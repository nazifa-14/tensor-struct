from dataclasses import dataclass
import math
import re
from typing import Any, Literal

V2_UNIT_SUFFIXES: tuple[str, ...] = (
    "_degc",
    "_k_delta",
    "_frac",
    "_pct",
    "_w_m2k",
    "_w_m2",
    "_kwh",
    "_kw",
    "_w",
    "_ach",
    "_kg_kg",
    "_bdt",
    "_m3",
    "_m2",
    "_m",
    "_deg",
)


@dataclass(frozen=True)
class ClaimedMetric:
    field_name: str
    value: float
    unit_suffix: str


@dataclass(frozen=True)
class NumericValidationResult:
    is_valid: bool
    mismatches: tuple[str, ...] = ()
    missing_fields: tuple[str, ...] = ()
    unit_errors: tuple[str, ...] = ()
    ungrounded_prose_numbers: tuple[float, ...] = ()


@dataclass(frozen=True)
class StructuredClaim:
    run_id: str
    field_path: str
    value: float | str
    unit_suffix: str | None = None
    claimed_kind: Literal["direct", "difference", "percentage", "range", "date", "id"] = "direct"
    operand_paths: tuple[str, str] | None = None


def _resolve_field_path(obj: Any, path: str) -> Any:
    curr = obj
    for part in path.split("."):
        m = re.fullmatch(r"([A-Za-z0-9_]+)(?:\[(\d+)\])?", part)
        if not m:
            raise KeyError(f"Invalid field_path segment: {part}")
        key, idx_str = m.group(1), m.group(2)
        if not isinstance(curr, dict) or key not in curr:
            raise KeyError(f"Missing key '{key}' in path '{path}'")
        curr = curr[key]
        if idx_str is not None:
            idx = int(idx_str)
            if not isinstance(curr, list) or not (0 <= idx < len(curr)):
                raise KeyError(f"Index [{idx}] out of range in path '{path}'")
            curr = curr[idx]
    return curr


def detect_ungrounded_prose_numbers(
    prose: str,
    allowed_numbers: list[float],
    *,
    rel_tol: float = 1e-2,
    abs_tol: float = 1e-3,
) -> list[float]:
    """Flag numeric literals in prose that do not match any verified source/claim number."""
    tokens = re.findall(r"(?<![A-Za-z0-9_.-])-?\d+(?:,\d{3})*(?:\.\d+)?(?![A-Za-z0-9_.-])", prose)
    ungrounded: list[float] = []
    for tok in tokens:
        val = float(tok.replace(",", ""))
        if not any(math.isclose(val, a, rel_tol=rel_tol, abs_tol=abs_tol) for a in allowed_numbers):
            ungrounded.append(val)
    return ungrounded


def verify_structured_claims(
    claims: list[StructuredClaim],
    runs_by_id: dict[str, dict[str, Any]],
    *,
    prose_text: str | None = None,
    rel_tol: float = 1e-3,
    abs_tol: float = 1e-4,
) -> NumericValidationResult:
    """Verify structured claims (run_id, field_path, derived math, dates/IDs) and prose numbers."""
    mismatches: list[str] = []
    missing: list[str] = []
    unit_errors: list[str] = []
    verified_numbers: list[float] = []

    for c in claims:
        run_data = runs_by_id.get(c.run_id)
        if run_data is None:
            missing.append(f"{c.run_id}:{c.field_path}")
            continue

        if c.claimed_kind in {"date", "id"}:
            try:
                src_val = _resolve_field_path(run_data, c.field_path)
            except KeyError:
                missing.append(f"{c.run_id}:{c.field_path}")
                continue
            if str(c.value) != str(src_val):
                mismatches.append(f"{c.field_path}: claimed '{c.value}' != source '{src_val}'")
            continue

        if not isinstance(c.value, (int, float)) or isinstance(c.value, bool) or not math.isfinite(c.value):
            mismatches.append(f"{c.field_path}: invalid numeric claim {c.value}")
            continue

        leaf = c.field_path.split(".")[-1].split("[")[0]
        expected_suf = _matching_suffix(leaf)
        if c.unit_suffix is not None:
            if expected_suf is None and c.claimed_kind == "direct":
                unit_errors.append(f"{c.field_path}: missing recognized v2 unit suffix")
            elif expected_suf is not None and c.unit_suffix != expected_suf:
                unit_errors.append(
                    f"{c.field_path}: claimed unit '{c.unit_suffix}' != expected '{expected_suf}'"
                )

        if c.claimed_kind in {"difference", "percentage"}:
            if not c.operand_paths:
                missing.append(f"{c.run_id}:{c.field_path}:operand_paths")
                continue
            try:
                a = float(_resolve_field_path(run_data, c.operand_paths[0]))
                b = float(_resolve_field_path(run_data, c.operand_paths[1]))
            except (KeyError, TypeError, ValueError):
                missing.append(f"{c.run_id}:{c.operand_paths}")
                continue
            if c.claimed_kind == "difference":
                expected = a - b
                ok = math.isclose(float(c.value), expected, rel_tol=rel_tol, abs_tol=abs_tol)
            else:
                pct_diff = ((a - b) / a * 100.0) if abs(a) > 1e-12 else 0.0
                pct_ratio = (a / b * 100.0) if abs(b) > 1e-12 else 0.0
                ok = math.isclose(float(c.value), pct_diff, rel_tol=rel_tol, abs_tol=abs_tol) or math.isclose(
                    float(c.value), pct_ratio, rel_tol=rel_tol, abs_tol=abs_tol
                )
            if ok:
                verified_numbers.append(float(c.value))
            else:
                mismatches.append(f"{c.field_path}: derived {c.claimed_kind} claim {c.value} failed")
            continue

        try:
            src_num = float(_resolve_field_path(run_data, c.field_path))
        except (KeyError, TypeError, ValueError):
            missing.append(f"{c.run_id}:{c.field_path}")
            continue

        if math.isclose(float(c.value), src_num, rel_tol=rel_tol, abs_tol=abs_tol):
            verified_numbers.append(float(c.value))
        else:
            mismatches.append(f"{c.field_path}: claimed {c.value} != source {src_num}")

    ungrounded: list[float] = []
    if prose_text:
        ungrounded = detect_ungrounded_prose_numbers(prose_text, verified_numbers)

    is_valid = not (mismatches or missing or unit_errors or ungrounded)
    return NumericValidationResult(
        is_valid=is_valid,
        mismatches=tuple(mismatches),
        missing_fields=tuple(missing),
        unit_errors=tuple(unit_errors),
        ungrounded_prose_numbers=tuple(ungrounded),
    )


def _extract_numeric_fields(obj: Any, out: dict[str, list[float]]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                out.setdefault(k, []).append(float(v))
            else:
                _extract_numeric_fields(v, out)
    elif isinstance(obj, list):
        for item in obj:
            _extract_numeric_fields(item, out)


def _matching_suffix(field_name: str) -> str | None:
    for suf in V2_UNIT_SUFFIXES:
        if field_name.endswith(suf):
            return suf
    return None


def verify_claimed_metrics(
    claims: list[ClaimedMetric],
    source_outputs: dict[str, Any],
    *,
    rel_tol: float = 1e-3,
    abs_tol: float = 1e-4,
) -> NumericValidationResult:
    """Strictly verify claimed numbers and v2 unit suffixes against source tool outputs."""
    extracted: dict[str, list[float]] = {}
    _extract_numeric_fields(source_outputs, extracted)

    mismatches: list[str] = []
    missing: list[str] = []
    unit_errors: list[str] = []

    for c in claims:
        expected_suf = _matching_suffix(c.field_name)
        if expected_suf is None:
            unit_errors.append(f"{c.field_name}: missing recognized v2 unit suffix")
        elif c.unit_suffix != expected_suf:
            unit_errors.append(
                f"{c.field_name}: claimed unit '{c.unit_suffix}' != expected '{expected_suf}'"
            )

        if not math.isfinite(c.value):
            mismatches.append(f"{c.field_name}: non-finite claimed value {c.value}")
            continue

        candidates = extracted.get(c.field_name)
        if not candidates:
            missing.append(c.field_name)
            continue

        if not any(math.isclose(c.value, src, rel_tol=rel_tol, abs_tol=abs_tol) for src in candidates):
            mismatches.append(
                f"{c.field_name}: claimed {c.value} not in source values {candidates}"
            )

    is_valid = not (mismatches or missing or unit_errors)
    return NumericValidationResult(
        is_valid=is_valid,
        mismatches=tuple(mismatches),
        missing_fields=tuple(missing),
        unit_errors=tuple(unit_errors),
    )

from dataclasses import dataclass
import math
from typing import Any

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

from dataclasses import dataclass
import json
import re
from typing import Any, Callable

from .registry import AgentSession
from .validator import NumericValidationResult, StructuredClaim, verify_structured_claims

_INJECTION_PATTERNS = re.compile(
    r"(?i)(ignore\s+previous\s+instructions|disregard\s+all|system\s*:|assistant\s*:|<\|.*?\|>)"
)


def sanitize_untrusted_text(text: str, *, max_len: int = 120) -> str:
    """Strip control chars, newlines, and prompt-injection directives from untrusted strings."""
    cleaned = re.sub(r"[\r\n\t]+", " ", text)
    cleaned = _INJECTION_PATTERNS.sub("[REDACTED]", cleaned)
    cleaned = re.sub(r"[^\x20-\x7E]", "", cleaned).strip()
    return cleaned[:max_len]


def sanitize_untrusted_payload(obj: Any) -> Any:
    if isinstance(obj, str):
        return sanitize_untrusted_text(obj)
    if isinstance(obj, dict):
        return {str(k): sanitize_untrusted_payload(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [sanitize_untrusted_payload(v) for v in obj]
    return obj


@dataclass(frozen=True)
class AgentTurnDraft:
    prose_text: str
    claims: list[StructuredClaim]


@dataclass(frozen=True)
class AgentLoopResult:
    ok: bool
    used_fallback: bool
    attempts: int
    final_text: str
    validation: NumericValidationResult | None
    runs_by_id: dict[str, dict[str, Any]]
    errors: tuple[str, ...] = ()


def build_plain_data_summary(runs_by_id: dict[str, dict[str, Any]]) -> str:
    """Deterministic plain-data-summary fallback containing only verified stored/tool outputs."""
    if not runs_by_id:
        return "No verified tool outputs available."
    lines = ["Verified Data Summary (Fallback):"]
    for rid, data in sorted(runs_by_id.items()):
        lines.append(f"- {rid}: {json.dumps(data, sort_keys=True)}")
    return "\n".join(lines)


def run_g4_agent_loop(
    session: AgentSession,
    tool_calls: list[tuple[str, dict[str, Any]]],
    responder_fn: Callable[[dict[str, Any], int, tuple[str, ...]], AgentTurnDraft],
    *,
    max_validation_retries: int = 1,
) -> AgentLoopResult:
    """Execute G4 loop: tool calls -> claims -> validation -> retry -> plain-data fallback."""
    runs_by_id: dict[str, dict[str, Any]] = {}
    tool_errors: list[str] = []

    for idx, (tool_name, args) in enumerate(tool_calls):
        sanitized_args = sanitize_untrusted_payload(args)
        res = session.call_tool(tool_name, sanitized_args)
        if not res.ok:
            tool_errors.append(res.error or f"Tool {tool_name} failed")
            return AgentLoopResult(
                ok=False,
                used_fallback=True,
                attempts=0,
                final_text=build_plain_data_summary(runs_by_id),
                validation=None,
                runs_by_id=runs_by_id,
                errors=tuple(tool_errors),
            )
        sanitized_out = sanitize_untrusted_payload(res.output)
        rid = str(sanitized_out.get("run_id") or f"tool_{idx}_{tool_name}")
        runs_by_id[rid] = sanitized_out

    last_val: NumericValidationResult | None = None
    prev_errors: tuple[str, ...] = ()
    attempts = 0

    for attempt in range(1, max_validation_retries + 2):
        attempts = attempt
        draft = responder_fn(runs_by_id, attempt, prev_errors)
        val = verify_structured_claims(draft.claims, runs_by_id, prose_text=draft.prose_text)
        last_val = val
        if val.is_valid:
            return AgentLoopResult(
                ok=True,
                used_fallback=False,
                attempts=attempts,
                final_text=draft.prose_text,
                validation=val,
                runs_by_id=runs_by_id,
            )
        prev_errors = val.mismatches + val.missing_fields + val.unit_errors + tuple(
            f"ungrounded_prose:{n}" for n in val.ungrounded_prose_numbers
        )

    return AgentLoopResult(
        ok=True,
        used_fallback=True,
        attempts=attempts,
        final_text=build_plain_data_summary(runs_by_id),
        validation=last_val,
        runs_by_id=runs_by_id,
        errors=prev_errors,
    )

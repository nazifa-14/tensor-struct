import time

from backend.agent import (
    AgentExecutionBudget,
    AgentSession,
    AgentToolRegistry,
    StructuredClaim,
    verify_structured_claims,
)


def test_agent_allowlist_step_and_time_budgets():
    reg = AgentToolRegistry()
    reg.register("allowed_op", "Allowed", lambda a: {"ok": True})
    reg.register("forbidden_op", "Forbidden", lambda a: {"ok": True})

    session = AgentSession(
        reg,
        AgentExecutionBudget(max_steps=2, max_seconds=5.0, allowed_tools=frozenset({"allowed_op"})),
    )
    assert session.call_tool("forbidden_op", {}).error == "Tool 'forbidden_op' not in allow-list"
    assert session.call_tool("allowed_op", {}).ok is True
    assert session.call_tool("allowed_op", {}).ok is True
    assert "Step budget exceeded" in (session.call_tool("allowed_op", {}).error or "")

    expired = AgentSession(
        reg,
        AgentExecutionBudget(max_steps=5, max_seconds=-0.01, allowed_tools=frozenset({"allowed_op"})),
    )
    time.sleep(0.01)
    assert "Time budget exceeded" in (expired.call_tool("allowed_op", {}).error or "")


def test_adversarial_structured_claims_and_prose_numbers():
    runs = {
        "run-101": {
            "run_id": "run-101",
            "updated_date": "2026-12-12",
            "baseline_peak_indoor_degc": 34.0,
            "scenario_peak_indoor_degc": 30.6,
            "total_cost": {"min_bdt": 28500.0, "likely_bdt": 32000.0, "max_bdt": 36500.0},
            "pareto_frontier": [{"peak_indoor_degc": 30.6}],
        }
    }

    # Valid structured claims (direct, derived difference, derived percentage, range, date, ID) + clean prose
    ok = verify_structured_claims(
        [
            StructuredClaim("run-101", "run_id", "run-101", claimed_kind="id"),
            StructuredClaim("run-101", "updated_date", "2026-12-12", claimed_kind="date"),
            StructuredClaim("run-101", "total_cost.likely_bdt", 32000.0, "_bdt"),
            StructuredClaim("run-101", "pareto_frontier[0].peak_indoor_degc", 30.6, "_degc"),
            StructuredClaim(
                "run-101",
                "peak_drop_k_delta",
                3.4,
                "_k_delta",
                claimed_kind="difference",
                operand_paths=("baseline_peak_indoor_degc", "scenario_peak_indoor_degc"),
            ),
            StructuredClaim(
                "run-101",
                "peak_drop_pct",
                10.0,
                "_pct",
                claimed_kind="percentage",
                operand_paths=("baseline_peak_indoor_degc", "scenario_peak_indoor_degc"),
            ),
        ],
        runs,
        prose_text="Likely cost is 32,000 BDT with a 3.4 K (10.0%) peak drop to 30.6 degC.",
    )
    assert ok.is_valid is True
    assert ok.ungrounded_prose_numbers == ()

    # Adversarial tampering: wrong rounding, unit mismatch, fake date, fake difference, hidden prose number
    bad = verify_structured_claims(
        [
            StructuredClaim("run-101", "total_cost.likely_bdt", 31500.0, "_usd"),
            StructuredClaim("run-101", "updated_date", "2026-01-01", claimed_kind="date"),
            StructuredClaim(
                "run-101",
                "peak_drop_k_delta",
                5.5,
                "_k_delta",
                claimed_kind="difference",
                operand_paths=("baseline_peak_indoor_degc", "scenario_peak_indoor_degc"),
            ),
            StructuredClaim("run-999", "run_id", "run-999", claimed_kind="id"),
        ],
        runs,
        prose_text="Hidden unverified claim: 42.5% cooling savings.",
    )
    assert bad.is_valid is False
    assert len(bad.mismatches) == 3
    assert len(bad.unit_errors) == 1
    assert "run-999:run_id" in bad.missing_fields
    assert 42.5 in bad.ungrounded_prose_numbers

from backend.agent import (
    AgentToolRegistry,
    ClaimedMetric,
    verify_claimed_metrics,
)


def test_agent_tool_registry_dispatch():
    reg = AgentToolRegistry()
    reg.register(
        "echo_thermal",
        "Return mock thermal summary",
        lambda args: {"peak_indoor_degc": 31.4, "nested": {"likely_bdt": 32000.0}},
    )
    assert reg.list_tools() == ["echo_thermal"]

    ok_res = reg.dispatch("echo_thermal", {"zone": "z1"})
    assert ok_res.ok is True
    assert ok_res.output["peak_indoor_degc"] == 31.4

    bad_res = reg.dispatch("missing_tool", {})
    assert bad_res.ok is False
    assert "Unknown tool" in (bad_res.error or "")


def test_strict_numeric_and_unit_validator():
    source = {
        "peak_indoor_degc": 31.42,
        "total_cost": {"min_bdt": 28500.0, "likely_bdt": 32000.0, "max_bdt": 36500.0},
        "cooling_reduction_pct": 18.5,
    }

    valid = verify_claimed_metrics(
        [
            ClaimedMetric("peak_indoor_degc", 31.42, "_degc"),
            ClaimedMetric("likely_bdt", 32000.0, "_bdt"),
            ClaimedMetric("cooling_reduction_pct", 18.5, "_pct"),
        ],
        source,
    )
    assert valid.is_valid is True

    invalid = verify_claimed_metrics(
        [
            ClaimedMetric("peak_indoor_degc", 26.0, "_degc"),  # fabricated number
            ClaimedMetric("likely_bdt", 32000.0, "_usd"),  # unit mismatch
            ClaimedMetric("unverified_metric_kwh", 10.0, "_kwh"),  # missing from source
        ],
        source,
    )
    assert invalid.is_valid is False
    assert len(invalid.mismatches) == 1
    assert len(invalid.unit_errors) == 1
    assert invalid.missing_fields == ("unverified_metric_kwh",)

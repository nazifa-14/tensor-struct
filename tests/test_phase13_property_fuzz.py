import math
import random

from pydantic import ValidationError
import pytest

from backend.app import main as app_main
from backend.schemas.common import CostRangeBDT
from backend.schemas.units import (
    celsius_to_kelvin,
    fraction_to_pct,
    kelvin_to_celsius,
    pct_to_fraction,
    r_value_to_u_value,
    sqft_to_sqm,
    sqm_to_sqft,
    u_value_to_r_value,
)
from engines.thermal_rc import (
    RCHourlyInput,
    RCZoneParams,
    humidity_ratio_from_rh,
    simulate_multinode_rc_zone,
    simulate_rc_zone,
)
from engines.surrogates.model import rc_params_to_multinode


def test_g1_to_g4_gate_status_endpoint():
    res = app_main.get_gates_status()
    gates = res["gates"]
    assert set(gates.keys()) == {"G1", "G2", "G3", "G4"}
    valid_statuses = {"passed", "partial", "pending", "unverified"}
    for g in gates.values():
        assert g["status"] in valid_statuses
        assert g["detail"]
    # G1 is honest: 'partial' when EnergyPlus CLI is not installed, 'passed' when available
    assert gates["G1"]["status"] in {"partial", "passed"}


def test_fuzz_unit_conversions_and_cost_bands():
    rng = random.Random(2026)
    for _ in range(30):
        area = rng.uniform(0.1, 5000.0)
        assert math.isclose(sqft_to_sqm(sqm_to_sqft(area)), area, rel_tol=1e-9)
        temp_c = rng.uniform(-40.0, 60.0)
        assert math.isclose(kelvin_to_celsius(celsius_to_kelvin(temp_c)), temp_c, rel_tol=1e-9)
        u_val = rng.uniform(0.1, 8.0)
        assert math.isclose(r_value_to_u_value(u_value_to_r_value(u_val)), u_val, rel_tol=1e-9)
        pct = rng.uniform(0.0, 100.0)
        assert math.isclose(fraction_to_pct(pct_to_fraction(pct)), pct, rel_tol=1e-9)

        a = rng.uniform(100.0, 1000.0)
        b = a + rng.uniform(10.0, 500.0)
        c = b + rng.uniform(10.0, 500.0)
        cb = CostRangeBDT(min_bdt=a, likely_bdt=b, max_bdt=c)
        assert cb.min_bdt <= cb.likely_bdt <= cb.max_bdt
        with pytest.raises(ValidationError):
            CostRangeBDT(min_bdt=b, likely_bdt=a, max_bdt=c)


def test_fuzz_rc_solvers_physical_invariants():
    rng = random.Random(2026)
    for idx in range(15):
        is_cond = bool(idx % 2)
        params = RCZoneParams(
            zone_id=f"fuzz-{idx}",
            floor_area_m2=rng.uniform(20.0, 200.0),
            volume_m3=rng.uniform(60.0, 600.0),
            opaque_ua_w_k=rng.uniform(40.0, 400.0),
            glazing_ua_w_k=rng.uniform(10.0, 100.0),
            solar_gain_factor_m2=rng.uniform(0.5, 12.0),
            thermal_capacitance_j_k=rng.uniform(2_000_000.0, 20_000_000.0),
            internal_gains_w=rng.uniform(0.0, 800.0),
            infiltration_ach=rng.uniform(0.2, 1.5),
            is_conditioned=is_cond,
            cooling_setpoint_degc=25.0 if is_cond else None,
            max_cooling_capacity_w=8000.0 if is_cond else 0.0,
        )
        w_out = humidity_ratio_from_rh(rng.uniform(20.0, 38.0), rng.uniform(30.0, 90.0))
        inputs = [
            RCHourlyInput(
                timestamp_iso=f"2025-05-15T{hr:02d}:00:00",
                outdoor_dry_bulb_degc=rng.uniform(22.0, 40.0),
                outdoor_humidity_ratio_kg_kg=w_out,
                solar_irradiance_w_m2=rng.uniform(0.0, 950.0),
                ventilation_ach=rng.uniform(0.0, 3.0),
            )
            for hr in range(12)
        ]
        r1 = simulate_rc_zone(params, inputs)
        r2 = simulate_multinode_rc_zone(rc_params_to_multinode(params), inputs)
        for res in (r1, r2):
            assert math.isfinite(res.peak_indoor_degc)
            assert math.isfinite(res.mean_indoor_degc)
            assert res.mean_indoor_degc <= res.peak_indoor_degc + 1e-9
            assert all(s.indoor_humidity_ratio_kg_kg >= 0.0 for s in res.hourly)
            if not is_cond:
                assert res.total_cooling_kwh is None
            else:
                assert res.total_cooling_kwh is not None and res.total_cooling_kwh >= 0.0

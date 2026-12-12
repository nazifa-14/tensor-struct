from dataclasses import dataclass
import json
import math
from pathlib import Path

from .network import RCHourlyInput, RCSimulationResult, RCZoneParams, simulate_rc_zone


@dataclass(frozen=True)
class ReferenceCaseBenchmark:
    case_id: str
    source: str
    reference_peak_degc: float
    reference_mean_degc: float
    reference_cooling_kwh: float | None = None
    tolerance_k_delta: float = 2.0
    tolerance_kwh: float | None = None


@dataclass(frozen=True)
class BenchmarkComparisonResult:
    case_id: str
    peak_error_k_delta: float
    mean_error_k_delta: float
    cooling_error_kwh: float | None
    within_tolerance: bool
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class G1BenchmarkReport:
    case_id: str
    source: str
    provenance_origin: str
    is_independent_energyplus: bool
    is_held_out: bool
    n_hours: int
    cvrmse_pct: float
    nmbe_pct: float
    peak_temp_error_k_delta: float
    min_temp_error_k_delta: float
    cooling_kwh_error: float | None
    gate_g1_passed: bool
    tolerance_cvrmse_pct: float
    tolerance_nmbe_pct: float


def compute_cvrmse_and_nmbe(predicted: list[float], observed: list[float]) -> tuple[float, float]:
    """ASHRAE Guideline 14 hourly CV(RMSE)% and NMBE%."""
    if not observed or len(predicted) != len(observed):
        raise ValueError("predicted and observed must be non-empty and equal length")
    n = len(observed)
    mean_obs = sum(observed) / n
    if abs(mean_obs) <= 1e-9:
        raise ValueError("Mean observed value too close to zero for CVRMSE/NMBE")
    rmse = math.sqrt(sum((p - o) ** 2 for p, o in zip(predicted, observed)) / n)
    mbe = sum(p - o for p, o in zip(predicted, observed)) / n
    return (rmse / mean_obs) * 100.0, (mbe / mean_obs) * 100.0


def _eval_single_case(
    case: dict,
    provenance_origin: str,
    is_independent_energyplus: bool,
) -> G1BenchmarkReport:
    zp = case["zone_params"]
    params = RCZoneParams(
        zone_id=zp["zone_id"],
        floor_area_m2=zp["floor_area_m2"],
        volume_m3=zp["volume_m3"],
        opaque_ua_w_k=zp["opaque_ua_w_k"],
        glazing_ua_w_k=zp["glazing_ua_w_k"],
        solar_gain_factor_m2=zp["solar_gain_factor_m2"],
        thermal_capacitance_j_k=zp["thermal_capacitance_j_k"],
        internal_gains_w=zp.get("internal_gains_w", 0.0),
        infiltration_ach=zp.get("infiltration_ach", 0.5),
        is_conditioned=zp.get("is_conditioned", False),
        cooling_setpoint_degc=zp.get("cooling_setpoint_degc"),
        max_cooling_capacity_w=zp.get("max_cooling_capacity_w", 0.0),
    )
    hourly_ref = case["hourly_reference"]
    inputs = [
        RCHourlyInput(
            timestamp_iso=h["timestamp_iso"],
            outdoor_dry_bulb_degc=h["outdoor_dry_bulb_degc"],
            outdoor_humidity_ratio_kg_kg=0.008,
            solar_irradiance_w_m2=h["solar_irradiance_w_m2"],
        )
        for h in hourly_ref
    ]
    obs = [h["reference_indoor_degc"] for h in hourly_ref]
    sim = simulate_rc_zone(params, inputs, initial_temp_degc=case.get("initial_temp_degc", 24.0))
    pred = [s.indoor_air_degc for s in sim.hourly]

    cvrmse, nmbe = compute_cvrmse_and_nmbe(pred, obs)
    peak_err = abs(max(pred) - max(obs))
    min_err = abs(min(pred) - min(obs))

    ref_cool = case.get("reference_cooling_kwh")
    cool_err: float | None = None
    cool_ok = True
    if ref_cool is not None:
        if sim.total_cooling_kwh is None:
            cool_ok = False
        else:
            cool_err = abs(sim.total_cooling_kwh - ref_cool)
            tol_cool = case.get("tolerance_cooling_kwh", 2.0)
            cool_ok = cool_err <= tol_cool

    tol_cv = case.get("tolerance_cvrmse_pct", 30.0)
    tol_nmbe = case.get("tolerance_nmbe_pct", 10.0)
    tol_peak = case.get("tolerance_peak_k_delta", 2.5)
    passed = (cvrmse <= tol_cv) and (abs(nmbe) <= tol_nmbe) and (peak_err <= tol_peak) and cool_ok

    return G1BenchmarkReport(
        case_id=case["case_id"],
        source=case["source"],
        provenance_origin=provenance_origin,
        is_independent_energyplus=is_independent_energyplus,
        is_held_out=bool(case.get("is_held_out", False)),
        n_hours=len(obs),
        cvrmse_pct=cvrmse,
        nmbe_pct=nmbe,
        peak_temp_error_k_delta=peak_err,
        min_temp_error_k_delta=min_err,
        cooling_kwh_error=cool_err,
        gate_g1_passed=passed,
        tolerance_cvrmse_pct=tol_cv,
        tolerance_nmbe_pct=tol_nmbe,
    )


def run_g1_benchmark_suite(benchmark_path: Path) -> list[G1BenchmarkReport]:
    raw = json.loads(benchmark_path.read_text(encoding="utf-8"))
    prov = raw.get("provenance", {})
    origin = prov.get("data_origin", "unspecified")
    is_ep = bool(prov.get("is_independent_energyplus", False))
    if "cases" in raw:
        return [_eval_single_case(c, origin, is_ep) for c in raw["cases"]]
    return [_eval_single_case(raw, origin, is_ep)]


def run_g1_benchmark_file(benchmark_path: Path) -> G1BenchmarkReport:
    return run_g1_benchmark_suite(benchmark_path)[0]


def compare_against_reference(
    sim: RCSimulationResult,
    benchmark: ReferenceCaseBenchmark,
) -> BenchmarkComparisonResult:
    peak_err = abs(sim.peak_indoor_degc - benchmark.reference_peak_degc)
    mean_err = abs(sim.mean_indoor_degc - benchmark.reference_mean_degc)

    cool_err: float | None = None
    cool_ok = True
    notes: list[str] = []

    if benchmark.reference_cooling_kwh is not None:
        if sim.total_cooling_kwh is None:
            cool_ok = False
            notes.append("Benchmark expects conditioned cooling_kwh, but simulation is free-running.")
        else:
            cool_err = abs(sim.total_cooling_kwh - benchmark.reference_cooling_kwh)
            if benchmark.tolerance_kwh is not None and cool_err > benchmark.tolerance_kwh:
                cool_ok = False

    within = (peak_err <= benchmark.tolerance_k_delta) and (mean_err <= benchmark.tolerance_k_delta) and cool_ok
    return BenchmarkComparisonResult(
        case_id=benchmark.case_id,
        peak_error_k_delta=peak_err,
        mean_error_k_delta=mean_err,
        cooling_error_kwh=cool_err,
        within_tolerance=within,
        notes=tuple(notes),
    )


def ashrae140_case600_hook() -> tuple[RCZoneParams, list[RCHourlyInput], ReferenceCaseBenchmark]:
    """24h ASHRAE 140 Case 600-inspired lightweight test-cell validation hook."""
    params = RCZoneParams(
        zone_id="ashrae140_600ff",
        floor_area_m2=48.0,
        volume_m3=129.6,
        opaque_ua_w_k=48.0,
        glazing_ua_w_k=36.0,
        solar_gain_factor_m2=2.2,
        thermal_capacitance_j_k=4_200_000.0,
        internal_gains_w=200.0,
        infiltration_ach=0.5,
        is_conditioned=False,
    )
    inputs = [
        RCHourlyInput(
            timestamp_iso=f"2025-07-15T{hr:02d}:00:00",
            outdoor_dry_bulb_degc=20.0 + 8.0 * max(0.0, 1.0 - abs(hr - 14) / 8.0),
            outdoor_humidity_ratio_kg_kg=0.008,
            solar_irradiance_w_m2=700.0 * max(0.0, 1.0 - abs(hr - 12) / 6.0),
            ventilation_ach=0.0,
        )
        for hr in range(24)
    ]
    benchmark = ReferenceCaseBenchmark(
        case_id="ASHRAE-140-600FF-24H-HOOK",
        source="EnergyPlus reference calibration hook",
        reference_peak_degc=31.0,
        reference_mean_degc=26.5,
        reference_cooling_kwh=None,
        tolerance_k_delta=4.0,
    )
    return params, inputs, benchmark

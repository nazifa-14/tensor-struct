from dataclasses import dataclass

from .network import RCHourlyInput, RCSimulationResult, RCZoneParams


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

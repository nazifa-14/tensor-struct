from dataclasses import dataclass
from typing import Literal

from engines.thermal_rc import (
    THERMAL_RC_ENGINE_VERSION,
    RCHourlyInput,
    RCZoneParams,
    simulate_multinode_rc_zone,
    simulate_rc_zone,
)

from .model import SurrogateModel, SurrogatePrediction, rc_params_to_multinode

VerificationTrigger = Literal[
    "OUT_OF_DOMAIN",
    "HIGH_UNCERTAINTY",
    "TOP_CANDIDATE_RECHECK",
    "FORCED_AUDIT",
    "STALE_ENGINE_VERSION",
]


@dataclass(frozen=True)
class VerifiedSurrogateResult:
    surrogate_prediction: SurrogatePrediction
    physics_rechecked: bool
    triggers: tuple[VerificationTrigger, ...]
    physics_peak_degc: float | None
    surrogate_error_k_delta: float | None
    final_peak_degc: float
    used_fallback: bool
    confidence_score: float
    scenario_tag: str
    is_scenario: bool
    assumptions: tuple[str, ...]
    limitations: tuple[str, ...]


def verify_surrogate_with_physics(
    surrogate: SurrogateModel,
    base_params: RCZoneParams,
    base_inputs: list[RCHourlyInput],
    *,
    opaque_ua_w_k: float,
    solar_gain_factor_m2: float,
    infiltration_ach: float,
    outdoor_temp_offset_k_delta: float = 0.0,
    uncertainty_threshold_k_delta: float = 1.0,
    is_top_candidate: bool = True,
    force_recheck: bool = False,
    expected_engine_version: str = THERMAL_RC_ENGINE_VERSION,
    initial_temp_degc: float = 26.0,
) -> VerifiedSurrogateResult:
    """Gate G3: mandatory physics re-check for OOD, high-uncertainty, or top candidates."""
    pred = surrogate.predict(
        opaque_ua_w_k=opaque_ua_w_k,
        solar_gain_factor_m2=solar_gain_factor_m2,
        infiltration_ach=infiltration_ach,
        outdoor_temp_offset_k_delta=outdoor_temp_offset_k_delta,
    )

    triggers: list[VerificationTrigger] = []
    if pred.provenance.engine_version != expected_engine_version:
        triggers.append("STALE_ENGINE_VERSION")
    if pred.is_out_of_domain:
        triggers.append("OUT_OF_DOMAIN")
    if pred.uncertainty_k_delta > uncertainty_threshold_k_delta:
        triggers.append("HIGH_UNCERTAINTY")
    if is_top_candidate:
        triggers.append("TOP_CANDIDATE_RECHECK")
    if force_recheck:
        triggers.append("FORCED_AUDIT")

    physics_rechecked = len(triggers) > 0
    physics_peak: float | None = None
    err_k: float | None = None
    used_fallback = False

    if physics_rechecked:
        p = RCZoneParams(
            zone_id=base_params.zone_id,
            floor_area_m2=base_params.floor_area_m2,
            volume_m3=base_params.volume_m3,
            opaque_ua_w_k=opaque_ua_w_k,
            glazing_ua_w_k=base_params.glazing_ua_w_k,
            solar_gain_factor_m2=solar_gain_factor_m2,
            thermal_capacitance_j_k=base_params.thermal_capacitance_j_k,
            internal_gains_w=base_params.internal_gains_w,
            infiltration_ach=infiltration_ach,
            is_conditioned=base_params.is_conditioned,
            cooling_setpoint_degc=base_params.cooling_setpoint_degc,
            max_cooling_capacity_w=base_params.max_cooling_capacity_w,
        )
        inps = [
            RCHourlyInput(
                timestamp_iso=i.timestamp_iso,
                outdoor_dry_bulb_degc=i.outdoor_dry_bulb_degc + outdoor_temp_offset_k_delta,
                outdoor_humidity_ratio_kg_kg=i.outdoor_humidity_ratio_kg_kg,
                solar_irradiance_w_m2=i.solar_irradiance_w_m2,
                ventilation_ach=i.ventilation_ach,
                moisture_generation_kg_s=i.moisture_generation_kg_s,
            )
            for i in base_inputs
        ]
        if pred.provenance.rc_model_type == "2R2C":
            physics_peak = simulate_multinode_rc_zone(
                rc_params_to_multinode(p),
                inps,
                initial_air_degc=initial_temp_degc,
                initial_mass_degc=initial_temp_degc,
            ).peak_indoor_degc
        else:
            physics_peak = simulate_rc_zone(
                p, inps, initial_temp_degc=initial_temp_degc
            ).peak_indoor_degc
        err_k = abs(pred.predicted_peak_degc - physics_peak)
        used_fallback = (
            pred.is_out_of_domain
            or ("STALE_ENGINE_VERSION" in triggers)
            or (err_k > uncertainty_threshold_k_delta)
        )
        final_peak = physics_peak
        confidence = 0.85 if not used_fallback else 0.78
    else:
        final_peak = pred.predicted_peak_degc
        confidence = max(0.5, 0.80 - 0.1 * pred.uncertainty_k_delta)

    return VerifiedSurrogateResult(
        surrogate_prediction=pred,
        physics_rechecked=physics_rechecked,
        triggers=tuple(triggers),
        physics_peak_degc=physics_peak,
        surrogate_error_k_delta=err_k,
        final_peak_degc=final_peak,
        used_fallback=used_fallback,
        confidence_score=confidence,
        scenario_tag="scenario_not_forecast",
        is_scenario=True,
        assumptions=pred.provenance.assumptions,
        limitations=pred.provenance.limitations,
    )

from backend.schemas.common import UncertaintyMetadata
from backend.schemas.surrogate import SurrogatePredictionSchema, VerifiedSurrogateResultSchema
from engines.surrogates import train_rc_surrogate, verify_surrogate_with_physics
from engines.thermal_rc import RCHourlyInput, RCZoneParams


def train_and_verify_surrogate(
    *,
    base_params: RCZoneParams,
    base_inputs: list[RCHourlyInput],
    opaque_ua_w_k: float,
    solar_gain_factor_m2: float,
    infiltration_ach: float,
    outdoor_temp_offset_k_delta: float = 0.0,
    n_samples: int = 24,
    seed: int = 42,
    is_top_candidate: bool = True,
    uncertainty_threshold_k_delta: float = 1.0,
) -> VerifiedSurrogateResultSchema:
    model = train_rc_surrogate(base_params, base_inputs, n_samples=n_samples, seed=seed)
    res = verify_surrogate_with_physics(
        model,
        base_params,
        base_inputs,
        opaque_ua_w_k=opaque_ua_w_k,
        solar_gain_factor_m2=solar_gain_factor_m2,
        infiltration_ach=infiltration_ach,
        outdoor_temp_offset_k_delta=outdoor_temp_offset_k_delta,
        is_top_candidate=is_top_candidate,
        uncertainty_threshold_k_delta=uncertainty_threshold_k_delta,
    )
    sp = res.surrogate_prediction
    return VerifiedSurrogateResultSchema(
        surrogate_prediction=SurrogatePredictionSchema(
            model_id=sp.provenance.model_id,
            n_training_samples=sp.provenance.n_training_samples,
            train_rmse_k_delta=sp.provenance.train_rmse_k_delta,
            predicted_peak_degc=sp.predicted_peak_degc,
            interval_p10_degc=sp.interval_p10_degc,
            interval_p90_degc=sp.interval_p90_degc,
            uncertainty_k_delta=sp.uncertainty_k_delta,
            is_out_of_domain=sp.is_out_of_domain,
            domain_violations=list(sp.domain_violations),
        ),
        physics_rechecked=res.physics_rechecked,
        triggers=list(res.triggers),
        physics_peak_degc=res.physics_peak_degc,
        surrogate_error_k_delta=res.surrogate_error_k_delta,
        final_peak_degc=res.final_peak_degc,
        used_fallback=res.used_fallback,
        uncertainty=UncertaintyMetadata(
            confidence_score=res.confidence_score,
            assumptions=list(res.assumptions),
            data_source=sp.provenance.model_id,
        ),
        limitations=list(res.limitations),
    )

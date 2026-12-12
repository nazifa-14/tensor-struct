from dataclasses import dataclass

from engines.thermal_rc import RCZoneParams


@dataclass(frozen=True)
class CostBandBDT:
    min_bdt: float
    likely_bdt: float
    max_bdt: float
    source: str | None = None
    updated_date: str | None = None
    region: str | None = None
    price_basis: str | None = None

    def __post_init__(self) -> None:
        if self.min_bdt < 0 or not (self.min_bdt <= self.likely_bdt <= self.max_bdt):
            raise ValueError("CostBandBDT requires 0 <= min_bdt <= likely_bdt <= max_bdt")


@dataclass(frozen=True)
class InterventionCandidate:
    id: str
    name: str
    category: str
    applicable_surfaces: tuple[str, ...]
    applicable_archetypes: tuple[str, ...]
    cost_per_m2: CostBandBDT
    fixed_cost: CostBandBDT | None = None
    target_u_value_w_m2k: float | None = None
    solar_gain_reduction_frac: float = 0.0
    delta_ventilation_ach: float = 0.0
    requires_ventilation_suitability: bool = False
    assumptions: tuple[str, ...] = ()


@dataclass(frozen=True)
class BuildingContextForIntervention:
    archetype: str
    roof_area_m2: float
    wall_area_m2: float
    window_area_m2: float
    baseline_u_wall_w_m2k: float
    baseline_u_roof_w_m2k: float
    ventilation_suitable: bool | None = None
    ventilation_flags: tuple[str, ...] = ()


@dataclass(frozen=True)
class ApplicabilityAssessment:
    intervention_id: str
    is_applicable: bool
    applicable_area_m2: float
    infeasible_reasons: tuple[str, ...] = ()
    missing_data_flags: tuple[str, ...] = ()
    unsupported_assumptions: tuple[str, ...] = ()


@dataclass(frozen=True)
class ModifiedRCParamsResult:
    params: RCZoneParams
    total_cost: CostBandBDT
    assessments: tuple[ApplicabilityAssessment, ...]
    applied_ids: tuple[str, ...]
    assumptions: tuple[str, ...]
    limitations: tuple[str, ...]


def _surface_area_for_intervention(
    surfaces: tuple[str, ...], ctx: BuildingContextForIntervention
) -> float:
    area = 0.0
    if "roof" in surfaces:
        area += max(0.0, ctx.roof_area_m2)
    if "wall" in surfaces:
        area += max(0.0, ctx.wall_area_m2)
    if "window" in surfaces:
        area += max(0.0, ctx.window_area_m2)
    return area


def check_intervention_applicability(
    candidate: InterventionCandidate,
    ctx: BuildingContextForIntervention,
) -> ApplicabilityAssessment:
    reasons: list[str] = []
    missing: list[str] = []
    unsupported: list[str] = []

    if ctx.archetype not in candidate.applicable_archetypes:
        reasons.append(f"ARCHETYPE_UNSUPPORTED:{ctx.archetype}")

    area_m2 = _surface_area_for_intervention(candidate.applicable_surfaces, ctx)
    if area_m2 <= 0.0:
        reasons.append("ZERO_APPLICABLE_SURFACE_AREA")

    if candidate.requires_ventilation_suitability:
        if ctx.ventilation_suitable is None:
            missing.append("MISSING_VENTILATION_CONTEXT")
        elif not ctx.ventilation_suitable:
            reasons.append("VENTILATION_UNSUITABLE:" + ",".join(ctx.ventilation_flags or ("FLAGGED",)))

    if candidate.solar_gain_reduction_frac < 0.0 or candidate.solar_gain_reduction_frac > 1.0:
        unsupported.append("SOLAR_GAIN_REDUCTION_OUT_OF_RANGE")

    is_ok = len(reasons) == 0 and len(missing) == 0 and len(unsupported) == 0
    return ApplicabilityAssessment(
        intervention_id=candidate.id,
        is_applicable=is_ok,
        applicable_area_m2=area_m2,
        infeasible_reasons=tuple(reasons),
        missing_data_flags=tuple(missing),
        unsupported_assumptions=tuple(unsupported),
    )


def apply_intervention_deltas(
    base_params: RCZoneParams,
    candidates: list[InterventionCandidate],
    ctx: BuildingContextForIntervention,
) -> ModifiedRCParamsResult:
    opaque_ua = base_params.opaque_ua_w_k
    glazing_ua = base_params.glazing_ua_w_k
    solar_factor = base_params.solar_gain_factor_m2
    infiltration_ach = base_params.infiltration_ach

    min_total = 0.0
    likely_total = 0.0
    max_total = 0.0
    assessments: list[ApplicabilityAssessment] = []
    applied_ids: list[str] = []
    assumptions: list[str] = []

    for cand in candidates:
        assess = check_intervention_applicability(cand, ctx)
        assessments.append(assess)
        if not assess.is_applicable:
            continue

        applied_ids.append(cand.id)
        area = assess.applicable_area_m2
        min_total += cand.cost_per_m2.min_bdt * area + (cand.fixed_cost.min_bdt if cand.fixed_cost else 0.0)
        likely_total += cand.cost_per_m2.likely_bdt * area + (
            cand.fixed_cost.likely_bdt if cand.fixed_cost else 0.0
        )
        max_total += cand.cost_per_m2.max_bdt * area + (cand.fixed_cost.max_bdt if cand.fixed_cost else 0.0)

        if cand.target_u_value_w_m2k is not None:
            if "roof" in cand.applicable_surfaces and cand.target_u_value_w_m2k < ctx.baseline_u_roof_w_m2k:
                delta_ua = (ctx.baseline_u_roof_w_m2k - cand.target_u_value_w_m2k) * ctx.roof_area_m2
                opaque_ua = max(1.0, opaque_ua - delta_ua)
            if "wall" in cand.applicable_surfaces and cand.target_u_value_w_m2k < ctx.baseline_u_wall_w_m2k:
                delta_ua = (ctx.baseline_u_wall_w_m2k - cand.target_u_value_w_m2k) * ctx.wall_area_m2
                opaque_ua = max(1.0, opaque_ua - delta_ua)
            if "window" in cand.applicable_surfaces:
                glazing_ua = max(0.5, min(glazing_ua, cand.target_u_value_w_m2k * ctx.window_area_m2))

        if cand.solar_gain_reduction_frac > 0.0:
            solar_factor = max(0.0, solar_factor * (1.0 - cand.solar_gain_reduction_frac))

        if cand.delta_ventilation_ach > 0.0:
            infiltration_ach += cand.delta_ventilation_ach

        assumptions.extend(cand.assumptions)

    modified = RCZoneParams(
        zone_id=base_params.zone_id,
        floor_area_m2=base_params.floor_area_m2,
        volume_m3=base_params.volume_m3,
        opaque_ua_w_k=opaque_ua,
        glazing_ua_w_k=glazing_ua,
        solar_gain_factor_m2=solar_factor,
        thermal_capacitance_j_k=base_params.thermal_capacitance_j_k,
        internal_gains_w=base_params.internal_gains_w,
        infiltration_ach=infiltration_ach,
        is_conditioned=base_params.is_conditioned,
        cooling_setpoint_degc=base_params.cooling_setpoint_degc,
        max_cooling_capacity_w=base_params.max_cooling_capacity_w,
    )
    return ModifiedRCParamsResult(
        params=modified,
        total_cost=CostBandBDT(
            min_bdt=min_total,
            likely_bdt=likely_total,
            max_bdt=max_total,
            price_basis="bundle_installed_bdt",
        ),
        assessments=tuple(assessments),
        applied_ids=tuple(applied_ids),
        assumptions=tuple(assumptions),
        limitations=("Multiplicative solar-gain reduction assumes independent surface shading/reflectance",),
    )

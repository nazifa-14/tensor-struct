from backend.services.optimization_service import (
    evaluate_robust_catalog_bundles,
    optimize_catalog_bundles,
)
from engines.interventions import BuildingContextForIntervention, CostBandBDT, InterventionCandidate
from engines.optimization import (
    OptimizationConstraints,
    enumerate_portfolios,
    extract_pareto_frontier,
    nsga2_optimize,
)
from engines.thermal_rc import RCHourlyInput, RCZoneParams, humidity_ratio_from_rh


def _base_params() -> RCZoneParams:
    return RCZoneParams(
        zone_id="dhaka-apt-1",
        floor_area_m2=100.0,
        volume_m3=300.0,
        opaque_ua_w_k=320.0,
        glazing_ua_w_k=60.0,
        solar_gain_factor_m2=8.0,
        thermal_capacitance_j_k=14_000_000.0,
        internal_gains_w=350.0,
        infiltration_ach=0.5,
        is_conditioned=False,
    )


def _dhaka_inputs() -> list[RCHourlyInput]:
    w_out = humidity_ratio_from_rh(34.0, 62.0)
    return [
        RCHourlyInput(
            timestamp_iso=f"2025-05-15T{hr:02d}:00:00",
            outdoor_dry_bulb_degc=28.0 + (7.5 if 10 <= hr <= 17 else 0.0),
            outdoor_humidity_ratio_kg_kg=w_out,
            solar_irradiance_w_m2=850.0 if 9 <= hr <= 16 else 0.0,
            ventilation_ach=1.0 if hr < 7 or hr > 20 else 0.0,
        )
        for hr in range(24)
    ]


def _ctx() -> BuildingContextForIntervention:
    return BuildingContextForIntervention(
        archetype="apartment",
        roof_area_m2=100.0,
        wall_area_m2=120.0,
        window_area_m2=20.0,
        baseline_u_wall_w_m2k=2.2,
        baseline_u_roof_w_m2k=2.9,
        ventilation_suitable=True,
    )


def _candidates() -> list[InterventionCandidate]:
    return [
        InterventionCandidate(
            id="cool-roof",
            name="Cool Roof",
            category="reflective_coating",
            applicable_surfaces=("roof",),
            applicable_archetypes=("apartment",),
            cost_per_m2=CostBandBDT(285.0, 320.0, 365.0),
            target_u_value_w_m2k=2.1,
            solar_gain_reduction_frac=0.40,
        ),
        InterventionCandidate(
            id="xps-roof",
            name="XPS Roof",
            category="thermal_insulation",
            applicable_surfaces=("roof",),
            applicable_archetypes=("apartment",),
            cost_per_m2=CostBandBDT(1000.0, 1150.0, 1320.0),
            target_u_value_w_m2k=0.58,
        ),
        InterventionCandidate(
            id="bamboo-shade",
            name="Bamboo Shade",
            category="solar_shading",
            applicable_surfaces=("window",),
            applicable_archetypes=("apartment",),
            cost_per_m2=CostBandBDT(460.0, 540.0, 640.0),
            solar_gain_reduction_frac=0.25,
        ),
    ]


def test_constraint_filtering_and_cost_band_bounds():
    cands = _candidates()
    # Budget 45,000 BDT allows cool-roof (32k likely, 36.5k max) and bamboo-shade (10.8k likely)
    # under likely_bdt, but rejects xps-roof (115k) as hard violation.
    constraints = OptimizationConstraints(
        budget_bdt=45_000.0,
        budget_basis="likely_bdt",
    )
    enum_res = enumerate_portfolios(_base_params(), _dhaka_inputs(), _ctx(), cands, constraints)
    assert enum_res.total_evaluated == 8
    assert len(enum_res.infeasible) >= 4
    for inf in enum_res.infeasible:
        assert "BUDGET_EXCEEDED_LIKELY" in inf.constraints.hard_violations

    # Under max_bdt basis with tight budget 35,000, cool-roof (max 36,500) becomes infeasible
    strict_res = enumerate_portfolios(
        _base_params(),
        _dhaka_inputs(),
        _ctx(),
        cands,
        OptimizationConstraints(budget_bdt=35_000.0, budget_basis="max_bdt"),
    )
    cool_only = [p for p in strict_res.infeasible if p.bundle_ids == ("cool-roof",)]
    assert len(cool_only) == 1
    assert "BUDGET_EXCEEDED_MAX" in cool_only[0].constraints.hard_violations


def test_enumeration_vs_nsga2_parity_on_small_space():
    cands = _candidates()
    constraints = OptimizationConstraints(budget_bdt=160_000.0, budget_basis="likely_bdt")

    enum_res = enumerate_portfolios(_base_params(), _dhaka_inputs(), _ctx(), cands, constraints)
    exact_pareto = extract_pareto_frontier(enum_res.feasible)
    nsga2_pareto = nsga2_optimize(
        _base_params(),
        _dhaka_inputs(),
        _ctx(),
        cands,
        constraints,
        population_size=16,
        generations=8,
        seed=7,
    )
    assert {p.bundle_ids for p in exact_pareto} == {p.bundle_ids for p in nsga2_pareto}


def test_robust_mode_and_backend_service():
    constraints = OptimizationConstraints(budget_bdt=160_000.0, budget_basis="likely_bdt")
    opt_res = optimize_catalog_bundles(
        material_ids=["cool-roof-elastomeric-coat", "exterior-bamboo-louver-shading"],
        base_params=_base_params(),
        base_inputs=_dhaka_inputs(),
        ctx=_ctx(),
        constraints=constraints,
        use_exact=True,
    )
    assert opt_res.is_scenario is True
    assert opt_res.scenario_tag == "scenario_not_forecast"
    assert len(opt_res.pareto_frontier) >= 1
    for opt in opt_res.pareto_frontier:
        assert opt.cost_range_bdt.min_bdt <= opt.cost_range_bdt.likely_bdt <= opt.cost_range_bdt.max_bdt

    robust = evaluate_robust_catalog_bundles(
        material_id_bundles=[
            [],
            ["cool-roof-elastomeric-coat"],
            ["cool-roof-elastomeric-coat", "exterior-bamboo-louver-shading"],
        ],
        base_params=_base_params(),
        base_inputs=_dhaka_inputs(),
        ctx=_ctx(),
        scenario_deltas_k_delta=[0.0, 2.0, 3.5],
        constraints=constraints,
        mode="worst_case",
    )
    assert len(robust) == 3
    assert all(r.is_scenario is True and r.scenario_tag == "scenario_not_forecast" for r in robust)
    assert robust[0].worst_case_peak_degc <= robust[-1].worst_case_peak_degc

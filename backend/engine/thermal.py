"""Single-zone lumped 1R1C thermal model, implicit Euler, 10-minute sub-steps.

Sensible heat only. Ground slab is treated as adiabatic and sky long-wave loss from the roof is
ignored; both are listed as limitations in every report.

Besides indoor temperature the model returns the hourly heat flow into the zone through each
envelope component. They close the energy balance exactly:
    sum(flows) * 3600 = C * (T_end - T_start) + sum(q_cool) * 3600
"""
VERSION = "thermal-1r1c-0.3.0"
RSE = 0.04  # m2K/W external surface resistance (sol-air)
RHO_CP_AIR = 1200.0  # J/m3K
SUBSTEPS = 6
NIGHT_HOURS = set(range(20, 24)) | set(range(0, 7))
FACADES = ("N", "E", "S", "W")
FLOW_KEYS = ("roof",) + tuple(f"walls_{f}" for f in FACADES) + tuple(f"windows_{f}" for f in FACADES) + ("ventilation", "internal")


def derive(p):
    """Areas, volume, conductance and capacitance from building parameters."""
    floors, fh = p["floors"], p["floor_height_m"]
    lens = {"N": p["width_m"], "S": p["width_m"], "E": p["depth_m"], "W": p["depth_m"]}
    win = {f: p[f"wwr_{f.lower()}"] * lens[f] * floors * fh for f in FACADES}
    wall = {f: lens[f] * floors * fh - win[f] for f in FACADES}
    roof = p["width_m"] * p["depth_m"]
    floor_total = roof * floors
    return {
        "win": win,
        "wall": wall,
        "roof": roof,
        "floor_area_total": floor_total,
        "volume": floor_total * fh,
        "h_tr": p["wall_u"] * sum(wall.values()) + p["window_u"] * sum(win.values()) + p["roof_u"] * roof,
        "c": p["thermal_mass_kj_m2k"] * 1000.0 * floor_total,
    }


def simulate(p, w, t_init):
    """Hourly indoor temperature (degC), sensible cooling (W), air changes (1/h) and heat flows (W, into zone)."""
    g = derive(p)
    c_dt = g["c"] / (3600.0 / SUBSTEPS)
    h_ve_per_ach = RHO_CP_AIR * g["volume"] / 3600.0
    conditioned = p["mode"] == "conditioned"
    tsp = p["cooling_setpoint_c"]
    q_int = p["internal_gains_w_m2"] * g["floor_area_total"]
    ua = {"roof": p["roof_u"] * g["roof"]}
    solar = {"roof": ua["roof"] * p["roof_absorptance"] * RSE}
    for f in FACADES:
        shade = p["ew_shade_factor"] if f in ("E", "W") else 1.0  # trees shade the low east and west sun
        ua[f"walls_{f}"] = p["wall_u"] * g["wall"][f]
        ua[f"windows_{f}"] = p["window_u"] * g["win"][f]
        solar[f"walls_{f}"] = ua[f"walls_{f}"] * p["wall_absorptance"] * RSE * shade
        solar[f"windows_{f}"] = g["win"][f] * p["window_shgc"] * p["window_shading_factor"] * shade

    t = t_init
    t_in, q_cool, ach_out = [], [], []
    flows = {k: [] for k in FLOW_KEYS}
    for i, to in enumerate(w["t_out"]):
        sol = {"roof": solar["roof"] * w["ghi"][i]}
        for f in FACADES:
            irr = w["facade"][f][i]
            sol[f"walls_{f}"] = solar[f"walls_{f}"] * irr
            sol[f"windows_{f}"] = solar[f"windows_{f}"] * irr
        q = q_int + sum(sol.values())
        ach = p["ach_infiltration"]
        if not conditioned and to < t:  # occupants open windows only when outside is cooler
            ach += p["ach_open"] * p["window_open_fraction"]
            if w["hour"][i] in NIGHT_HOURS:
                ach += p["night_vent_ach"]
        h_ve = h_ve_per_ach * ach
        h = g["h_tr"] + h_ve
        t_sum = qc_sum = 0.0
        for _ in range(SUBSTEPS):
            t_new = (c_dt * t + h * to + q) / (c_dt + h)
            qc = 0.0
            if conditioned and t_new > tsp:
                qc = c_dt * t + h * to + q - (c_dt + h) * tsp
                t_new = tsp
            t = t_new
            t_sum += t
            qc_sum += qc
        t_mean = t_sum / SUBSTEPS
        t_in.append(t_mean)
        q_cool.append(qc_sum / SUBSTEPS)
        ach_out.append(ach)
        dt_mean = to - t_mean  # conductances are constant within the hour, so this is exact
        for k in ua:
            flows[k].append(ua[k] * dt_mean + sol[k])
        flows["ventilation"].append(h_ve * dt_mean)
        flows["internal"].append(q_int)
    return {"t_in": t_in, "q_cool_w": q_cool, "ach": ach_out, "flows": flows, "t_end": t}

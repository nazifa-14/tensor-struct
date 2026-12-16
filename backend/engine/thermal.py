"""Single-zone lumped 1R1C thermal model, implicit Euler, 10-minute sub-steps.

Sensible heat only. Ground slab is treated as adiabatic and sky long-wave loss from the roof is
ignored; both are listed as limitations in every report.
"""
VERSION = "thermal-1r1c-0.1.0"
RSE = 0.04  # m2K/W external surface resistance (sol-air)
RHO_CP_AIR = 1200.0  # J/m3K
SUBSTEPS = 6
NIGHT_HOURS = set(range(20, 24)) | set(range(0, 7))


def derive(p):
    """Areas, volume, conductance and capacitance from building parameters."""
    floors, fh = p["floors"], p["floor_height_m"]
    lens = {"N": p["width_m"], "S": p["width_m"], "E": p["depth_m"], "W": p["depth_m"]}
    win = {f: p[f"wwr_{f.lower()}"] * lens[f] * floors * fh for f in lens}
    wall = {f: lens[f] * floors * fh - win[f] for f in lens}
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
    """Hourly indoor temperature (degC) and sensible cooling (W, hourly mean)."""
    g = derive(p)
    c_dt = g["c"] / (3600.0 / SUBSTEPS)
    h_ve_per_ach = RHO_CP_AIR * g["volume"] / 3600.0
    conditioned = p["mode"] == "conditioned"
    tsp = p["cooling_setpoint_c"]
    q_int = p["internal_gains_w_m2"] * g["floor_area_total"]
    win_gain = {f: g["win"][f] * p["window_shgc"] * p["window_shading_factor"] for f in g["win"]}
    wall_gain = {f: p["wall_u"] * g["wall"][f] * p["wall_absorptance"] * RSE for f in g["wall"]}
    roof_gain = p["roof_u"] * g["roof"] * p["roof_absorptance"] * RSE

    t = t_init
    t_in, q_cool = [], []
    for i, to in enumerate(w["t_out"]):
        q = q_int + roof_gain * w["ghi"][i]
        for f in win_gain:
            q += (win_gain[f] + wall_gain[f]) * w["facade"][f][i]
        ach = p["ach_infiltration"]
        if not conditioned and to < t:  # occupants open windows only when outside is cooler
            ach += p["ach_open"] * p["window_open_fraction"]
            if w["hour"][i] in NIGHT_HOURS:
                ach += p["night_vent_ach"]
        h = g["h_tr"] + h_ve_per_ach * ach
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
        t_in.append(t_sum / SUBSTEPS)
        q_cool.append(qc_sum / SUBSTEPS)
    return {"t_in": t_in, "q_cool_w": q_cool, "t_end": t}

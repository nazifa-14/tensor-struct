"""Synthetic hot-season climate for demos.

This is NOT measured weather. It is a deterministic generator so the pipeline can run end to end
until licensed Dhaka EPW data is added (Remaining Work D4). Every run that uses it is flagged.
"""
import math
import random

VERSION = "weather-synthetic-0.1.0"
LAT_DEG = 23.8  # Dhaka latitude; the climate values themselves are synthetic
FACADES = {"N": 0.0, "E": 90.0, "S": 180.0, "W": 270.0}  # surface azimuth, clockwise from north


def sun_position(doy, hour, lat_deg=LAT_DEG):
    """Solar altitude and azimuth in degrees (azimuth clockwise from north) at hour + 0.5."""
    # shortcut: clock time is treated as solar time (about 20 min off in Dhaka); upgrade with
    # longitude and equation of time once real EPW data replaces this generator.
    decl = math.radians(23.45 * math.sin(math.radians(360 / 365 * (284 + doy))))
    lat = math.radians(lat_deg)
    omega = math.radians(15 * (hour + 0.5 - 12))
    sin_alt = math.sin(lat) * math.sin(decl) + math.cos(lat) * math.cos(decl) * math.cos(omega)
    alt = math.asin(max(-1.0, min(1.0, sin_alt)))
    cos_az = (math.sin(decl) - sin_alt * math.sin(lat)) / max(1e-9, math.cos(alt) * math.cos(lat))
    az = math.degrees(math.acos(max(-1.0, min(1.0, cos_az))))
    return math.degrees(alt), (360.0 - az if omega > 0 else az)


def generate(start_doy=91, days=61, seed=7):
    rng = random.Random(seed)
    out = {"t_out": [], "ghi": [], "hour": [], "doy": [], "sun_alt": [], "sun_az": [],
           "facade": {f: [] for f in FACADES}}
    anomaly = 0.0
    for d in range(days):
        doy = (start_doy - 1 + d) % 365 + 1
        anomaly = 0.7 * anomaly + rng.gauss(0, 0.6)
        clear = rng.uniform(0.55, 0.95)
        t_mean = 29.0 + 1.2 * math.sin(2 * math.pi * (doy - 80) / 365) + anomaly
        amp = 3.0 + 3.0 * clear
        for h in range(24):
            alt, az = sun_position(doy, h)
            s = math.sin(math.radians(alt))
            ghi = dhi = dni = 0.0
            if s > 0:
                ghi = 1098 * s * math.exp(-0.057 / s) * clear  # Haurwitz clear-sky times cloud factor
                dhi = ghi * (1.0 - 0.8 * clear)
                dni = (ghi - dhi) / s if s > 0.05 else 0.0
            out["t_out"].append(t_mean + amp * math.cos(2 * math.pi * (h + 0.5 - 15) / 24))
            out["ghi"].append(ghi)
            out["hour"].append(h)
            out["doy"].append(doy)
            out["sun_alt"].append(alt)
            out["sun_az"].append(az)
            for f, az_f in FACADES.items():
                cos_inc = math.cos(math.radians(alt)) * math.cos(math.radians(az - az_f))
                out["facade"][f].append(dni * max(0.0, cos_inc) + 0.5 * dhi + 0.5 * 0.2 * ghi)
    out["provenance"] = {
        "source": "synthetic_demo_climate",
        "generator": VERSION,
        "seed": seed,
        "start_doy": start_doy,
        "days": days,
        "latitude_deg": LAT_DEG,
        "measured": False,
        "note": "Synthetic hot-season climate. Not measured data and not a forecast.",
    }
    return out


def slice_hours(w, n):
    """First n hours of a weather dict (used for warm-up)."""
    s = {k: v[:n] for k, v in w.items() if isinstance(v, list)}
    s["facade"] = {f: v[:n] for f, v in w["facade"].items()}
    return s

"""Synthetic hot-season climate for demos.

This is NOT measured weather. It is a deterministic generator so the pipeline can run end to end
until licensed Dhaka EPW data is added (Remaining Work D4). Every run that uses it is flagged.
"""
import math
import random

VERSION = "weather-synthetic-0.2.0"
SCENARIOS = ("typical_hot_season", "heatwave_stress_test")
HEATWAVE_DELTA_C = 3.5  # added to the daily mean during the stress-test week (assumption, not a forecast)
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


def heatwave_days(days):
    """The stress-test week: seven days starting a third of the way into the period."""
    start = days // 3
    return list(range(start, min(days, start + 7)))


def generate(start_doy=91, days=61, seed=7, scenario="typical_hot_season"):
    if scenario not in SCENARIOS:
        raise ValueError(f"scenario must be one of {SCENARIOS}")
    rng = random.Random(seed)
    rng_air = random.Random(seed + 1)  # humidity and wind use their own stream, so temperatures do not change
    hot = set(heatwave_days(days)) if scenario == "heatwave_stress_test" else set()
    out = {"t_out": [], "ghi": [], "hour": [], "doy": [], "sun_alt": [], "sun_az": [], "rh": [], "wind_speed": [],
           "wind_dir": [], "facade": {f: [] for f in FACADES}}
    anomaly = 0.0
    for d in range(days):
        doy = (start_doy - 1 + d) % 365 + 1
        anomaly = 0.7 * anomaly + rng.gauss(0, 0.6)
        clear = rng.uniform(0.55, 0.95)
        t_mean = 29.0 + 1.2 * math.sin(2 * math.pi * (doy - 80) / 365) + anomaly + (HEATWAVE_DELTA_C if d in hot else 0.0)
        amp = 3.0 + 3.0 * clear
        rh_day = rng_air.gauss(0, 4) - (6 if d in hot else 0)
        wind_dir = (170 + 25 * math.sin(2 * math.pi * d / 9) + rng_air.gauss(0, 15)) % 360
        for h in range(24):
            alt, az = sun_position(doy, h)
            s = math.sin(math.radians(alt))
            ghi = dhi = dni = 0.0
            if s > 0:
                ghi = 1098 * s * math.exp(-0.057 / s) * clear  # Haurwitz clear-sky times cloud factor
                dhi = ghi * (1.0 - 0.8 * clear)
                dni = (ghi - dhi) / s if s > 0.05 else 0.0
            diurnal = math.cos(2 * math.pi * (h + 0.5 - 15) / 24)
            out["t_out"].append(t_mean + amp * diurnal)
            out["rh"].append(min(98.0, max(40.0, 78 - 2.6 * amp * diurnal + rh_day)))
            out["wind_speed"].append(max(0.3, 1.2 + 1.8 * clear + 1.2 * max(0.0, diurnal) + rng_air.gauss(0, 0.4)))
            out["wind_dir"].append(wind_dir)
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
        "scenario": scenario,
        "heatwave_days": sorted(hot),
        "missing_hours": 0,
        "seed": seed,
        "start_doy": start_doy,
        "days": days,
        "latitude_deg": LAT_DEG,
        "measured": False,
        "note": "Synthetic hot-season climate. Not measured data and not a forecast."
                + (f" Stress test: +{HEATWAVE_DELTA_C} °C on the daily mean for one week." if hot else ""),
    }
    return out


def slice_hours(w, n):
    """First n hours of a weather dict (used for warm-up)."""
    s = {k: v[:n] for k, v in w.items() if isinstance(v, list)}
    s["facade"] = {f: v[:n] for f, v in w["facade"].items()}
    return s


COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


def summary(w):
    """Outdoor conditions a user should see before trusting a result (all from the generated series)."""
    t, rh, ws, wd, hr = w["t_out"], w["rh"], w["wind_speed"], w["wind_dir"], w["hour"]
    days = len(t) // 24
    dmax = [max(t[i * 24:(i + 1) * 24]) for i in range(days)]
    dmin = [min(t[i * 24:(i + 1) * 24]) for i in range(days)]
    night = [i for i, h in enumerate(hr) if h >= 20 or h < 7]
    day = [i for i, h in enumerate(hr) if 9 <= h < 18]
    mean = lambda xs: sum(xs) / len(xs)  # noqa: E731
    sx = sum(math.sin(math.radians(a)) for a in wd)
    cx = sum(math.cos(math.radians(a)) for a in wd)
    prevailing = math.degrees(math.atan2(sx, cx)) % 360
    return {
        "days": days,
        "scenario": w["provenance"]["scenario"],
        "t_out_max_c": round(max(t), 1),
        "mean_daily_max_c": round(mean(dmax), 1),
        "mean_daily_min_c": round(mean(dmin), 1),
        "rh_day_mean_pct": round(mean([rh[i] for i in day]), 1),
        "rh_night_mean_pct": round(mean([rh[i] for i in night]), 1),
        "night_hours_rh_above_85_pct": round(100 * sum(rh[i] > 85 for i in night) / len(night), 1),
        "wind_mean_m_s": round(mean(ws), 1),
        "wind_prevailing_deg": round(prevailing),
        "wind_prevailing": COMPASS[int(((prevailing + 22.5) % 360) // 45)],
        "ghi_kwh_m2_day": round(sum(w["ghi"]) / 1000 / days, 2),
        "heatwave_days": w["provenance"]["heatwave_days"],
        "missing_hours": w["provenance"]["missing_hours"],
        "measured": False,
    }

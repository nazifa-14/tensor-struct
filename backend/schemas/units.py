import math

SQM_PER_SQFT = 0.09290304
KELVIN_OFFSET = 273.15


def _require_finite(value: float, name: str) -> float:
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


def sqm_to_sqft(area_m2: float) -> float:
    _require_finite(area_m2, "area_m2")
    if area_m2 < 0:
        raise ValueError("area_m2 must be non-negative")
    return area_m2 / SQM_PER_SQFT


def sqft_to_sqm(area_ft2: float) -> float:
    _require_finite(area_ft2, "area_ft2")
    if area_ft2 < 0:
        raise ValueError("area_ft2 must be non-negative")
    return area_ft2 * SQM_PER_SQFT


def celsius_to_kelvin(temp_degc: float) -> float:
    _require_finite(temp_degc, "temp_degc")
    if temp_degc < -KELVIN_OFFSET:
        raise ValueError("temp_degc cannot be below absolute zero")
    return temp_degc + KELVIN_OFFSET


def kelvin_to_celsius(temp_k: float) -> float:
    _require_finite(temp_k, "temp_k")
    if temp_k < 0:
        raise ValueError("temp_k must be non-negative")
    return temp_k - KELVIN_OFFSET


def degc_delta_to_k_delta(delta_degc: float) -> float:
    return _require_finite(delta_degc, "delta_degc")


def u_value_to_r_value(u_value_w_m2k: float) -> float:
    _require_finite(u_value_w_m2k, "u_value_w_m2k")
    if u_value_w_m2k <= 0:
        raise ValueError("u_value_w_m2k must be positive")
    return 1.0 / u_value_w_m2k


def r_value_to_u_value(r_value_m2k_w: float) -> float:
    _require_finite(r_value_m2k_w, "r_value_m2k_w")
    if r_value_m2k_w <= 0:
        raise ValueError("r_value_m2k_w must be positive")
    return 1.0 / r_value_m2k_w


def bdt_to_usd(amount_bdt: float, rate_bdt_per_usd: float = 120.0) -> float:
    _require_finite(amount_bdt, "amount_bdt")
    _require_finite(rate_bdt_per_usd, "rate_bdt_per_usd")
    if amount_bdt < 0:
        raise ValueError("amount_bdt must be non-negative")
    if rate_bdt_per_usd <= 0:
        raise ValueError("rate_bdt_per_usd must be positive")
    return amount_bdt / rate_bdt_per_usd


def usd_to_bdt(amount_usd: float, rate_bdt_per_usd: float = 120.0) -> float:
    _require_finite(amount_usd, "amount_usd")
    _require_finite(rate_bdt_per_usd, "rate_bdt_per_usd")
    if amount_usd < 0:
        raise ValueError("amount_usd must be non-negative")
    if rate_bdt_per_usd <= 0:
        raise ValueError("rate_bdt_per_usd must be positive")
    return amount_usd * rate_bdt_per_usd


def deg_to_rad(angle_deg: float) -> float:
    _require_finite(angle_deg, "angle_deg")
    return math.radians(angle_deg)


def rad_to_deg(angle_rad: float) -> float:
    _require_finite(angle_rad, "angle_rad")
    return math.degrees(angle_rad)


def pct_to_fraction(value_pct: float) -> float:
    _require_finite(value_pct, "value_pct")
    if not 0.0 <= value_pct <= 100.0:
        raise ValueError("value_pct must be between 0 and 100")
    return value_pct / 100.0


def fraction_to_pct(value_frac: float) -> float:
    _require_finite(value_frac, "value_frac")
    if not 0.0 <= value_frac <= 1.0:
        raise ValueError("value_frac must be between 0 and 1")
    return value_frac * 100.0

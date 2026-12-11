import math
import pytest

from backend.schemas.units import (
    bdt_to_usd,
    celsius_to_kelvin,
    deg_to_rad,
    degc_delta_to_k_delta,
    fraction_to_pct,
    kelvin_to_celsius,
    pct_to_fraction,
    r_value_to_u_value,
    rad_to_deg,
    sqft_to_sqm,
    sqm_to_sqft,
    u_value_to_r_value,
    usd_to_bdt,
)


def test_area_conversions():
    sqft = sqm_to_sqft(10.0)
    assert math.isclose(sqft_to_sqm(sqft), 10.0, rel_tol=1e-9)
    with pytest.raises(ValueError):
        sqm_to_sqft(-1.0)


def test_temperature_conversions():
    assert math.isclose(celsius_to_kelvin(25.0), 298.15)
    assert math.isclose(kelvin_to_celsius(298.15), 25.0)
    assert math.isclose(degc_delta_to_k_delta(2.5), 2.5)
    with pytest.raises(ValueError):
        celsius_to_kelvin(-300.0)
    with pytest.raises(ValueError):
        kelvin_to_celsius(-1.0)


def test_thermal_u_r_conversions():
    assert math.isclose(u_value_to_r_value(2.0), 0.5)
    assert math.isclose(r_value_to_u_value(0.5), 2.0)
    with pytest.raises(ValueError):
        u_value_to_r_value(0.0)


def test_currency_angle_pct_conversions():
    assert math.isclose(usd_to_bdt(bdt_to_usd(12000.0)), 12000.0)
    assert math.isclose(rad_to_deg(deg_to_rad(180.0)), 180.0)
    assert math.isclose(fraction_to_pct(pct_to_fraction(45.0)), 45.0)
    with pytest.raises(ValueError):
        pct_to_fraction(101.0)
    with pytest.raises(ValueError):
        fraction_to_pct(-0.1)

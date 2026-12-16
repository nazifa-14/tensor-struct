"""ASHRAE 55 adaptive comfort, 80 % acceptability upper limit (naturally ventilated spaces)."""
from statistics import mean

VERSION = "comfort-ashrae55-adaptive-0.1.0"
PMA_MIN, PMA_MAX = 10.0, 33.5


def upper_limit_80(t_out):
    """Hourly upper comfort limit and whether the prevailing mean left the standard's range."""
    daily = [mean(t_out[i:i + 24]) for i in range(0, len(t_out), 24)]
    upper, clamped = [], False
    for d in range(len(daily)):
        pma = mean(daily[max(0, d - 7):d] or daily[:1])  # 7-day running mean of previous days
        if not PMA_MIN <= pma <= PMA_MAX:
            clamped = True
            pma = min(PMA_MAX, max(PMA_MIN, pma))
        upper += [0.31 * pma + 17.8 + 3.5] * 24
    return upper[:len(t_out)], clamped

"""Scoring bands and weights from Analysis.xlsx. Every metric scores 0-1, linear between limits."""


def linear(value: float, zero_at: float, one_at: float) -> float:
    """0 at `zero_at`, 1 at `one_at`, linear in between, clamped. Works in either direction."""
    t = (value - zero_at) / (one_at - zero_at)
    return min(1.0, max(0.0, t))


def middle_band(value: float, zero_low: float, one_low: float, one_high: float, zero_high: float) -> float:
    """1 inside [one_low, one_high], falling linearly to 0 at zero_low and zero_high."""
    if value <= one_high:
        return linear(value, zero_low, one_low)
    return linear(value, zero_high, one_high)


# Metric code -> (description, weight in its test, scoring function). Values in the sheet's units:
# percent for returns, ratios and shares of the portfolio; crore for AUM; years for managers.
METRICS = {
    "1A": ("3-year rolling return over 10 years (%)", 0.2, lambda v: linear(v, 10, 15)),
    "1B": ("5-year return minus category average (%)", 0.2, lambda v: linear(v, 0, 5)),
    "1C": ("5-year return minus benchmark (%)", 0.2, lambda v: linear(v, 0, 3)),
    "1D": ("Sharpe, 3 years", 0.2, lambda v: linear(v, 0.2, 0.7)),
    "1E": ("Alpha, 3 years", 0.2, lambda v: linear(v, 0, 3)),
    "2A": ("% in top 10 stocks", 0.2, lambda v: linear(v, 50, 30)),
    "2B": ("% in top 5 stocks", 0.2, lambda v: linear(v, 30, 20)),
    "2C": ("% in top 3 sectors", 0.2, lambda v: linear(v, 60, 30)),
    "2D": ("Cash held (%)", 0.2, lambda v: middle_band(v, 3, 7, 10, 13)),
    "2E": ("Portfolio turnover (%)", 0.2, lambda v: middle_band(v, 15, 25, 50, 100)),
    "3A": ("Average rolling return minus category average (%)", 0.25, lambda v: linear(abs(v), 5, 2)),
    "3B": ("Sortino, 3 years", 0.25, lambda v: linear(v, 0.5, 1.5)),
    "3C": ("Up capture / down capture, 5 years", 0.25, lambda v: linear(v, 0.9, 1.1)),
    "3D": ("Down capture, 5 years (%)", 0.25, lambda v: linear(v, 100, 90)),
    "4A": ("Expense ratio, 3-year average (%)", 0.25, lambda v: linear(v, 1.1, 0.7)),
    "4B": ("AUM (crore)", 0.25, lambda v: linear(v, 10_000, 20_000)),
    "4C": ("Fund manager experience, average (years)", 0.25, lambda v: linear(v, 10, 20)),
    "4D": ("Fund manager tenure (years)", 0.25, lambda v: linear(v, 3, 10)),
}

# 4C/4D are dropped (owner allows it) until factsheet reading is reliable: a local 7B model misread
# experience and dates. Set True to restore them; the run then reads factsheets monthly.
USE_MANAGERS = False
if not USE_MANAGERS:
    del METRICS["4C"], METRICS["4D"]
    METRICS["4A"] = (*METRICS["4A"][:1], 0.5, METRICS["4A"][2])
    METRICS["4B"] = (*METRICS["4B"][:1], 0.5, METRICS["4B"][2])

TEST_WEIGHTS = {"1": 0.35, "2": 0.25, "3": 0.30, "4": 0.10}
MARKS = 10


def score_metrics(values: dict[str, float | None]) -> dict:
    """Metric scores (0-1), test scores (out of 10) and overall (out of 10).
    A missing value scores 0 (insufficient history, not published, or stale)."""
    scores = {code: (fn(values[code]) if values.get(code) is not None else 0.0)
              for code, (_, _, fn) in METRICS.items()}
    tests = {t: MARKS * sum(w * scores[c] for c, (_, w, _) in METRICS.items() if c[0] == t)
             for t in TEST_WEIGHTS}
    overall = sum(TEST_WEIGHTS[t] * s for t, s in tests.items())
    return {"scores": scores, "tests": tests, "overall": overall}

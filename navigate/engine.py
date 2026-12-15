"""Turns raw per-fund inputs into metric values, category averages and scores."""

from dataclasses import dataclass, field
from datetime import date
from statistics import mean, median

from . import metrics as m
from .scoring import METRICS, score_metrics


@dataclass
class FundInputs:
    """Raw data for one fund (Direct-Growth). Any field may be None when its source failed."""
    name: str
    navs: list[tuple[date, float]]          # mfapi.in, ascending
    benchmark_5y: float | None = None       # AMFI fund performance API, %
    sharpe: float | None = None             # Advisorkhoj
    alpha: float | None = None              # Advisorkhoj
    equity_weights: list[float] | None = None  # Advisorkhoj holdings, % of NAV
    sector_weights: dict[str, float] | None = None
    cash: float | None = None
    turnover: float | None = None           # Advisorkhoj, raw (percent or ratio)
    capture_ratio: float | None = None      # Advisorkhoj, up/down
    down_capture: float | None = None       # Advisorkhoj, %
    monthly_ter: list[float] | None = None  # AMFI month-end TER, oldest first, %
    aum: float | None = None                # AMFI, crore
    managers: list[dict] = field(default_factory=list)  # {name, role, experience_years, since}


def _opt(fn, *args):
    return None if any(a is None for a in args) else fn(*args)


MIN_HISTORY = 5  # years; younger funds are excluded entirely (owner's rule)


def evaluate(funds: list[FundInputs], as_of: date) -> dict:
    """Scores every fund with at least five years of NAVs, and the category average row.

    1A and 3A use 3-year rolling returns over the last 10 years, or over 5 years for funds with
    5-10 years of history. Category values are the mean of the funds' values."""
    excluded = [f.name for f in funds if not m.has_history(f.navs, MIN_HISTORY)]
    funds = [f for f in funds if f.name not in excluded]
    rolling = {f.name: m.rolling_returns(f.navs, span=10 if m.has_history(f.navs, 10) else MIN_HISTORY)
               for f in funds}
    category_rolling = m.category_series([s for s in rolling.values() if s])
    cagr5 = {f.name: m.cagr(f.navs, 5) for f in funds}
    with_5y = [v for v in cagr5.values() if v is not None]
    category_cagr5 = mean(with_5y) if with_5y else None
    monthly = {f.name: m.monthly_returns(f.navs) for f in funds}

    # Risk-free rate implied by Advisorkhoj's Sharpe; median smooths their rounding.
    implied = [m.implied_risk_free(monthly[f.name], f.sharpe) for f in funds
               if monthly[f.name] and f.sharpe is not None]
    risk_free = median(implied) if implied else None

    values = {}
    for f in funds:
        r = rolling[f.name]
        values[f.name] = {
            "1A": mean(r.values()) if r else None,
            "1B": _opt(lambda c, cat: c - cat, cagr5[f.name], category_cagr5),
            "1C": _opt(lambda c, b: c - b, cagr5[f.name], f.benchmark_5y),
            "1D": f.sharpe,
            "1E": f.alpha,
            "2A": _opt(m.top_n_sum, f.equity_weights, 10),
            "2B": _opt(m.top_n_sum, f.equity_weights, 5),
            "2C": _opt(lambda s: m.top_n_sum(list(s.values()), 3), f.sector_weights),
            "2D": f.cash,
            "2E": _opt(m.turnover_percent, f.turnover),
            "3A": m.gap_vs_category(r, category_rolling) if r else None,
            "3B": _opt(m.sortino, monthly[f.name], risk_free),
            "3C": f.capture_ratio,
            "3D": f.down_capture,
            "4A": _opt(m.average_ter, f.monthly_ter),
            "4B": f.aum,
            "4C": m.manager_experience(f.managers),
            "4D": m.manager_tenure(f.managers, as_of),
        }
        values[f.name] = {c: values[f.name][c] for c in METRICS}  # only the metrics in use

    category = {}
    for code in METRICS:
        present = [v[code] for v in values.values() if v[code] is not None]
        category[code] = mean(present) if present else None

    return {
        "as_of": as_of,
        "excluded": excluded,
        "risk_free": risk_free,
        "funds": {name: {"values": v, **score_metrics(v)} for name, v in values.items()},
        "category": {"values": category, **score_metrics(category)},
    }

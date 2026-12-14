"""Metric calculations from raw fund data. Returns are in percent unless noted."""

from bisect import bisect_right
from datetime import date
from statistics import mean, pstdev, stdev


def add_years(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:  # 29 Feb in a non-leap year
        return d.replace(year=d.year + years, day=28)


def nav_on_or_before(navs: list[tuple[date, float]], d: date) -> tuple[date, float] | None:
    """Last NAV on or before d (Advisorkhoj's rule for holidays). navs sorted ascending."""
    i = bisect_right(navs, (d, float("inf")))
    return navs[i - 1] if i else None


def cagr(navs: list[tuple[date, float]], years: int) -> float | None:
    """Trailing CAGR to the latest NAV, annualised over actual days (Advisorkhoj screener method)."""
    if not has_history(navs, years):
        return None
    end_date, end_nav = navs[-1]
    start = nav_on_or_before(navs, add_years(end_date, -years))
    days = (end_date - start[0]).days
    return ((end_nav / start[1]) ** (365 / days) - 1) * 100


def has_history(navs: list[tuple[date, float]], years: int) -> bool:
    return navs[0][0] <= add_years(navs[-1][0], -years)


def rolling_returns(navs: list[tuple[date, float]], period: int = 3, span: int = 10) -> dict[date, float] | None:
    """Daily rolling returns (Advisorkhoj method): from every NAV date in the last `span` years whose
    `period`-year forward date has passed, (NAV_fwd / NAV) ^ (1/period) - 1. Annualised over whole years."""
    if not has_history(navs, span):
        return None
    last = navs[-1][0]
    start = add_years(last, -span)
    out = {}
    for d, nav in navs:
        if d < start:
            continue
        fwd_date = add_years(d, period)
        if fwd_date > last:
            break
        fwd = nav_on_or_before(navs, fwd_date)
        out[d] = ((fwd[1] / nav) ** (1 / period) - 1) * 100
    return out


def category_series(series: list[dict[date, float]]) -> dict[date, float]:
    """Per-date mean across funds that have a value on that date."""
    by_date: dict[date, list[float]] = {}
    for s in series:
        for d, v in s.items():
            by_date.setdefault(d, []).append(v)
    return {d: mean(vs) for d, vs in sorted(by_date.items())}


def swing_vs_category(fund: dict[date, float], category: dict[date, float]) -> float:
    """3A: std dev of the fund's rolling returns minus the category's, over the fund's dates."""
    dates = [d for d in fund if d in category]
    return stdev(fund[d] for d in dates) - stdev(category[d] for d in dates)


def monthly_returns(navs: list[tuple[date, float]], months: int = 36) -> list[float] | None:
    """Last `months` complete calendar-month returns in percent, from month-end NAVs.
    The month of the latest NAV counts as incomplete."""
    month_end: dict[tuple[int, int], float] = {}
    for d, nav in navs:
        month_end[(d.year, d.month)] = nav  # ascending, so the last NAV of each month wins
    keys = sorted(month_end)[:-1]
    if len(keys) < months + 1:
        return None
    keys = keys[-(months + 1):]
    return [(month_end[b] / month_end[a] - 1) * 100 for a, b in zip(keys, keys[1:])]


def implied_risk_free(monthly: list[float], sharpe: float) -> float:
    """Risk-free rate implied by a published Sharpe: mean x 12 - Sharpe x annualised std dev."""
    return mean(monthly) * 12 - sharpe * stdev(monthly) * 12 ** 0.5


def sortino(monthly: list[float], risk_free: float) -> float | None:
    """(Annualised mean monthly return - rf) / downside deviation. Downside deviation follows
    Value Research: population std dev of the negative months only, annualised."""
    negatives = [r for r in monthly if r < 0]
    if len(negatives) < 2:
        return None
    downside = pstdev(negatives) * 12 ** 0.5
    return (mean(monthly) * 12 - risk_free) / downside if downside else None


def top_n_sum(weights: list[float], n: int) -> float:
    return sum(sorted(weights, reverse=True)[:n])


def turnover_percent(value: float) -> float:
    """Advisorkhoj shows turnover as a percent for some funds (30.6) and a ratio for others (0.40)."""
    # shortcut: values under 5 are treated as ratios; breaks for a real turnover under 5%, which no
    # large cap fund has shown so far. Upgrade to a per-fund unit map if one ever does.
    return value * 100 if value < 5 else value


def average_ter(monthly_ter: list[float], months: int = 36) -> float | None:
    return mean(monthly_ter[-months:]) if len(monthly_ter) >= months else None


def named_managers(managers: list[dict]) -> list[dict]:
    """Drop assistant and overseas-only managers (4C/4D rule)."""
    return [m for m in managers if not any(w in (m.get("role") or "").lower() for w in ("assistant", "overseas"))]


def manager_experience(managers: list[dict]) -> float | None:
    """4C: mean total experience in years of the named managers. None if any is unpublished."""
    named = named_managers(managers)
    if not named or any(m.get("experience_years") is None for m in named):
        return None
    return mean(m["experience_years"] for m in named)


def manager_tenure(managers: list[dict], as_of: date) -> float | None:
    """4D: years since the longest-serving named manager started on the scheme."""
    starts = [m["since"] for m in named_managers(managers) if m.get("since")]
    return (as_of - min(starts)).days / 365.25 if starts else None

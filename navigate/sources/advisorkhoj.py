"""Advisorkhoj (scraped, undocumented): portfolio, turnover, Sharpe, alpha and capture ratios.

Advisorkhoj names schemes two ways: a short name ("HDFC Large Cap Fund Dir Gr") for its tools, and
a full name ("HDFC Large Cap Fund - Growth Option - Direct Plan") whose slug keys the portfolio."""

import html
import json
import re
import urllib.parse
from datetime import datetime

from ..http import fetch
from .amfi import CATEGORIES, fund_key

BASE = "https://www.advisorkhoj.com/mutual-funds-research/"
_PLAN_WORDS = {"dir", "direct", "gr", "growth", "plan", "option", "reg", "regular"}
_NOT_GROWTH = ("bonus", "idcw", "dividend", "div ", "payout")
# Advisorkhoj's short names abbreviate some fund houses.
_ALIASES = {"aditya birla sun life": "absl", "icici prudential": "icici pru"}


def _base_key(name: str) -> str:
    """fund_key without plan/option words, so 'SBI Large Cap Fund Dir Plan Gr' matches 'SBI Large Cap Fund'."""
    key = " ".join(w for w in fund_key(name).split() if w not in _PLAN_WORDS)
    for long, short in _ALIASES.items():
        key = key.replace(long, short)
    return key


def pick_direct_growth(candidates: list[str], fund_name: str) -> str | None:
    """The Direct-Growth entry among Advisorkhoj search results for a fund, or None."""
    want = _base_key(fund_name)
    for c in candidates:
        words = set(re.findall(r"[a-z]+", c.lower()))  # keeps "(Direct)", which fund_key drops
        if (words & {"dir", "direct"} and not any(w in c.lower() + " " for w in _NOT_GROWTH)
                and _base_key(c) == want):
            return c
    return None


def _search(endpoint: str, fund_name: str, **extra) -> list[str]:
    # Advisorkhoj search matches word-for-word, so query the normalised name without "fund".
    results = json.loads(fetch(BASE + endpoint, form={"query": _base_key(fund_name), **extra}))
    if not results:  # full scheme names aren't abbreviated, so retry without the aliases
        results = json.loads(fetch(BASE + endpoint, form={"query": fund_key(fund_name), **extra}))
    return results


def short_name(fund_name: str) -> str | None:
    return pick_direct_growth(_search("autoSuggestAllMfSchemesShortNames", fund_name, category="All"), fund_name)


def scheme_slug(fund_name: str) -> str | None:
    full = pick_direct_growth(_search("autoSuggestAllMfSchemesInSchemeDetailsPage", fund_name), fund_name)
    return re.sub(r"[^A-Za-z0-9]+", "-", full).strip("-") if full else None


def _text(page: str) -> str:
    page = re.sub(r"<script.*?</script>|<style.*?</style>", " ", page, flags=re.S)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", page)).split())


def parse_info(page: str) -> dict:
    """Turnover (raw, percent or ratio), Sharpe and alpha from the Mutual Fund Information page."""
    text = _text(page)

    def num(label):
        m = re.search(label + r"\s*:?\s*(-?\d+(?:\.\d+)?)", text)
        return float(m.group(1)) if m else None
    return {"turnover": num(r"Turn over Ratio"), "sharpe": num(r"Sharpe Ratio"), "alpha": num(r"Alpha")}


def info(short: str) -> dict:
    return parse_info(fetch(BASE + "mutual-fund-information?" + urllib.parse.urlencode({"scheme": short})))


def parse_portfolio(payload: dict) -> dict:
    """Equity holding weights (merged by ISIN), sector weights, cash % and the disclosure date."""
    r = payload["schemePortfolioAnalysisResponse"]
    weights: dict[str, float] = {}
    for h in r["schemePortfolioList"]:
        if h["asset_class"] == "Equity":
            weights[h["isin"] or h["instrument"]] = weights.get(h["isin"] or h["instrument"], 0) + h["holdings"]
    dates = {h["portfolio_date"] for h in r["schemePortfolioList"]}
    return {
        "equity_weights": list(weights.values()),
        "sector_weights": r["sectorAllocationMap"],
        "cash": r["assetAllocationMap"].get("Cash & Cash Equivalents", 0.0),
        "as_of": datetime.strptime(max(dates, key=lambda d: datetime.strptime(d, "%d-%m-%Y")), "%d-%m-%Y").date(),
    }


def portfolio(slug: str) -> dict:
    return parse_portfolio(json.loads(fetch(BASE + "getPortfolioAnalysis", form={"scheme_amfi": slug})))


def _float(cell: str) -> float | None:
    """Advisorkhoj shows "-" when a fund is too young for the period."""
    try:
        return float(cell)
    except ValueError:
        return None


def parse_capture(page: str) -> dict[str, dict]:
    """{short name: {capture_ratio, down_capture}} from the market capture ratio table."""
    out = {}
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page, flags=re.S):
        cells = [_text(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, flags=re.S)]
        if len(cells) >= 8:
            out[cells[0]] = {"down_capture": _float(cells[-2]), "capture_ratio": _float(cells[-1])}
    return out


def capture(shorts: list[str], category: str, years: int = 5) -> dict[str, dict]:
    """5-year capture ratios. The tool takes at most 4 funds per request."""
    out = {}
    for i in range(0, len(shorts), 4):
        q = urllib.parse.urlencode({"category": CATEGORIES[category]["advisorkhoj"], "schemes": ",".join(shorts[i:i + 4]),
                                    "period": str(years)})
        out.update(parse_capture(fetch(BASE + "market-capture-ratio?" + q)))
    return out

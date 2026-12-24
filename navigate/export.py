"""Turns a scored run into the dashboard's data.json."""

import json
from datetime import date, datetime
from pathlib import Path

from .scoring import MARKS, METRICS, TEST_WEIGHTS
from .store import Store

TESTS = {"1": "Returns", "2": "Portfolio", "3": "Safety", "4": "Cost & Size"}
# Crore; smaller funds are still scored (so the category average is unchanged) but not shown.
MIN_AUM = {"large": 5000, "flexi": 0}
LABELS = {"large": "Large Cap", "flexi": "Flexi Cap"}

# Display text per metric: the sheet's scoring band and where the value comes from.
DISPLAY = {
    "1A": ("3-Yr Rolling Return", "1 above 15%, 0 below 10%", "Calculated from mfapi.in NAVs"),
    "1B": ("5-Yr Return vs Category", "1 above +5 pp, 0 below 0", "Calculated from mfapi.in NAVs"),
    "1C": ("5-Yr Return vs Benchmark", "1 above +3 pp, 0 below 0", "mfapi.in NAVs vs AMFI benchmark return"),
    "1D": ("Sharpe Ratio (3-Yr)", "1 above 0.7, 0 below 0.2", "Advisorkhoj"),
    "1E": ("Alpha (3-Yr)", "1 above 3, 0 below 0", "Advisorkhoj"),
    "2A": ("Top 10 Stocks", "1 below 30%, 0 above 50%", "Advisorkhoj portfolio"),
    "2B": ("Top 5 Stocks", "1 below 20%, 0 above 30%", "Advisorkhoj portfolio"),
    "2C": ("Top 3 Sectors", "1 below 30%, 0 above 60%", "Advisorkhoj portfolio"),
    "2D": ("Cash Held", "1 at 7–10%, 0 below 3% or above 13%", "Advisorkhoj portfolio"),
    "2E": ("Portfolio Turnover", "1 at 25–50%, 0 below 15% or above 100%", "Advisorkhoj"),
    "3A": ("Rolling Return vs Category", "1 within ±2 pp, 0 beyond ±5 pp", "Calculated from mfapi.in NAVs"),
    "3B": ("Sortino Ratio (3-Yr)", "1 above 1.5, 0 below 0.5", "Calculated from mfapi.in NAVs"),
    "3C": ("Up / Down Capture (5-Yr)", "1 above 1.1, 0 below 0.9", "Advisorkhoj"),
    "3D": ("Down Capture (5-Yr)", "1 below 90%, 0 above 100%", "Advisorkhoj"),
    "4A": ("Expense Ratio (3-Yr Avg)", "1 below 0.7%, 0 above 1.1%", "AMFI expense ratio history"),
    "4B": ("AUM", "1 above ₹20,000 Cr, 0 below ₹10,000 Cr", "AMFI"),
    "4C": ("Manager Experience (Avg)", "1 above 20 yrs, 0 below 10 yrs", "Factsheet"),
    "4D": ("Manager Tenure", "1 above 10 yrs, 0 below 3 yrs", "Factsheet"),
}
UNITS = {"1A": "%", "1B": "pp", "1C": "pp", "2A": "%", "2B": "%", "2C": "%", "2D": "%", "2E": "%",
         "3A": "pp", "3D": "%", "4A": "%", "4B": "Cr"}
# Known data problems worth showing to the reader, until they go away.
CAVEATS = {
    "large": ["HDFC Large Cap's turnover on Advisorkhoj (30.6%) is out of date; its October factsheet says 15.34%. "
              "Its 2E score is too high until Advisorkhoj updates."],
    "flexi": ["Flexi cap funds are scored with the large cap bands from the owner's sheet until flexi cap bands are set."],
}
SHARED_CAVEATS = ["Fund manager metrics (4C, 4D) are not scored; Test 4 uses expense ratio and AUM at equal weight."]


def _iso(d):
    return d.isoformat() if isinstance(d, (date, datetime)) else d


def build(result: dict, store: Store, names: dict[str, str], category: str = "large") -> dict:
    """data.json payload. `names` maps store keys to display names."""
    key_of = {name: key for key, name in names.items()}
    funds = []
    for name, f in result["funds"].items():
        key = key_of[name]
        perf = store.last_good(key, "perf")[1]
        navs = store.last_good(key, "navs")
        portfolio = store.last_good(key, "portfolio")
        funds.append({
            "id": key.replace(" ", "-"),
            "name": name,
            "aum": perf["aum"],
            "benchmark": perf["benchmark"],
            "values": f["values"],
            "scores": f["scores"],
            "tests": f["tests"],
            "overall": f["overall"],
            "asOf": {"nav": navs[1][-1][0], "portfolio": portfolio[1]["as_of"], "amfi": perf["as_of"],
                     "fetched": _iso(min(store.last_good(key, x)[0] for x in ("navs", "info", "portfolio", "capture")))},
        })
    funds = sorted((f for f in funds if f["aum"] >= MIN_AUM[category]), key=lambda f: -f["aum"])
    return {
        "kind": {"id": category, "label": LABELS[category], "minAum": MIN_AUM[category]},
        "generatedAt": datetime.now().isoformat(timespec="seconds"),
        "asOf": _iso(result["as_of"]),
        "riskFree": result["risk_free"],
        "marks": MARKS,
        "tests": [{"id": t, "name": TESTS[t], "weight": w} for t, w in TEST_WEIGHTS.items()],
        "metrics": [{"code": c, "test": c[0], "name": DISPLAY[c][0], "description": desc, "weight": w,
                     "band": DISPLAY[c][1], "source": DISPLAY[c][2], "unit": UNITS.get(c, "")}
                    for c, (desc, w, _) in METRICS.items()],
        "funds": funds,
        "category": {**{k: result["category"][k] for k in ("values", "scores", "tests", "overall")}, "size": len(result["funds"])},
        "excluded": [{"name": n, "reason": "Under 5 Years of NAV History"} for n in result.get("excluded", [])
                     if (store.last_good(key_of[n], "perf") or (None, {}))[1].get("aum", 0) >= MIN_AUM[category]],
        "health": {
            "unavailable": [{"name": n, "fields": fs} for n, fs in result.get("unavailable", {}).items()],
            "failures": [{"fund": f, "source": s, "error": e} for f, s, e in result.get("failures", [])],
            "caveats": CAVEATS[category] + SHARED_CAVEATS,
        },
    }


def build_history(runs: list[tuple[str, dict]]) -> dict:
    """history.json payload: one series per fund and key, aligned with `dates`, None where a fund was not scored.
    Keys are "overall", the test ids ("1".."4") and the metric codes ("1A".."4B")."""
    dates = [d for d, _ in runs]
    funds, category = {}, {}

    def add(series: dict, i: int, entry: dict) -> None:
        for k, v in {"overall": entry["overall"], **entry["tests"], **entry["values"]}.items():
            series.setdefault(k, [None] * len(dates))[i] = None if v is None else round(v, 4)

    for i, (_, payload) in enumerate(runs):
        for name, f in payload["funds"].items():
            add(funds.setdefault(name, {}), i, f)
        add(category, i, payload["category"])
    return {"dates": dates, "funds": funds, "category": category}


def write(result: dict, store: Store, names: dict[str, str], category: str, folder: str = "web/public/data") -> None:
    """web/public/data/<category>.json and <category>-history.json."""
    Path(folder).mkdir(parents=True, exist_ok=True)
    Path(folder, f"{category}.json").write_text(json.dumps(build(result, store, names, category), default=_iso, indent=1))
    Path(folder, f"{category}-history.json").write_text(json.dumps(build_history(store.results(category)), default=_iso))

"""Weekly job: fetch every source, store what arrived, score from the last good values.

Usage: python3 -m navigate.run [path/to/navigate.db]"""

import sys
from datetime import date, timedelta

from . import export
from .engine import FundInputs, evaluate
from .sources import advisorkhoj, amfi, factsheets, mfapi
from .scoring import USE_MANAGERS
from .store import Store

STALE_AFTER = timedelta(weeks=6)
TER_MONTHS = 36
FIELDS = ("navs", "perf", "info", "portfolio", "capture")
# Managers come from monthly factsheets. They are optional: a fund whose factsheet can't be read
# scores 0 on 4C/4D instead of being dropped.
MANAGERS_EVERY = timedelta(days=28)


def _guard(store: Store, today: date, fund: str, source: str, fn):
    """Run one fetch; on failure record it and return None so the run carries on."""
    try:
        return fn()
    except Exception as e:  # any source can break; the run must not
        store.fail(today, fund, source, f"{type(e).__name__}: {e}")
        return None


def checked_info(store: Store, today: date, key: str, new: dict) -> dict:
    """Advisorkhoj sometimes blanks a fund's indicators or scales its turnover by 10 to 1,000,000.
    Keep the last good value for a blank field, and for a turnover over 500 or more than 3x off last week's."""
    old = (store.last_good(key, "info") or (None, {}))[1]
    out = {k: v if v is not None else old.get(k) for k, v in new.items()}
    t_new, t_old = new["turnover"], old.get("turnover")
    if t_new is not None and (t_new > 500 or t_old and not t_old / 3 <= t_new <= t_old * 3):
        # shortcut: a held value is re-saved with today's date, so it never goes stale; the failure
        # below shows on Data Health every week it happens. Add an age limit if Advisorkhoj stays broken.
        out["turnover"] = t_old
    if out != new:
        store.fail(today, key, "advisorkhoj info", f"suspect values {new}; kept last good {out}")
    return out


def ter_months_needed(today: date, n: int = TER_MONTHS) -> list[str]:
    """The last n complete months before today's month, oldest first, as 'MM-YYYY'."""
    y, m = today.year, today.month
    out = []
    for _ in range(n):
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
        out.append(f"{m:02d}-{y}")
    return out[::-1]


def fetch_ter(store: Store, today: date) -> None:
    """Download the TER months not cached yet; each month's file covers every category."""
    for month in sorted(set(ter_months_needed(today)) - store.ter_months()):
        values = _guard(store, today, "*", f"amfi ter {month}", lambda: amfi.ter_month(month))
        if values is not None:
            store.save_ter_month(month, values)


def fetch_all(store: Store, today: date, category: str) -> dict[str, str]:
    """Fetch one category's sources into the store. Returns {fund key: display name}."""
    funds = {amfi.fund_key(f["name"]): f for f in amfi.direct_growth(category)}  # no fund list, no run
    perf = _guard(store, today, "*", f"amfi performance {category}", lambda: amfi.performance(category)) or {}

    shorts = {}
    for key, f in funds.items():
        name = perf.get(key, {}).get("name", f["name"])
        if key in perf:
            store.save(today, key, "perf", perf[key])
        navs = _guard(store, today, key, "mfapi", lambda: mfapi.nav_history(f["code"]))
        if navs:
            store.save(today, key, "navs", navs)

        names = store.last_good(key, "advisorkhoj_names")
        names = names[1] if names else _guard(store, today, key, "advisorkhoj names", lambda: {
            "short": advisorkhoj.short_name(name), "slug": advisorkhoj.scheme_slug(name)})
        if not names or not names["short"] or not names["slug"]:
            store.fail(today, key, "advisorkhoj names", f"no Direct-Growth match for {name!r}")
            continue
        store.save(today, key, "advisorkhoj_names", names)
        shorts[names["short"]] = key

        known = store.last_good(key, "managers")
        if USE_MANAGERS and (known is None or today - known[0] >= MANAGERS_EVERY):
            house = store.last_good(key, "fund_house")
            house = house[1] if house else _guard(store, today, key, "mfapi fund house",
                                                  lambda: mfapi.fund_house(f["code"]))
            if house:
                store.save(today, key, "fund_house", house)
                found = _guard(store, today, key, "factsheet managers",
                               lambda: factsheets.managers(house, name, today))
                if found:
                    store.save(today, key, "managers", found)
        for field, fn in (("info", lambda: checked_info(store, today, key, advisorkhoj.info(names["short"]))),
                          ("portfolio", lambda: advisorkhoj.portfolio(names["slug"]))):
            value = _guard(store, today, key, f"advisorkhoj {field}", fn)
            if value is not None:
                store.save(today, key, field, value)

    captured = _guard(store, today, "*", f"advisorkhoj capture {category}",
                      lambda: advisorkhoj.capture(list(shorts), category)) or {}
    for short, key in shorts.items():
        if short in captured:
            store.save(today, key, "capture", captured[short])
        else:
            store.fail(today, key, "advisorkhoj capture", "fund missing from capture table")
    return {key: perf.get(key, {}).get("name", f["name"]) for key, f in funds.items()}


def build_inputs(store: Store, today: date, names: dict[str, str]) -> tuple[list[FundInputs], dict]:
    """FundInputs from each fund's last good values. A fund with any field older than six weeks
    (or never fetched) is left out and reported as data unavailable."""
    inputs, unavailable = [], {}
    months = ter_months_needed(today)
    for key, name in names.items():
        got = {field: store.last_good(key, field) for field in FIELDS}
        bad = [f for f, v in got.items() if v is None or today - v[0] > STALE_AFTER]
        if bad:
            unavailable[name] = bad
            continue
        v = {field: value for field, (_, value) in got.items()}
        found = store.last_good(key, "managers")
        managers = [] if found is None or today - found[0] > STALE_AFTER else [
            {**m, "since": date.fromisoformat(m["since"])} for m in found[1]["managers"]]
        inputs.append(FundInputs(
            name=name,
            navs=[(date.fromisoformat(d), nav) for d, nav in v["navs"]],
            benchmark_5y=v["perf"]["benchmark_5y"],
            aum=v["perf"]["aum"],
            sharpe=v["info"]["sharpe"],
            alpha=v["info"]["alpha"],
            turnover=v["info"]["turnover"],
            equity_weights=v["portfolio"]["equity_weights"],
            sector_weights=v["portfolio"]["sector_weights"],
            cash=v["portfolio"]["cash"],
            capture_ratio=v["capture"]["capture_ratio"],
            down_capture=v["capture"]["down_capture"],
            monthly_ter=store.ter_history(key, months),
            managers=managers,
        ))
    return inputs, unavailable


def run(db_path: str = "navigate.db", today: date | None = None) -> dict[str, dict]:
    """Fetch, score, store and export every category. Returns {category: result}."""
    today = today or date.today()
    store = Store(db_path)
    fetch_ter(store, today)
    results = {}
    for category in amfi.CATEGORIES:
        names = fetch_all(store, today, category)
        inputs, unavailable = build_inputs(store, today, names)
        result = evaluate(inputs, today)
        result["unavailable"] = unavailable
        others = set(amfi.CATEGORIES) - {category}
        result["failures"] = [(fund, source, error) for fund, source, error in store.failures(today)
                              if fund in names or fund == "*" and not others & set(source.split())]
        store.save_results(today, category, result)
        export.write(result, store, names, category)
        results[category] = result
    return results


if __name__ == "__main__":
    for category, r in run(*sys.argv[1:2]).items():
        print(f"== {category}")
        ranked = sorted(r["funds"].items(), key=lambda kv: -kv[1]["overall"])
        for name, f in ranked:
            print(f"{f['overall']:5.2f}  " + "  ".join(f"T{t} {s:4.1f}" for t, s in f["tests"].items()) + f"  {name}")
        print(f"category average: {r['category']['overall']:.2f}; risk-free {r['risk_free']}")
        for name, fields in r["unavailable"].items():
            print(f"data unavailable: {name} ({', '.join(fields)})")
        for fund, source, error in r["failures"]:
            print(f"failed: {fund} / {source}: {error}")

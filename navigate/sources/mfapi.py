"""mfapi.in: full daily NAV history per AMFI scheme code."""

from datetime import date, datetime

from ..http import fetch_json


def parse_navs(payload: dict) -> list[tuple[date, float]]:
    """mfapi data ([{date: 'dd-mm-yyyy', nav: '...'}], newest first) as ascending (date, nav)."""
    navs = {datetime.strptime(r["date"], "%d-%m-%Y").date(): float(r["nav"]) for r in payload["data"]}
    return sorted((d, v) for d, v in navs.items() if v > 0)


# Schemes whose AMFI code changed in a merger; mfapi keeps the earlier history under the old code.
PREDECESSORS = {
    "150187": "119893",  # Baroda BNP Paribas Large Cap Direct-Growth <- BNP Paribas Large Cap (2022 merger)
}


def nav_history(code: str) -> list[tuple[date, float]]:
    navs = parse_navs(fetch_json(f"https://api.mfapi.in/mf/{code}"))
    if code in PREDECESSORS:
        earlier = nav_history(PREDECESSORS[code])
        navs = [x for x in earlier if x[0] < navs[0][0]] + navs
    return navs


def fund_house(code: str) -> str:
    return fetch_json(f"https://api.mfapi.in/mf/{code}/latest")["meta"]["fund_house"]

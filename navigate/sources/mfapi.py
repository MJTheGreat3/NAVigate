"""mfapi.in: full daily NAV history per AMFI scheme code."""

from datetime import date, datetime

from ..http import fetch_json


def parse_navs(payload: dict) -> list[tuple[date, float]]:
    """mfapi data ([{date: 'dd-mm-yyyy', nav: '...'}], newest first) as ascending (date, nav)."""
    navs = {datetime.strptime(r["date"], "%d-%m-%Y").date(): float(r["nav"]) for r in payload["data"]}
    return sorted((d, v) for d, v in navs.items() if v > 0)


def nav_history(code: str) -> list[tuple[date, float]]:
    return parse_navs(fetch_json(f"https://api.mfapi.in/mf/{code}"))

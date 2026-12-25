"""AMFI: the fund list with scheme codes, and benchmark returns and AUM per fund."""

import io
import re
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timedelta

from ..http import fetch, fetch_bytes, fetch_json

NAV_ALL = "https://www.amfiindia.com/spages/NAVAll.txt"
PERFORMANCE = "https://www.amfiindia.com/gateway/pollingsebi/api/amfi/fundperformance"
PERFORMANCE_FILTERS = "https://www.amfiindia.com/gateway/pollingsebi/api/amfi/fundperformancefilters"
# Per fund category: AMFI performance API sub-category (Open Ended / Equity / ...), the NAVAll section
# and TER "Scheme Category" endings, and Advisorkhoj's category name.
CATEGORIES = {
    "large": {"sub": 1, "section": "Large Cap Fund)", "ter": "- Large Cap Fund", "advisorkhoj": "Equity: Large Cap"},
    "flexi": {"sub": 3, "section": "Flexi Cap Fund)", "ter": "- Flexi Cap Fund", "advisorkhoj": "Equity: Flexi Cap"},
}
TER_EXCEL = "https://www.amfiindia.com/api/populate-te-rdata-revised?MF_ID=All&Month={month}&strCat=-1&strType=-1&excel=true"

_NOT_GROWTH = ("income", "idcw", "payout", "dividend", "bonus")


def fund_key(name: str) -> str:
    """Normalised fund name for joining sources: 'UTI - Large Cap Fund' == 'UTI Large Cap Fund'."""
    name = re.sub(r"\(.*?\)", " ", name.lower())
    name = name.replace("largecap", "large cap").replace("flexicap", "flexi cap").replace("licmf", "lic mf").replace(" mf ", " ")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", name).replace(" fund", " ").split())


def parse_direct_growth(nav_all: str, category: str = "large") -> list[dict]:
    """Direct-Growth schemes of one category from NAVAll.txt as {code, isin, name}."""
    section, rows = "", []
    for line in nav_all.splitlines():
        cols = line.split(";")
        if len(cols) == 1:
            if cols[0].strip().startswith(("Open Ended", "Close Ended", "Interval")):
                section = cols[0]
            continue
        if CATEGORIES[category]["section"] in section and len(cols) >= 8 and cols[0].isdigit():
            rows.append({"code": cols[0], "isin": cols[1], "reinvest_isin": cols[2], "name": cols[3].strip(),
                         "plan": cols[4].strip().lower(), "option": cols[5].strip().lower(), "nav": float(cols[6])})

    picked = {}
    for r in rows:
        if "direct" in r["plan"] and "growth" in r["option"] and not any(w in r["option"] for w in _NOT_GROWTH):
            picked[fund_key(r["name"])] = r
    # shortcut: some funds leave plan/option blank (Motilal Oswal); among their rows without a
    # reinvestment ISIN, the highest NAV is Direct-Growth. Upgrade if a fund breaks this rule.
    for r in rows:
        key = fund_key(r["name"])
        if not r["plan"] and r["reinvest_isin"] == "-" and (key not in picked or
                                                              not picked[key]["plan"] and r["nav"] > picked[key]["nav"]):
            picked[key] = r
    return [{"code": r["code"], "isin": r["isin"], "name": r["name"]} for r in picked.values()]


def direct_growth(category: str) -> list[dict]:
    return parse_direct_growth(fetch(NAV_ALL), category)


def performance(category: str) -> dict[str, dict]:
    """Latest AMFI fund performance for one category's funds, keyed by fund_key(name):
    {name, benchmark, benchmark_5y (%), direct_5y (%), aum (crore), as_of}."""
    # The filters' reportDate can be a weekend or holiday with no data; step back to the last one with data.
    day = datetime.strptime(fetch_json(PERFORMANCE_FILTERS, json_body={})["data"]["reportDate"], "%d-%b-%Y")
    for _ in range(10):
        rows = fetch_json(PERFORMANCE, json_body={"maturityType": 1, "category": 1, "subCategory": CATEGORIES[category]["sub"], "mfid": 0, "reportDate": day.strftime("%d-%b-%Y")})["data"]
        if rows:
            break
        day -= timedelta(days=1)
    else:
        raise RuntimeError("AMFI fund performance returned no data for the last 10 days")
    return {fund_key(r["schemeName"]): {
        "name": r["schemeName"],
        "benchmark": r["benchmark"],
        "benchmark_5y": r["return5YearBenchmark"],
        "direct_5y": r["return5YearDirect"],
        "aum": r["dailyAUM"],
        "as_of": datetime.strptime(r["navDate"], "%d-%b-%Y").date(),
    } for r in rows}


def _xlsx_rows(data: bytes):
    """Rows of the first sheet as lists of strings. Enough xlsx for AMFI's exports, stdlib only."""
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    z = zipfile.ZipFile(io.BytesIO(data))
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        shared = ["".join(t.text or "" for t in si.iter(ns + "t"))
                  for si in ET.parse(z.open("xl/sharedStrings.xml")).getroot()]
    for _, el in ET.iterparse(z.open("xl/worksheets/sheet1.xml")):
        if el.tag == ns + "row":
            row = []
            for c in el:
                v, inline = c.find(ns + "v"), c.find(ns + "is")
                if inline is not None:
                    row.append("".join(t.text or "" for t in inline.iter(ns + "t")))
                elif v is not None:
                    row.append(shared[int(v.text)] if c.get("t") == "s" else v.text)
                else:
                    row.append("")
            yield row
            el.clear()


# Large cap funds renamed during the TER history window (old fund_key -> current fund_key).
# Files before mid-2025 carry no NSDL code, so names are the only join.
RENAMED = {fund_key(old): fund_key(new) for old, new in [
    ("Aditya Birla Sun Life Frontline Equity Fund", "Aditya Birla Sun Life Large Cap Fund"),
    ("Axis Bluechip Fund", "Axis Large Cap Fund"),
    ("Bank of India Bluechip Fund", "Bank of India Large Cap Fund"),
    ("Canara Robeco Bluechip Equity Fund", "Canara Robeco Large Cap Fund"),
    ("DSP Top 100 Equity Fund", "DSP Large Cap Fund"),
    ("Franklin India Bluechip Fund", "Franklin India Large Cap Fund"),
    ("HDFC Top 100 Fund", "HDFC Large Cap Fund"),
    ("ICICI Prudential Bluechip Fund", "ICICI Prudential Large Cap Fund"),
    ("Kotak Bluechip Fund", "Kotak Large Cap Fund"),
    ("SBI Blue Chip Fund", "SBI Large Cap Fund"),
    ("Taurus Largecap Equity Fund", "Taurus Large Cap Fund"),
]}


def parse_ter_month(data: bytes) -> dict[str, float]:
    """{fund_key: Direct-plan total TER (%) on the last date of the month} for every category's funds,
    with old fund names mapped to current ones."""
    endings = tuple(c["ter"] for c in CATEGORIES.values())
    rows = _xlsx_rows(data)
    header = next(rows)
    name, cat, day, ter = (header.index(h) for h in
                           ("Scheme Name", "Scheme Category", "TER Date", "Direct Plan - Total TER (%)"))
    latest: dict[str, tuple[float, float]] = {}
    for r in rows:
        if len(r) > ter and r[cat].endswith(endings) and r[ter]:
            key = RENAMED.get(fund_key(r[name]), fund_key(r[name]))
            serial = float(r[day])
            if key not in latest or serial >= latest[key][0]:
                latest[key] = (serial, float(r[ter]))
    return {k: v for k, (_, v) in latest.items()}


def ter_month(month: str) -> dict[str, float]:
    """Month-end Direct TER for one month, month as 'MM-YYYY'. One ~4 MB download."""
    return parse_ter_month(fetch_bytes(TER_EXCEL.format(month=month), timeout=180))

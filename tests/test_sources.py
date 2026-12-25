import os
import tempfile
import unittest
from datetime import date, timedelta

from navigate.run import FIELDS, build_inputs, ter_months_needed
from navigate.sources import advisorkhoj as ak
from navigate.sources import amfi
from navigate.store import Store

NAV_ALL = """Scheme Code;ISIN Div Payout/ ISIN Growth;ISIN Div Reinvestment;Scheme Name;Plan;Option;Net Asset Value;Date

Open Ended Schemes(Equity Scheme - Large Cap Fund)

HDFC Mutual Fund

119018;INF179K01YV8;-;HDFC Large Cap Fund;Direct Plan;Growth Option;1300.145;11-Dec-2026
119017;INF179K01YW6;INF179K01YX4;HDFC Large Cap Fund;Direct Plan;IDCW Option;90.1;11-Dec-2026
102001;INF179K01BE2;-;HDFC Large Cap Fund;Regular Plan;Growth Option;1190.1;11-Dec-2026
Motilal Oswal Mutual Fund

152354;INF247L01CE3;-;Motilal Oswal Large Cap Fund;;;15.2535;11-Dec-2026
152351;INF247L01CF0;INF247L01CG8;Motilal Oswal Large Cap Fund;;;13.7490;11-Dec-2026
152352;INF247L01CB9;-;Motilal Oswal Large Cap Fund;;;14.7215;11-Dec-2026

Open Ended Schemes(Equity Scheme - Large & Mid Cap Fund)

130498;INF179K01UT0;-;HDFC Large and Mid Cap Fund;Direct Plan;Growth Option;400.0;11-Dec-2026

Open Ended Schemes(Equity Schemes - Flexi Cap Fund)

122639;INF879O01027;-;Parag Parikh Flexi Cap Fund;Direct Plan;Growth Option;95.1;11-Dec-2026
"""


class Amfi(unittest.TestCase):
    def test_direct_growth_picks(self):
        codes = {f["name"]: f["code"] for f in amfi.parse_direct_growth(NAV_ALL)}
        self.assertEqual(codes, {"HDFC Large Cap Fund": "119018", "Motilal Oswal Large Cap Fund": "152354"})
        flexi = {f["name"]: f["code"] for f in amfi.parse_direct_growth(NAV_ALL, "flexi")}
        self.assertEqual(flexi, {"Parag Parikh Flexi Cap Fund": "122639"})
        self.assertEqual(amfi.fund_key("Kotak Flexicap Fund"), "kotak flexi cap")
        self.assertEqual(ak.pick_direct_growth(["LICMF Flexi Cap Reg Gr", "LICMF Flexi Cap Dir Gr"], "LIC MF Flexi Cap Fund"),
                         "LICMF Flexi Cap Dir Gr")

    def test_fund_key_and_renames(self):
        self.assertEqual(amfi.fund_key("UTI - Large Cap Fund"), amfi.fund_key("UTI Large Cap Fund"))
        self.assertEqual(amfi.fund_key("Union Largecap Fund"), "union large cap")
        self.assertEqual(amfi.RENAMED[amfi.fund_key("SBI BLUE CHIP FUND")], "sbi large cap")


class Advisorkhoj(unittest.TestCase):
    def test_pick_direct_growth(self):
        pick = ak.pick_direct_growth
        self.assertEqual(pick(["Nippon India Large Cap Dir Gr Bonus", "Nippon India Large Cap Dir Gr Gr",
                               "Nippon India Large Cap  Fund Gr Gr"], "Nippon India Large Cap Fund"),
                         "Nippon India Large Cap Dir Gr Gr")
        self.assertEqual(pick(["JM Large & Mid Cap Fund (Direct) - Growth Option",
                               "JM Large Cap Fund (Direct) - Growth Option"], "JM Large Cap Fund"),
                         "JM Large Cap Fund (Direct) - Growth Option")
        self.assertEqual(pick(["ABSL Large Cap Fund Gr Dir Plan", "ABSL Large Cap Fund Gr"],
                              "Aditya Birla Sun Life Large Cap Fund"), "ABSL Large Cap Fund Gr Dir Plan")
        self.assertIsNone(pick(["HDFC Large Cap Fund Gr"], "HDFC Large Cap Fund"))

    def test_parse_info(self):
        page = "<td>Turn over Ratio:</td><td> 0.40 </td> <td>Volatility: 12.4</td> Sharpe Ratio: 0.53 Alpha: -1.84"
        self.assertEqual(ak.parse_info(page), {"turnover": 0.40, "sharpe": 0.53, "alpha": -1.84})

    def test_parse_capture_handles_dashes(self):
        page = ("<tr><td>HDFC Large Cap Fund Dir Gr</td><td>HDFCMF</td><td>Nifty 100 TRI</td><td>01-01-2013</td>"
                "<td>12.24</td><td> 100.00 </td><td> 86.00 </td><td>1.16</td></tr>"
                "<tr><td>New Fund Dir Gr</td><td>X</td><td>Nifty 100 TRI</td><td>01-01-2025</td>"
                "<td>-</td><td>-</td><td>-</td><td>-</td></tr>")
        self.assertEqual(ak.parse_capture(page), {
            "HDFC Large Cap Fund Dir Gr": {"down_capture": 86.0, "capture_ratio": 1.16},
            "New Fund Dir Gr": {"down_capture": None, "capture_ratio": None}})

    def test_parse_portfolio_merges_isins(self):
        row = {"asset_class": "Equity", "portfolio_date": "31-10-2026", "instrument": "X"}
        payload = {"schemePortfolioAnalysisResponse": {
            "schemePortfolioList": [{**row, "isin": "A", "holdings": 5.0}, {**row, "isin": "A", "holdings": 1.0},
                                    {**row, "isin": "B", "holdings": 3.0},
                                    {**row, "isin": "T", "holdings": 2.0, "asset_class": "Debt"}],
            "sectorAllocationMap": {"Financial Services": 30.0},
            "assetAllocationMap": {"Equity": 96.0, "Cash & Cash Equivalents": 4.0}}}
        p = ak.parse_portfolio(payload)
        self.assertEqual(sorted(p["equity_weights"]), [3.0, 6.0])
        self.assertEqual((p["cash"], p["as_of"]), (4.0, date(2026, 10, 31)))


class Factsheets(unittest.TestCase):
    def test_validate_rejects_numbers_not_in_the_text(self):
        from navigate.sources.factsheets import validate
        text = "Fund Manager Details Mr. Saurabh Pant 18 years April 2024 20.00 29.51"
        good = {"managers": [{"name": "Mr. Saurabh Pant", "role": "Fund Manager",
                              "managing_since": "2024-04", "experience_years": 18}]}
        self.assertEqual(validate(good, text, date(2026, 12, 15))[0]["since"], date(2024, 4, 1))
        bad_year = {"managers": [{**good["managers"][0], "managing_since": "2004-04"}]}
        bad_exp = {"managers": [{**good["managers"][0], "experience_years": 25}]}
        for answer in (bad_year, bad_exp):
            with self.assertRaises(ValueError):
                validate(answer, text, date(2026, 12, 15))


class Run(unittest.TestCase):
    def test_ter_months_needed(self):
        months = ter_months_needed(date(2026, 1, 15), 3)
        self.assertEqual(months, ["10-2025", "11-2025", "12-2025"])

    def test_stale_or_missing_fund_is_unavailable(self):
        with tempfile.TemporaryDirectory() as d:
            store = Store(os.path.join(d, "t.db"))
            today = date(2026, 12, 14)
            values = {"navs": [["2026-12-11", 10.0]], "perf": {"benchmark_5y": 9.0, "aum": 1.0},
                      "info": {"sharpe": 1, "alpha": 1, "turnover": 0.3},
                      "portfolio": {"equity_weights": [1.0], "sector_weights": {"a": 1.0}, "cash": 2.0},
                      "capture": {"capture_ratio": 1.0, "down_capture": 90.0}}
            for f in FIELDS:
                store.save(today, "fresh", f, values[f])
                store.save(today - timedelta(weeks=7) if f == "portfolio" else today, "stale", f, values[f])
            inputs, unavailable = build_inputs(store, today, {"fresh": "Fresh", "stale": "Stale", "none": "None"})
            self.assertEqual([i.name for i in inputs], ["Fresh"])
            self.assertEqual(unavailable, {"Stale": ["portfolio"], "None": list(FIELDS)})


if __name__ == "__main__":
    unittest.main()


class StoreMigration(unittest.TestCase):
    def test_results_without_category_become_large_cap(self):
        import sqlite3, tempfile, os
        path = os.path.join(tempfile.mkdtemp(), "old.db")
        db = sqlite3.connect(path)
        db.execute("CREATE TABLE results (run_date TEXT PRIMARY KEY, payload TEXT)")
        db.execute("INSERT INTO results VALUES ('2026-12-14', '{\"x\": 1}')")
        db.commit()
        db.close()
        store = Store(path)
        self.assertEqual(store.results("large"), [("2026-12-14", {"x": 1})])
        self.assertEqual(store.results("flexi"), [])
        Store(path)  # opening again must not migrate twice


class InfoCheck(unittest.TestCase):
    def test_suspect_turnover_and_blanks_keep_last_good(self):
        from datetime import date
        from navigate.run import checked_info
        store, today = Store(":memory:"), date(2026, 12, 26)
        store.save(date(2026, 12, 19), "a", "info", {"turnover": 0.17, "sharpe": 0.4, "alpha": 1.0})
        self.assertEqual(checked_info(store, today, "a", {"turnover": 1.7, "sharpe": 0.5, "alpha": None}),
                         {"turnover": 0.17, "sharpe": 0.5, "alpha": 1.0})
        self.assertEqual(checked_info(store, today, "a", {"turnover": 0.3, "sharpe": 0.5, "alpha": 1.1})["turnover"], 0.3)
        self.assertIsNone(checked_info(store, today, "new", {"turnover": 900000.0, "sharpe": 0.5, "alpha": 1})["turnover"])
        self.assertEqual(len(store.failures(today)), 2)


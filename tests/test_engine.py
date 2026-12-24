import unittest
from datetime import date, timedelta
from statistics import mean, pstdev, stdev

from navigate import metrics as m
from navigate.engine import FundInputs, evaluate
from navigate.scoring import linear, middle_band, score_metrics

END = date(2026, 12, 11)


def growth_navs(rate: float, years: int, end: date = END) -> list[tuple[date, float]]:
    """Weekday NAVs growing at exactly `rate` a year (compounded over actual days)."""
    start = m.add_years(end, -years)
    out, d = [], start
    while d <= end:
        if d.weekday() < 5:
            out.append((d, 100 * (1 + rate) ** ((d - start).days / 365)))
        d += timedelta(days=1)
    return out


class Scoring(unittest.TestCase):
    def test_linear_both_directions_and_clamped(self):
        self.assertEqual(linear(12.5, 10, 15), 0.5)
        self.assertEqual(linear(40, 50, 30), 0.5)   # lower is better (2A)
        self.assertEqual(linear(99, 10, 15), 1.0)
        self.assertEqual(linear(-1, 0.2, 0.7), 0.0)  # negative Sharpe scores 0

    def test_middle_band(self):
        self.assertEqual(middle_band(5, 3, 7, 10, 13), 0.5)     # 2D cash
        self.assertEqual(middle_band(8, 3, 7, 10, 13), 1.0)
        self.assertEqual(middle_band(11.5, 3, 7, 10, 13), 0.5)
        self.assertEqual(middle_band(20, 15, 25, 50, 100), 0.5)  # 2E turnover
        self.assertEqual(middle_band(75, 15, 25, 50, 100), 0.5)
        self.assertEqual(middle_band(150, 15, 25, 50, 100), 0.0)

    def test_perfect_and_missing(self):
        perfect = {"1A": 20, "1B": 9, "1C": 9, "1D": 1, "1E": 5, "2A": 20, "2B": 10, "2C": 20,
                   "2D": 8, "2E": 30, "3A": 0, "3B": 2, "3C": 1.5, "3D": 80, "4A": 0.5,
                   "4B": 50_000, "4C": 25, "4D": 15}
        self.assertAlmostEqual(score_metrics(perfect)["overall"], 10)
        r = score_metrics({**perfect, "1A": None})
        self.assertAlmostEqual(r["tests"]["1"], 8)
        self.assertAlmostEqual(r["overall"], 10 - 0.35 * 2)


class Metrics(unittest.TestCase):
    def test_cagr_exact_and_history(self):
        navs = growth_navs(0.12, 6)
        self.assertAlmostEqual(m.cagr(navs, 5), 12, places=6)
        self.assertIsNone(m.cagr(growth_navs(0.12, 4), 5))

    def test_nav_on_or_before_uses_last_earlier_nav(self):
        navs = [(date(2026, 1, 2), 1.0), (date(2026, 1, 5), 2.0)]
        self.assertEqual(m.nav_on_or_before(navs, date(2026, 1, 4)), (date(2026, 1, 2), 1.0))
        self.assertIsNone(m.nav_on_or_before(navs, date(2026, 1, 1)))

    def test_rolling_returns(self):
        r = m.rolling_returns(growth_navs(0.12, 11))
        self.assertGreaterEqual(min(r), m.add_years(END, -10))
        self.assertLessEqual(max(r), m.add_years(END, -3))
        self.assertAlmostEqual(mean(r.values()), 12, delta=0.05)  # whole-year annualising
        self.assertIsNone(m.rolling_returns(growth_navs(0.12, 9)))

    def test_monthly_returns_skip_current_month(self):
        navs = growth_navs(0.12, 4)
        r = m.monthly_returns(navs)
        self.assertEqual(len(r), 36)
        self.assertAlmostEqual(mean(r), 100 * (1.12 ** (1 / 12) - 1), delta=0.05)
        self.assertIsNone(m.monthly_returns(growth_navs(0.12, 2)))

    def test_sortino_and_implied_risk_free(self):
        monthly = [2, -1, 3, -2, 1, -3] * 6
        neg = [-1, -2, -3] * 6
        expected = (mean(monthly) * 12 - 6) / (pstdev(neg) * 12 ** 0.5)
        self.assertAlmostEqual(m.sortino(monthly, 6), expected)
        sharpe = (mean(monthly) * 12 - 6) / (stdev(monthly) * 12 ** 0.5)
        self.assertAlmostEqual(m.implied_risk_free(monthly, sharpe), 6)
        self.assertIsNone(m.sortino([1, 2, -1], 6))

    def test_turnover_units(self):
        self.assertEqual(m.turnover_percent(30.6), 30.6)
        self.assertAlmostEqual(m.turnover_percent(0.40), 40)

    def test_managers(self):
        managers = [
            {"name": "Lead", "role": "Fund Manager", "experience_years": 24, "since": date(2016, 12, 11)},
            {"name": "Co", "role": "Fund Manager", "experience_years": 16, "since": date(2022, 1, 1)},
            {"name": "Asst", "role": "Assistant Fund Manager", "experience_years": 4, "since": date(2006, 1, 1)},
            {"name": "Abroad", "role": "Dedicated Overseas Equity Manager", "experience_years": 2},
        ]
        self.assertEqual(m.manager_experience(managers), 20)
        self.assertAlmostEqual(m.manager_tenure(managers, END), 10, delta=0.01)
        self.assertIsNone(m.manager_experience([{"name": "X", "role": "Fund Manager", "since": END}]))

    def test_average_ter_needs_36_months(self):
        self.assertAlmostEqual(m.average_ter([1.0] * 12 + [0.8] * 36), 0.8)
        self.assertIsNone(m.average_ter([0.8] * 35))


class Engine(unittest.TestCase):
    def test_funds_under_five_years_are_excluded(self):
        old = FundInputs("Old", growth_navs(0.14, 12), benchmark_5y=12, sharpe=0.8, aum=40_000)
        old2 = FundInputs("Old2", growth_navs(0.10, 12), benchmark_5y=12, aum=40_000)
        young = FundInputs("Young", growth_navs(0.20, 4), aum=5_000, sharpe=0.9)
        r = evaluate([old, old2, young], END)

        self.assertEqual(r["excluded"], ["Young"])
        self.assertNotIn("Young", r["funds"])
        self.assertAlmostEqual(r["funds"]["Old"]["values"]["1B"], 2, places=6)   # 14 vs mean(14, 10)
        self.assertAlmostEqual(r["funds"]["Old"]["values"]["1C"], 2, places=6)
        self.assertAlmostEqual(r["category"]["values"]["4B"], 40_000)
        self.assertIsNotNone(r["risk_free"])

    def test_3a_is_average_gap_and_short_funds_use_five_year_window(self):
        old = FundInputs("Old", growth_navs(0.14, 12))
        mid = FundInputs("Mid", growth_navs(0.10, 7))  # 5-10 years: 3-year rolling over 5 years
        r = evaluate([old, mid], END)
        old_1a, mid_1a = r["funds"]["Old"]["values"]["1A"], r["funds"]["Mid"]["values"]["1A"]
        self.assertAlmostEqual(old_1a, 14, delta=0.05)
        self.assertAlmostEqual(mid_1a, 10, delta=0.05)
        # Category on Mid's dates is mean(14, 10) = 12, so Mid trails by about 2 points.
        self.assertAlmostEqual(r["funds"]["Mid"]["values"]["3A"], -2, delta=0.05)


if __name__ == "__main__":
    unittest.main()


class History(unittest.TestCase):
    def test_series_align_with_dates_and_pad_missing_funds(self):
        from navigate.export import build_history
        entry = lambda o: {"overall": o, "tests": {"1": o}, "values": {"1A": o * 2}}
        runs = [("2026-12-05", {"funds": {"A": entry(5)}, "category": entry(4)}),
                ("2026-12-12", {"funds": {"A": entry(6), "B": entry(7)}, "category": entry(5)})]
        h = build_history(runs)
        self.assertEqual(h["dates"], ["2026-12-05", "2026-12-12"])
        self.assertEqual(h["funds"]["A"]["1A"], [10, 12])
        self.assertEqual(h["funds"]["B"]["overall"], [None, 7])
        self.assertEqual(h["category"]["1"], [4, 5])

    def test_funds_under_5000_crore_are_hidden_but_kept_in_the_category(self):
        from navigate.export import build
        entry = {"values": {}, "scores": {}, "tests": {}, "overall": 5}
        perf = {"Big": {"aum": 9000, "benchmark": "B", "as_of": "2026-12-01"},
                "Small": {"aum": 900, "benchmark": "B", "as_of": "2026-12-01"},
                "Young": {"aum": 400}}

        class FakeStore:
            def last_good(self, key, field):
                return {"perf": ("2026-12-01", perf[key]), "navs": ("2026-12-01", [("2026-12-01", 1)]),
                        "portfolio": ("2026-12-01", {"as_of": "2026-11-30"})}.get(field, ("2026-12-01", None))

        result = {"as_of": "2026-12-05", "risk_free": 6, "funds": {"Big": entry, "Small": entry}, "excluded": ["Young"],
                  "category": entry}
        d = build(result, FakeStore(), {k: k for k in perf}, "large")
        self.assertEqual(build(result, FakeStore(), {k: k for k in perf}, "flexi")["funds"][1]["name"], "Small")
        self.assertEqual([f["name"] for f in d["funds"]], ["Big"])
        self.assertEqual(d["category"]["size"], 2)
        self.assertEqual(d["excluded"], [])


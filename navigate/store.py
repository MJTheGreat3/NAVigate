"""SQLite storage: the latest fetched value per fund and field, cached TER months, failures and
scored runs. Only the latest raw value is kept; each run's values live on in `results`."""

import json
import sqlite3
from datetime import date

SCHEMA = """
CREATE TABLE IF NOT EXISTS latest (
    fund TEXT, field TEXT, run_date TEXT, value TEXT, PRIMARY KEY (fund, field));
CREATE TABLE IF NOT EXISTS ter_months (month TEXT, fund TEXT, ter REAL, PRIMARY KEY (month, fund));
CREATE TABLE IF NOT EXISTS failures (run_date TEXT, fund TEXT, source TEXT, error TEXT);
CREATE TABLE IF NOT EXISTS results (run_date TEXT, category TEXT, payload TEXT, PRIMARY KEY (run_date, category));
"""
# Results stored before flexi cap was added have no category; they are all large cap.
MIGRATE_RESULTS = """
ALTER TABLE results RENAME TO results_v1;
CREATE TABLE results (run_date TEXT, category TEXT, payload TEXT, PRIMARY KEY (run_date, category));
INSERT INTO results SELECT run_date, 'large', payload FROM results_v1;
DROP TABLE results_v1;
"""


def _encode(value):
    return json.dumps(value, default=lambda d: d.isoformat())


class Store:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path)
        self.db.executescript(SCHEMA)
        if "category" not in {r[1] for r in self.db.execute("PRAGMA table_info(results)")}:
            self.db.executescript(MIGRATE_RESULTS)

    def save(self, run_date: date, fund: str, field: str, value) -> None:
        self.db.execute("INSERT OR REPLACE INTO latest VALUES (?, ?, ?, ?)",
                        (fund, field, run_date.isoformat(), _encode(value)))
        self.db.commit()

    def last_good(self, fund: str, field: str) -> tuple[date, object] | None:
        """Most recent successfully fetched value and the run date it was fetched on."""
        row = self.db.execute("SELECT run_date, value FROM latest WHERE fund = ? AND field = ?",
                              (fund, field)).fetchone()
        return (date.fromisoformat(row[0]), json.loads(row[1])) if row else None

    def fail(self, run_date: date, fund: str, source: str, error: str) -> None:
        self.db.execute("INSERT INTO failures VALUES (?, ?, ?, ?)", (run_date.isoformat(), fund, source, error))
        self.db.commit()

    def failures(self, run_date: date) -> list[tuple[str, str, str]]:
        return self.db.execute("SELECT fund, source, error FROM failures WHERE run_date = ?",
                               (run_date.isoformat(),)).fetchall()

    def ter_months(self) -> set[str]:
        return {r[0] for r in self.db.execute("SELECT DISTINCT month FROM ter_months")}

    def save_ter_month(self, month: str, values: dict[str, float]) -> None:
        self.db.executemany("INSERT OR REPLACE INTO ter_months VALUES (?, ?, ?)",
                            [(month, fund, ter) for fund, ter in values.items()])
        self.db.commit()

    def ter_history(self, fund: str, months: list[str]) -> list[float]:
        """TER for the given months, oldest first, skipping months the fund has no TER for."""
        found = dict(self.db.execute(
            f"SELECT month, ter FROM ter_months WHERE fund = ? AND month IN ({','.join('?' * len(months))})",
            (fund, *months)))
        return [found[m] for m in months if m in found]

    def save_results(self, run_date: date, category: str, payload: dict) -> None:
        self.db.execute("INSERT OR REPLACE INTO results VALUES (?, ?, ?)",
                        (run_date.isoformat(), category, _encode(payload)))
        self.db.commit()

    def results(self, category: str) -> list[tuple[str, dict]]:
        """Every scored run of one category, oldest first."""
        return [(d, json.loads(p)) for d, p in self.db.execute(
            "SELECT run_date, payload FROM results WHERE category = ? ORDER BY run_date", (category,))]

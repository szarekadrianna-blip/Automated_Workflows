"""Use the real annual archive. Fault injection is confined to a SQLite backup."""

import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path

from evidence import bounds, last_closed, policy, report_data, snapshot
from project import DATABASE, ROOT
from scheduled import due

GOOD = "S2C_T17TLG_20250811T163124_L2A"
FOCUS = date(2025, 8, 11)


class CalendarTests(unittest.TestCase):
    def test_calendar_boundaries(self):
        self.assertEqual(bounds("weekly", date(2025, 1, 1)), (date(2024, 12, 30), date(2025, 1, 6)))
        self.assertEqual(bounds("monthly", date(2024, 2, 29)), (date(2024, 2, 1), date(2024, 3, 1)))
        self.assertEqual(
            last_closed("quarterly", date(2026, 1, 1)), (date(2025, 10, 1), date(2026, 1, 1))
        )
        self.assertEqual(
            last_closed("yearly", date(2026, 1, 1)), (date(2025, 1, 1), date(2026, 1, 1))
        )

    def test_schedule(self):
        self.assertEqual(due(date(2024, 1, 1)), ["weekly", "monthly", "quarterly", "yearly"])
        self.assertEqual(due(date(2025, 8, 18)), ["weekly"])
        self.assertEqual(due(date(2025, 8, 19)), [])


class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(dir=ROOT)
        cls.db = Path(cls.tmp.name) / "catalogue.sqlite"
        a = sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True)
        b = sqlite3.connect(cls.db)
        try:
            a.backup(b)
        finally:
            a.close()
            b.close()
        cls.rules = policy(ROOT / "config/qc.json")
        with snapshot(cls.rules, database=cls.db) as c:
            cls.reports = {
                k: report_data(c, k, bounds(k, FOCUS), cls.rules)
                for k in ("weekly", "monthly", "quarterly", "yearly")
            }

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_real_cases(self):
        w = self.reports["weekly"]
        self.assertEqual(w["latest"]["item_id"], GOOD)
        self.assertEqual(w["latest"]["age_days"], 6)
        self.assertEqual([x["valid_pixels"] for x in w["rows"]], [9235, 0, 5])
        self.assertEqual(w["rows"][2]["diagnostic_pixels"], 4)
        self.assertIsNone(w["rows"][2]["fraction"])
        self.assertIsNone(w["rows"][1]["area_km2"])
        self.assertEqual(w["rows"][0]["diagnostic_pixels"], 33)
        self.assertEqual(self.reports["monthly"]["summary"]["accepted"], 5)
        self.assertEqual(self.reports["quarterly"]["summary"]["signals"], 3)

    def test_no_retry_or_same_day_inflation(self):
        y = self.reports["yearly"]
        self.assertEqual(y["previous"]["expected"], 75)
        self.assertEqual(y["summary"]["expected"], 89)
        self.assertEqual(y["summary"]["accepted"], 34)
        self.assertEqual(y["summary"]["usable_dates"], 33)
        self.assertEqual(y["summary"]["current_days"], 258)
        self.assertEqual(y["summary"]["longest_gap"], 47)
        self.assertEqual(y["status"], "Stale")
        self.assertEqual(len({r["item_id"] for r in y["rows"]}), 89)

    def test_replay_does_not_look_forward(self):
        with snapshot(self.rules, GOOD, self.db) as c:
            replay = report_data(c, "weekly", bounds("weekly", FOCUS), self.rules, GOOD)
            self.assertEqual(replay["summary"]["unavailable"], 1)
            self.assertEqual(replay["latest"]["day"], "2025-08-06")
            self.assertEqual(replay["latest"]["age_days"], 11)
            self.assertIsNone(replay["rows"][0]["fraction"])
            self.assertEqual(replay["status"], "Missing output")

    def test_policy_history_and_idempotence(self):
        strict = policy(ROOT / "config/qc_strict.json")
        with snapshot(strict, database=self.db) as c:
            changed = report_data(c, "monthly", bounds("monthly", FOCUS), strict)
            self.assertEqual(changed["summary"]["accepted"], 4)
            count = c.execute("SELECT count(*) FROM scientific_qc_assessments").fetchone()[0]
        with snapshot(self.rules, database=self.db) as c:
            original = report_data(c, "monthly", bounds("monthly", FOCUS), self.rules)
            self.assertEqual(original["rows"], self.reports["monthly"]["rows"])
            self.assertEqual(
                c.execute("SELECT count(*) FROM scientific_qc_assessments").fetchone()[0], count
            )
            self.assertEqual(
                c.execute("SELECT count(*) FROM processing_attempts").fetchone()[0],
                self.count_attempts(),
            )

    def count_attempts(self):
        c = sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True)
        try:
            return c.execute("SELECT count(*) FROM processing_attempts").fetchone()[0]
        finally:
            c.close()

    def test_empty_window(self):
        with snapshot(self.rules, database=self.db) as c:
            w = report_data(c, "weekly", bounds("weekly", date(2023, 1, 10)), self.rules)
            self.assertEqual(w["status"], "Inventory incomplete")
            self.assertIsNone(w["latest"])
            self.assertEqual(w["summary"]["longest_gap"], 7)
            self.assertEqual(w["summary"]["unknown_days"], 7)
            self.assertIsNone(w["summary"]["peak_fraction"])

    def test_z_lost_layer_overrides_prior_pass(self):
        # Remove a link in this disposable database only. No GeoTIFF is modified.
        db = sqlite3.connect(self.db)
        try:
            with db:
                db.execute(
                    "DELETE FROM processing_outputs WHERE role='candidate' AND attempt_id=?",
                    (self.reports["weekly"]["rows"][0]["attempt_id"],),
                )
        finally:
            db.close()
        with snapshot(self.rules, database=self.db) as c:
            w = report_data(c, "weekly", bounds("weekly", FOCUS), self.rules)
            self.assertEqual(w["rows"][0]["state"], "bad_output")
            self.assertIsNone(w["rows"][0]["fraction"])
            self.assertEqual(w["latest"]["day"], "2025-08-06")

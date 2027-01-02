"""Explicit integration tests requiring the local public files, DuckDB and P3 results."""

import unittest

from .audit import audit
from .replay import replay


class RealData(unittest.TestCase):
    def test_candidate_source_review(self):
        report = audit()
        self.assertEqual(report["status"], "Blocked")
        self.assertFalse(report["payoffs_computed"])
        self.assertEqual((report["warmup"], report["first"], report["last_decision"],
                          report["last_exit"]),
                         ("2019-11-22", "2020-07-01", "2023-12-21", "2023-12-29"))
        self.assertEqual((report["quotes"], report["actions"], report["sessions"],
                          report["decisions"]), (1907030, 9097, 871, 866))
        self.assertEqual(report["changes"], (440, 30, 34))
        self.assertEqual(report["affected_sessions"], 16)
        self.assertEqual((report["months"], len(report["month_differences"])), (50, 18))
        checks = report["exchange_checks"]
        self.assertEqual(len({row["date"] for row in checks}), 10)
        self.assertEqual(sum(row["matched"] for row in checks), 18480)
        for row in checks:
            self.assertEqual((row["different"], row["exchange_only"], row["candidate_only"]),
                             (0, 0, 0), row["date"])

    def test_development_reconstruction(self):
        result = replay()
        self.assertEqual(result["label"], "Development only")
        self.assertEqual(result["lock"],
                         "3dbb7fbe59f33a32248cef6557e43e616d4cef26b6ed48a616e1f5b471174d83")
        self.assertEqual((result["decisions"], result["active"], result["accounts"],
                          result["eligible"], result["picks"]), (311, 147, 622, 112028, 20008))
        self.assertEqual(result["base_bp"], {"G": 9.702, "A": -31.805, "M": -15.254, "C": 0})
        self.assertEqual(result["high_bp"], 4.759)
        self.assertEqual(result["failed"], ["20-session lower bound G-C", "episode 2025-04-04 G-C"])

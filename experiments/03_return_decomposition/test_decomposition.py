import gzip
import io
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from datetime import date, timedelta
from math import sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import historical
from decomposition import Comparison, Observation, decompose, scale
from historical import SNAPSHOT, read_panel, verify_rows


class DecompositionTests(unittest.TestCase):
    def fixture(self, focal=4, peer=3, outsider=-1):
        sectors = {"A": "one"}
        sectors.update({f"P{i}": "one" for i in range(5)})
        sectors.update({f"O{i}": "two" for i in range(5)})
        sessions = []
        for i in range(21):
            day = {}
            for stock in sectors:
                gain = focal if stock == "A" else peer if stock.startswith("P") else outsider
                close = 100 + gain if i == 20 else 100
                day[stock] = Observation(stock, "EQ", close, 110_000_000)
            sessions.append(((date(2024, 3, 1) + timedelta(days=i)).isoformat(), day))
        return sectors, sessions

    def last(self, sectors, sessions):
        return {row.stock: row for row in list(decompose(sectors, sessions))[-1]}

    def test_four_worked_cases(self):
        for inputs, expected in [
            ((2, 2, 2), (2, 0, 0)),
            ((2, 2, 0), (1, 1, 0)),
            ((4, 0, 0), (0, 0, 4)),
            ((4, 3, -1), (1, 2, 1)),
        ]:
            with self.subTest(inputs=inputs):
                row = self.last(*self.fixture(*inputs))["A"]
                self.assertIsNone(row.exclusion)
                self.assertEqual((row.market_count, row.peer_count), (10, 5))
                for actual, wanted in zip(
                    (row.market_contribution, row.sector_contribution, row.residual), expected
                ):
                    self.assertAlmostEqual(actual, wanted / 100)
                self.assertAlmostEqual(row.observed_return, inputs[0] / 100)

    def test_peer_boundary_and_frozen_market(self):
        sectors, sessions = self.fixture()
        del sectors["P0"]
        rows = self.last(sectors, sessions)
        row = rows["A"]
        self.assertEqual((row.market_count, row.peer_count), (9, 4))
        self.assertAlmostEqual(row.market_return, 7 / 900)
        self.assertEqual(row.exclusion, "small peer group")
        self.assertIsNone(row.peer_return)
        self.assertIsNone(row.residual)
        self.assertIsNone(row.sector_contribution)
        self.assertAlmostEqual(row.observed_return, .04)
        # The small groups still enter each other's market averages.
        self.assertEqual(rows["O0"].market_count, 9)
        self.assertAlmostEqual(rows["O0"].market_return, 12 / 900)

    def test_empty_market_comparison(self):
        sectors, sessions = self.fixture()
        row = self.last({"A": sectors["A"]}, sessions)["A"]
        self.assertEqual((row.market_count, row.peer_count), (0, 0))
        self.assertIsNone(row.market_return)
        self.assertIsNone(row.residual)

    def test_liquidity_boundary(self):
        sectors, sessions = self.fixture()
        for _, day in sessions[:10]:
            day["A"] = replace(day["A"], turnover=90_000_000)
        row = self.last(sectors, sessions)["A"]
        self.assertEqual(row.median_turnover, 100_000_000)
        self.assertIsNone(row.exclusion)
        sessions[-1][1]["A"] = replace(sessions[-1][1]["A"], turnover=1)
        self.assertEqual(self.last(sectors, sessions)["A"], row)
        sessions[10][1]["A"] = replace(sessions[10][1]["A"], turnover=100_000_000)
        row = self.last(sectors, sessions)["A"]
        self.assertEqual(row.median_turnover, 95_000_000)
        self.assertEqual(row.exclusion, "low turnover")

    def test_missing_intermediate_close_and_exclusion_order(self):
        sectors, sessions = self.fixture()
        del sessions[17][1]["A"]
        sessions[-1][1]["A"] = replace(sessions[-1][1]["A"], series="BE")
        row = self.last(sectors, sessions)["A"]
        self.assertEqual(row.exclusion, "missing close")
        self.assertIsNone(row.observed_return)
        sessions[17][1]["A"] = Observation("A", "EQ", 100, 110_000_000)
        self.assertEqual(self.last(sectors, sessions)["A"].exclusion, "series")

    def test_turnover_gap_and_historical_series(self):
        sectors, sessions = self.fixture()
        sessions[0][1]["A"] = replace(sessions[0][1]["A"], series="BZ")
        self.assertIsNone(self.last(sectors, sessions)["A"].exclusion)
        del sessions[0][1]["A"]
        self.assertEqual(self.last(sectors, sessions)["A"].exclusion, "turnover history")
        sessions[0][1]["A"] = Observation("A", "EQ", 100, float("nan"))
        self.assertEqual(self.last(sectors, sessions)["A"].exclusion, "turnover history")

    def test_nonpositive_and_nonfinite_close(self):
        sectors, sessions = self.fixture()
        for close in (0, -1, float("inf"), float("nan")):
            with self.subTest(close=close):
                sessions[19][1]["A"] = replace(sessions[19][1]["A"], close=close)
                self.assertEqual(self.last(sectors, sessions)["A"].exclusion, "missing close")

    def test_history_uses_exact_dates(self):
        row = Comparison("2025-01-01", "A", "A", "one", residual=.02)
        past = [{"A": 99.0} for _ in range(130)]
        for i in range(1, 27):
            past[-i * 5] = {"A": .01 if i % 2 else -.01}
        result = scale(row, past)
        self.assertAlmostEqual(result.historical_mean, 0)
        self.assertAlmostEqual(result.historical_std, .01 * sqrt(26 / 25))
        self.assertAlmostEqual(result.scaled_residual, 2 / sqrt(26 / 25))
        past[-15] = {}
        self.assertEqual(scale(row, past).scale_reason, "insufficient history")
        self.assertEqual(scale(row, past[1:]).scale_reason, "insufficient history")
        constant = scale(row, [{"A": .01}] * 130)
        self.assertEqual(constant.historical_std, 0)
        self.assertEqual(constant.scale_reason, "negligible variation")
        self.assertIsNone(constant.scaled_residual)
        self.assertEqual(scale(replace(row, residual=None), past).scale_reason, "no current residual")

    def test_rename_and_price_multiplier(self):
        sectors, sessions = self.fixture()
        original = self.last(sectors, sessions)["A"]
        for _, day in sessions[-6:]:
            day["A"] = replace(day["A"], close=day["A"].close * 2)
        sessions[-1][1]["A"] = replace(sessions[-1][1]["A"], ticker="RENAMED")
        self.assertEqual(self.last(sectors, sessions)["A"], replace(original, ticker="RENAMED"))

    def test_prefix_and_row_order(self):
        sectors, sessions = self.fixture()
        original = list(decompose(sectors, sessions))
        shuffled = [(day, dict(reversed(list(rows.items())))) for day, rows in sessions]
        self.assertEqual(original, list(decompose(sectors, shuffled)))
        future = {name: replace(obs, close=500) for name, obs in sessions[-1][1].items()}
        extended = sessions + [("2024-03-22", future)]
        self.assertEqual(original, list(decompose(sectors, extended))[:-1])
        with self.assertRaisesRegex(ValueError, "strictly increasing"):
            list(decompose(sectors, sessions + [sessions[-1]]))

    def test_history_in_sequential_replay(self):
        sectors, _ = self.fixture()
        sessions = []
        close = 100.0
        for i in range(151):
            if i >= 20 and i % 5 == 0:
                close *= 1.01 if i % 10 == 0 else .99
            day = {name: Observation(name, "EQ", close if name == "A" else 100,
                                     110_000_000) for name in sectors}
            sessions.append(((date(2024, 3, 1) + timedelta(days=i)).isoformat(), day))
        result = list(decompose(sectors, sessions))
        previous = [next(row for row in rows if row.stock == "A") for rows in result]
        self.assertTrue(all(row.scaled_residual is None for row in previous[:150]))
        current = previous[-1]
        self.assertAlmostEqual(current.historical_mean, 0, places=12)
        self.assertAlmostEqual(current.historical_std, .01 * sqrt(26 / 25), places=12)
        self.assertAlmostEqual(current.scaled_residual, .01 / current.historical_std)
        self.assertEqual(result[:-1], list(decompose(sectors, sessions[:-1])))

        # A streaming caller may clear and reuse the same dictionary each day.
        def reused_sessions():
            day = {}
            for date, observations in sessions:
                day.clear()
                day.update(observations)
                yield date, day

        self.assertEqual(result, list(decompose(sectors, reused_sessions())))


class JoinTests(unittest.TestCase):
    def row(self, date=SNAPSHOT, ticker="A", isin="idA", close=100):
        return date, ticker, isin, "EQ", 100, close, 100_000_000

    def test_identity_transition(self):
        rename, split = "2024-03-01", "2024-03-02"
        rows = [self.row(), self.row(rename, "NEW", "idA"), self.row(split, "NEW", "idB")]
        identities = {"A": ("A", "idA")}
        changes = {(rename, "A"): ("NEW", "idA"), (split, "A"): ("NEW", "idB")}
        panel = {(SNAPSHOT, "A"): ("A", 100, 100), (rename, "A"): ("NEW", 100, 100),
                 (split, "A"): ("NEW", 100, 100)}
        result = verify_rows(rows, panel, identities, changes)
        self.assertEqual(result[rename]["A"].ticker, "NEW")
        self.assertEqual(result[split]["A"].ticker, "NEW")
        with self.assertRaisesRegex(ValueError, "Unverified identity"):
            verify_rows(rows, panel, identities, {})
        with self.assertRaisesRegex(ValueError, "no matching continuous"):
            verify_rows(rows[:1], panel, identities, changes)
        # Removing the change and its observation cannot hide the source rename.
        with self.assertRaisesRegex(ValueError, "Unverified identity"):
            verify_rows(rows, {(SNAPSHOT, "A"): ("A", 100, 100)}, identities, {})

    def test_disconnected_identity(self):
        day = "2024-03-01"
        identities = {"A": ("A", "idA")}
        changes = {(day, "A"): ("OTHER", "idOTHER")}
        panel = {(SNAPSHOT, "A"): ("A", 100, 100), (day, "A"): ("OTHER", 100, 100)}
        unrelated = self.row(day, "OTHER", "idOTHER")
        with self.assertRaisesRegex(ValueError, "Conflicting identity change"):
            verify_rows([self.row(), self.row(day), unrelated], panel, identities, changes)
        with self.assertRaisesRegex(ValueError, "no matching continuous"):
            verify_rows([self.row(), unrelated], panel, identities, changes)

        # An old ticker and a fresh ISIN cannot be attached to a renamed stock.
        rename = "2024-02-29"
        changes[(rename, "A")] = ("NEW", "idA")
        changes[(day, "A")] = ("A", "idOTHER")
        panel[(rename, "A")] = ("NEW", 100, 100)
        panel[(day, "A")] = ("A", 100, 100)
        with self.assertRaisesRegex(ValueError, "Disconnected source identity"):
            verify_rows([self.row(), self.row(rename, "NEW", "idA"),
                         self.row(day, "A", "idOTHER")], panel, identities, changes)

    def test_missing_panel_row_and_genuine_trading_gap(self):
        identities = {"A": ("A", "idA")}
        dates = [(date.fromisoformat(SNAPSHOT) + timedelta(days=i)).isoformat() for i in range(21)]
        missing = dates[-2]
        rows = []
        panel = {}
        for day in dates:
            # Another security establishes the exchange session even when A did not trade.
            rows.append(self.row(day, "OTHER", "idOTHER"))
            if day != missing:
                rows.append(self.row(day))
                panel[(day, "A")] = ("A", 100, 100)
        sessions = verify_rows(rows, panel, identities, {})
        self.assertEqual(list(sessions), dates)
        self.assertEqual(sessions[missing], {})
        comparison = list(decompose({"A": "one"}, sessions.items()))[-1][0]
        self.assertEqual(comparison.exclusion, "missing close")
        # An identical panel is incomplete if the source carries the missing trade.
        complete_source = sorted(rows + [self.row(missing)])
        with self.assertRaisesRegex(ValueError, "Missing panel row"):
            verify_rows(complete_source, panel, identities, {})

    def test_duplicate_mismatch_and_unmatched(self):
        identities = {"A": ("A", "idA")}
        panel = {(SNAPSHOT, "A"): ("A", 100, 100)}
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            verify_rows([self.row(), self.row()], panel, identities, {})
        with self.assertRaisesRegex(ValueError, "price mismatch"):
            verify_rows([self.row(close=101)], panel, identities, {})
        with self.assertRaisesRegex(ValueError, "Panel identity mismatch"):
            verify_rows([self.row()], {(SNAPSHOT, "A"): ("OTHER", 100, 100)}, identities, {})
        with self.assertRaisesRegex(ValueError, "Unmatched panel row"):
            verify_rows([self.row()], {**panel, ("2024-03-01", "A"): ("A", 100, 100)},
                        identities, {})

    def test_duplicate_panel_keys(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "panel.csv.gz"
            for stock, ticker in [("A", "NEW"), ("B", "A")]:
                with self.subTest(stock=stock, ticker=ticker):
                    with gzip.open(path, "wt") as file:
                        file.write("date,stock,ticker,adj_open,adj_close\n"
                                   f"{SNAPSHOT},A,A,100,100\n"
                                   f"{SNAPSHOT},{stock},{ticker},100,100\n")
                    with self.assertRaisesRegex(ValueError, "Duplicate panel key"):
                        read_panel(path)


class ReportTests(unittest.TestCase):
    def sample(self):
        # The selected example is excluded during warm-up and no peers qualify.
        return {"INFY": "IT"}, {"2025-01-01": {}}

    def seed_outputs(self, folder):
        old = {"comparisons.csv": b"old comparisons", "summary.txt": b"old summary"}
        for name, content in old.items():
            (folder / name).write_bytes(content)
        return old

    def assert_outputs(self, folder, expected):
        files = {file.name: file.read_bytes() for file in folder.iterdir() if file.name != ".writer"}
        self.assertEqual(files, expected)

    def test_excluded_example_and_zero_coverage(self):
        with TemporaryDirectory() as directory:
            output = Path(directory)
            with patch.object(historical, "load", return_value=self.sample()), redirect_stdout(io.StringIO()):
                historical.run(output)
            summary = (output / "summary.txt").read_text(encoding="utf-8")
            self.assertIn("Full comparisons on 0 dates; daily range unavailable", summary)
            self.assertIn("First scaled residual: unavailable", summary)
            self.assertIn("Median turnover unavailable", summary)
            self.assertIn("Eligibility: calendar warmup", summary)
            self.assertIn("2025-01-01,INFY,", (output / "comparisons.csv").read_text())

    def test_failed_report_build_preserves_prior_outputs(self):
        with TemporaryDirectory() as directory:
            output = Path(directory)
            previous = self.seed_outputs(output)
            with patch.object(historical, "load", return_value=self.sample()), \
                    patch.object(historical, "describe", side_effect=RuntimeError("format failed")):
                with self.assertRaisesRegex(RuntimeError, "format failed"):
                    historical.run(output)
            self.assert_outputs(output, previous)

    def test_failed_second_replacement_rolls_back_first(self):
        original_replace = Path.replace

        def fail_summary(path, target):
            if path.name == "summary.txt":
                raise OSError("replace failed")
            return original_replace(path, target)

        for has_previous in (True, False):
            with self.subTest(has_previous=has_previous), TemporaryDirectory() as directory:
                output = Path(directory)
                previous = self.seed_outputs(output) if has_previous else {}
                with patch.object(historical, "load", return_value=self.sample()), \
                        patch.object(Path, "replace", fail_summary):
                    with self.assertRaisesRegex(OSError, "replace failed"):
                        historical.run(output)
                self.assert_outputs(output, previous)

    def test_concurrent_publisher_preserves_outputs(self):
        with TemporaryDirectory() as directory:
            output = Path(directory)
            previous = self.seed_outputs(output)
            with historical.publication_lock(output), patch.object(historical, "load", return_value=self.sample()):
                with self.assertRaisesRegex(RuntimeError, "publication is in progress"):
                    historical.run(output)
            self.assert_outputs(output, previous)

    def test_failed_rollback_retains_a_complete_backup_for_retry(self):
        original_replace = Path.replace

        def fail_twice(path, target):
            if path.name in ("summary.txt", "comparisons.csv.previous"):
                raise OSError("I/O failure")
            return original_replace(path, target)

        with TemporaryDirectory() as directory, patch.object(historical, "load", return_value=self.sample()):
            output = Path(directory)
            previous = self.seed_outputs(output)
            with patch.object(Path, "replace", fail_twice), self.assertRaises(OSError):
                historical.run(output)
            self.assert_outputs(output / ".previous-reports", previous)
            with redirect_stdout(io.StringIO()):
                historical.run(output)
            self.assertFalse((output / ".previous-reports").exists())
            self.assertIn("calendar warmup", (output / "summary.txt").read_text(encoding="utf-8"))

    def test_process_exit_mid_publication_releases_lock_and_recovers_pair(self):
        # Exit in a separate process so neither exception handlers nor cleanup run.
        script = """
import os, sys
from pathlib import Path
import historical
output, stage = map(Path, sys.argv[1:])
replace = Path.replace
def interrupt(path, target):
    replace(path, target)
    if target == output / 'comparisons.csv':
        os._exit(19)
Path.replace = interrupt
historical.publish_reports(stage, output)
"""
        with TemporaryDirectory() as directory, TemporaryDirectory() as stage:
            output = Path(directory)
            previous = self.seed_outputs(output)
            for name in previous:
                (Path(stage) / name).write_text("interrupted")
            child = subprocess.run([sys.executable, "-B", "-c", script, directory, stage],
                                   cwd=historical.HERE, timeout=10)
            self.assertEqual(child.returncode, 19)
            self.assertEqual((output / "comparisons.csv").read_text(), "interrupted")
            # Force a failure in the next attempt after recovery. Both files should
            # return to the last complete run, even after another rollback.
            original_replace = Path.replace

            def fail_new_csv(path, target):
                if path.name == "comparisons.csv":
                    raise OSError("retry failed")
                return original_replace(path, target)

            with patch.object(historical, "load", return_value=self.sample()), \
                    patch.object(Path, "replace", fail_new_csv), self.assertRaisesRegex(OSError, "retry failed"):
                historical.run(output)
            self.assert_outputs(output, previous)


if __name__ == "__main__":
    unittest.main()

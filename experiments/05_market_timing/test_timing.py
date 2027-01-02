"""Synthetic acceptance tests; no market files needed."""

from dataclasses import asdict, replace
from decimal import Decimal as D
from importlib import import_module
from itertools import combinations, product
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

# P3 also uses run.py. Keep the test module bound to its own experiment.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    run = import_module("05_market_timing.run")
finally:
    sys.path.pop(0)
ev = run.ev
Stock, decide = run.Stock, run.decide


def stocks(sign):
    return tuple(Stock(chr(65 + i), "sector", sign * value)
                 for i, value in enumerate((-.06, -.02, -.01, .01, .02, .06 + .01)))


def decision(index, active, day=None):
    return decide(day or f"2025-01-{index + 1:02}", index,
                  stocks(-1 if active else 1))


def account(d, bp=0, case="base", claim_bp=0, filled=True):
    profit = D(str(bp)) * ev.CAPITAL / 10000
    claim = D(str(claim_bp)) * ev.CAPITAL / 10000
    fills = int(filled and d.opportunity)
    return ev.Account(d.date, case, d.pick_count, fills, d.pick_count-fills,
                      int(bool(claim)), bool(claim), profit, profit, D(0), D(0),
                      ev.CAPITAL if fills else D(0), ev.CAPITAL+profit-claim, claim,
                      float(profit/ev.CAPITAL), float(profit/ev.CAPITAL), float((profit-claim)/ev.CAPITAL))


def row(d, bp=0, high=None, claim=0):
    return ev.Row(d, account(d, bp, claim_bp=claim), account(d, bp if high is None else high, "high"))


def joined(decisions, values):
    accounts = [account(d, value, case) for d, value in zip(decisions, values) for case in ("base", "high")]
    return ev.join(decisions, accounts)


class SignalTests(unittest.TestCase):
    def test_zero_and_threshold(self):
        values = [-.06, -.02, -.01, .01, .02, .06]
        for last, expected in ((.05, True), (.06, False), (.07, False)):
            values[-1] = last
            selected = decide("2025-01-01", 0, [Stock(str(i), "S", v) for i, v in enumerate(values)])
            self.assertEqual(selected.active, expected)
            self.assertEqual(selected.picks, ("0",))
            if last == .06:
                self.assertEqual(selected.mean_raw, 0.0)

    def test_equal_stock_votes_and_ties(self):
        group = [Stock(f"A{i}", "S", -.1) for i in range(6)]
        group += [Stock(f"B{i}", "T", .08) for i in range(10)]
        d = decide("2025-01-01", 0, group)
        self.assertAlmostEqual(d.mean_raw, .0125)
        self.assertEqual(d.picks, ("A0", "B0", "B1"))
        self.assertFalse(d.active)
        self.assertEqual(d, decide(d.date, d.index, reversed(group)))

    def test_empty_and_missed(self):
        d = decide("2025-01-01", 0, ())
        self.assertIsNone(d.mean_raw)
        self.assertFalse(d.active or d.opportunity)
        empty = ev.join((d,), (account(d), account(d, case="high")))
        self.assertEqual(ev.paired_means(empty).pooled_random, 0.0)
        self.assertIsNone(ev.risk_summary((), "G")["mean"])
        d = decision(0, True)
        rows = ev.join((d,), (account(d, filled=False), account(d, case="high", filled=False)))
        self.assertTrue(rows[0].decision.active)
        self.assertEqual(rows[0].base.filled, 0)
        self.assertEqual(ev.group_probabilities(rows)[rows[0].group], 1.0)

    def test_empty_date_in_mixed_group(self):
        empty = decide("2025-01-06", 5, ())
        rows = (row(decision(0, True), 5), row(empty), row(decision(10, False), -3))
        records = list(run.date_records(rows))
        self.assertEqual([item["random_probability"] for item in records], [.5, 0, .5])
        self.assertEqual(sum(item["random_probability"] for item in records), 1)
        self.assertEqual(records[1]["base_M"], 0)
        self.assertAlmostEqual(ev.paired_means(rows).returns["M"], .0001 / 3)

    def test_bad_inputs(self):
        good = stocks(-1)
        for bad in (good + (good[0],), good[:5], (*good[:-1], Stock("Z", "sector", float("nan"))),
                    (*good[:-1], Stock(None, "sector", .05)), (*good[:-1], Stock("Z", "sector", None)),
                    (*good[:-1], Stock("Z", "", .1)), (*good[:-1], Stock("Z", "sector", float("inf")))):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                decide("2025-01-01", 0, bad)
        with self.assertRaises(ValueError):
            decide("2025-02-30", 0, good)

    def test_causality(self):
        first = decision(0, True)
        decisions = (first, decision(1, False))
        original = joined(decisions, (1, 2))
        changed = joined((*decisions, decision(2, True)), (1, -999, 777))
        self.assertEqual(original[0].decision, changed[0].decision)
        self.assertEqual(original[0].decision, decide(first.date, first.index, reversed(stocks(-1))))


class StatisticsTests(unittest.TestCase):
    def test_grouped_random_expected(self):
        # Two offset groups on the original calendar.
        rows = [row(decision(i, active, f"2025-01-{i+1:02}"), bp)
                for i, active, bp in [(0, True, 5), (5, False, -2), (10, True, 3),
                                      (1, True, 2), (6, False, -4)]]
        means = ev.paired_means(rows)
        for key, expected in {"G": 2, "A": .8, "M": .6, "C": 0}.items():
            self.assertAlmostEqual(means.returns[key] * 10000, expected)
        for key, expected in zip(ev.COMPARISONS, (2, 1.2, 1.4)):
            self.assertAlmostEqual(means.differences[key] * 10000, expected)
        self.assertAlmostEqual(means.pooled_random * 10000, .48)
        schedules = [sum(a+b)/5 for a, b in product(combinations([5, -2, 3], 2), combinations([2, -4], 1))]
        self.assertEqual(len(schedules), 6)
        self.assertAlmostEqual(ev.average(schedules), means.returns["M"] * 10000)

    def test_adverse_and_high_cost(self):
        self.assertAlmostEqual(ev.adverse_difference(1, .4, .003, .001), .0012)
        self.assertAlmostEqual(ev.adverse_difference(0, .4, .003, .001), -.0012)
        self.assertEqual(ev.adverse_difference(1, 1, .003, .001), 0)
        rows = [row(decision(0, True), 30, high=-20, claim=10),
                row(decision(5, False), 30, high=40, claim=10)]
        self.assertAlmostEqual(ev.paired_means(rows, "high").returns["G"], -.001)
        adverse = ev.paired_means(rows, "adverse").differences
        self.assertAlmostEqual(adverse["G-C"], .001)
        self.assertAlmostEqual(adverse["G-M"], -.00025)
        self.assertAlmostEqual(adverse["G-A"], -.0015)
        self.assertAlmostEqual(ev.risk_summary(rows, "G")["downside"], .001)

    def test_blocks_and_percentile(self):
        self.assertEqual(ev.block_indices(7, 3, (6, 2, 5)), (6, 0, 1, 2, 3, 4, 5))
        self.assertEqual(ev.block_indices(7, 3, (0, 0, 0)), (0, 1, 2, 0, 1, 2, 0))
        self.assertAlmostEqual(ev.percentile([0, 4, 8, 12], .25), 3)
        for n, length, starts in ((0, 1, ()), (7, 3, (7, 2, 5)), (7, 0, ()), (7, 3, (0,))):
            with self.assertRaises(ValueError):
                ev.block_indices(n, length, starts)

    def test_probabilities_recomputed_with_multiplicities(self):
        a, b, c = row(decision(0, True), 10), row(decision(5, False), -10), row(decision(1, True), 20)
        for subset, expected in (((a, b, c), 20/3), ((a, a, b), 20/9), ((b, b, b), 0)):
            self.assertAlmostEqual(ev.paired_means(subset).returns["M"] * 10000, expected)
        rows = (a, b, c)
        self.assertEqual(ev.intervals(rows, 2, 50), ev.intervals(rows, 2, 50))
        constant = tuple(row(decision(i, True), 3) for i in range(7))
        limits = ev.intervals(constant, 3, 50)
        self.assertAlmostEqual(limits["G-C"][0], .0003)
        self.assertAlmostEqual(limits["G-C"][1], .0003)
        self.assertEqual(limits["G-A"], (0, 0))
        self.assertEqual(limits["G-M"], (0, 0))

    def test_risk(self):
        rows = tuple(row(decision(i, i % 2 == 0), i-10) for i in range(21))
        risk = ev.risk_summary(rows, "A")
        self.assertAlmostEqual(risk["worst"], -.001)
        self.assertAlmostEqual(risk["tail"], -.00095)
        self.assertEqual(risk["worst_date"], "2025-01-01")
        self.assertEqual(risk["filled"], 21)
        self.assertEqual(ev.risk_summary(rows, "G")["filled"], 11)
        with self.assertRaises(ValueError):
            ev.risk_summary(rows, "G", "bsae")
        with self.assertRaises(ValueError):
            ev.risk_summary((), "unknown")

    def test_one_pass_inputs_preserve_observations(self):
        rows = (row(decision(0, False), -1), row(decision(1, True), 2))
        self.assertTrue(ev.variation(iter(rows)))
        self.assertEqual(ev.omissions(iter(rows)), ev.omissions(rows))
        self.assertEqual(ev.offsets(iter(rows)), ev.offsets(rows))
        self.assertEqual(ev.paired_means(iter(rows)), ev.paired_means(rows))
        self.assertEqual(ev.risk_summary(iter(rows), "G"), ev.risk_summary(rows, "G"))
        with self.assertRaises(ValueError):
            ev.join(iter(()), ())

    def test_episodes_and_overlap(self):
        rows = tuple(row(decision(i, i in (0, 6, 7, 8, 10, 18, 19)), i) for i in range(20))
        self.assertEqual(ev.episodes(rows), ((0,), (6, 7, 8), (10,), (18, 19)))
        results = ev.omissions(rows)
        self.assertEqual(results[0].omitted_dates, ("2025-01-01",))
        self.assertEqual(results[1].omitted_dates, tuple(d.decision.date for d in rows[:5]))
        self.assertEqual(results[2].omitted_dates, tuple(d.decision.date for d in rows[6:9]))
        self.assertEqual(results[3].omitted_dates, tuple(d.decision.date for d in rows[2:13]))
        self.assertEqual(results[5].omitted_dates, tuple(d.decision.date for d in rows[6:15]))
        self.assertEqual(results[7].omitted_dates, tuple(d.decision.date for d in rows[14:]))
        remaining = tuple(d for d in rows if d.decision.date not in results[3].omitted_dates)
        self.assertTrue(all(d.decision.index % 5 == slot for slot, ds in ev.offsets(remaining).items() for d in ds))
        self.assertEqual(ev.paired_means(remaining), results[3].means)

    def test_weekend_year_boundary_and_no_variation(self):
        dates = ("2024-12-27", "2024-12-30", "2024-12-31", "2025-01-01", "2025-01-02")
        rows = tuple(row(decision(i, i in (1, 2, 3), day), 1) for i, day in enumerate(dates))
        self.assertEqual(ev.episodes(rows), ((1, 2, 3),))
        simple, overlap = ev.omissions(rows)
        self.assertFalse(simple.varies)
        self.assertFalse(overlap.varies)
        self.assertIsNone(overlap.means)


class AccountingTests(unittest.TestCase):
    def test_join_and_account_failures(self):
        d = decision(0, True)
        a, b = account(d, 30), account(d, 10, "high")
        ev.join((d,), (a, b))
        for accounts in ((a,), (a, b, a), (a, b, replace(a, date="2025-01-02")),
                         (replace(a, filled=-1), b), (replace(a, target_count=5), b),
                         (replace(a, net=float("nan")), b), (replace(a, claim_value=D("-1")), b),
                         (replace(a, cash=a.cash + 1), b), (replace(a, gross_profit=D("NaN")), b),
                         (replace(a, unresolved=2), b), (replace(a, provisional=True), b),
                         (replace(a, entry_cost=D(3)), b), (replace(a, downside_net=0), b)):
            with self.subTest(accounts=accounts), self.assertRaises(ValueError):
                ev.join((d,), accounts)
        with self.assertRaises(ValueError):
            ev.join((replace(d, index=1),), (a, b))
        with self.assertRaises(ValueError):
            ev.join((d, d), (a, b))
        no_trade = account(d, filled=False)
        with self.assertRaises(ValueError):
            ev.join((d,), (replace(no_trade, committed=D(100)), b))

    def test_reject_impossible_cash_flows(self):
        d = decision(0, True)
        for bad in (replace(account(d, 2), committed=D(0)),
                    replace(account(d, -999), committed=D(100)),
                    account(d, 30, claim_bp=10),
                    replace(account(d, filled=False), net=1e-13)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                bad.verify(d)
        # An unresolved position has its full marked value in the claim.
        account(d, -10, claim_bp=9990).verify(d)

    def test_verdict_branches(self):
        yes = {key: .001 for key in ev.COMPARISONS}
        no = dict.fromkeys(ev.COMPARISONS, 0.0)
        ci = {key: (.0001, .002) for key in ev.COMPARISONS}
        omission = ev.Omission("episode", ("d",), ("d",), 10, 5, True, ev.Means({}, yes, 0), 0)
        overlap = replace(omission, method="overlap")
        def verdict(base=yes, high=yes, adverse=yes, bounds=ci, offsets=None, removed=None, passed=True):
            return ev.numerical_criteria(base, high, adverse, bounds, [yes]*5 if offsets is None else offsets,
                                        (omission, overlap) if removed is None else removed, checks_passed=passed)[0]
        self.assertEqual(verdict(passed=False), "Blocked")
        self.assertEqual(verdict(offsets=[yes]*4+[None]), "Inconclusive")
        self.assertEqual(verdict(removed=(replace(omission, varies=False), overlap)), "Inconclusive")
        self.assertEqual(verdict(base=no), "No support")
        self.assertEqual(verdict(base=yes | {"G-A": 1e-12}), "No support")
        self.assertEqual(verdict(high=no), "Inconclusive")
        self.assertEqual(verdict(adverse=no), "Inconclusive")
        self.assertEqual(verdict(bounds=ci | {"G-M": (0, .002)}), "Inconclusive")
        self.assertEqual(verdict(offsets=[yes]*3+[no]*2), "Inconclusive")
        failed = replace(omission, means=ev.Means({}, no, 0))
        self.assertEqual(verdict(removed=iter((failed, overlap))), "Inconclusive")
        for incomplete in ((), (omission,), (overlap,), (omission, overlap, overlap),
                           (omission, replace(overlap, episode_dates=("other",)))):
            with self.subTest(incomplete=incomplete), self.assertRaises(ValueError):
                verdict(removed=incomplete)
        self.assertEqual(verdict(offsets=[yes]*4+[no]), "Worth forward validation")
        with self.assertRaises(ValueError):
            verdict(base=yes | {"G-C": float("nan")})
        self.assertEqual(ev.EVIDENCE, "Development only")


class RunnerTests(unittest.TestCase):
    def test_reconcile_saved_ranks_and_weights(self):
        rows = [dict(stock=s.stock, sector=s.sector, raw=str(s.raw), n="6", k="1", K="1",
                     rank_R=str(i), weight_R=str(int(i == 1)))
                for i, s in enumerate(stocks(1), 1)]
        self.assertEqual(run.checked_decision("2025-01-01", 0, reversed(rows)), decision(0, False))
        for key, value in (("n", "7"), ("k", "2"), ("K", "2"), ("rank_R", "2"), ("weight_R", "0")):
            with self.subTest(field=key), self.assertRaisesRegex(ValueError, "mismatch"):
                run.checked_decision("2025-01-01", 0, [rows[0] | {key: value}, *rows[1:]])

    def test_parsed_capital_and_turnover(self):
        saved = account(decision(0, True), 0)
        fields = {key: str(value) for key, value in asdict(saved).items()}
        fields.update(raw_cost="10000000", traded_value="20000000", turnover="2",
                      factor_changes="0", stale_marks="0")
        self.assertEqual(run.parse_account(fields), saved)
        for key, value in (("raw_cost", "1"), ("committed", "1"), ("turnover", "0.2"),
                           ("stale_marks", "6"), ("factor_changes", "2"), ("traded_value", "1"),
                           ("provisional", "maybe"), ("filled", "0.5"), ("entry_cost", "bad")):
            with self.subTest(field=key), self.assertRaises(ValueError):
                run.parse_account(fields | {key: value})

    def test_risk_groups_include_cash_and_preserve_offsets(self):
        rows = (row(decision(0, False, "2024-12-31"), -50, -60),
                row(decision(1, True), 10, 8), row(decision(5, True), -15, -20))
        reports = {(r["grouping"], r["group"], r["case"], r["policy"], r["sample"]): r
                   for r in run.group_risk_records(rows)}
        no_entries = reports["year", "2024", "base", "G", "G active"]
        self.assertIsNone(no_entries["tail"])
        self.assertEqual(no_entries["dates"], 0)
        group = reports["offset", 0, "high", "G", "calendar"]
        self.assertEqual(group["participation"], .5)
        self.assertEqual(group["filled"], 1)
        self.assertAlmostEqual(group["mean"], -.001)
        self.assertEqual(group["tail"], -.002)
        self.assertEqual(reports["offset", 0, "high", "A", "calendar"]["worst"], -.006)
        self.assertEqual(reports["year", "2025", "base", "A", "G active"]["dates"], 2)

    def test_input_rejection_and_prior_report(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "p3"
            source.mkdir()
            output = root / "p4"
            output.mkdir()
            old = output / "summary.txt"
            old.write_text("last successful report")
            (source / "summary.txt").write_text("Detail record: ../../outside/manifest.json\n")
            with self.assertRaisesRegex(ValueError, "pointer"):
                run.run(source, output)
            self.assertEqual(old.read_text(), "last successful report")

    def test_atomic_publication_and_corrupt_existing_details(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            first = run.publish(root, {"example.csv": b"hello"}, "Development only\n", {"evidence": ev.EVIDENCE})
            self.assertEqual(first, run.publish(root, {"example.csv": b"hello"}, "Development only\n", {"evidence": ev.EVIDENCE}))
            detail = next((root / "runs").iterdir())
            (detail / "example.csv").write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "damaged"):
                run.publish(root, {"example.csv": b"hello"}, "Development only\n", {"evidence": ev.EVIDENCE})
            self.assertEqual((root / "summary.txt").read_text(), first)

    def test_file_hash_gate(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            decisions, accounts = b"first", b"second"
            pins = {"decisions.csv": run.digest(decisions), "date_accounts.csv": run.digest(accounts)}
            run.publish(root, {"decisions.csv": decisions, "date_accounts.csv": accounts},
                        "P3 fixture\n", run.SETTINGS)
            detail = next((root / "runs").iterdir())
            metadata = detail / "manifest.json"
            manifest = json.loads(metadata.read_bytes())
            with patch.object(run, "PINNED", pins):
                self.assertEqual(run.read_inputs(root)[0]["decisions.csv"], decisions)
                metadata.write_text(json.dumps(manifest | {"seed": 42}))
                with self.assertRaisesRegex(ValueError, "identity"):
                    run.read_inputs(root)
                metadata.write_text(json.dumps(manifest))
                (detail / "date_accounts.csv").write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "hash mismatch"):
                    run.read_inputs(root)


if __name__ == "__main__":
    unittest.main()

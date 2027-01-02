"""Acceptance cases for the locked P3 protocol."""

import json
import math
import sys
import unittest
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal as D, localcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

import execution as ex
import run as runner
import selection as sel
from decomposition import Comparison, Observation, decompose

study = runner.study

DATES = ("2024-09-25", "2024-09-26", "2024-09-27", "2024-09-30", "2024-10-01")
T = D("100000000")


def quote(opening="1000", closing="1020", factor="1", ticker="A", series="EQ"):
    return ex.Quote(ticker, series, D(opening), D(factor), D(closing))


def scores(stock, sector="one", raw=0, z=0, peer=0):
    return sel.Scores(stock, sector, T, raw, z, peer)


def ticket(quotes=None, budget="100000", turnover=T, high=False):
    return ex.execute("A", D(budget), turnover, DATES,
                      quotes if quotes is not None else [quote()] * 5, high)


class SelectionTests(unittest.TestCase):
    def test_exact_history(self):
        h = [{"A": 999.0} for _ in range(130)]
        for j in range(1, 27):
            h[-5*j] = {"A": .01 if j % 2 else -.01}
        expected = -2 / math.sqrt(26/25)
        self.assertAlmostEqual(sel.scaled_raw("A", -.02, h), expected)
        self.assertIsNone(sel.scaled_raw("A", None, h))
        self.assertIsNone(sel.scaled_raw("A", -.02, h[1:]))
        h[-130] = {}
        self.assertIsNone(sel.scaled_raw("A", -.02, h))
        self.assertIsNone(sel.scaled_raw("A", -.02, [{"A": .01}] * 130))

    def test_rank_controls_and_ties(self):
        rows = [scores(stock, raw=r, z=z, peer=p)
                for stock, r, z, p in zip("ABCDEF", [-6,-5,-4,1,2,3],
                                         [-1,-5,-1,1,2,3], [-1,-1,-6,1,2,3])]
        result = sel.rank("2024-09-24", rows)
        for portfolio, stock in zip(sel.RANKED, "ABC"):
            self.assertEqual([t.scores.stock for t in result.targets if t.weight(portfolio)], [stock])
        self.assertEqual(result, sel.rank(result.date, reversed(rows)))
        tied = sel.rank(result.date, [scores(stock) for stock in "FEDCBA"])
        self.assertEqual([t.scores.stock for t in tied.targets if t.weight("P")], ["A"])

    def test_weights_and_empty_sector(self):
        result = sel.rank("2024-09-24",
                          [scores(f"{g}{i:02}", str(g)) for g in (5,6,11) for i in range(g)])
        self.assertEqual(result.K, 3)
        self.assertEqual(len(result.targets), 17)
        self.assertEqual(sum(t.weight("R") != 0 for t in result.targets), 3)
        for t in result.targets:
            self.assertEqual(t.weight("D"), D(1)/18 if t.n == 6 else D(2)/33)
        empty = sel.rank(result.date, [scores("A")])
        self.assertEqual(empty.K, 0)
        accounts = study.paired(empty, DATES, [{}]*5)
        self.assertTrue(all(a.net == 0 and a.cash == study.CAPITAL for a in accounts.values()))

    def test_matched_expectation(self):
        weights = [t.weight(sel.MATCHED) for t in sel.rank(
            "2024-09-24", [scores(s) for s in "ABCDEF"]).targets]
        self.assertAlmostEqual(float(sum(w*p for w,p in zip(weights, (60,0,0,0,0,0)))), 10)

    def test_prefix_stable_on_changed_future_prices(self):
        sectors = {stock: "s" for stock in "ABCDEF"}
        sessions = []
        for i in range(166):
            day = (date(2024,3,1)+timedelta(days=i)).isoformat()
            rows = {stock: Observation(stock, "EQ", 100 + (j+1)*(i%13) + i*.01, 1.1e8)
                    for j, stock in enumerate(sectors)}
            sessions.append((day, rows))
        def calculate(source):
            return list(sel.decisions((rows[0].date, rows) for rows in decompose(sectors, source)))
        old = calculate(sessions)
        self.assertTrue(any(d.K for d in old))
        edited = sessions[:-1] + [(sessions[-1][0],
                                  {s: replace(o, close=o.close*2) for s,o in sessions[-1][1].items()})]
        self.assertEqual(old[:-1], calculate(edited)[:-1])
        extended = sessions + [("2024-09-01", sessions[-1][1])]
        self.assertEqual(old, calculate(extended)[:-1])

    def test_bad_inputs_and_empty_reporting_date(self):
        row = Comparison("2024-09-24", "A", "A", "one", observed_return=float("nan"))
        with self.assertRaisesRegex(ValueError, "Non-finite"):
            list(sel.decisions([(row.date, [row])]))
        valid = replace(row, observed_return=0.1)
        with self.assertRaisesRegex(ValueError, "comparison key"):
            list(sel.decisions([(valid.date, [valid, valid])]))
        with self.assertRaisesRegex(ValueError, "strictly"):
            list(sel.decisions([(row.date, []), (row.date, [])]))
        self.assertEqual(list(sel.decisions([(row.date, [])]))[0].targets, ())


class ExecutionTests(unittest.TestCase):
    def test_worked_trade(self):
        base = ticket()
        self.assertEqual(base.shares, 99)
        self.assertEqual(base.buy_value, D("99049.50"))
        self.assertEqual(base.buy_fee, D("117.904166622"))
        self.assertEqual(base.unused, D("832.595833378"))
        self.assertEqual(base.sell_value, D("100929.51"))
        self.assertEqual(base.sell_fee, D("104.70487925106"))
        self.assertEqual(base.sale, D("100809.46512074894"))
        self.assertEqual(base.gross, D("1980"))
        self.assertEqual(base.costs, D("337.93904587306"))
        self.assertEqual(base.net, D("1642.06095412694"))
        self.assertEqual(ticket(high=True).net, D("1542.06441013388"))

    def test_boundaries(self):
        self.assertEqual(ex.fee_rate("2024-09-30", True), D("0.001190356"))
        self.assertEqual(ex.fee_rate("2024-09-30", False), D("0.001040356"))
        self.assertEqual(ex.fee_rate("2024-10-01", True), D("0.001187406"))
        self.assertEqual(ex.fee_rate("2024-10-01", False), D("0.001037406"))
        with self.assertRaises(ValueError):
            ex.fee_rate("2026-01-01", True)
        self.assertEqual(ticket(budget="100000").slippage, D("0.0005"))
        self.assertEqual(ticket(budget="100000.01").slippage, D("0.0010"))
        self.assertEqual(ticket(budget="300000").budget, D("250000"))
        self.assertEqual(ticket(budget="10").status, "unaffordable")

    def test_entry_conditions(self):
        for q, reason in [(None, "missing entry"), (quote(series="BE"), "entry series")]:
            t = ticket([q]+[quote()]*4)
            self.assertEqual(t.status, reason)
            self.assertEqual((t.shares, t.net, t.costs, t.purchase), (0,0,0,0))
        with self.assertRaises(ValueError):
            quote(opening="0")
        with self.assertRaises(ValueError):
            quote(factor="NaN")

    def test_marks_and_suspended_exit(self):
        t = ticket([quote(closing="1000"), None, quote(closing="1030"), None, None])
        self.assertEqual(t.status, "unresolved")
        self.assertEqual(t.stale, (False,True,False,True,True))
        self.assertEqual(t.marks, (D(99000),D(99000),D(101970),D(101970),D(101970)))
        self.assertEqual(t.claim, D(101970))
        self.assertEqual(t.sale, 0)
        self.assertEqual(t.debit_fee, 0)
        self.assertEqual(t.net, t.claim-t.purchase)
        account = study.Account(D(100000), ((t,D(1)),))
        account.verify()
        self.assertEqual(study.adverse_difference(account, account), 0)
        self.assertAlmostEqual(study.adverse_difference(account, study.Account(D(100000), ())),
                               -float(t.purchase / D(100000)))
        with self.assertRaisesRegex(ValueError, "reappeared"):
            study.ensure_no_resumption(account, [{"A": quote()}])

    def test_split_and_ticker_rename_and_series(self):
        t = ticket([quote(closing="500", factor=".5")] +
                   [quote(opening="500", closing="500", ticker="RENAMED", series="BE")]*4)
        self.assertEqual(t.shares, 99)
        self.assertEqual(t.gross, 0)
        self.assertTrue(t.factor_changed)
        self.assertEqual(t.status, "sold")
        self.assertEqual(t.debit_fee, ex.DEBIT_FEE)

    def test_calendar_slots(self):
        calendar = ("2024-12-27","2024-12-30","2024-12-31",
                    "2025-01-01","2025-01-02","2025-01-03")
        prices = {d: {} for d in calendar}
        dates, days = study.window(calendar, 0, prices)
        self.assertEqual(dates, calendar[1:])
        self.assertEqual(len(days), 5)
        with self.assertRaises(ValueError):
            study.window(calendar, 1, prices)

    def test_malformed_session_dates(self):
        for invalid in ("2024-02-31", "2024-9-30"):
            with self.assertRaises(ValueError):
                ex.fee_rate(invalid, False)
        bad_dates = (*DATES[:3], "2024-09-31", DATES[-1])
        with self.assertRaises(ValueError):
            ex.execute("A", D(100000), T, bad_dates, [quote()] * 5)


class StudyTests(unittest.TestCase):
    def test_whole_shares_at_exact_budget_boundary(self):
        # 15 names select 3 stocks. Rounding 1/3 before applying the capital
        # used to make the last affordable share disappear in the schedule.
        decision = sel.rank("2024-09-24", [scores(str(i)) for i in range(15)])
        days = [{str(i): quote(ticker=str(i)) for i in range(15)}] * 5
        exact = D(99) * D(1000) * D("1.0005") * D("1.001190356") + ex.DEBIT_FEE
        for precision in (28, 40):
            with self.subTest(precision=precision), localcontext(prec=precision):
                capital = exact * 3
                paired = study.paired(decision, DATES, days, capital=capital)
                scheduled = study.portfolio(decision, "P", capital, DATES, days, False)
                self.assertEqual(paired["P"], scheduled)
                self.assertEqual([t.shares for t, _ in scheduled.entries], [99] * 3)
                self.assertEqual(decision.targets[0].budget("D", exact * 15), exact)
                below = study.portfolio(decision, "P", capital - D(".01"), DATES, days, False)
                self.assertEqual([t.shares for t, _ in below.entries], [98] * 3)

    def test_schedule_rejects_invalid_timing_and_portfolios(self):
        calendar = ("2024-09-24", *DATES, "2024-10-03", "2024-10-04",
                    "2024-10-07", "2024-10-08", "2024-10-09", "2024-10-10")
        prices = {d: {"A": quote()} for d in calendar}
        rows = [(i, sel.rank(d, [scores(s) for s in "ABCDEF"])) for i, d in enumerate(calendar)]
        for invalid in ([(0, rows[2][1])], [rows[0], rows[1]], [rows[0], rows[6]],
                        [rows[0], rows[0]], [rows[5], rows[0]]):
            with self.subTest(days=[i for i, _ in invalid]), self.assertRaises(ValueError):
                study.schedule(invalid, calendar, prices, "P")
        with self.assertRaises(ValueError):
            study.window(calendar, -1, prices)
        with self.assertRaises(ValueError):
            study.paired(rows[1][1], DATES, [prices[d] for d in DATES])
        for name in ("p", "Matched"):
            with self.assertRaises(ValueError):
                study.schedule(rows[:1], calendar, prices, name)
        balances = study.schedule([rows[0], rows[5]], calendar, prices, "P")
        self.assertEqual([balance.date for balance in balances], list(calendar[1:11]))

    def test_invalid_statistics_cannot_pass_verdict(self):
        x = {key: .01 for key, _, _ in study.COMPARISONS}
        ci = {key: (.001, .02) for key in x}
        for invalid in (math.nan, math.inf, -math.inf):
            bad = {**x, "P-R": invalid}
            with self.assertRaises(ValueError):
                study.intervals({"P-R": [0.1, invalid]}, 1, draws=2)
            for args in [(bad, x, x, ci, [x]*5), (x, bad, x, ci, [x]*5),
                         (x, x, bad, ci, [x]*5), (x, x, x, ci, [x]*4 + [bad]),
                         (x, x, x, {**ci, "P-R": (invalid, .02)}, [x]*5)]:
                with self.assertRaises(ValueError):
                    study.verdict(*args)
        with self.assertRaises(ValueError):
            study.verdict(x, x, x, ci, [x]*4)
        with self.assertRaises(ValueError):
            study.verdict(x, x, x, {**ci, "P-R": (.1, .01)}, [x]*5)

    def test_bootstrap_and_percentile(self):
        self.assertEqual(study.circular_indices(5,3,[4,2]), [4,0,1,2,3])
        self.assertAlmostEqual(study.percentile([0,10,20], .25), 5)
        self.assertEqual(study.intervals({"zero":[0.0]*20}, 10)["zero"], (0,0))
        values = {"one":[float(i) for i in range(6)], "two":[float(i)*2 for i in range(6)]}
        a = study.intervals(values, 4, draws=50)
        self.assertEqual(a, study.intervals(values, 4, draws=50))
        self.assertEqual(tuple(2*x for x in a["one"]), a["two"])

    def test_verdicts(self):
        x = {key: .01 for key, _, _ in study.COMPARISONS}
        intervals = {key: (.001,.02) for key in x}
        offsets = [x]*5
        self.assertEqual(study.verdict(x,x,x,intervals,offsets)[0], "Worth independent validation")
        self.assertEqual(study.verdict(dict(x, **{"P-R":0}),x,x,intervals,offsets)[0], "No support")
        self.assertEqual(study.verdict(x,x,x,dict(intervals, **{"P-Z":(0,.02)}),offsets)[0], "Inconclusive")
        self.assertEqual(study.verdict(x,dict(x, **{"P-Cash":-1}),x,intervals,offsets)[0], "Inconclusive")
        self.assertEqual(study.verdict(x,x,x,intervals,[x]*3+[dict(x, **{"P-Z":0})]*2)[0], "Inconclusive")

    def test_drawdown(self):
        self.assertAlmostEqual(float(study.drawdown(list(map(D,[100,110,90,105])), D(100))), 2/11)

    def test_offsets_and_frozen_capital(self):
        calendar = tuple((date(2024,9,24)+timedelta(days=i)).isoformat() for i in range(16))
        rows = [(i, sel.rank(calendar[i], [scores(s, raw=j, z=j, peer=j)
                                          for j,s in enumerate("ABCDEF")])) for i in range(11)]
        self.assertEqual(sorted(i for offset in range(5) for i,_ in rows[offset::5]), list(range(11)))
        prices = {day: {"A":quote(closing="1000"), "B":quote(ticker="B")} for day in calendar}
        for day in calendar[5:]:
            del prices[day]["A"]
        # After A is suspended, B is the next cycle's pick.
        rows[5] = (5, sel.rank(calendar[5], [scores(s, raw=j, z=j, peer=j)
                                           for j,s in enumerate("BACDEF")]))
        captured = []
        balances = study.schedule([rows[0], rows[5]], calendar, prices, "P", capital=D(100000),
                                  record_ticket=lambda date,t: captured.append(t))
        self.assertEqual(len(captured),2)
        self.assertEqual(captured[1].target, balances[4].cash)
        self.assertGreater(balances[4].frozen, 0)
        self.assertEqual(balances[9].frozen, balances[4].frozen)
        self.assertLess(captured[1].target, D(100000))
        self.assertEqual(balances[4].downside_value, balances[4].cash)

    def test_equal_portfolios_and_cost_matching(self):
        decision = sel.rank("2024-09-24", [scores(s) for s in "ABCDEF"])
        days = [{s:quote(ticker=s) for s in "ABCDEF"} for _ in DATES]
        accounts = study.paired(decision, DATES, days)
        self.assertEqual(accounts["R"].net, accounts["P"].net)
        self.assertAlmostEqual(accounts["Matched"].net, accounts["P"].net)

    def test_provisional_returns_and_matched_claim_weight(self):
        decision = sel.rank("2024-09-24", [scores(s) for s in "ABCDEF"])
        days = [{s: quote(ticker=s) for s in "ABCDEF"} for _ in DATES]
        del days[-1]["A"]
        accounts = study.paired(decision, DATES, days, capital=D(100000))
        p, matched = accounts["P"], accounts["Matched"]
        self.assertTrue(study.account_row(p)["provisional"])
        self.assertTrue(study.account_row(matched)["provisional"])
        self.assertFalse(study.account_row(accounts["Cash"])["provisional"])
        self.assertAlmostEqual(float(matched.claims["A"]), float(p.claims["A"] / 6))
        expected = p.net - matched.net - float(5 * p.claims["A"] / 6 / p.budget)
        self.assertAlmostEqual(study.adverse_difference(p, matched), expected)


class RunnerTests(unittest.TestCase):
    def test_quote_source_must_still_match_after_p2_read(self):
        sessions = {DATES[0]: {"A": Observation("A", "EQ", 1020, 1e8)}}
        duckdb = MagicMock()
        cursor = duckdb.connect.return_value.__enter__.return_value.execute.return_value
        with TemporaryDirectory() as folder, patch.dict(sys.modules, {"duckdb": duckdb}):
            data = Path(folder)
            for name in ("nse_2024.parquet", "nse_2025.parquet"):
                (data / name).write_bytes(b"verified")
            pins = {path.name: runner.digest(path) for path in data.iterdir()}
            with patch.dict(runner.p2.HASHES, pins):
                cursor.fetchmany.side_effect = [[(DATES[0], "A", "EQ", 1000, 1, 1020)], []]
                self.assertEqual(runner.attach_prices(sessions, data)[DATES[0]]["A"].raw_open, 1000)
                (data / "nse_2024.parquet").write_bytes(b"modified")
                cursor.fetchmany.side_effect = [[(DATES[0], "A", "EQ", 2000, 1, 1020)], []]
                with self.assertRaisesRegex(ValueError, "source hash"):
                    runner.attach_prices(sessions, data)

    def test_published_hash_covers_pointer_and_failed_retry_preserves_report(self):
        with TemporaryDirectory() as folder:
            output = Path(folder)
            (output / "runs").mkdir()
            report = output / "summary.txt"
            def publish(body):
                with TemporaryDirectory(dir=output) as staging:
                    staged = Path(staging)
                    (staged / "details").mkdir()
                    (staged / "details" / "a.csv").write_bytes(b"id\n1\n")
                    return runner.publish(staged, output, body, {"protocol": 1})
            text = publish("complete\n")
            self.assertEqual(publish("complete\n"), text)
            path = output / text.split("Detail record: ")[1].strip()
            manifest = json.loads(path.read_text())
            self.assertEqual(manifest["summary_sha256"], runner.digest(report))
            self.assertEqual(manifest["files"]["a.csv"], runner.digest(path.parent / "a.csv"))
            with patch.object(Path, "replace", side_effect=OSError("failed publication")):
                with self.assertRaises(OSError):
                    publish("different\n")
            self.assertEqual(report.read_text(), text)
            self.assertTrue(path.is_file())
            self.assertEqual(publish("different\n"), report.read_text())


if __name__ == "__main__":
    unittest.main()

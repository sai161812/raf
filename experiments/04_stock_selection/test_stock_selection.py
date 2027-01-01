"""Acceptance cases for the locked P3 protocol."""

import math
import sys
import unittest
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal as D
from pathlib import Path
from statistics import mean
from types import SimpleNamespace

import execution as ex
import selection as sel
import study

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "03_return_decomposition"))
from decomposition import Comparison, Observation, decompose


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


class StudyTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()

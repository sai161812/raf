"""Source admission, point-in-time reconstruction and independent pricing tests."""

from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal as D
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from . import audit
from .pricing import account, historical_fee, price
from .reconstruct import Adjustment, Change, comparisons, known_on, p2, plans, rosters


def sample(n=156):
    days = [(date(2021, 1, 1) + timedelta(days=i)).isoformat() for i in range(n)]
    sectors = {s: "group" for s in "ABCDEFG"}
    changes = [Change(days[0], days[0], s, s, sector) for s, sector in sectors.items()]
    sessions = {day: {s: p2.Observation(s, "EQ", 100 + ((i + j) ** 2 % 31), 2e8)
                      for j, s in enumerate(sectors)} for i, day in enumerate(days)}
    return days, sessions, changes, {d: dict(sectors) for d in days}


class DatedInputs(unittest.TestCase):
    def test_exchange_cutoff(self):
        before = datetime.fromisoformat("2020-07-02T18:29:59+00:00")
        self.assertEqual(known_on(before), "2020-07-02")
        self.assertEqual(known_on(before + timedelta(seconds=1)), "2020-07-03")
        with self.assertRaises(ValueError):
            known_on(before.replace(tzinfo=None))

    def test_notice_date_is_specific_to_index(self):
        # Two-name excerpt only, with dummy sectors. NSE Indices notice of 2 July 2020.
        days = ["2020-07-01", "2020-07-09", "2020-07-30", "2020-07-31"]
        opening = Change(days[0], days[0], "VEDL", "v", "A")
        drop = Change(days[-1], "2020-07-02", "VEDL", "v", None)
        add = Change(days[-1], "2020-07-02", "SBICARD", "s", "B")
        records = [opening, drop, add]
        checks = {days[0]: {"VEDL": "A"}, days[1]: {"VEDL": "A"}, days[-1]: {"SBICARD": "B"}}
        actual = dict(rosters(days, records, checks))
        self.assertEqual(actual[days[2]], {"VEDL": "A"})
        wrong = [opening, replace(drop, effective=days[1]), replace(add, effective=days[1])]
        with self.assertRaisesRegex(ValueError, days[1]):
            list(rosters(days, wrong, checks))

    def test_delayed_sector_correction(self):
        days, _, changes, checks = sample(4)
        changes += [Change(days[1], days[2], "A", "A", "new")]
        for d in days[2:]:
            checks[d]["A"] = "new"
        actual = dict(rosters(days, changes[::-1], checks))
        self.assertEqual(actual[days[1]]["A"], "group")
        self.assertEqual(actual[days[2]]["A"], "new")

    def test_no_duplicate_primary_or_unconfirmed_change(self):
        days, _, changes, checks = sample(4)
        with self.assertRaisesRegex(ValueError, "primary"):
            list(rosters(days, changes + [replace(changes[0], stock="A2")], checks))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            list(rosters(days, changes + changes[:1], checks))
        with self.assertRaisesRegex(ValueError, "confirmation"):
            list(rosters(days, changes + [Change(days[2], days[2], "A", "A", None)], checks))

    def test_no_missing_calendar_or_decision_checkpoints(self):
        days, sessions, changes, checks = sample()
        with self.assertRaisesRegex(ValueError, "150"):
            list(plans(days[:-1], sessions, changes, checks, []))
        session = sessions.pop(days[51])
        with self.assertRaisesRegex(ValueError, "coverage"):
            list(plans(days, sessions, changes, checks, []))
        sessions[days[51]] = session
        del checks[days[150]]
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            list(plans(days, sessions, changes, checks, []))

    def test_reentry_cannot_borrow_nonmember_history(self):
        days, sessions, changes, checks = sample()
        plan, = plans(days, sessions, changes, checks, [])
        self.assertEqual(plan.decision.count, 7)
        self.assertEqual(plan.holding, tuple(days[151:]))
        changes += [Change(days[20], days[19], "A", "A", None),
                    Change(days[21], days[21], "A", "A", "group")]
        del checks[days[20]]["A"]
        revised, = plans(days, sessions, changes, checks, [])
        self.assertEqual(revised.decision.count, 6)
        self.assertNotIn("A", {t.scores.stock for t in revised.targets})

    def test_adjustments_are_dated_and_never_rewrite_earlier_scores(self):
        days, sessions, changes, checks = sample(25)
        for i, day in enumerate(days):
            sessions[day]["A"] = p2.Observation("A", "EQ", 100 if i < 21 else 50, 2e8)
        split = Adjustment(days[21], days[19], "A", "split", .5)
        correction = replace(split, known=days[22], multiplier=.4)
        stream = list(comparisons(days, sessions, changes, checks, [correction, split]))
        self.assertEqual([stream[i][1][0].observed_return for i in (20, 21, 22)], [0, 0, .25])
        with self.assertRaisesRegex(ValueError, "adjustment"):
            list(comparisons(days, sessions, changes, checks, [replace(split, multiplier=float("nan"))]))

    def test_future_quotes_do_not_change_a_decision(self):
        days, sessions, changes, checks = sample()
        first = tuple(plans(days, sessions, changes, checks, []))
        for d in days[151:]:
            sessions[d].clear()
        self.assertEqual(first, tuple(plans(days, sessions, changes, checks, [])))

    def test_damaged_or_absent_source_fails(self):
        with TemporaryDirectory() as folder:
            path = audit.Path(folder)
            with self.assertRaisesRegex(ValueError, "Missing"):
                audit.verify_sources(path)
            (path / "changes.csv").write_bytes(b"replacement")
            with self.assertRaisesRegex(ValueError, "Changed"):
                audit.verify_sources(path)


class Execution(unittest.TestCase):
    days = ("2023-03-29", "2023-03-31", "2023-04-03", "2023-04-05", "2023-04-06")

    @staticmethod
    def quote(close="1020", series="EQ"):
        return SimpleNamespace(raw_open=D("1000"), adjusted_open=D("1000"),
                               adjusted_close=D(close), series=series)

    def test_all_fee_boundaries(self):
        cases = [
            ("2020-07-01", "2020-12-31", "0.00118885118", "0.00103885118"),
            ("2021-01-01", "2021-03-31", "0.00119121118", "0.00104121118"),
            ("2021-04-01", "2022-07-17", "0.00119171118", "0.00104171118"),
            ("2022-07-18", "2023-03-31", "0.00119189118", "0.00104189118"),
            ("2023-04-01", "2023-12-31", "0.00119071000", "0.00104071000"),
        ]
        for start, end, buy, sell in cases:
            for day in (start, end):
                self.assertEqual(historical_fee(day, True), D(buy))
                self.assertEqual(historical_fee(day, False), D(sell))
        for day in ("2020-06-30", "2024-01-01"):
            with self.assertRaises(ValueError):
                historical_fee(day, True)

    def test_priced_across_rate_change(self):
        for case, expected in (("base", "1641.57542421449"), ("high", "1541.57897104898")):
            fill = price(D("100000"), D("1e8"), self.days, [self.quote()]*5, case)
            self.assertEqual(fill.shares, 99)
            self.assertEqual(fill.net, D(expected))

    def test_unfilled_and_unresolved(self):
        def ticket(quotes):
            return price(D("100000"), D("1e8"), self.days, quotes, "base")
        for entry in (None, self.quote(series="BE")):
            self.assertIsNone(ticket([entry] + [self.quote()]*4))
        claim = ticket([self.quote(), self.quote("998"), None, None, None])
        self.assertEqual(claim.claim, D(99 * 998))
        self.assertEqual(claim.exit_cost, 0)
        with self.assertRaisesRegex(ValueError, "Invalid quote"):
            ticket([self.quote("0")]*5)

    def test_cap_and_resizing(self):
        limited = price(D("1e6"), D("1e8"), self.days, [self.quote()]*5, "base")
        self.assertLessEqual(limited.committed + D("15.34"), D("250000"))
        sizes = [price(D("100200"), D("2e8"), self.days, [self.quote()]*5, case).shares
                 for case in ("base", "high")]
        self.assertEqual(sizes, [100, 99])

    def test_unresolved_reappearance_blocks_account(self):
        plan, = plans(*sample(), [])
        stock, = plan.decision.picks
        prices = {d: {stock: self.quote()} for d in plan.holding}
        prices[plan.holding[-1]] = {}
        self.assertTrue(account(plan, prices, "base").provisional)
        prices["2021-12-31"] = {stock: self.quote()}
        with self.assertRaisesRegex(ValueError, "reappeared"):
            account(plan, prices, "base")

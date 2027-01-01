import unittest
from collections import Counter
from dataclasses import replace
from fractions import Fraction

from replay import (
    Balance,
    Cancel,
    Event,
    Order,
    bel_case,
    format_trace,
    opposite_cases,
    replay,
    standard_book,
)


class ReplayTests(unittest.TestCase):
    def checked(self, opening, ltp, events):
        result = replay(opening, ltp, events)
        balances = dict(result.balances)
        live = {o.id: o.quantity for o in result.final.orders}
        active, passive = Counter(), Counter()
        cancelled, expired = Counter(), Counter()
        previous = result.initial
        self.assertEqual(previous.orders, tuple(opening))
        self.assertEqual(previous.ltp, ltp)
        limits = {o.id: o for o in opening}
        for event, step in zip(events, result.steps, strict=True):
            self.assertEqual(step.event, event)
            self.assertEqual(step.before, previous)
            self.assertEqual(step.after.ltp, step.fills[-1].price if step.fills else previous.ltp)
            previous = step.after
            cancelled[event.action.id] += step.cancelled
            expired[event.action.id] += step.expired
            if isinstance(event.action, Order):
                limits[event.action.id] = event.action
            else:
                self.assertFalse(step.fills)
            for fill in step.fills:
                buy, sell = limits[fill.buyer], limits[fill.seller]
                self.assertEqual(fill.sequence, event.sequence)
                self.assertEqual((buy.side, sell.side), ("buy", "sell"))
                self.assertEqual(fill.initiator, event.action.side)
                self.assertGreater(fill.quantity, 0)
                self.assertTrue(buy.price is None or fill.price <= buy.price)
                self.assertTrue(sell.price is None or fill.price >= sell.price)
                incoming, resting = (buy, sell) if fill.initiator == "buy" else (sell, buy)
                self.assertEqual(incoming.id, event.action.id)
                active[incoming.id] += fill.quantity
                passive[resting.id] += fill.quantity
                self.assertEqual(fill.price, resting.price)
            self.assertTrue(step.after.spread is None or step.after.spread > 0)
        self.assertEqual(balances.keys(), limits.keys())
        self.assertEqual(len(result.final.orders), len(live))
        self.assertEqual(live, {k: b.live for k, b in balances.items() if b.live})
        for name, order in limits.items():
            parts = (active[name], passive[name], live.get(name, 0), cancelled[name], expired[name])
            self.assertTrue(all(q >= 0 for q in parts))
            self.assertEqual(sum(parts), order.quantity)
            self.assertEqual(balances[name], Balance(order.quantity, *parts))
        return result

    def standard(self, *actions):
        return self.checked(standard_book(), 10000,
                            tuple(Event(i, a) for i, a in enumerate(actions, 1)))

    def test_original(self):
        step = self.standard(Order("M", "buy", 700, None)).steps[0]
        self.assertEqual([(f.quantity, f.price) for f in step.fills],
                         [(100, 10000), (200, 10020), (300, 10050), (100, 10100)])
        self.assertEqual(step.gross, 7029000)
        self.assertEqual(step.vwap, Fraction(7029000, 700))
        self.assertEqual(step.after.ltp, 10100)
        self.assertEqual(step.after.ask, (10100, 300))
        self.assertEqual(step.before.midpoint, Fraction(19995, 2))
        self.assertEqual(step.after.midpoint, Fraction(20095, 2))

    def test_boundary(self):
        for quantity, ltp in [(600, 10050), (601, 10100)]:
            with self.subTest(quantity=quantity):
                state = self.standard(Order("M", "buy", quantity, None)).final
                self.assertEqual(state.ltp, ltp)
                self.assertEqual(state.ask, (10100, 1000 - quantity))

    def test_withdrawal(self):
        result = self.standard(Cancel("O1"), Cancel("O2"), Cancel("O3"), Order("M", "buy", 1, None))
        self.assertEqual([s.cancelled for s in result.steps], [100, 200, 300, 0])
        self.assertEqual([s.volume for s in result.steps], [0, 0, 0, 1])
        self.assertEqual(result.steps[2].after.ltp, 10000)
        self.assertEqual(result.steps[2].after.ask, (10100, 400))
        self.assertEqual(result.final.ask, (10100, 399))
        self.assertEqual(result.final.ltp, 10100)

    def test_more_depth(self):
        opening = tuple(replace(o, quantity=1000) if o.id == "O1" else o for o in standard_book())
        result = self.checked(opening, 10000, (Event(1, Order("M", "buy", 700, None)),))
        self.assertEqual(len(result.steps[0].fills), 1)
        self.assertEqual(result.final.ltp, 10000)
        self.assertEqual(result.final.ask, (10000, 300))

    def test_limit(self):
        step = self.standard(Order("L", "buy", 350, 10020)).steps[0]
        self.assertEqual((step.volume, step.gross), (300, 3004000))
        self.assertEqual(step.after.bid, (10020, 50))
        self.assertEqual(step.after.ask, (10050, 300))

    def test_queue(self):
        result = self.checked((Order("A", "sell", 30, 10000), Order("B", "sell", 40, 10000)), None,
                              (Event(1, Order("X", "buy", 10, None)), Event(2, Order("Y", "buy", 25, None))))
        self.assertEqual([(f.seller, f.quantity) for f in result.steps[1].fills], [("A", 20), ("B", 5)])
        self.assertEqual(result.final.ask, (10000, 35))

    def test_exhaustion(self):
        result = self.standard(Order("M", "buy", 1800, None), Order("N", "buy", 50, None))
        first, second = result.steps
        self.assertEqual((first.volume, first.gross, first.expired), (1700, 17164000, 100))
        self.assertEqual((first.after.ask, first.after.midpoint, first.after.spread), (None, None, None))
        self.assertEqual(result.final.ltp, 10150)
        self.assertEqual((second.volume, second.expired, second.vwap), (0, 50, None))

    def test_opposite(self):
        first, second = (self.checked(*args) for args in opposite_cases())
        self.assertEqual(first.final, second.final)
        self.assertEqual(first.final.ltp, 10100)
        for result, side in [(first, "buy"), (second, "sell")]:
            fill = result.steps[-1].fills[0]
            self.assertEqual((fill.price, fill.quantity, fill.initiator), (10100, 1, side))
            self.assertIn("motives and future returns are unknown", format_trace(result))

    def test_bel(self):
        result = self.checked(*bel_case())
        fills = [(f.buyer, f.seller, f.initiator, f.quantity, f.price)
                 for step in result.steps for f in step.fills]
        self.assertEqual(fills, [("A","S","sell",175,22895), ("B","S","sell",4,22890),
                                 ("C","S","sell",60,22890), ("D","S","sell",60,22885),
                                 ("E","S","buy",2,22885)])
        self.assertEqual(sum(s.gross for s in result.steps), 6890455)
        self.assertEqual(dict(result.balances)["S"], Balance(4950, active=299, passive=2, live=4649))

    def test_active_then_passive_then_cancelled(self):
        result = self.standard(Order("L", "buy", 350, 10020),
                               Order("S", "sell", 15, None), Cancel("L"))
        self.assertEqual([step.volume for step in result.steps], [300, 15, 0])
        self.assertEqual(result.steps[1].after.bid, (10020, 35))
        self.assertEqual(dict(result.balances)["L"], Balance(350, active=300, passive=15, cancelled=35))

    def test_empty_book(self):
        self.assertIsNone(self.checked((), None, ()).final.ltp)
        result = self.checked((), None, (Event(1, Order("M", "sell", 5, None)),))
        self.assertIsNone(result.final.ltp)
        self.assertEqual(result.steps[0].expired, 5)

    def test_invalid_opening(self):
        bid = Order("B", "buy", 1, 10000)
        for orders in [(bid, bid), (replace(bid, price=None),), (bid, Order("A", "sell", 1, 9999))]:
            with self.subTest(orders=orders), self.assertRaises(ValueError):
                replay(orders, None, ())
        with self.assertRaises(ValueError):
            replay((), False, ())

    def test_invalid_event_identified(self):
        with self.assertRaisesRegex(ValueError, "event 17.*bad-id.*quantity"):
            replay((), None, (Event(17, Order("bad-id", "sell", 0, None)),))

    def test_invalid(self):
        opening = standard_book()
        scenarios = [
            (Event(1, Order("O1", "buy", 1, None)),),
            (Event(1, Order("M", "buy", 1, None)), Event(1, Cancel("O1"))),
            (Event(1, Order("M", "buy", 1, None)), Event(2, Order("M", "buy", 1, None))),
            (Event(1, Order("M", "bad", 1, None)),),
            (Event(1, Order("M", "buy", 0, None)),),
            (Event(1, Order("M", "buy", 1.5, None)),),
            (Event(1, Order("M", "buy", True, None)),),
            (Event(1, Order("M", "buy", 1, -100)),),
            (Event(1, Order("M", "buy", 1, 100.5)),),
            (Event(1, Cancel("missing")),),
            (Event(1, "modify"),),
        ]
        for events in scenarios:
            with self.subTest(events=events), self.assertRaises(ValueError):
                replay(opening, 10000, events)
        with self.assertRaises(ValueError):
            replay(opening + (Order("cross", "buy", 1, 10000),), 10000, ())
        self.assertEqual(opening, standard_book())

    def test_partial_cancel_and_sell_exhaustion(self):
        result = self.standard(Order("M", "buy", 40, None), Cancel("O1"), Order("N", "sell", 550, None))
        self.assertEqual(dict(result.balances)["O1"], Balance(100, passive=40, cancelled=60))
        sell = result.steps[-1]
        self.assertEqual((sell.volume, sell.expired, sell.after.ltp), (500, 50, 9995))
        self.assertIsNone(sell.after.bid)
        self.assertIsNone(sell.after.spread)

    def test_prefix_and_quote_improvement(self):
        actions = (Event(1, Order("L", "buy", 10, 9999)),
                   Event(2, Order("M", "sell", 5, None)), Event(3, Cancel("L")))
        args = standard_book(), 10000
        full = self.checked(*args, actions)
        self.assertEqual(full, replay(*args, actions))
        self.assertEqual(full.steps[:1], replay(*args, actions[:1]).steps)
        self.assertEqual(full.steps[0].after.ltp, 10000)
        self.assertEqual(full.steps[0].after.bid, (9999, 10))
        self.assertEqual(full.steps[0].volume, 0)
        self.assertNotEqual(full.steps[0].before.midpoint, full.steps[0].after.midpoint)


if __name__ == "__main__":
    unittest.main()

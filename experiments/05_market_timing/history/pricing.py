"""Price a reconstructed five-session basket. No source files are opened here."""

from dataclasses import dataclass
from decimal import Context, Decimal as D, localcontext
from functools import lru_cache
from importlib import import_module
from pathlib import Path
import sys

from .reconstruct import valid_day

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    ev = import_module("05_market_timing.evaluation")
finally:
    sys.path.pop(0)


@lru_cache(maxsize=1024)
def historical_fee(day, buy):
    if not "2020-07-01" <= valid_day(day) <= "2023-12-31" or type(buy) is not bool:
        raise ValueError("Outside the historical fee schedule")
    exchange = D("3.45" if "2021-01-01" <= day < "2023-04-01" else "3.25") / 100000
    fund = D("0.01" if day < "2023-04-01" else "10") / 10000000
    sebi = D("5" if day < "2021-04-01" else "10") / 10000000
    service = (exchange + fund) * D("1.18") + sebi * (1 if day < "2022-07-18" else D("1.18"))
    return service + D("0.00115" if buy else "0.001")


@dataclass(frozen=True)
class Fill:
    shares: int
    committed: D
    gross: D
    entry_cost: D
    exit_cost: D
    claim: D

    @property
    def net(self):
        return self.gross - self.entry_cost - self.exit_cost


def price(target, turnover, days, quotes, case, fee=historical_fee):
    """Each quote carries the raw open, adjusted open, adjusted close and series."""
    if (case not in ("base", "high") or len(days) != 5 or len(quotes) != 5
            or any(valid_day(a) >= valid_day(b) for a, b in zip(days, days[1:]))
            or not target.is_finite() or not turnover.is_finite() or target < 0 or turnover <= 0):
        raise ValueError("Invalid pricing inputs")
    buy, sell = fee(days[0], True), fee(days[-1], False)
    for quote in quotes:
        if quote is not None and (quote.series not in ("EQ", "BE", "BZ")
                                  or not all(n.is_finite() and n > 0 for n in
                                             (quote.raw_open, quote.adjusted_open, quote.adjusted_close))):
            raise ValueError("Invalid quote")
    entry = quotes[0]
    if entry is None or entry.series != "EQ":
        return None
    with localcontext(Context(prec=40)):
        budget = min(target, turnover * D("0.0025"))
        slip = D("0.0005" if budget <= turnover * D("0.001") else "0.001")
        if case == "high":
            slip *= 2
        debit = D("15.34")
        unit = entry.raw_open * (1 + slip) * (1 + buy)
        shares = int((budget - debit) // unit)
        if shares <= 0:
            return None
        principal = entry.raw_open * shares
        committed = unit * shares
        if committed + debit > budget:
            raise ArithmeticError("Over budget")
        last = next(q for q in reversed(quotes) if q is not None)
        mark = principal * last.adjusted_close / entry.adjusted_open
        if quotes[-1] is None:
            claim, exit_cost = mark, D(0)
        else:
            claim, exit_cost = D(0), mark * (slip + sell * (1 - slip)) + debit
        return Fill(shares, committed, mark - principal, committed - principal, exit_cost, claim)


def account(plan, prices, case, fee=historical_fee):
    decision = plan.decision
    if (case not in ("base", "high") or len(plan.holding) != 5
            or plan.holding[0] <= decision.date or any(day not in prices for day in plan.holding)
            or any(a >= b for a, b in zip(plan.holding, plan.holding[1:]))):
        raise ValueError("Invalid case or missing holding session")
    turnover = {t.scores.stock: t.scores.turnover for t in plan.targets if t.weight("R")}
    if tuple(sorted(turnover)) != decision.picks:
        raise ValueError("Unreconciled picks")
    with localcontext(Context(prec=40)):
        fills = []
        for stock in decision.picks:
            quotes = tuple(prices[day].get(stock) for day in plan.holding)
            fill = price(ev.CAPITAL / decision.pick_count, turnover[stock], plan.holding,
                         quotes, case, fee)
            if fill and fill.claim and any(day > plan.holding[-1] and stock in book
                                           for day, book in prices.items()):
                raise ValueError(f"Unresolved holding reappeared after exit for {stock}")
            if fill is not None:
                fills.append(fill)

        def total(name):
            return sum((getattr(f, name) for f in fills), D(0))

        gross, net, claim = total("gross"), total("net"), total("claim")
        result = ev.Account(
            date=decision.date, case=case, target_count=decision.pick_count, filled=len(fills),
            unfilled=decision.pick_count-len(fills), unresolved=sum(bool(f.claim) for f in fills),
            provisional=bool(claim), gross_profit=gross, net_profit=net,
            entry_cost=total("entry_cost"), exit_cost=total("exit_cost"),
            committed=total("committed"), cash=ev.CAPITAL+net-claim, claim_value=claim,
            gross=float(gross/ev.CAPITAL), net=float(net/ev.CAPITAL),
            downside_net=float((net-claim)/ev.CAPITAL))
        result.verify(decision)
        return result

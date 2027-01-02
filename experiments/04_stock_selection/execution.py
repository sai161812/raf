"""Whole-share cash accounting for the frozen 2024–25 execution rules."""

from dataclasses import dataclass
from datetime import date as calendar_date
from decimal import Decimal
from functools import lru_cache

from selection import HORIZON


D = Decimal
ZERO = D(0)
ONE = D(1)
CAP = D("0.0025")
TIER = D("0.001")
LOW_SLIPPAGE = D("0.0005")
HIGH_SLIPPAGE = D("0.0010")
DEBIT_FEE = D("15.34")
MONEY_TOLERANCE = D("0.000001")
SERIES = ("EQ", "BE", "BZ")


def close_money(actual, expected):
    if abs(actual - expected) > MONEY_TOLERANCE:
        raise ArithmeticError(f"Money does not reconcile: {actual} vs {expected}")


@lru_cache(maxsize=512)
def validate_date(date):
    if calendar_date.fromisoformat(date).isoformat() != date or not "2024-01-01" <= date <= "2025-12-31":
        raise ValueError(f"Unsupported fee date {date}")


@lru_cache(maxsize=512)
def validate_dates(dates):
    if len(dates) != HORIZON or any(a >= b for a, b in zip(dates, dates[1:])):
        raise ValueError("Expected five ordered trading sessions")
    for date in dates:
        validate_date(date)


def fee_rate(date, buy):
    validate_date(date)
    exchange = D("0.0000322") if date < "2024-10-01" else D("0.0000297")
    service = exchange + D("0.000001") * 2
    return D("0.001") + service * D("1.18") + (D("0.00015") if buy else ZERO)


@dataclass(frozen=True)
class Quote:
    ticker: str
    series: str
    raw_open: Decimal
    factor: Decimal
    adjusted_close: Decimal

    def __post_init__(self):
        if (not self.ticker or self.series not in SERIES
                or not all(x.is_finite() and x > 0
                           for x in (self.raw_open, self.factor, self.adjusted_close))):
            raise ValueError(f"Malformed quote {self}")

    @property
    def adjusted_open(self):
        return self.raw_open * self.factor


@dataclass(frozen=True)
class Ticket:
    stock: str
    target: Decimal
    budget: Decimal
    slippage: Decimal
    status: str
    shares: int = 0
    raw_cost: Decimal = ZERO
    buy_value: Decimal = ZERO
    buy_fee: Decimal = ZERO
    sell_value: Decimal = ZERO
    sell_fee: Decimal = ZERO
    debit_fee: Decimal = ZERO
    entry_slippage: Decimal = ZERO
    exit_slippage: Decimal = ZERO
    marks: tuple[Decimal, ...] = (ZERO,) * HORIZON
    stale: tuple[bool, ...] = (False,) * HORIZON
    factor_changed: bool = False

    @property
    def purchase(self):
        return self.buy_value + self.buy_fee

    @property
    def sale(self):
        return self.sell_value - self.sell_fee - self.debit_fee

    @property
    def claim(self):
        return self.marks[-1] if self.status == "unresolved" else ZERO

    @property
    def unused(self):
        return self.target - self.purchase

    @property
    def gross(self):
        return self.marks[-1] - self.raw_cost

    @property
    def net(self):
        return self.sale + self.claim - self.purchase

    @property
    def costs(self):
        return self.buy_fee + self.sell_fee + self.debit_fee + self.entry_slippage + self.exit_slippage


def execute(stock, target, turnover, dates, quotes, high_cost=False):
    """One budget, five future calendar slots; no stock substitution."""
    validate_dates(tuple(dates))
    if len(quotes) != HORIZON:
        raise ValueError("Expected five ordered trading sessions")
    if not (target.is_finite() and target >= 0 and turnover.is_finite() and turnover > 0):
        raise ValueError("Invalid ticket budget or turnover")
    b, e = fee_rate(dates[0], True), fee_rate(dates[-1], False)
    budget = min(target, CAP * turnover)
    slippage = LOW_SLIPPAGE if budget <= TIER * turnover else HIGH_SLIPPAGE
    if high_cost:
        slippage *= 2
    entry = quotes[0]
    if entry is None or entry.series != "EQ":
        return Ticket(stock, target, budget, slippage,
                      "missing entry" if entry is None else "entry series")
    unit = entry.raw_open * (ONE + slippage)
    shares = max(0, int((budget - DEBIT_FEE) // (unit * (ONE + b))))
    if shares == 0:
        return Ticket(stock, target, budget, slippage, "unaffordable")
    raw_cost = shares * entry.raw_open
    buy_value = shares * unit
    buy_fee = buy_value * b
    if buy_value + buy_fee + DEBIT_FEE > budget:
        raise ArithmeticError("Ticket exceeds budget including debit reserve")
    last_close = entry.adjusted_open
    marks, stale = [], []
    factor_changed = False
    for quote in quotes:
        if quote is not None:
            last_close = quote.adjusted_close
            factor_changed |= quote.factor != entry.factor
        marks.append(raw_cost * last_close / entry.adjusted_open)
        stale.append(quote is None)
    sold = quotes[-1] is not None
    sell_value = marks[-1] * (ONE - slippage) if sold else ZERO
    ticket = Ticket(stock, target, budget, slippage, "sold" if sold else "unresolved",
                    shares, raw_cost, buy_value, buy_fee, sell_value, sell_value * e,
                    DEBIT_FEE if sold else ZERO, buy_value - raw_cost,
                    marks[-1] * slippage if sold else ZERO, tuple(marks), tuple(stale), factor_changed)
    close_money(ticket.gross - ticket.net, ticket.costs)
    if ticket.unused < 0:
        raise ArithmeticError("Negative unused budget")
    return ticket

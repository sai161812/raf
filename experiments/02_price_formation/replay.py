"""Deterministic replay of a small continuous limit-order market (integer paise)."""
from dataclasses import dataclass, replace
from fractions import Fraction


@dataclass(frozen=True)
class Order:
    id: str
    side: str
    quantity: int
    price: int | None  # None denotes a market order


@dataclass(frozen=True)
class Cancel:
    id: str


@dataclass(frozen=True)
class Event:
    sequence: int
    action: Order | Cancel


@dataclass(frozen=True)
class Fill:
    sequence: int
    buyer: str
    seller: str
    initiator: str
    price: int
    quantity: int


@dataclass(frozen=True)
class Snapshot:
    orders: tuple[Order, ...]
    ltp: int | None
    bid: tuple[int, int] | None
    ask: tuple[int, int] | None

    @property
    def spread(self):
        return self.ask[0] - self.bid[0] if self.bid and self.ask else None

    @property
    def midpoint(self):
        return Fraction(self.ask[0] + self.bid[0], 2) if self.bid and self.ask else None


@dataclass(frozen=True)
class Step:
    event: Event
    before: Snapshot
    after: Snapshot
    fills: tuple[Fill, ...]
    cancelled: int = 0
    expired: int = 0

    @property
    def volume(self):
        return sum(fill.quantity for fill in self.fills)

    @property
    def gross(self):
        return sum(fill.quantity * fill.price for fill in self.fills)

    @property
    def vwap(self):
        return Fraction(self.gross, self.volume) if self.volume else None


@dataclass(frozen=True)
class Balance:
    original: int
    active: int = 0
    passive: int = 0
    live: int = 0
    cancelled: int = 0
    expired: int = 0


@dataclass(frozen=True)
class Result:
    initial: Snapshot
    steps: tuple[Step, ...]
    balances: tuple[tuple[str, Balance], ...]

    @property
    def final(self):
        return self.steps[-1].after if self.steps else self.initial


def positive_int(value):
    return type(value) is int and value > 0


def validate(order):
    if not isinstance(order.id, str) or not order.id.strip():
        raise ValueError("order ID must be nonempty text")
    if order.side not in ("buy", "sell"):
        raise ValueError(f"{order.id}: invalid side")
    if not positive_int(order.quantity):
        raise ValueError(f"{order.id}: quantity must be a positive integer")
    if order.price is not None and not positive_int(order.price):
        raise ValueError(f"{order.id}: limit must be positive integer paise")


def snapshot(book, ltp):
    book = tuple(book)

    def quote(side):
        orders = [order for order in book if order.side == side]
        if not orders:
            return None
        price = (max if side == "buy" else min)(order.price for order in orders)
        return price, sum(order.quantity for order in orders if order.price == price)

    return Snapshot(book, ltp, quote("buy"), quote("sell"))


def _match(book, balances, number, incoming):
    """Match one incoming order against a price-ordered snapshot of the other side."""
    buying = incoming.side == "buy"
    opposite = (o for o in book.values() if o.side != incoming.side)
    # Stable sorting preserves arrival order at each price. Updating a quantity
    # in the ordered dictionary leaves the resting order in its original slot.
    queue = sorted(opposite, key=lambda o: o.price, reverse=not buying)
    remaining = incoming.quantity
    fills = []
    for resting in queue:
        if incoming.price is not None:
            if buying and resting.price > incoming.price:
                break
            if not buying and resting.price < incoming.price:
                break

        qty = min(remaining, resting.quantity)
        buyer, seller = (incoming, resting) if buying else (resting, incoming)
        fills.append(Fill(number, buyer.id, seller.id, incoming.side, resting.price, qty))
        remaining -= qty
        left = resting.quantity - qty
        balance = balances[resting.id]
        balances[resting.id] = replace(balance, passive=balance.passive + qty, live=left)
        if left:
            book[resting.id] = replace(resting, quantity=left)
        else:
            del book[resting.id]
        if not remaining:
            break

    expired = remaining if incoming.price is None else 0
    live = remaining - expired
    if live:
        book[incoming.id] = replace(incoming, quantity=live)
    balances[incoming.id] = Balance(incoming.quantity, active=incoming.quantity - remaining,
                                    live=live, expired=expired)
    return tuple(fills), expired


def replay(initial_orders, previous_ltp, events):
    """Replay one instrument. Prices are integer paise and quantities are shares."""
    if previous_ltp is not None and not positive_int(previous_ltp):
        raise ValueError("initial LTP must be positive integer paise or None")
    book = {}
    balances = {}
    for index, order in enumerate(initial_orders, 1):
        if not isinstance(order, Order):
            raise ValueError(f"initial order {index}: expected a limit order")
        validate(order)
        if order.price is None:
            raise ValueError(f"{order.id}: initial order needs a limit price")
        if order.id in balances:
            raise ValueError(f"{order.id}: duplicate initial ID")
        book[order.id] = order
        balances[order.id] = Balance(order.quantity, live=order.quantity)
    initial = snapshot(book.values(), previous_ltp)
    if initial.spread is not None and initial.spread <= 0:
        raise ValueError("initial book is crossed or locked")

    state = initial
    steps = []
    for position, event in enumerate(events, 1):
        if not isinstance(event, Event):
            raise ValueError(f"input {position}: expected Event")
        number, action = event.sequence, event.action
        if type(number) is not int or (steps and number <= steps[-1].event.sequence):
            raise ValueError(f"event {number}: sequence must be strictly increasing integers")
        fills = ()
        cancelled = expired = 0
        if isinstance(action, Cancel):
            if not isinstance(action.id, str) or action.id not in book:
                raise ValueError(f"event {number}: {action.id}: cancel of non-live order")
            cancelled = book.pop(action.id).quantity
            balances[action.id] = replace(balances[action.id], live=0, cancelled=cancelled)
        elif isinstance(action, Order):
            try:
                validate(action)
            except ValueError as error:
                raise ValueError(f"event {number}: {error}") from error
            if action.id in balances:
                raise ValueError(f"event {number}: {action.id}: duplicate ID")
            fills, expired = _match(book, balances, number, action)
        else:
            raise ValueError(f"event {number}: unsupported action")
        after = snapshot(book.values(), fills[-1].price if fills else state.ltp)
        steps.append(Step(event, state, after, fills, cancelled, expired))
        state = after
    return Result(initial, tuple(steps), tuple(balances.items()))


def standard_book():
    return (Order("B1", "buy", 500, 9995),
            *(Order(f"O{i}", "sell", qty, price) for i, (qty, price) in enumerate(
                [(100, 10000), (200, 10020), (300, 10050), (400, 10100), (700, 10150)], 1)))


def bel_case():
    return (
        (Order("B", "buy", 4, 22890), Order("C", "buy", 60, 22890),
         Order("A", "buy", 175, 22895), Order("D", "buy", 60, 22885)),
        None,
        (Event(1, Order("S", "sell", 4950, 22885)), Event(2, Order("E", "buy", 2, None))),
    )


def opposite_cases():
    opening = (Order("B", "buy", 50, 9995), Order("S", "sell", 50, 10150))
    buy, sell = Order("b", "buy", 1, 10100), Order("s", "sell", 1, 10100)
    return [(opening, 10000, (Event(1, first), Event(2, second)))
            for first, second in [(sell, buy), (buy, sell)]]


def money(paise, decimals=2):
    if paise is None:
        return "unavailable"
    # Round exactly to requested display precision, including half-paise midpoints.
    scale = 10 ** decimals
    units = round(Fraction(paise) * scale / 100)
    sign = "-" if units < 0 else ""
    whole, fraction = divmod(abs(units), scale)
    return f"{sign}₹{whole:,}.{fraction:0{decimals}d}"


def describe(state):
    def quote(level):
        return f"{level[1]} at {money(level[0])}" if level else "unavailable"
    orders = ", ".join(f"{o.id} {o.side} {o.quantity} at {money(o.price)}" for o in state.orders)
    return (f"book [{orders or 'empty'}]\n"
            f"  Bid {quote(state.bid)} | Ask {quote(state.ask)}\n"
            f"  LTP {money(state.ltp)} | Spread {money(state.spread)} | Midpoint {money(state.midpoint, 3)}")


def format_trace(result):
    lines = ["Opening " + describe(result.initial)]
    for step in result.steps:
        action = step.event.action
        instruction = (f"cancel {action.id}" if isinstance(action, Cancel) else
                       f"{action.id} {action.side} {action.quantity} "
                       f"{'at market (IOC)' if action.price is None else 'limit ' + money(action.price)}")
        lines.append(f"Event {step.event.sequence} — {instruction}")
        for fill in step.fills:
            initiator = "buyer" if fill.initiator == "buy" else "seller"
            lines.append(f"  {fill.buyer} buys from {fill.seller} at {money(fill.price)} "
                         f"for {fill.quantity} shares ({initiator} initiates)")
        lines.append(f"  Volume {step.volume}, gross {money(step.gross)}, VWAP {money(step.vwap, 4)}, "
                     f"cancelled {step.cancelled}, IOC expired {step.expired}")
        lines.append("  After " + describe(step.after))
        for label, old, new in (("LTP", step.before.ltp, step.after.ltp),
                                ("Midpoint", step.before.midpoint, step.after.midpoint)):
            change = money(new - old, 3) if old is not None and new is not None else "unavailable"
            lines.append(f"  {label} change {change}")
    lines.append("Order balances (original = active + passive + live + cancelled + expired)")
    for id_, b in result.balances:
        lines.append(f"  {id_}: {b.original} = {b.active} + {b.passive} + {b.live} + {b.cancelled} + {b.expired}")
    lines.append("Initiators follow the supplied event sequence. Participant motives and future returns are unknown.")
    return "\n".join(lines)


if __name__ == "__main__":
    buyer_initiates, seller_initiates = opposite_cases()
    scenarios = [
        ("Original 700-share buy", (standard_book(), 10000, (Event(1, Order("M", "buy", 700, None)),))),
        ("Identical print — buyer initiates", buyer_initiates),
        ("Identical print — seller initiates", seller_initiates),
        ("BEL — reduced historical case", bel_case()),
    ]
    for title, args in scenarios:
        print(f"\n{title}\n{format_trace(replay(*args))}")

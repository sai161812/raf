"""Paired five-session comparisons and separate cash-funded schedules."""

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from math import fsum, isfinite
from random import Random
from statistics import mean

from execution import ZERO, close_money, execute, validate_date, validate_dates
from selection import HORIZON, MATCHED, PORTFOLIOS, RANKED, TOLERANCE


CAPITAL = Decimal("10000000")
BENCHMARKS = ("R", "Z", "D", MATCHED, "Cash")
COMPARISONS = (*((f"P-{p}", "P", p) for p in BENCHMARKS), ("Z-R", "Z", "R"))
DRAW_COUNT = 5000
SEED = 202401
BLOCKS = (20, 10, 40)


@dataclass(frozen=True)
class Account:
    budget: Decimal
    entries: tuple  # (ticket, probability weight), weight 1 for actual portfolios

    def total(self, field):
        return sum((getattr(ticket, field) * weight for ticket, weight in self.entries), ZERO)

    @property
    def cash(self):
        return self.budget - self.total("purchase") + self.total("sale")

    @property
    def claims(self):
        return {ticket.stock: ticket.claim * weight for ticket, weight in self.entries if ticket.claim}

    @property
    def net(self):
        return float(self.total("net") / self.budget) if self.budget else 0.0

    @property
    def gross(self):
        return float(self.total("gross") / self.budget) if self.budget else 0.0

    def verify(self):
        if self.budget < 0 or self.cash < 0 or self.total("purchase") > self.budget:
            raise ArithmeticError("Insufficient cash")
        close_money(self.cash + sum(self.claims.values(), ZERO) - self.budget, self.total("net"))
        close_money(self.total("gross") - self.total("net"), self.total("costs"))


def window(calendar, day, prices, signal=None):
    """Create the next five slots, retaining missing stock observations."""
    if not 0 <= day < len(calendar) or (signal is not None and calendar[day] != signal):
        raise ValueError("Decision date and calendar index disagree")
    dates = calendar[day + 1:day + HORIZON + 1]
    validate_dates(tuple(dates))
    if dates[0] <= calendar[day]:
        raise ValueError("Entry must follow the decision close")
    return dates, tuple(prices[date] for date in dates)


def validate_trade_window(decision, dates, days):
    validate_date(decision.date)
    validate_dates(tuple(dates))
    if len(days) != HORIZON or dates[0] <= decision.date:
        raise ValueError("Expected five sessions after the decision close")


def ticket_for(target, budget, dates, days, high_cost):
    scores = target.scores
    return execute(scores.stock, budget, scores.turnover, dates,
                   tuple(day.get(scores.stock) for day in days), high_cost)


def portfolio(decision, name, capital, dates, days, high_cost):
    if name not in PORTFOLIOS:
        raise ValueError(f"Unknown schedule portfolio {name}")
    validate_trade_window(decision, dates, days)
    entries = []
    for target in decision.targets:
        if target.weight(name):
            budget = target.budget(name, capital)
            entries.append((ticket_for(target, budget, dates, days, high_cost), Decimal(1)))
    account = Account(capital, tuple(entries))
    account.verify()
    return account


def paired(decision, dates, days, high_cost=False, capital=CAPITAL):
    """Reuse the ranked-budget ticket for every ranked pick and expected random pick."""
    validate_trade_window(decision, dates, days)
    entries = {name: [] for name in (*RANKED, "D", MATCHED, "Cash")}
    if decision.K:
        for target in decision.targets:
            ticket = ticket_for(target, target.budget(MATCHED, capital), dates, days, high_cost)
            for name in RANKED:
                if target.weight(name):
                    entries[name].append((ticket, Decimal(1)))
            entries[MATCHED].append((ticket, target.weight(MATCHED)))
            entries["D"].append((ticket_for(target, target.budget("D", capital),
                                           dates, days, high_cost), Decimal(1)))
    accounts = {name: Account(capital, tuple(tickets)) for name, tickets in entries.items()}
    for account in accounts.values():
        account.verify()
    return accounts


def adverse_difference(candidate, benchmark):
    a, b = candidate.claims, benchmark.claims
    adjustment = sum((max(ZERO, u - b.get(stock, ZERO)) for stock, u in a.items()), ZERO)
    return candidate.net - benchmark.net - (float(adjustment / candidate.budget) if candidate.budget else 0.0)


@dataclass(frozen=True)
class DayResult:
    date: str
    base: dict
    high: dict
    adverse: dict


def compare(date, base, high):
    return DayResult(date, {name: account.net for name, account in base.items()},
                     {name: account.net for name, account in high.items()},
                     {f"P-{name}": adverse_difference(base["P"], base[name]) for name in BENCHMARKS})


def differences(rows, field="base"):
    return {label: [getattr(row, field)[a] - getattr(row, field)[b] for row in rows]
            for label, a, b in COMPARISONS}


def percentile(ordered, p):
    index = (len(ordered) - 1) * p
    low = int(index)
    return ordered[low] + (ordered[min(low + 1, len(ordered) - 1)] - ordered[low]) * (index - low)


def circular_indices(n, length, starts):
    return [((start + offset) % n) for start in starts for offset in range(length)][:n]


def intervals(series, length, draws=DRAW_COUNT, seed=SEED):
    """Reuse the same circular block starts for every paired series."""
    n = len(next(iter(series.values()), ()))
    if draws <= 0 or not 0 < length <= n or any(len(values) != n for values in series.values()):
        raise ValueError("Invalid paired block sample")
    if any(not isfinite(x) for values in series.values() for x in values):
        raise ValueError("Non-finite paired observations")
    complete, tail = divmod(n, length)
    rng = Random(seed)
    starts = [tuple(rng.randrange(n) for _ in range(complete + bool(tail))) for _ in range(draws)]
    result = {}
    for label, values in series.items():
        doubled = values + values
        block_sums = [fsum(doubled[i:i + length]) for i in range(n)]
        tail_sums = [fsum(doubled[i:i + tail]) for i in range(n)] if tail else []
        samples = sorted((fsum(block_sums[i] for i in draw[:complete])
                          + (tail_sums[draw[-1]] if tail else 0)) / n for draw in starts)
        result[label] = percentile(samples, .025), percentile(samples, .975)
    return result


def offset_means(base):
    return [{key: mean(values[offset::HORIZON]) for key, values in base.items()}
            for offset in range(HORIZON)]


def verdict(base, high, adverse, confidence, offsets):
    if len(offsets) != HORIZON:
        raise ValueError("Expected five date offsets")
    for values in (base, high, adverse, *offsets):
        if not all(isfinite(value) for value in values.values()):
            raise ValueError("Non-finite comparison in decision inputs")
    for lower, upper in confidence.values():
        if not (isfinite(lower) and isfinite(upper) and lower <= upper):
            raise ValueError("Invalid confidence interval")
    failing = [f"P-{name}" for name in BENCHMARKS if base[f"P-{name}"] <= TOLERANCE]
    if failing:
        return "No support", failing
    keys = ("P-R", "P-Z", "P-Cash")
    failures = [f"20-session lower limit {key}" for key in keys if confidence[key][0] <= TOLERANCE]
    failures.extend(f"{case} {key}" for case, values in (("high cost", high), ("adverse", adverse))
                    for key in (f"P-{name}" for name in BENCHMARKS) if values[key] <= TOLERANCE)
    if sum(all(offset[key] > TOLERANCE for key in keys) for offset in offsets) < 4:
        failures.append("fewer than four positive offsets together")
    return ("Inconclusive", failures) if failures else ("Worth independent validation", [])


@dataclass(frozen=True)
class Balance:
    date: str
    cash: Decimal
    active: Decimal
    frozen: Decimal

    @property
    def value(self):
        return self.cash + self.active + self.frozen

    @property
    def downside_value(self):
        return self.cash + self.active


def drawdown(values, initial=CAPITAL):
    peak, maximum = initial, ZERO
    for value in values:
        peak = max(peak, value)
        if peak:
            maximum = max(maximum, 1 - value / peak)
    return maximum


def schedule(decision_rows, calendar, prices, name, high_cost=False, capital=CAPITAL,
             record_ticket=None):
    """One five-session offset. Only sale proceeds may fund a subsequent cycle."""
    cash, frozen = capital, {}
    balances = []
    previous_day = None
    for day, decision in decision_rows:
        if previous_day is not None and day != previous_day + HORIZON:
            raise ValueError("Reinvestment decisions must be exactly five sessions apart")
        dates, days = window(calendar, day, prices, decision.date)
        previous_day = day
        account = portfolio(decision, name, cash, dates, days, high_cost)
        if record_ticket:
            for ticket, _ in account.entries:
                record_ticket(decision.date, ticket)
        cash -= account.total("purchase")
        for slot, date in enumerate(dates):
            if frozen.keys() & days[slot].keys():
                raise ValueError(f"Frozen stock resumed trading on {date}; settlement rule needed")
            if slot == HORIZON - 1:
                cash += account.total("sale")
                if frozen.keys() & account.claims.keys():
                    raise ArithmeticError("Duplicate frozen claim")
                frozen.update(account.claims)
                active = ZERO
            else:
                active = sum((ticket.marks[slot] for ticket, _ in account.entries), ZERO)
            balances.append(Balance(date, cash, active, sum(frozen.values(), ZERO)))
        close_money(cash, account.cash)
    # Some offsets finish before the final source date. Still check frozen claims.
    if balances:
        end = calendar.index(balances[-1].date)
        for date in calendar[end + 1:]:
            if frozen.keys() & prices[date].keys():
                raise ValueError(f"Frozen stock resumed trading on {date}; settlement rule needed")
    return balances


def ensure_no_resumption(account, future_days):
    claims = account.claims.keys()
    if claims and any(claims & day.keys() for day in future_days):
        raise ValueError("Unresolved stock reappeared; settlement rule needed")


def account_row(account):
    entries = account.entries
    def count(predicate):
        return sum((weight for ticket, weight in entries if predicate(ticket)), ZERO)
    return {
        "gross": account.gross, "net": account.net,
        "provisional": bool(account.claims),
        "downside_net": account.net - (float(sum(account.claims.values(), ZERO) / account.budget)
                                      if account.budget else 0.0),
        "target_count": count(lambda t: True), "filled": count(lambda t: t.shares > 0),
        "unfilled": count(lambda t: not t.shares), "unresolved": count(lambda t: t.status == "unresolved"),
        "factor_changes": count(lambda t: t.factor_changed),
        "stale_marks": sum((weight * sum(ticket.stale) for ticket, weight in entries), ZERO),
        "committed": account.total("purchase"), "raw_cost": account.total("raw_cost"),
        "gross_profit": account.total("gross"), "net_profit": account.total("net"),
        "entry_cost": account.total("buy_fee") + account.total("entry_slippage"),
        "exit_cost": account.total("sell_fee") + account.total("debit_fee") + account.total("exit_slippage"),
        "traded_value": account.total("buy_value") + account.total("sell_value"),
        "turnover": ((account.total("buy_value") + account.total("sell_value")) / account.budget
                     if account.budget else ZERO),
        "cash": account.cash, "claim_value": sum(account.claims.values(), ZERO),
    }


def sector_rows(decision, accounts):
    sectors = {target.scores.stock: target.scores.sector for target in decision.targets}
    result = defaultdict(lambda: [ZERO, ZERO])
    for name, account in accounts.items():
        for ticket, weight in account.entries:
            row = result[name, sectors[ticket.stock]]
            row[0] += ticket.net * weight
            row[1] += ticket.purchase * weight
    return result

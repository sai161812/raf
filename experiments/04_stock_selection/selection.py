"""Rank the common eligible set using only the completed P2 sessions."""

from collections import defaultdict, deque
from dataclasses import dataclass
from decimal import Decimal
from math import isfinite
from statistics import mean, stdev


HORIZON = 5
HISTORY_WINDOWS = 26
MIN_GROUP = 6
TOLERANCE = 1e-12
RANKED = ("R", "Z", "P")
PORTFOLIOS = (*RANKED, "D", "Cash")
MATCHED = "Matched"


@dataclass(frozen=True)
class Scores:
    stock: str
    sector: str
    turnover: Decimal
    raw: float
    scaled_raw: float
    scaled_peer: float


@dataclass(frozen=True)
class Target:
    scores: Scores
    ranks: tuple[int, int, int]
    n: int
    k: int
    K: int

    def weight(self, portfolio):
        if portfolio == "D":
            return Decimal(self.k) / (self.K * self.n)
        if portfolio == MATCHED:
            return Decimal(self.k) / self.n  # probability of one ranked-size ticket
        if portfolio == "Cash":
            return Decimal(0)
        if portfolio not in RANKED:
            raise ValueError(f"Unknown portfolio {portfolio}")
        if self.ranks[RANKED.index(portfolio)] <= self.k:
            return Decimal(1) / self.K
        return Decimal(0)

    def budget(self, portfolio, capital):
        """Multiply before dividing so exact whole-share boundaries stay affordable."""
        if portfolio == "D":
            return (capital * self.k) / (self.K * self.n)
        if self.weight(portfolio):
            # Matched uses a full ranked ticket, weighted only after execution.
            return capital / self.K
        return Decimal(0)


@dataclass(frozen=True)
class Decision:
    date: str
    targets: tuple[Target, ...]

    @property
    def K(self):
        return self.targets[0].K if self.targets else 0


def scaled_raw(stock, current, history):
    if current is None or len(history) < HORIZON * HISTORY_WINDOWS:
        return None
    values = [history[-offset].get(stock) for offset in
              range(HORIZON, HORIZON * HISTORY_WINDOWS + 1, HORIZON)]
    if any(value is None for value in values):
        return None
    deviation = stdev(values)
    if deviation <= TOLERANCE:
        return None
    value = (current - mean(values)) / deviation
    if not isfinite(value):
        raise ValueError(f"Invalid scaled raw return for {stock}")
    return value


def rank(date, scores):
    groups = defaultdict(list)
    seen = set()
    for row in scores:
        if row.stock in seen:
            raise ValueError(f"Duplicate score {date} {row.stock}")
        seen.add(row.stock)
        if not (row.turnover.is_finite() and row.turnover > 0
                and all(isfinite(x) for x in (row.raw, row.scaled_raw, row.scaled_peer))):
            raise ValueError(f"Invalid score {date} {row.stock}")
        groups[row.sector].append(row)
    groups = {sector: rows for sector, rows in groups.items() if len(rows) >= MIN_GROUP}
    K = sum(len(rows) // 5 for rows in groups.values())
    targets = []
    for sector in sorted(groups):
        rows = groups[sector]
        n, k = len(rows), len(rows) // 5
        ranks = []
        for field in ("raw", "scaled_raw", "scaled_peer"):
            ordered = sorted(rows, key=lambda row: (getattr(row, field), row.stock))
            ranks.append({row.stock: i for i, row in enumerate(ordered, 1)})
        for row in sorted(rows, key=lambda row: row.stock):
            targets.append(Target(row, tuple(order[row.stock] for order in ranks), n, k, K))
    for portfolio in (*RANKED, "D"):
        total = sum((target.weight(portfolio) for target in targets), Decimal(0))
        if abs(total - bool(K)) > Decimal("1e-12"):
            raise ArithmeticError(f"Weights do not reconcile for {date} {portfolio}")
    return Decision(date, tuple(targets))


def decisions(dated_comparisons):
    """Accept (calendar date, comparisons) pairs, including empty dates."""
    history = deque(maxlen=HORIZON * HISTORY_WINDOWS)
    previous = None
    for date, rows in dated_comparisons:
        if previous is not None and date <= previous:
            raise ValueError("Comparison dates must increase strictly")
        previous = date
        returns, scores = {}, []
        for row in rows:
            if row.date != date or row.stock in returns:
                raise ValueError(f"Invalid comparison key {date} {row.stock}")
            for value in (row.observed_return, row.scaled_residual, row.residual,
                          row.median_turnover, row.historical_mean, row.historical_std,
                          row.market_return, row.peer_return, row.market_contribution,
                          row.sector_contribution):
                if value is not None and not isfinite(value):
                    raise ValueError(f"Non-finite comparison for {date} {row.stock}")
            returns[row.stock] = row.observed_return
            if row.exclusion is not None or row.scaled_residual is None:
                continue
            if row.observed_return is None or row.residual is None or row.historical_std is None:
                raise ValueError(f"Incomplete P2 score for {date} {row.stock}")
            if row.historical_std <= TOLERANCE:
                continue
            z = scaled_raw(row.stock, row.observed_return, history)
            if z is None:
                continue
            if row.median_turnover is None or row.median_turnover <= 0:
                raise ValueError(f"Invalid turnover for {date} {row.stock}")
            scores.append(Scores(row.stock, row.sector, Decimal(str(row.median_turnover)),
                                 row.observed_return, z, row.scaled_residual))
        decision = rank(date, scores)
        history.append(returns)
        yield decision

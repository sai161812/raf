"""Five-session return decomposition using a fixed universe and dated observations."""

from collections import defaultdict, deque
from dataclasses import dataclass, replace
from math import fsum, isclose, isfinite
from statistics import mean, median, stdev

HORIZON = 5
TURNOVER_WINDOW = 20
MIN_TURNOVER = 100_000_000
MIN_PEERS = 5
HISTORY_WINDOWS = 26
TOLERANCE = 1e-12
START = "2024-03-01"


@dataclass(frozen=True)
class Observation:
    ticker: str
    series: str
    close: float
    turnover: float


@dataclass(frozen=True)
class Comparison:
    date: str
    stock: str
    ticker: str | None
    sector: str
    exclusion: str | None = None
    median_turnover: float | None = None
    observed_return: float | None = None
    market_count: int | None = None
    peer_count: int | None = None
    market_return: float | None = None
    peer_return: float | None = None
    market_contribution: float | None = None
    sector_contribution: float | None = None
    residual: float | None = None
    historical_mean: float | None = None
    historical_std: float | None = None
    scaled_residual: float | None = None
    scale_reason: str = "no current residual"


def positive(value):
    return value is not None and isfinite(value) and value > 0


def screen(date, stock, sector, sessions):
    """Evaluate in the specified exclusion order using only the current prefix."""
    current = sessions[-1].get(stock)
    row = Comparison(date, stock, current.ticker if current else None, sector)
    if len(sessions) <= TURNOVER_WINDOW:
        return replace(row, exclusion="calendar warmup")
    window = [day.get(stock) for day in sessions[-HORIZON - 1:]]
    if any(obs is None or not positive(obs.close) for obs in window):
        return replace(row, exclusion="missing close")
    observed_return = window[-1].close / window[0].close - 1
    if current.series != "EQ":
        return replace(row, exclusion="series", observed_return=observed_return)
    values = [day.get(stock) for day in sessions[-TURNOVER_WINDOW - 1:-1]]
    if any(obs is None or not positive(obs.turnover) for obs in values):
        return replace(row, exclusion="turnover history", observed_return=observed_return)
    traded = median(obs.turnover for obs in values)
    exclusion = "low turnover" if traded < MIN_TURNOVER else None
    return replace(row, exclusion=exclusion, median_turnover=traded,
                   observed_return=observed_return)


def compare(rows):
    """Freeze the screened market set, then calculate leave-one-out means."""
    eligible = [row for row in rows if row.exclusion is None]
    groups = defaultdict(list)
    for row in eligible:
        groups[row.sector].append(row.observed_return)
    total = fsum(row.observed_return for row in eligible)
    group_totals = {name: fsum(values) for name, values in groups.items()}

    for row in rows:
        if row.exclusion is not None:
            yield row
            continue
        value = row.observed_return
        market_count = len(eligible) - 1
        peer_count = len(groups[row.sector]) - 1
        market = (total - value) / market_count if market_count else None
        row = replace(row, market_count=market_count, peer_count=peer_count,
                      market_return=market, market_contribution=market)
        if peer_count < MIN_PEERS:
            yield replace(row, exclusion="small peer group")
            continue
        peer = (group_totals[row.sector] - value) / peer_count
        sector = peer - market
        residual = value - peer
        if not isclose(market + sector + residual, value, rel_tol=0, abs_tol=TOLERANCE):
            raise ArithmeticError(f"Return reconciliation failed for {row.date} {row.stock}")
        yield replace(row, peer_return=peer, sector_contribution=sector, residual=residual)


def scale(row, past):
    """Use the 26 preceding non-overlapping residual windows, preserving gaps."""
    if row.residual is None:
        return row
    if len(past) < HORIZON * HISTORY_WINDOWS:
        return replace(row, scale_reason="insufficient history")
    values = [past[-offset].get(row.stock)
              for offset in range(HORIZON, HORIZON * HISTORY_WINDOWS + 1, HORIZON)]
    if any(value is None for value in values):
        return replace(row, scale_reason="insufficient history")
    average, deviation = mean(values), stdev(values)
    row = replace(row, historical_mean=average, historical_std=deviation)
    if deviation <= TOLERANCE:
        return replace(row, scale_reason="negligible variation")
    return replace(row, scaled_residual=(row.residual - average) / deviation,
                   scale_reason=None)


def decompose(sectors, dated_sessions, start=START):
    """Yield one tuple of comparisons per reporting date in chronological order.

    Each session is a (date, stock-to-Observation mapping) pair. The caller
    supplies the complete trading calendar, including each special session.
    """
    names = sorted(sectors)
    sessions = deque(maxlen=TURNOVER_WINDOW + 1)
    past = deque(maxlen=HORIZON * HISTORY_WINDOWS)
    previous = None
    for date, observations in dated_sessions:
        if previous is not None and date <= previous:
            raise ValueError(f"Session dates must be strictly increasing: {date}")
        previous = date
        sessions.append(dict(observations))
        window = list(sessions)
        rows = [screen(date, stock, sectors[stock], window) for stock in names]
        result = tuple(scale(row, past) for row in compare(rows))
        past.append({row.stock: row.residual for row in result if row.residual is not None})
        if date >= start:
            yield result

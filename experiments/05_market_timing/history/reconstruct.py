"""Reconstruct decisions on normalized inputs. This module never reads future payouts."""

from collections import defaultdict, deque
from dataclasses import dataclass, replace
from datetime import date, timedelta, timezone
from importlib import import_module
from math import isfinite, prod
from pathlib import Path
import sys

# Bind the existing components by their numbered directories.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    p2 = import_module("03_return_decomposition.decomposition")
    p3 = import_module("04_stock_selection.selection")
    timing = import_module("05_market_timing.timing")
finally:
    sys.path.pop(0)


def valid_day(day):
    if not isinstance(day, str) or date.fromisoformat(day).isoformat() != day:
        raise ValueError(f"Expected an exchange date, got {day!r}")
    return day


def known_on(timestamp):
    """Convert a documented publication instant to the exchange's end-of-day cutoff."""
    if timestamp.utcoffset() is None:
        raise ValueError("Publication timestamp needs a time zone")
    india = timezone(timedelta(hours=5, minutes=30))
    return timestamp.astimezone(india).date().isoformat()


@dataclass(frozen=True)
class Change:
    """One verified primary listing, or a removal (sector=None). Dates are local to India."""
    effective: str
    known: str
    stock: str
    issuer: str
    sector: str | None


@dataclass(frozen=True)
class Adjustment:
    """Verified multiplier applied to closes strictly before the ex-date."""
    effective: str
    known: str
    stock: str
    event: str
    multiplier: float


def schedule(records, key):
    batches = defaultdict(list)
    seen = set()
    for item in records:
        identity = (key(item), valid_day(item.effective), valid_day(item.known))
        if identity in seen or not item.stock.strip():
            raise ValueError(f"Duplicate or ambiguous event {identity}")
        seen.add(identity)
        batches[max(item.effective, item.known)].append(item)
    return deque(sorted(batches.items()))


def rosters(calendar, changes, checkpoints):
    """Check primary stock-to-sector maps against independently supplied snapshots."""
    if not calendar or not set(checkpoints).issubset(calendar):
        raise ValueError("Missing calendar or checkpoint session")
    changes = tuple(changes)
    owners = {}
    for change in changes:
        if (not change.issuer.strip() or (change.sector is not None and not change.sector.strip())
                or owners.setdefault(change.stock, change.issuer) != change.issuer):
            raise ValueError(f"Unresolved issuer or sector for {change.stock}")
    pending = schedule(changes, lambda c: c.stock)
    previous = ""
    current = {}
    for i, day in enumerate(calendar):
        if valid_day(day) <= previous:
            raise ValueError("Calendar out of order")
        verify = (not i or i == len(calendar) - 1 or previous[:4] != day[:4]
                  or calendar[i + 1][:7] != day[:7])
        while pending and pending[0][0] <= day:
            _, batch = pending.popleft()
            for item in sorted(batch, key=lambda x: (x.effective, x.known)):
                older = current.get(item.stock)
                if older and (item.effective, item.known) <= (older.effective, older.known):
                    continue
                if item.sector is None and (older is None or older.sector is None):
                    raise ValueError(f"Unmatched removal {item.stock}")
                current[item.stock] = item
                verify = True
        members = {s: c.sector for s, c in current.items() if c.sector is not None}
        if not members or len({owners[s] for s in members}) != len(members):
            raise ValueError(f"Missing roster or multiple primary shares on {day}")
        if (verify or day in checkpoints) and members != checkpoints.get(day):
            raise ValueError(f"Missing or conflicting roster confirmation on {day}")
        yield day, members
        previous = day


def comparisons(calendar, sessions, changes, checkpoints, adjustments):
    """Reprice only the current lookback. Previously emitted comparisons stay frozen."""
    if set(calendar) != set(sessions):
        raise ValueError("Session coverage mismatch")
    actions = tuple(adjustments)
    ex_dates = {}
    for item in actions:
        if (not item.event.strip() or isinstance(item.multiplier, bool)
                or not isfinite(item.multiplier) or item.multiplier <= 0
                or ex_dates.setdefault((item.stock, item.event), item.effective) != item.effective):
            raise ValueError("Unverified adjustment")
    pending = schedule(actions, lambda a: (a.stock, a.event))
    known = defaultdict(dict)
    past = deque(maxlen=130)
    window = deque(maxlen=21)
    for i, (day, sectors) in enumerate(rosters(calendar, changes, checkpoints)):
        while pending and pending[0][0] <= day:
            _, batch = pending.popleft()
            for item in sorted(batch, key=lambda a: a.known):
                known[item.stock][item.event] = item
        window.append(sessions[day])
        observations = list(window)
        rows = []
        for stock, sector in sorted(sectors.items()):
            row = p2.screen(day, stock, sector, observations)
            if row.observed_return is not None and stock in known:
                factor = prod(a.multiplier for a in known[stock].values()
                              if calendar[i-5] < a.effective <= day)
                if factor != 1:
                    start = observations[-6][stock].close * factor
                    row = replace(row, observed_return=observations[-1][stock].close / start - 1)
            rows.append(row)
        result = tuple(p2.scale(row, past) for row in p2.compare(rows))
        past.append({r.stock: r.residual for r in result if r.residual is not None})
        yield day, result


@dataclass(frozen=True)
class Plan:
    decision: timing.Decision
    holding: tuple[str, ...]
    targets: tuple[p3.Target, ...]


def plans(calendar, sessions, changes, checkpoints, adjustments):
    calendar = tuple(calendar)
    if len(calendar) < 156:
        raise ValueError("Need 150 preceding sessions, a decision and five holding sessions")
    if calendar[150] not in checkpoints or calendar[-6] not in checkpoints:
        raise ValueError("Missing first or last decision checkpoint")
    rows = comparisons(calendar, sessions, changes, checkpoints, adjustments)
    for i, ranked in enumerate(p3.decisions(rows)):
        if i < 150 or i + 5 >= len(calendar):
            continue
        stocks = (timing.Stock(t.scores.stock, t.scores.sector, t.scores.raw)
                  for t in ranked.targets)
        decision = timing.decide(ranked.date, i - 150, stocks)
        picks = sorted(t.scores.stock for t in ranked.targets if t.weight("R"))
        if tuple(picks) != decision.picks:
            raise ValueError(f"Ranking mismatch on {ranked.date}")
        yield Plan(decision, calendar[i+1:i+6], ranked.targets)

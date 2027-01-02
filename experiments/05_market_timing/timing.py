"""Decide at the close from the common P3 eligible set alone."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from math import fsum, isfinite


HORIZON = 5
MIN_GROUP = 6


@dataclass(frozen=True)
class Stock:
    stock: str
    sector: str
    raw: float


@dataclass(frozen=True)
class Decision:
    date: str
    index: int
    count: int
    pick_count: int
    mean_raw: float | None
    opportunity: bool
    active: bool
    reason: str
    picks: tuple[str, ...]


def decide(day, index, stocks):
    if date.fromisoformat(day).isoformat() != day or type(index) is not int or index < 0:
        raise ValueError(f"Invalid decision date or index: {day}, {index}")
    groups = defaultdict(list)
    seen = set()
    ordered = []
    for row in stocks:
        if (not isinstance(row.stock, str) or not row.stock.strip() or row.stock in seen
                or not isinstance(row.sector, str) or not row.sector.strip()
                or row.raw is None or isinstance(row.raw, bool) or not isfinite(row.raw) or row.raw < -1):
            raise ValueError(f"Invalid eligible stock on {day}: {row}")
        seen.add(row.stock)
        groups[row.sector].append(row)
        ordered.append(row)
    if not ordered:
        return Decision(day, index, 0, 0, None, False, False, "empty universe", ())
    picks = []
    for group in groups.values():
        if len(group) < MIN_GROUP:
            raise ValueError(f"Eligible set contains a small sector on {day}")
        group.sort(key=lambda row: (row.raw, row.stock))
        picks.extend(row.stock for row in group[:len(group) // 5])
    ordered.sort(key=lambda row: row.stock)
    mean_raw = fsum(row.raw for row in ordered) / len(ordered)
    active = mean_raw < 0
    return Decision(day, index, len(ordered), len(picks), mean_raw, True, active,
                    "decline" if active else "nonnegative mean", tuple(sorted(picks)))

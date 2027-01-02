"""Paired full-capital returns, conditional entry and dependence checks."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Context, Decimal, localcontext
from math import ceil, fsum, isfinite
from random import Random

if __package__:
    from .timing import HORIZON, Decision
else:
    from timing import HORIZON, Decision


CAPITAL = Decimal("10000000")
MONEY_TOLERANCE = Decimal("0.000001")
TOLERANCE = 1e-12
SEED = 202401
DRAWS = 5000
BLOCKS = (20, 10, 40)
POLICIES = ("G", "C", "A", "M")
COMPARISONS = ("G-C", "G-A", "G-M")
EVIDENCE = "Development only"


@dataclass(frozen=True)
class Account:
    date: str
    case: str
    target_count: int
    filled: int
    unfilled: int
    unresolved: int
    provisional: bool
    gross_profit: Decimal
    net_profit: Decimal
    entry_cost: Decimal
    exit_cost: Decimal
    committed: Decimal
    cash: Decimal
    claim_value: Decimal
    gross: float
    net: float
    downside_net: float

    def verify(self, decision):
        counts = (self.target_count, self.filled, self.unfilled, self.unresolved)
        money = (self.gross_profit, self.net_profit, self.entry_cost, self.exit_cost,
                 self.committed, self.cash, self.claim_value)
        if (self.date != decision.date or self.case not in ("base", "high")
                or any(type(n) is not int or n < 0 for n in counts)
                or self.target_count != decision.pick_count
                or self.filled + self.unfilled != self.target_count
                or self.unresolved > self.filled
                or not all(x.is_finite() for x in money)
                or any(x < 0 for x in money[2:])
                or self.committed > CAPITAL
                or type(self.provisional) is not bool
                or self.provisional != bool(self.claim_value)
                or bool(self.unresolved) != bool(self.claim_value)
                or not all(isfinite(x) for x in (self.gross, self.net, self.downside_net))):
            raise ValueError(f"Invalid {self.case} account on {self.date}")
        with localcontext(Context(prec=40)):
            if (abs(self.gross_profit - self.entry_cost - self.exit_cost - self.net_profit) > MONEY_TOLERANCE
                    or abs(self.cash + self.claim_value - CAPITAL - self.net_profit) > MONEY_TOLERANCE
                    or abs(self.gross - float(self.gross_profit / CAPITAL)) > TOLERANCE
                    or abs(self.net - float(self.net_profit / CAPITAL)) > TOLERANCE
                    or abs(self.downside_net - float((self.net_profit - self.claim_value) / CAPITAL)) > TOLERANCE):
                raise ValueError(f"Accounting mismatch on {self.date} ({self.case})")
            if not self.filled:
                if (any(money[:5]) or self.claim_value or self.cash != CAPITAL
                        or any((self.gross, self.net, self.downside_net))):
                    raise ValueError(f"Cash-only account has trading activity on {self.date}")
                return
            principal = self.committed - self.entry_cost
            sale_mark = principal + self.gross_profit - self.claim_value
            if principal <= 0 or sale_mark < -MONEY_TOLERANCE:
                raise ValueError(f"Impossible purchase or sale value on {self.date}")
            if self.unresolved == self.filled and (abs(sale_mark) > MONEY_TOLERANCE or self.exit_cost):
                raise ValueError(f"Unresolved positions produced a sale on {self.date}")

    @property
    def claim_fraction(self):
        return float(self.claim_value / CAPITAL)


@dataclass(frozen=True)
class Row:
    decision: Decision
    base: Account
    high: Account

    @property
    def group(self):
        return self.decision.date[:4], self.decision.index % HORIZON


def join(decisions, accounts):
    decisions = tuple(decisions)
    if not decisions:
        raise ValueError("Empty decision calendar")
    by_key = {}
    for account in accounts:
        key = account.date, account.case
        if key in by_key:
            raise ValueError(f"Duplicate account: {key}")
        by_key[key] = account
    rows = []
    previous = ""
    for index, decision in enumerate(decisions):
        if (type(decision.index) is not int or decision.index != index or decision.date <= previous
                or date.fromisoformat(decision.date).isoformat() != decision.date
                or type(decision.count) is not int or type(decision.pick_count) is not int
                or type(decision.opportunity) is not bool or type(decision.active) is not bool
                or decision.opportunity != (decision.pick_count > 0)
                or decision.opportunity != (decision.count > 0)
                or decision.pick_count != len(decision.picks)
                or len(set(decision.picks)) != decision.pick_count
                or not 0 <= decision.pick_count <= decision.count // 5
                or (decision.mean_raw is None) != (decision.count == 0)
                or (decision.mean_raw is not None and not isfinite(decision.mean_raw))
                or decision.active != (decision.opportunity and decision.mean_raw < 0)):
            raise ValueError(f"Invalid decision sequence on {decision.date}")
        previous = decision.date
        pair = []
        for case in ("base", "high"):
            account = by_key.pop((decision.date, case), None)
            if account is None:
                raise ValueError(f"Missing {case} account on {decision.date}")
            account.verify(decision)
            pair.append(account)
        rows.append(Row(decision, *pair))
    if by_key:
        raise ValueError(f"Unexpected accounts: {list(by_key)[:3]}")
    return tuple(rows)


def average(values):
    values = tuple(values)
    return fsum(values) / len(values) if values else None


def group_probabilities(rows):
    counts = defaultdict(lambda: [0, 0])
    for row in rows:
        counts[row.group][0] += row.decision.active
        counts[row.group][1] += row.decision.opportunity
    return {group: active / eligible if eligible else 0.0
            for group, (active, eligible) in counts.items()}


def weights(row, probabilities):
    decision = row.decision
    return {"G": int(decision.active), "C": 0, "A": int(decision.opportunity),
            "M": probabilities[row.group] if decision.opportunity else 0.0}


def differences(returns):
    return {key: returns["G"] - returns[key[-1]] for key in COMPARISONS}


def adverse_difference(active, benchmark, net, unresolved):
    spread = active - benchmark
    return spread * net - max(spread, 0) * unresolved


@dataclass(frozen=True)
class Means:
    returns: dict[str, float]
    differences: dict[str, float]
    pooled_random: float


def paired_means(rows, case="base"):
    """Use original groups even for repeated or omitted calendar rows."""
    if case not in ("base", "high", "adverse"):
        raise ValueError(f"Unknown return case {case}")
    rows = tuple(rows)
    if not rows:
        return None
    groups = defaultdict(list)
    for row in rows:
        groups[row.group].append(row)
    all_returns, active_returns, random_returns = [], [], []
    adverse = {key: [] for key in COMPARISONS}
    active = eligible = 0
    for group in groups.values():
        n_active = sum(row.decision.active for row in group)
        n_eligible = sum(row.decision.opportunity for row in group)
        active += n_active
        eligible += n_eligible
        p = n_active / n_eligible if n_eligible else 0.0
        accounts = [row.high if case == "high" else row.base for row in group]
        total = fsum(account.net for account in accounts)
        selected = fsum(account.net for row, account in zip(group, accounts) if row.decision.active)
        all_returns.append(total)
        active_returns.append(selected)
        random_returns.append(p * total)
        if case == "adverse":
            for row, account in zip(group, accounts):
                g = int(row.decision.active)
                for key, w in zip(COMPARISONS, (0, 1, p)):
                    adverse[key].append(adverse_difference(g, w, account.net, account.claim_fraction))
    n = len(rows)
    returns = {"G": fsum(active_returns) / n, "C": 0.0,
               "A": fsum(all_returns) / n, "M": fsum(random_returns) / n}
    spreads = ({key: fsum(values) / n for key, values in adverse.items()}
               if case == "adverse" else differences(returns))
    # Adverse spreads use pair-specific recovery. Display full write-down
    # policy returns through risk_summary, separately from these spreads.
    return Means(returns, spreads, returns["A"] * active / eligible if eligible else 0.0)


def block_indices(n, length, starts):
    if n <= 0 or length <= 0 or len(starts) != ceil(n / length) or any(not 0 <= i < n for i in starts):
        raise ValueError("Invalid block sample")
    return tuple((start + j) % n for start in starts for j in range(length))[:n]


def percentile(sorted_values, p):
    position = (len(sorted_values) - 1) * p
    lower = int(position)
    return sorted_values[lower] + (position - lower) * (sorted_values[ceil(position)] - sorted_values[lower])


def intervals(rows, length, draws=DRAWS, seed=SEED):
    rows = tuple(rows)
    if not rows or draws < 2 or length <= 0:
        raise ValueError("Invalid bootstrap settings")
    rng = Random(seed)
    results = {key: [] for key in COMPARISONS}
    n = len(rows)
    for _ in range(draws):
        starts = tuple(rng.randrange(n) for _ in range(ceil(n / length)))
        sampled = tuple(rows[i] for i in block_indices(n, length, starts))
        values = paired_means(sampled).differences
        for key in COMPARISONS:
            results[key].append(values[key])
    for values in results.values():
        values.sort()
    return {key: (percentile(values, .025), percentile(values, .975))
            for key, values in results.items()}


def variation(rows):
    return len({row.decision.active for row in rows if row.decision.opportunity}) == 2


def episodes(rows):
    runs = []
    for row in rows:
        if row.decision.active:
            i = row.decision.index
            if runs and runs[-1][-1] + 1 == i:
                runs[-1].append(i)
            else:
                runs.append([i])
    return tuple(tuple(run) for run in runs)


@dataclass(frozen=True)
class Omission:
    method: str
    episode_dates: tuple[str, ...]
    omitted_dates: tuple[str, ...]
    remaining: int
    active: int
    varies: bool
    means: Means | None
    active_mean: float | None


def omissions(rows):
    rows = tuple(rows)
    results = []
    by_index = {row.decision.index: row.decision.date for row in rows}
    for run in episodes(rows):
        for method, padding in (("episode", 0), ("overlap", HORIZON - 1)):
            removed = tuple(row for row in rows if run[0] - padding <= row.decision.index <= run[-1] + padding)
            remaining = tuple(row for row in rows if not run[0] - padding <= row.decision.index <= run[-1] + padding)
            active = [row.base.net for row in remaining if row.decision.active]
            results.append(Omission(method, tuple(by_index[i] for i in run),
                                    tuple(row.decision.date for row in removed), len(remaining),
                                    len(active), variation(remaining), paired_means(remaining), average(active)))
    return tuple(results)


def offsets(rows):
    rows = tuple(rows)
    return {i: tuple(row for row in rows if row.decision.index % HORIZON == i)
            for i in range(HORIZON)}


def risk_summary(rows, policy, case="base", probabilities=None):
    if case not in ("base", "high") or policy not in POLICIES:
        raise ValueError(f"Unknown risk policy or cost case: {policy}, {case}")
    rows = tuple(rows)
    probabilities = group_probabilities(rows) if probabilities is None else probabilities
    positions = [(getattr(row, case), weights(row, probabilities)[policy]) for row in rows]
    ordered = sorted((weight * account.net, account.date) for account, weight in positions)

    def total(field):
        return fsum(weight * getattr(account, field) for account, weight in positions)

    with localcontext(Context(prec=40)):
        money = {key: sum((Decimal(str(w)) * getattr(a, key) for a, w in positions), Decimal(0))
                 for key in ("committed", "entry_cost", "exit_cost", "claim_value")}
    return dict(dates=len(rows), mean=average(v for v, _ in ordered),
                downside=average(w * a.downside_net for a, w in positions),
                gross=average(w * a.gross for a, w in positions),
                worst_date=ordered[0][1] if ordered else None,
                worst=ordered[0][0] if ordered else None,
                tail=average(v for v, _ in ordered[:ceil(.05 * len(ordered))]),
                filled=total("filled"), targets=total("target_count"), unresolved=total("unresolved"),
                provisional_dates=sum(bool(w and a.provisional) for a, w in positions), **money)


def numerical_criteria(base, high, adverse, confidence, offset_means, episode_results,
                       *, checks_passed=True):
    """Evaluate numerical requirements separately from source admission."""
    if not checks_passed:
        return "Blocked", ["Source or accounting verification failed"]
    offset_means = tuple(offset_means)
    episode_results = tuple(episode_results)
    if len(offset_means) != HORIZON:
        raise ValueError("Expected five original offsets")
    methods = defaultdict(set)
    for item in episode_results:
        if not item.episode_dates or item.method in methods[item.episode_dates]:
            raise ValueError("Missing episode dates or duplicate omission")
        methods[item.episode_dates].add(item.method)
        if item.varies and item.means is None:
            raise ValueError("Missing omission estimates")
    if any(pair != {"episode", "overlap"} for pair in methods.values()):
        raise ValueError("Each episode requires both omission methods")
    values = [base, high, adverse]
    values.extend(item for item in offset_means if item is not None)
    values.extend(item.means.differences for item in episode_results if item.means is not None)
    if (any(set(item) != set(COMPARISONS) or not all(isfinite(v) for v in item.values()) for item in values)
            or set(confidence) != set(COMPARISONS)
            or any(not isfinite(lo) or not isfinite(hi) or lo > hi for lo, hi in confidence.values())):
        raise ValueError("Invalid numerical criteria inputs")
    if any(item is None for item in offset_means) or any(not item.varies for item in episode_results):
        return "Inconclusive", ["Insufficient variation"]
    if not episode_results:
        raise ValueError("Missing episode checks for a sample with active decisions")
    failed = [key for key in COMPARISONS if base[key] <= TOLERANCE]
    if failed:
        return "No support", failed
    failed = [f"20-session lower bound {key}" for key in COMPARISONS if confidence[key][0] <= TOLERANCE]
    for name, means in (("high cost", high), ("adverse", adverse)):
        failed.extend(f"{name} {key}" for key in COMPARISONS if means[key] <= TOLERANCE)
    for item in episode_results:
        failed.extend(f"{item.method} {item.episode_dates[0]} {key}" for key in COMPARISONS
                      if item.means.differences[key] <= TOLERANCE)
    if sum(all(means[key] > TOLERANCE for key in COMPARISONS) for means in offset_means) < 4:
        failed.append("Fewer than four jointly positive offsets")
    return ("Inconclusive", failed) if failed else ("Worth forward validation", [])

"""Rebuild decisions and accounts against the known 2024–25 development study only."""

from dataclasses import asdict
from decimal import Context, Decimal, localcontext
from importlib import import_module
import json
from pathlib import Path
import sys

from .pricing import account, ev
from .reconstruct import Change, plans

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "04_stock_selection")]
try:
    selection_run = import_module("04_stock_selection.run")
    timing_run = import_module("05_market_timing.run")
finally:
    del sys.path[:2]


def locked_bytes(study):
    """Lock all order inputs, including the calendar and turnover for each selected name."""
    rows = []
    for plan in study:
        orders = [(t.scores.stock, str(t.scores.turnover), 1, t.K)
                  for t in plan.targets if t.weight("R")]
        rows.append(dict(decision=asdict(plan.decision), holding=plan.holding, orders=orders))
    return json.dumps(rows, sort_keys=True, allow_nan=False).encode()


def compare_accounts(actual, expected):
    if len(actual) != len(expected):
        raise ValueError("Missing account")
    for a, b in zip(actual, expected, strict=True):
        fields = asdict(b)
        for name, value in asdict(a).items():
            original = fields[name]
            if isinstance(value, Decimal):
                match = abs(value - original) <= ev.MONEY_TOLERANCE
            elif isinstance(value, float):
                match = abs(value - original) <= ev.TOLERANCE
            else:
                match = value == original
            if not match:
                raise ValueError(f"Account mismatch {a.date} {a.case} {name}")


def replay():
    with localcontext(Context(prec=40)):
        return _replay()


def _replay():
    sectors, sessions = selection_run.p2.load()
    calendar = tuple(sessions)
    # The intentionally fixed development cohort already excludes the secondary share class.
    initial = [Change(calendar[0], calendar[0], s, s, sector) for s, sector in sectors.items()]
    checkpoints = dict.fromkeys(calendar, sectors)
    # The known P2 inputs have already been adjusted. Never apply a second adjustment.
    study = tuple(plans(calendar, sessions, initial, checkpoints, ()))
    decisions = tuple(p.decision for p in study)
    frozen = locked_bytes(study)
    sources, _ = timing_run.read_inputs(timing_run.P3)
    if timing_run.load_decisions(sources["decisions.csv"]) != decisions:
        raise ValueError("Reconstructed decisions differ from pinned development decisions")
    eligible = {(p.decision.date, t.scores.stock): t for p in study for t in p.targets}
    count = len(eligible)
    for row in timing_run.records(sources["decisions.csv"]):
        target = eligible.pop((row["date"], row["stock"]))
        if (target.scores.raw != float(row["raw"]) or target.scores.sector != row["sector"]
                or target.scores.turnover != Decimal(row["turnover"])
                or abs(target.weight("R") - Decimal(row["weight_R"])) > Decimal("1e-12")):
            raise ValueError(f"Unmatched eligible record {row['date']} {row['stock']}")
    if eligible or count != 112028:
        raise ValueError("Development eligibility mismatch")
    prices = selection_run.attach_prices(sessions)
    fees = selection_run.execution.fee_rate
    accounts = [account(p, prices, case, fees) for p in study for case in ("base", "high")]
    if locked_bytes(study) != frozen:
        raise ValueError("Order inputs changed after the lock")
    saved = [timing_run.parse_account(row) for row in timing_run.records(sources["date_accounts.csv"])
             if row["portfolio"] == "R"]
    compare_accounts(accounts, sorted(saved, key=lambda a: (a.date, a.case)))
    rows = ev.join(decisions, accounts)
    analysis = timing_run.analyse(rows)
    timing_run.verify_development(rows, analysis)
    return dict(label=ev.EVIDENCE, lock=timing_run.digest(frozen), decisions=len(rows),
                eligible=count, picks=sum(d.pick_count for d in decisions),
                active=sum(d.active for d in decisions), accounts=len(accounts),
                base_bp={k: round(v*10000, 3) for k, v in analysis[0]["base"].returns.items()},
                high_bp=round(analysis[0]["high"].returns["G"]*10000, 3),
                failed=analysis[-1])


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))

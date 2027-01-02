"""Run protocol 1 on the pinned P2 sample and publish a completed report."""

import csv
import hashlib
import json
import platform
import sys
from collections import Counter, defaultdict
from dataclasses import asdict, fields
from decimal import Context, Decimal, getcontext, localcontext
from importlib import import_module
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory

import execution
import selection


HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "outputs"
P2 = HERE.parent / "03_return_decomposition"
# Experiment 01 also has a study.py. Bind this experiment by its directory
# even when the earlier study is already loaded in the same interpreter.
sys.path[:0] = [str(HERE.parent), str(P2)]
try:
    study = import_module(f"{HERE.name}.study")
    import historical as p2
    from decomposition import decompose
finally:
    del sys.path[:2]


FIRST = "2024-09-24"
LAST = "2025-12-23"
CASES = ("base", "high")
ACCOUNT_NAMES = (*selection.PORTFOLIOS, selection.MATCHED)


def check(label, actual, expected):
    if actual != expected:
        raise ValueError(f"Preflight {label}: expected {expected}, got {actual}")


def load_decisions(sectors, sessions):
    calendar = tuple(sessions)
    check("source sessions", len(calendar), 466)
    counts = Counter()

    def comparisons():
        for rows in decompose(sectors, sessions.items()):
            counts.update(rows=len(rows), dates=1,
                          full=sum(row.residual is not None for row in rows),
                          scaled=sum(row.scaled_residual is not None for row in rows))
            yield rows[0].date, rows

    decisions = [decision for decision in selection.decisions(comparisons())
                 if FIRST <= decision.date <= LAST]
    check("P2 counts", dict(counts), dict(rows=227500, dates=455, full=188086, scaled=114502))
    check("dates", tuple(d.date for d in decisions), calendar[calendar.index(FIRST):-5])
    check("date count", len(decisions), 311)
    check("last date", decisions[-1].date, LAST)
    check("common observations", sum(len(d.targets) for d in decisions), 112028)
    check("common names", len({t.scores.stock for d in decisions for t in d.targets}), 423)
    groups = [len({t.scores.sector for t in d.targets}) for d in decisions]
    check("sector groups", (sum(groups), min(groups), max(groups)), (5325, 17, 18))
    sizes = [len(d.targets) for d in decisions]
    check("daily size", (min(sizes), max(sizes)), (337, 378))
    picks = [d.K for d in decisions]
    check("targets", (sum(picks), min(picks), max(picks)), (20008, 61, 68))
    check("endpoints", (sizes[0], picks[0], sizes[-1], picks[-1]), (371, 67, 337, 61))
    check("offsets", [len(decisions[i::5]) for i in range(5)], [63, 62, 62, 62, 62])
    check("first offsets", [d.date for d in decisions[:5]],
          ["2024-09-24", "2024-09-25", "2024-09-26", "2024-09-27", "2024-09-30"])
    check("last entry/exit", (calendar[-5], calendar[-1]), ("2025-12-24", "2025-12-31"))
    return calendar, list(zip(range(calendar.index(FIRST), len(calendar) - 5), decisions)), counts


def attach_prices(sessions, data=p2.DATA):
    """Join raw source prices to already verified dated P2 identities."""
    import duckdb

    paths = [data / name for name in ("nse_2024.parquet", "nse_2025.parquet")]
    lookup = {(date, obs.ticker): (stock, obs)
              for date, day in sessions.items() for stock, obs in day.items()}
    check("unique verified ticker matches", len(lookup), sum(map(len, sessions.values())))
    prices = {date: {} for date in sessions}
    with duckdb.connect() as connection:
        cursor = connection.execute("""
            SELECT date::VARCHAR, symbol, series, open, adj_factor_cumulative, adj_close
            FROM read_parquet(?)
            WHERE date >= ?::DATE AND series IN ('EQ','BE','BZ') AND volume > 0
            ORDER BY date, symbol
        """, [list(map(str, paths)), p2.FIRST_SESSION])
        matched = set()
        while batch := cursor.fetchmany(25000):
            for date, ticker, series, opening, factor, closing in batch:
                key = date, ticker
                if key not in lookup:
                    continue
                if key in matched:
                    raise ValueError(f"Duplicate source quote {key}")
                stock, obs = lookup[key]
                if closing != obs.close or series != obs.series:
                    raise ValueError(f"Source disagreement {key}")
                prices[date][stock] = execution.Quote(
                    ticker, series, Decimal(str(opening)), Decimal(str(factor)), Decimal(str(closing)))
                matched.add(key)
    if len(matched) != len(lookup):
        raise ValueError(f"Missing source quote {next(iter(lookup.keys() - matched))}")
    # P2 verified the first read. Opening prices and adjustment factors come
    # from this second read, which must still use the same source vintage.
    for path in paths:
        check(f"source hash for {path.name}", digest(path), p2.HASHES[path.name])
    return prices


def check_quotes(calendar, decisions, prices):
    counts = Counter()
    for day, decision in decisions:
        for target in decision.targets:
            stock = target.scores.stock
            a, b = (prices[calendar[day + offset]].get(stock) for offset in (1, 5))
            counts[a.series if a else None, b.series if b else None] += 1
    check("entry and exit availability", dict(counts),
          {("EQ", "EQ"): 112007, ("EQ", "BE"): 8, ("EQ", None): 8,
           ("BE", "BE"): 3, (None, None): 2})
    return counts


class Csv:
    def __init__(self, folder, name, columns):
        self.file = (folder / name).open("w", newline="", encoding="utf-8")
        self.writer = csv.DictWriter(self.file, fieldnames=columns)
        self.writer.writeheader()

    def __enter__(self):
        return self.writer.writerow

    def __exit__(self, *args):
        self.file.close()


def decision_records(folder, rows):
    columns = ("date", "stock", "sector", "turnover", "raw", "scaled_raw", "scaled_peer",
               "rank_R", "rank_Z", "rank_P", "n", "k", "K", "weight_R", "weight_Z",
               "weight_P", "weight_D", "matched_probability")
    with Csv(folder, "decisions.csv", columns) as write:
        for _, decision in rows:
            for target in decision.targets:
                write(dict(date=decision.date, **asdict(target.scores),
                           **dict(zip(("rank_R", "rank_Z", "rank_P"), target.ranks)),
                           n=target.n, k=target.k, K=target.K,
                           **{f"weight_{name}": target.weight(name) for name in (*selection.RANKED, "D")},
                           matched_probability=target.weight(selection.MATCHED)))


TICKET_FIELDS = tuple(field.name for field in fields(execution.Ticket))
TICKET_EXTRA = ("purchase", "sale", "claim", "unused", "gross", "net", "costs")
TICKET_COLUMNS = ("case", "offset", "portfolio", "date", "entry", "exit", *TICKET_FIELDS, *TICKET_EXTRA)


def ticket_record(write, case, offset, portfolio, date, dates, ticket):
    row = {key: getattr(ticket, key) for key in (*TICKET_FIELDS, *TICKET_EXTRA)}
    row["marks"] = "|".join(map(str, ticket.marks))
    row["stale"] = "|".join(str(int(value)) for value in ticket.stale)
    write(dict(case=case, offset=offset, portfolio=portfolio, date=date, entry=dates[0], exit=dates[-1], **row))


def paired_study(folder, calendar, decisions, prices, write_ticket):
    results = []
    totals = defaultdict(Counter)
    years = defaultdict(list)
    base_sectors = Counter()
    account_columns = tuple(study.account_row(study.Account(study.CAPITAL, ())))
    diff_columns = tuple(label for label, _, _ in study.COMPARISONS)
    fields = ("date", *[f"{case}_{label}" for case in CASES for label in diff_columns],
              *[f"adverse_P-{name}" for name in study.BENCHMARKS])
    with Csv(folder, "date_accounts.csv", ("date", "case", "portfolio", *account_columns)) as write_account, \
         Csv(folder, "sector_accounts.csv", ("date", "case", "portfolio", "sector", "net_profit", "committed")) as write_sector, \
         Csv(folder, "date_comparisons.csv", fields) as write_diff:
        for day, decision in decisions:
            dates, days = study.window(calendar, day, prices, decision.date)
            scenarios = {}
            for case in CASES:
                accounts = study.paired(decision, dates, days, case == "high")
                scenarios[case] = accounts
                # All common names already have a ranked-size ticket in Matched.
                for name in (selection.MATCHED, "D"):
                    for ticket, _ in accounts[name].entries:
                        ticket_record(write_ticket, case, "", name, decision.date, dates, ticket)
                for name, account in accounts.items():
                    study.ensure_no_resumption(account, (prices[d] for d in calendar[day + 6:]))
                    row = study.account_row(account)
                    write_account(dict(date=decision.date, case=case, portfolio=name, **row))
                    totals[case, name].update(row)
                    totals[case, name]["positive_days"] += int(row["net"] > 0)
                    key = case, name, decision.date[:4]
                    years[key].append(row["net"])
                sector = study.sector_rows(decision, accounts)
                for (name, group), (profit, committed) in sorted(sector.items()):
                    write_sector(dict(date=decision.date, case=case, portfolio=name,
                                      sector=group, net_profit=profit, committed=committed))
                    if case == "base":
                        if name == "P":
                            base_sectors[group] += profit
                        elif name == "R":
                            base_sectors[group] -= profit
            row = study.compare(decision.date, scenarios["base"], scenarios["high"])
            results.append(row)
            write_diff(dict(date=row.date,
                            **{f"{case}_{label}": getattr(row, case)[a] - getattr(row, case)[b]
                               for case in CASES for label, a, b in study.COMPARISONS},
                            **{f"adverse_{label}": value for label, value in row.adverse.items()}))
    return results, totals, years, base_sectors


def reinvest(folder, calendar, decisions, prices, write_ticket):
    rows = []
    with Csv(folder, "schedule_balances.csv",
             ("case", "offset", "portfolio", "date", "cash", "active", "frozen",
              "value", "downside_value", "provisional")) as write:
        for case in CASES:
            for offset in range(5):
                subset = decisions[offset::5]
                dates_by_signal = {decision.date: calendar[day + 1:day + 6] for day, decision in subset}
                for name in selection.PORTFOLIOS:
                    def record(date, ticket):
                        ticket_record(write_ticket, case, offset, name, date, dates_by_signal[date], ticket)
                    balances = study.schedule(subset, calendar, prices, name, case == "high",
                                              record_ticket=record)
                    for balance in balances:
                        write(dict(case=case, offset=offset, portfolio=name, **asdict(balance),
                                   value=balance.value, downside_value=balance.downside_value,
                                   provisional=balance.frozen > 0))
                    last = balances[-1]
                    rows.append((case, offset, name, last.value, last.cash, last.frozen,
                                 study.drawdown([b.value for b in balances]),
                                 study.drawdown([b.downside_value for b in balances])))
    return rows


def bp(value):
    return f"{value * 10000:+.3f}"


def report(results, totals, years, sectors, schedules, prices_count, counts, settings):
    base = study.differences(results)
    high = study.differences(results, "high")
    adverse = {f"P-{name}": [row.adverse[f"P-{name}"] for row in results] for name in study.BENCHMARKS}
    means = lambda data: {label: mean(values) for label, values in data.items()}
    average, expensive, downside = map(means, (base, high, adverse))
    confidence = {length: study.intervals(base, length) for length in study.BLOCKS}
    offsets = study.offset_means(base)
    label, reasons = study.verdict(average, expensive, downside, confidence[20], offsets)
    N = len(results)
    attribution = {name: float(profit / (study.CAPITAL * N)) for name, profit in sectors.items()}
    if abs(sum(attribution.values()) - average["P-R"]) > selection.TOLERANCE:
        raise ArithmeticError("Sector attribution does not reconcile")
    lines = ["Problem 3 | Protocol 1 | Fixed February 2024 sample",
             f"{N} dates, {results[0].date} to {results[-1].date}; capital INR {study.CAPITAL:,}",
             f"P2 rows {counts['rows']:,}; full {counts['full']:,}; scaled {counts['scaled']:,}; eligible 112,028",
             f"Preflight quote matches {prices_count:,}; 20,008 ranked targets, 112,028 common observations",
             f"Decision: {label}", "Criteria failed: " + (", ".join(reasons) or "none"),
             "", "Paired differences (bp per five sessions; approximate 95% intervals)",
             "Difference | Base | High | Adverse | 20-session CI | 10-session CI | 40-session CI"]
    for key in average:
        ci = ["[" + ", ".join(bp(v) for v in confidence[length][key]) + "]" for length in study.BLOCKS]
        lines.append(" | ".join([key, bp(average[key]), bp(expensive[key]),
                                 bp(downside[key]) if key in downside else "-", *ci]))
    lines += ["", "Portfolio means (bp), strictly positive dates, worst date, turnover, break-even and headroom (bp of raw purchases)",
              "Case | Portfolio | Gross | Net | Downside | Positive dates % | Worst date/net bp | Turnover | Break-even | Headroom"]
    for case in CASES:
        for name in ACCOUNT_NAMES:
            t = totals[case, name]
            worst = min(results, key=lambda row: getattr(row, case)[name])
            raw = t["raw_cost"]
            lines.append(" | ".join(map(str, [case, name, bp(t["gross"]/N), bp(t["net"]/N),
                         bp(t["downside_net"]/N), f"{100*t['positive_days']/N:.2f}",
                         f"{worst.date} {bp(getattr(worst, case)[name])}", f"{t['turnover']/N:.4f}",
                         bp(t["gross_profit"]/raw) if raw else "-",
                         bp(t["net_profit"]/raw) if raw else "-"])))
    lines += ["", "Total cash accounting (INR); Matched counts and amounts are probability-weighted",
              "Case | Portfolio | Targets | Filled | Unfilled | Unresolved | Factor changes | Stale marks | Entry cost | Exit cost | Traded value | Committed | Claim value"]
    for case in CASES:
        for name in ACCOUNT_NAMES:
            t = totals[case,name]
            lines.append(" | ".join([case, name, *[f"{t[key]:,.4f}" for key in
                         ("target_count","filled","unfilled","unresolved","factor_changes","stale_marks")],
                         *[f"{t[key]:,.2f}" for key in
                           ("entry_cost","exit_cost","traded_value","committed","claim_value")]]))
    lines += ["", "Mean net bp by decision year", "Case | Portfolio | 2024 | 2025"]
    for case in CASES:
        for name in ACCOUNT_NAMES:
            lines.append(f"{case} | {name} | {bp(mean(years[case,name,'2024']))} | {bp(mean(years[case,name,'2025']))}")
    lines += ["", "Base paired means by offset (bp)", "Offset | " + " | ".join(average)]
    for offset, values in enumerate(offsets):
        lines.append(f"{offset} | " + " | ".join(bp(values[key]) for key in average))
    lines += ["", "Sector contributions to P-R (bp, largest absolute first)"]
    lines.extend(f"{name} | {bp(value)}" for name, value in sorted(attribution.items(), key=lambda item: (-abs(item[1]), item[0])))
    lines += ["", "Reinvestment schedules (INR); maximum drawdown includes initial capital",
              "Case | Offset | Portfolio | Ending value | Cash | Frozen | Drawdown % | Downside drawdown %"]
    for case, offset, name, value, cash, frozen, dd, downside_dd in schedules:
        lines.append(f"{case} | {offset} | {name} | {value:,.2f} | {cash:,.2f} | {frozen:,.2f} | {dd*100:.3f} | {downside_dd*100:.3f}")
    lines += ["", "Limitations: fixed membership, broad sectors, retrospective adjustments, daily-bar fill proxies,",
              "assumed slippage, approximate corporate actions and pre-income-tax returns. Suspended claims",
              "remain at last mark. Results with outstanding claims are provisional. Downside values",
              "assign zero to those claims. Explored sample only.",
              f"Python {settings['python']}; DuckDB {settings['duckdb']}; seed {study.SEED}."]
    return "\n".join(lines) + "\n"


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def publish(staged, output, summary, settings):
    """Publish a verified set of details before switching the summary pointer."""
    detail = staged / "details"
    files = {path.name: digest(path) for path in sorted(detail.iterdir())}
    manifest = dict(settings, files=files)
    # Derive the directory key before adding the pointer. Hash the actual
    # published summary, including that pointer, in the final manifest.
    identity = json.dumps(manifest, sort_keys=True) + "\n" + summary
    record = hashlib.sha256(identity.encode()).hexdigest()
    destination = output / "runs" / record
    summary += f"Detail record: runs/{record}/manifest.json\n"
    report = staged / "summary.txt"
    report.write_bytes(summary.encode())
    manifest["summary_sha256"] = digest(report)
    (detail / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n",
                                         encoding="utf-8", newline="\n")
    with p2.publication_lock(output):
        if destination.exists():
            for path in detail.iterdir():
                if digest(path) != digest(destination / path.name):
                    raise ValueError(f"Existing report is damaged: {path.name}")
        else:
            detail.rename(destination)
        report.replace(output / "summary.txt")
    return summary


def run(output=OUTPUT):
    with localcontext(Context(prec=40)):
        _run(output)


def _run(output):
    import duckdb

    derived = ("panel.csv.gz", "identity_changes.csv")
    sources = {**p2.HASHES, **{name: digest(p2.DATA / name) for name in derived}}
    sectors, sessions = p2.load()
    calendar, decisions, counts = load_decisions(sectors, sessions)
    prices = attach_prices(sessions)
    for name in (*derived, "members.csv"):
        check(f"source hash for {name}", digest(p2.DATA / name), sources[name])
    quote_counts = check_quotes(calendar, decisions, prices)
    settings = dict(protocol=1, python=platform.python_version(), duckdb=duckdb.__version__,
                    capital=str(study.CAPITAL), start=FIRST, end=LAST, horizon=selection.HORIZON,
                    history_windows=selection.HISTORY_WINDOWS, min_group=selection.MIN_GROUP,
                    selection_fraction="1/5", score_tolerance=selection.TOLERANCE, decimal_precision=getcontext().prec,
                    cap=str(execution.CAP), tier=str(execution.TIER),
                    slippage=[str(execution.LOW_SLIPPAGE), str(execution.HIGH_SLIPPAGE)], high_multiplier=2,
                    debit_fee=str(execution.DEBIT_FEE),
                    fees={date: [str(execution.fee_rate(date, buy)) for buy in (True, False)]
                          for date in ("2024-09-30", "2024-10-01")},
                    seed=study.SEED, draws=study.DRAW_COUNT, blocks=study.BLOCKS,
                    sources=sources,
                    p2_counts=dict(counts), quote_counts={str(key): val for key, val in sorted(quote_counts.items(), key=str)})
    output.mkdir(parents=True, exist_ok=True)
    runs = output / "runs"
    runs.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix=".run-", dir=output) as folder:
        staged = Path(folder)
        detail = staged / "details"
        detail.mkdir()
        decision_records(detail, decisions)
        print("Preflight passed; evaluating locked decisions.", flush=True)
        with Csv(detail, "tickets.csv", TICKET_COLUMNS) as write_ticket:
            results, totals, years, sector = paired_study(detail, calendar, decisions, prices, write_ticket)
            print("Paired study complete; running reinvestment schedules.", flush=True)
            schedules = reinvest(detail, calendar, decisions, prices, write_ticket)
        summary = report(results, totals, years, sector, schedules, sum(map(len, prices.values())), counts, settings)
        summary = publish(staged, output, summary, settings)
    print(summary)


if __name__ == "__main__":
    run()

"""Replay only the pinned P3 development results, publishing after verification."""

import csv
from collections import Counter, defaultdict
from dataclasses import asdict
from decimal import Context, Decimal, InvalidOperation, localcontext
import hashlib
import io
from itertools import groupby
import json
from math import isfinite
from pathlib import Path
import platform
import re
from tempfile import TemporaryDirectory

if __package__:
    from . import evaluation as ev
    from .timing import Stock, decide
else:
    import evaluation as ev
    from timing import Stock, decide


HERE = Path(__file__).resolve().parent
P3 = HERE.parent / "04_stock_selection" / "outputs"
OUTPUT = HERE / "outputs"
PINNED = {
    "decisions.csv": "34637fd2a0b9bbe26dfae8ebda0643b6921310a1a7a68f1a1788cdfa61174889",
    "date_accounts.csv": "942f4f20a226220cd328a815d7aeb86dda0476e07c9016a75682af2f280fced5",
}
SETTINGS = {
    "protocol": 1, "capital": "10000000", "horizon": 5, "history_windows": 26,
    "min_group": 6, "selection_fraction": "1/5", "decimal_precision": 40,
    "start": "2024-09-24", "end": "2025-12-23",
    "cap": "0.0025", "tier": "0.001", "slippage": ["0.0005", "0.0010"],
    "high_multiplier": 2, "debit_fee": "15.34",
    "fees": {"2024-09-30": ["0.001190356", "0.001040356"],
             "2024-10-01": ["0.001187406", "0.001037406"]},
}
APRIL = ("2025-04-04", "2025-04-07", "2025-04-08", "2025-04-09", "2025-04-11")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, label):
    if not condition:
        raise ValueError(label)


def read_inputs(root):
    report = root / "summary.txt"
    require(report.resolve() == root.resolve() / report.name, "Unexpected P3 summary path")
    summary = report.read_bytes()
    body, marker, pointer = summary.rpartition(b"Detail record: ")
    match = re.fullmatch(r"(runs/([0-9a-f]{64})/manifest\.json)\n", pointer.decode("utf-8"))
    require(marker and body.endswith(b"\n"), "Invalid P3 detail pointer")
    require(match is not None, "Unexpected P3 detail pointer")
    path = root / match[1]
    require(path.resolve() == root.resolve() / match[1], "Unexpected P3 manifest path")
    manifest_bytes = path.read_bytes()
    manifest = json.loads(manifest_bytes)
    require(isinstance(manifest, dict) and isinstance(manifest.get("files"), dict),
            "Invalid P3 manifest")
    require(manifest.pop("summary_sha256", None) == digest(summary), "P3 summary hash mismatch")
    for key, expected in SETTINGS.items():
        require(type(manifest.get(key)) is type(expected) and manifest[key] == expected,
                f"Unexpected P3 setting: {key}")
    # P3 names the immutable run from its settings, file hashes and report body.
    identity = (json.dumps(manifest, sort_keys=True) + "\n").encode() + body
    require(digest(identity) == match[2], "P3 run identity mismatch")
    sources = {}
    for name, expected in PINNED.items():
        require(manifest["files"].get(name) == expected, f"Unexpected pinned P3 manifest digest: {name}")
        source = path.parent / name
        require(source.resolve() == path.parent.resolve() / name, f"Unexpected P3 file path: {name}")
        data = source.read_bytes()
        require(digest(data) == expected, f"P3 input hash mismatch: {name}")
        sources[name] = data
    provenance = {"detail": match[1], "summary_sha256": digest(summary),
                  "manifest_sha256": digest(manifest_bytes), "files": dict(PINNED)}
    return sources, provenance


def records(data):
    reader = csv.DictReader(io.StringIO(data.decode("utf-8"), newline=""))
    require(reader.fieldnames and len(set(reader.fieldnames)) == len(reader.fieldnames), "Invalid CSV header")
    for row in reader:
        require(None not in row and all(v is not None for v in row.values()), "Malformed CSV row")
        yield row


def decimal(value):
    try:
        number = Decimal(value)
    except InvalidOperation as error:
        raise ValueError(f"Invalid decimal: {value}") from error
    require(number.is_finite(), f"Non-finite number: {value}")
    return number


def count(value):
    number = decimal(value)
    require(number >= 0 and number == number.to_integral_value(), f"Invalid count: {value}")
    return int(number)


def checked_decision(day, index, day_rows):
    day_rows = tuple(day_rows)
    stocks = (Stock(row["stock"], row["sector"], float(row["raw"])) for row in day_rows)
    decision = decide(day, index, stocks)
    sectors = defaultdict(list)
    for row in day_rows:
        sectors[row["sector"]].append(row)
    picks = set(decision.picks)
    for group in sectors.values():
        n = len(group)
        for rank, row in enumerate(sorted(group, key=lambda r: (float(r["raw"]), r["stock"])), 1):
            require((count(row["n"]), count(row["k"]), count(row["K"]), count(row["rank_R"]))
                    == (n, n // 5, decision.pick_count, rank), f"P3 rank/count mismatch on {day}")
            selected = rank <= n // 5
            require((row["stock"] in picks) == selected, f"P3 pick mismatch on {day}")
            weight = Decimal(1) / decision.pick_count if selected else Decimal(0)
            require(abs(weight - decimal(row["weight_R"])) <= Decimal("1e-12"),
                    f"P3 weight mismatch on {day}")
    return decision


def load_decisions(data):
    result = []
    for day, group in groupby(records(data), key=lambda row: row["date"]):
        require(not result or day > result[-1].date, f"Unordered date: {day}")
        result.append(checked_decision(day, len(result), group))
    require(len(result) == 311 and result[0].date == SETTINGS["start"] and result[-1].date == SETTINGS["end"],
            "Incomplete P3 development calendar")
    return tuple(result)


def parse_account(row):
    counts = {key: count(row[key]) for key in ("target_count", "filled", "unfilled", "unresolved")}
    money = {key: decimal(row[key]) for key in ("gross_profit", "net_profit", "entry_cost",
                                               "exit_cost", "committed", "cash", "claim_value")}
    filled = counts["filled"]
    require(count(row["factor_changes"]) <= filled and count(row["stale_marks"]) <= ev.HORIZON * filled,
            f"Impossible fill counts on {row['date']}")
    principal = decimal(row["raw_cost"])
    traded = decimal(row["traded_value"])
    turnover = decimal(row["turnover"])
    with localcontext(Context(prec=40)):
        require(principal >= 0 and traded >= principal and turnover >= 0
                and bool(filled) == bool(principal) == bool(traded)
                and abs(principal + money["entry_cost"] - money["committed"]) <= ev.MONEY_TOLERANCE
                and abs(traded / ev.CAPITAL - turnover) <= Decimal("1e-12"),
                f"Purchase or turnover mismatch on {row['date']}")
    require(row["provisional"] in ("True", "False"), "Invalid provisional flag")
    return ev.Account(date=row["date"], case=row["case"], provisional=row["provisional"] == "True",
                      **counts, **money,
                      **{key: float(row[key]) for key in ("gross", "net", "downside_net")})


def encode_csv(rows):
    rows = iter(rows)
    first = next(rows, None)
    require(first is not None, "No audit rows")
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=tuple(first), lineterminator="\n")
    writer.writeheader()
    writer.writerow(first)
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def decision_bytes(decisions):
    return encode_csv(asdict(decision) | {"picks": "|".join(decision.picks)} for decision in decisions)


def analyse(rows):
    rows = tuple(rows)
    means = {case: ev.paired_means(rows, case) for case in ("base", "high", "adverse")}
    intervals = {length: ev.intervals(rows, length) for length in ev.BLOCKS}
    omissions = ev.omissions(rows)
    by_offset = ev.offsets(rows)
    offsets = {key: ev.paired_means(group) for key, group in by_offset.items()}
    years = {year: ev.paired_means(tuple(row for row in rows if row.decision.date[:4] == year))
             for year in sorted({row.decision.date[:4] for row in rows})}
    _, failed = ev.numerical_criteria(means["base"].differences, means["high"].differences,
                                     means["adverse"].differences, intervals[20],
                                     [offsets[i].differences if ev.variation(by_offset[i]) else None
                                      for i in range(5)], omissions)
    return means, intervals, omissions, offsets, years, failed


def near(label, value, expected_bp):
    require(value is not None and isfinite(value) and abs(value * 10000 - expected_bp) <= .001,
            f"Development acceptance failed: {label} ({value})")


def verify_development(rows, analysis):
    means, intervals, omissions, offsets, _, _ = analysis
    active = tuple(row for row in rows if row.decision.active)
    skipped = tuple(row for row in rows if row.decision.opportunity and not row.decision.active)
    require((len(rows), sum(r.decision.count for r in rows), sum(r.decision.pick_count for r in rows))
            == (311, 112028, 20008), "Development coverage mismatch")
    require((len(active), len(skipped), len(ev.episodes(rows))) == (147, 164, 27)
            and all(r.decision.mean_raw != 0 for r in rows), "Development participation mismatch")
    require([len(group) for group in ev.offsets(rows).values()] == [63, 62, 62, 62, 62],
            "Development offset mismatch")
    base = means["base"]
    for name, expected in {"G": 9.702, "A": -31.805, "C": 0, "M": -15.254}.items():
        near(name, base.returns[name], expected)
    near("pooled random", base.pooled_random, -15.033)
    near("G-A", base.differences["G-A"], 41.508)
    near("G-M", base.differences["G-M"], 24.957)
    near("active", ev.average(r.base.net for r in active), 20.527)
    near("skipped", ev.average(r.base.net for r in skipped), -78.713)
    near("lower bound", intervals[20]["G-C"][0], -23.719)
    near("upper bound", intervals[20]["G-C"][1], 45.394)
    near("high cost", means["high"].returns["G"], 4.759)
    runs = [tuple(row.decision.date for row in group)
            for on, group in groupby(rows, key=lambda row: row.decision.active) if on]
    expected_checks = Counter((method, dates) for dates in runs for method in ("episode", "overlap"))
    require(Counter((item.method, item.episode_dates) for item in omissions) == expected_checks,
            "Incomplete or duplicate episode checks")
    simple = next((item for item in omissions if item.method == "episode" and item.episode_dates == APRIL), None)
    require(simple is not None, "Missing April regression episode")
    require((simple.remaining, simple.active) == (306, 142), "April removal count mismatch")
    near("April active omission", simple.active_mean, -7.271)
    near("April omission", simple.means.returns["G"], -3.374)

    # Independent calculation of the expected random-date return from counts
    # and sums, preserving the original groups after each removal.
    def independently_check(subset, expected):
        totals = defaultdict(Decimal)
        eligible = Counter()
        admitted = Counter()
        for row in subset:
            key = row.decision.date[:4], row.decision.index % 5
            totals[key] += row.base.net_profit / ev.CAPITAL
            eligible[key] += int(row.decision.opportunity)
            admitted[key] += int(row.decision.active)
        random_mean = sum(totals[key] * admitted[key] / n for key, n in eligible.items() if n) / len(subset)
        require(abs(float(random_mean) - expected.returns["M"]) <= ev.TOLERANCE, "Grouped random audit mismatch")
        selected = sum(row.base.net_profit for row in subset if row.decision.active) / ev.CAPITAL / len(subset)
        require(abs(float(selected) - expected.returns["G"]) <= ev.TOLERANCE, "Selective mean audit mismatch")
        always = sum(totals.values()) / len(subset)
        for key, control in zip(ev.COMPARISONS, (0, always, random_mean)):
            require(abs(float(selected - control) - expected.differences[key]) <= ev.TOLERANCE,
                    f"Paired spread audit mismatch for {key}")

    independently_check(rows, base)
    by_date = {row.decision.date: row.decision.index for row in rows}
    for item in omissions:
        omitted = set(item.omitted_dates)
        if item.method == "episode":
            expected = set(item.episode_dates)
        else:
            holding_sessions = {session for day in item.episode_dates
                                for session in range(by_date[day] + 1, by_date[day] + 6)}
            expected = {day for day, index in by_date.items()
                        if holding_sessions.intersection(range(index + 1, index + 6))}
        require(omitted == expected and len(omitted) == len(item.omitted_dates),
                f"Independent {item.method} date audit mismatch")
        subset = tuple(row for row in rows if row.decision.date not in omitted)
        require(len(subset) == item.remaining and sum(r.decision.active for r in subset) == item.active,
                f"Independent {item.method} count mismatch")
        independently_check(subset, item.means)
    for row in (active[0], skipped[0]):
        require(abs(row.base.net - float(row.base.net_profit / ev.CAPITAL)) <= ev.TOLERANCE,
                f"Independent date audit failed: {row.decision.date}")
        require(row.decision.active == (row.decision.mean_raw < 0), "Independent flag mismatch")


def date_records(rows):
    rows = tuple(rows)
    probabilities = ev.group_probabilities(rows)
    for row in rows:
        d = row.decision
        weights = ev.weights(row, probabilities)
        record = dict(date=d.date, index=d.index, year=d.date[:4], offset=d.index % 5,
                      active=d.active, opportunity=d.opportunity, random_probability=weights["M"])
        for case in ("base", "high"):
            account = row.base if case == "base" else row.high
            returns = {key: weight * account.net for key, weight in weights.items()}
            record.update({f"{case}_{key}": value for key, value in returns.items()})
            record.update({f"{case}_{key}": value for key, value in ev.differences(returns).items()})
            record.update({f"{case}_downside_{key}": weight * account.downside_net
                           for key, weight in weights.items()})
            for key in ("target_count", "filled", "unfilled", "unresolved", "claim_value",
                        "provisional", "committed", "entry_cost", "exit_cost"):
                record[f"{case}_R_{key}"] = getattr(account, key)
        record.update({f"adverse_{key}": ev.adverse_difference(weights["G"], weights[key[-1]],
                                                               row.base.net, row.base.claim_fraction)
                       for key in ev.COMPARISONS})
        yield record


def group_risk_records(rows):
    """Keep calendar membership and conditional tails visible for both cost cases."""
    rows = tuple(rows)
    probabilities = ev.group_probabilities(rows)
    years = defaultdict(list)
    for row in rows:
        years[row.decision.date[:4]].append(row)
    for grouping, groups in (("year", years), ("offset", ev.offsets(rows))):
        for label, group in groups.items():
            active = [row for row in group if row.decision.active]
            opportunities = sum(row.decision.opportunity for row in group)
            for case in ("base", "high"):
                for policy in ("G", "A"):
                    for sample, subset in (("calendar", group), ("G active", active)):
                        yield dict(grouping=grouping, group=label, case=case, policy=policy,
                                   sample=sample, calendar_dates=len(group), opportunities=opportunities,
                                   active=len(active), participation=len(active) / len(group) if group else None,
                                   **ev.risk_summary(subset, policy, case, probabilities))


def omission_records(omissions):
    for item in omissions:
        yield dict(method=item.method, episode_dates="|".join(item.episode_dates),
                   omitted_dates="|".join(item.omitted_dates), remaining=item.remaining,
                   active=item.active, varies=item.varies, active_mean=item.active_mean,
                   **{key: item.means.differences[key] if item.means else None for key in ev.COMPARISONS})


def bp(value):
    return "unavailable" if value is None else f"{(value or 0.0) * 10000:+.3f}"


def means_line(name, means):
    return " | ".join([str(name), *(bp(means.returns[key]) for key in ev.POLICIES),
                       *(bp(means.differences[key]) for key in ev.COMPARISONS)])


def render(rows, analysis):
    means, intervals, omissions, offsets, years, failed = analysis
    active = tuple(row for row in rows if row.decision.active)
    opportunities = tuple(row for row in rows if row.decision.opportunity)
    skipped = tuple(row for row in opportunities if not row.decision.active)
    n = len(rows)
    lines = [
        f"Problem 4 | Protocol 1 | {ev.EVIDENCE}",
        f"{n} decisions, {rows[0].decision.date} to {rows[-1].decision.date} | reset capital INR 10,000,000",
        f"{len(opportunities)} opportunities | {len(active)} active ({len(active)/n:.2%}) | "
        f"{len(skipped)} skipped | {len(ev.episodes(rows))} active episodes",
        f"{sum(r.decision.count for r in rows):,} eligible stock-dates | "
        f"{sum(r.decision.pick_count for r in rows):,} always-enter targets | {2*n} R accounts verified",
        "G selective entry | C cash | A always enter | M same-frequency random entry | R raw ranking",
        "", "Net means and paired differences (bp per decision, including cash)",
        "Case | G | C | A | M | G-C | G-A | G-M",
        means_line("base", means["base"]), means_line("high", means["high"]),
        "Adverse (base fills) | " + " | ".join(f"{key} {bp(means['adverse'].differences[key])}"
                                               for key in ev.COMPARISONS),
        f"Pooled random mean (base) {bp(means['base'].pooled_random)} bp",
        f"R on active dates {bp(ev.average(r.base.net for r in active))} bp | "
        f"R on skipped opportunities {bp(ev.average(r.base.net for r in skipped))} bp",
        "", "Paired circular-block intervals (bp, approximate 95%)",
        "Length | G-C | G-A | G-M",
    ]
    for length in ev.BLOCKS:
        lines.append(f"{length} | " + " | ".join(f"[{bp(lo)}, {bp(hi)}]" for lo, hi in intervals[length].values()))
    lines.extend(["", "Base by original year and offset (bp per decision)", "Group | G | C | A | M | G-C | G-A | G-M"])
    lines.extend(means_line(year, value) for year, value in years.items())
    lines.extend(means_line(f"offset {i}", value) for i, value in offsets.items())
    lines.extend(["", "Risk and execution by policy (bp returns, INR totals across reset-capital dates)",
                  "Case | Policy | Dates | Net | Gross | Downside | Worst date | Worst bp | Worst 5% mean | Targets | Filled | Committed INR | Entry cost INR | Exit cost INR | Claims INR | Unresolved | Provisional dates"])
    probs = ev.group_probabilities(rows)
    for case in ("base", "high"):
        for policy in ev.POLICIES:
            subsets = [("all", rows)]
            if policy == "G":
                subsets.append(("active", active))
            if policy == "A":
                if len(opportunities) != len(rows):
                    subsets.append(("opportunities", opportunities))
                subsets.append(("on G active dates", active))
            for label, subset in subsets:
                risk = ev.risk_summary(subset, policy, case, probs)
                lines.append(" | ".join(map(str, [case, f"{policy} {label}", risk["dates"],
                    bp(risk["mean"]), bp(risk["gross"]), bp(risk["downside"]), risk["worst_date"] or "unavailable",
                    bp(risk["worst"]), bp(risk["tail"]), f"{risk['targets']:.2f}", f"{risk['filled']:.2f}",
                    *(f"{risk[key]:,.2f}" for key in ("committed", "entry_cost", "exit_cost", "claim_value", "unresolved")),
                    risk["provisional_dates"]])))
    lines.extend(["", "Worst remaining paired means after removing one episode (bp)",
                  "Method | Comparison | Worst mean | Episode | All omitted dates"])
    for method in ("episode", "overlap"):
        candidates = [item for item in omissions if item.method == method and item.means]
        for key in ev.COMPARISONS:
            item = min(candidates, key=lambda result: result.means.differences[key])
            lines.append(f"{method} | {key} | {bp(item.means.differences[key])} | "
                         f"{item.episode_dates[0]} to {item.episode_dates[-1]} | {', '.join(item.omitted_dates)}")
    april = next(item for item in omissions if item.method == "episode" and item.episode_dates == APRIL)
    lines.extend(["", f"April omission check | {april.remaining} remaining dates, {april.active} active | "
                  f"G {bp(april.means.returns['G'])} bp all dates, {bp(april.active_mean)} bp active.",
                  "All development acceptance checks passed.",
                  "Failed numerical requirements | " + (" | ".join(failed) if failed else "none"),
                  f"Evidence label | {ev.EVIDENCE}. The explored sample cannot establish independent profitability.",
                  "Combined fees and slippage by leg. Random controls are expectations of full-size trades.",
                  "Overlapping five-session observations are reset-capital comparisons. No compounded return.",
                  "Fixed P3 membership, retrospective adjustments, approximate fills and settlement.",
                  f"Python {platform.python_version()} | seed {ev.SEED} | {ev.DRAWS} draws per length."])
    return "\n".join(lines) + "\n"


def publish(output, details, summary, settings):
    output.mkdir(parents=True, exist_ok=True)
    runs = output / "runs"
    runs.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix=".run-", dir=output) as folder:
        stage = Path(folder)
        detail = stage / "details"
        detail.mkdir()
        manifest = settings | {"files": {name: digest(data) for name, data in sorted(details.items())}}
        identity = digest((json.dumps(manifest, sort_keys=True) + "\n" + summary).encode())
        summary += f"Detail record: runs/{identity}/manifest.json\n"
        report = stage / "summary.txt"
        report.write_bytes(summary.encode())
        manifest["summary_sha256"] = digest(report.read_bytes())
        details = details | {"manifest.json": (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()}
        for name, data in details.items():
            (detail / name).write_bytes(data)
        destination = runs / identity
        try:
            detail.rename(destination)
        except OSError:
            if not destination.is_dir():
                raise
            for name, data in details.items():
                require((destination / name).read_bytes() == data, f"Existing P4 report is damaged: {name}")
        report.replace(output / "summary.txt")
    return summary


def run(source=P3, output=OUTPUT):
    with localcontext(Context(prec=40)):
        inputs, provenance = read_inputs(source)
        decisions = load_decisions(inputs["decisions.csv"])
        locked = decision_bytes(decisions)
        decision_digest = digest(locked)
        accounts = tuple(parse_account(row) for row in records(inputs["date_accounts.csv"]) if row["portfolio"] == "R")
        rows = ev.join(decisions, accounts)
        analysis = analyse(rows)
        verify_development(rows, analysis)
        details = {"decisions.csv": locked, "date_comparisons.csv": encode_csv(date_records(rows)),
                   "risk_by_group.csv": encode_csv(group_risk_records(rows)),
                   "episode_omissions.csv": encode_csv(omission_records(analysis[2]))}
        settings = dict(protocol=1, evidence=ev.EVIDENCE, inputs=provenance,
                        locked_decision_sha256=decision_digest, python=platform.python_version(),
                        code={name: digest((HERE / name).read_bytes()) for name in ("timing.py", "evaluation.py", "run.py")},
                        counts=dict(decisions=len(rows), eligible=sum(d.count for d in decisions),
                                    picks=sum(d.pick_count for d in decisions), accounts=len(accounts),
                                    active=sum(d.active for d in decisions), episodes=len(ev.episodes(rows))),
                        seed=ev.SEED, draws=ev.DRAWS, blocks=ev.BLOCKS, failed_acceptance_checks=[],
                        failed_numerical_requirements=analysis[-1])
        result = publish(output, details, render(rows, analysis), settings)
        print(result, end="")
        return result


if __name__ == "__main__":
    run()

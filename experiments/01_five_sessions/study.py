"""Five-day stock ranking study. Run with Python 3.12+ and the local price panel."""
import csv
import gzip
from math import isfinite
from pathlib import Path
from random import Random
from statistics import StatisticsError, correlation, fmean, quantiles

HERE = Path(__file__).resolve().parent
START = "2024-03-01"
HORIZON = 5
BLOCK = 20
DRAWS = 5000
COST = 0.003  # illustrative round-trip friction on a fresh position


def load():
    prices = {}
    with gzip.open(HERE / "data/panel.csv.gz", "rt", newline="") as file:
        for row in csv.DictReader(file):
            day = prices.setdefault(row["date"], {})
            name = row["stock"]
            pair = float(row["adj_open"]), float(row["adj_close"])
            if name in day or not all(isfinite(p) and p > 0 for p in pair):
                raise ValueError(f"Duplicate or invalid price: {name} {row['date']}")
            day[name] = pair
    return sorted(prices), prices


def rank_stocks(history):
    """Deliberately accepts only the six days known at the signal close."""
    if len(history) != HORIZON + 1:
        raise ValueError("Need exactly six consecutive market sessions")
    eligible = set.intersection(*(set(day) for day in history))
    past = {s: history[-1][s][1] / history[0][s][1] - 1 for s in eligible}
    # Q1 = weakest. Use stable identifiers to break exact ties at group boundaries.
    order = sorted(eligible, key=lambda s: (past[s], s))
    return [(s, past[s], 1 + (5 * i) // len(order)) for i, s in enumerate(order)]


def evaluate(ranked, entry, exit_day):
    pairs, missing = [], []
    groups = [[] for _ in range(5)]
    for stock, signal, q in ranked:
        if stock not in entry or stock not in exit_day:
            missing.append((stock, q, stock not in entry, stock not in exit_day))
            continue
        future = exit_day[stock][1] / entry[stock][0] - 1
        pairs.append((signal, future))
        groups[q-1].append(future)
    if not all(groups):
        raise ValueError("At least one group has no measurable outcomes")
    x, y = zip(*pairs)
    try:
        ic = correlation(x, y, method="ranked")  # Spearman, average ranks for ties
    except StatisticsError as e:
        raise ValueError("Rank correlation undefined for these returns") from e
    result = dict(n_ranked=len(ranked), n_scored=len(y), ic=ic, cohort=fmean(y))
    result.update({f"q{i}": fmean(g) for i, g in enumerate(groups, 1)})
    result["leaders_vs_cohort"] = result["q5"] - result["cohort"]
    result["laggards_vs_cohort"] = result["q1"] - result["cohort"]
    return result, missing


def study(dates, prices):
    rows, gaps = [], []
    for t in range(HORIZON, len(dates) - HORIZON):
        date, entry, exit_date = dates[t], dates[t+1], dates[t+HORIZON]
        if date < START or date[:4] != exit_date[:4]:
            continue  # no outcome crosses the calendar-year comparison boundary
        ranked = rank_stocks([prices[d] for d in dates[t-HORIZON:t+1]])
        result, missing = evaluate(ranked, prices[entry], prices[exit_date])
        rows.append(dict(signal=date, entry=entry, exit=exit_date, **result))
        gaps.extend((date, *m) for m in missing)
    return rows, gaps


def interval(values, block=BLOCK):
    """Percentile interval for a mean, using circular blocks of consecutive dates."""
    rng = Random(202401)
    n = len(values)
    if not 0 < block <= n:
        raise ValueError("Bad block length")
    full, remainder = divmod(n, block)
    twice = values + values
    sums = [sum(twice[i:i+block]) for i in range(n)]
    tails = [sum(twice[i:i+remainder]) for i in range(n)]
    draws = [(sum(rng.choices(sums, k=full)) + rng.choice(tails)) / n for _ in range(DRAWS)]
    cuts = quantiles(draws, n=40, method="inclusive")
    return cuts[0], cuts[-1]


def report(rows):
    for year in ("2024", "2025"):
        part = [r for r in rows if r["signal"].startswith(year)]
        count = sum(r["n_ranked"] for r in part)
        seen = sum(r["n_scored"] for r in part)
        print(f"\n{part[0]['signal']} to {part[-1]['signal']} | {len(part)} signal dates")
        print(f"{seen}/{count} measured, {count-seen} missing outcomes")
        for key in ("ic", "cohort", "q1", "q2", "q3", "q4", "q5",
                    "leaders_vs_cohort", "laggards_vs_cohort"):
            series = [r[key] for r in part]
            fmt = ".4f" if key == "ic" else ".3%"
            line = f"{key:22} {fmean(series):{fmt}}"
            if key in ("ic", "leaders_vs_cohort", "laggards_vs_cohort"):
                low, high = interval(series)
                line += f"   approx. 95% interval [{low:{fmt}}, {high:{fmt}}]"
            print(line)
        for group in ("leaders", "laggards"):
            diff = [r[group + "_vs_cohort"] for r in part]
            key = "q5" if group == "leaders" else "q1"
            net = fmean(r[key] for r in part) - COST
            print(f"{group} after illustrative {COST:.2%} cost: {net:.3%} absolute, "
                  f"{fmean(diff)-COST:.3%} vs gross cohort")
        offsets = [fmean(r["ic"] for r in part[i::HORIZON]) for i in range(HORIZON)]
        print("Non-overlapping mean IC by starting offset:", ", ".join(f"{v:.4f}" for v in offsets))
        clean = [r for r in part if r["n_ranked"] == r["n_scored"]]
        print(f"Mean IC on {len(clean)} complete dates: {fmean(r['ic'] for r in clean):.4f}")
        for k in (10, 40):
            lo, hi = interval([r["ic"] for r in part], k)
            print(f"IC interval with {k}-session blocks: [{lo:.4f}, {hi:.4f}]")


if __name__ == "__main__":
    daily, missing = study(*load())
    with (HERE / "daily.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=daily[0].keys())
        writer.writeheader()
        writer.writerows(daily)
    with (HERE / "missing.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["signal", "stock", "quintile", "entry_missing", "exit_missing"])
        writer.writerows(missing)
    report(daily)

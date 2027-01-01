"""Run the decomposition on the pinned local historical sample."""

import csv
import gzip
import hashlib
import os
from collections import Counter
from contextlib import contextmanager
from dataclasses import astuple, fields
from pathlib import Path
from shutil import copy2
from tempfile import TemporaryDirectory

from decomposition import Comparison, Observation, decompose, positive


HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "01_five_sessions" / "data"
OUTPUT = HERE / "outputs"
SNAPSHOT = "2024-02-26"
FIRST_SESSION = "2024-02-15"
REPORTS = ("comparisons.csv", "summary.txt")
# Same source vintages as experiments/01_five_sessions/prepare.py.
HASHES = {
    "members.csv": "c5f542379945f52ddf36e17ba38260691f909818386e2ed94a02999890d890a8",
    "nse_2024.parquet": "ce42afafe1a9f651149f0504a5c94eaa3d9c6ba9fbec72f23a1123f8de1656dc",
    "nse_2025.parquet": "086451a193239095f48be8268c7ec3f67fee5e1d0d4454db1a62036e3cd675e4",
}


def read_members(path):
    sectors, identities = {}, {}
    with path.open(newline="") as file:
        for row in csv.DictReader(file):
            stock, isin = row["Symbol"], row["ISIN Code"]
            if stock in identities or not all((stock, isin, row["Industry"])):
                raise ValueError(f"Duplicate or invalid member {stock}")
            identities[stock] = (stock, isin)
            sectors[stock] = row["Industry"]
    if len(identities) != 501 or len({value[1] for value in identities.values()}) != 501:
        raise ValueError("Unexpected membership snapshot")
    return sectors, identities


def read_changes(path):
    changes = {}
    with path.open(newline="") as file:
        for row in csv.DictReader(file):
            key = row["date"], row["stock"]
            identity = row["ticker"], row["isin"]
            if key in changes or key[0] <= SNAPSHOT or not all(identity):
                raise ValueError(f"Duplicate or invalid identity change {key}")
            changes[key] = identity
    return changes


def read_panel(path):
    panel = {}
    tickers = set()
    with gzip.open(path, "rt", newline="") as file:
        for row in csv.DictReader(file):
            key = row["date"], row["stock"]
            ticker_key = row["date"], row["ticker"]
            if key in panel or ticker_key in tickers:
                raise ValueError(f"Duplicate panel key {key} {row['ticker']}")
            panel[key] = row["ticker"], float(row["adj_open"]), float(row["adj_close"])
            tickers.add(ticker_key)
    return panel


def verify_rows(source_rows, panel, identities, changes):
    """Discover expected observations from the source and validate the derived files."""
    active = dict(identities)
    ticker_owners = {ticker: stock for stock, (ticker, _) in active.items()}
    isin_owners = {isin: stock for stock, (_, isin) in active.items()}
    matched, used_changes = set(), set()
    sessions = {}
    verified_count = 0
    previous_date = None
    for date, ticker, isin, series, opening, close, turnover in source_rows:
        if previous_date is not None and date < previous_date:
            raise ValueError(f"Source rows out of date order: {date}")
        previous_date = date
        # Retain every source session, even if the sample has no observations.
        day = sessions.setdefault(date, {})
        ticker_owner = ticker_owners.get(ticker)
        isin_owner = isin_owners.get(isin)
        stock = ticker_owner or isin_owner
        if stock is None:
            continue
        identity = ticker, isin
        if date < SNAPSHOT and identity != identities[stock]:
            continue
        if ticker_owner is not None and isin_owner is not None and ticker_owner != isin_owner:
            raise ValueError(f"Conflicting source identity {date} {identity}")
        key = date, stock
        if stock in day:
            raise ValueError(f"Duplicate source key {key} {ticker}")
        if identity != active[stock]:
            old_ticker, old_isin = active[stock]
            if date <= SNAPSHOT or not all(identity) or (ticker != old_ticker and isin != old_isin):
                raise ValueError(f"Disconnected source identity {key} {identity}")
            if changes.get(key) != identity:
                raise ValueError(f"Unverified identity change {key} {identity}")
            active[stock] = identity
            ticker_owners[ticker] = stock
            isin_owners[isin] = stock
            used_changes.add(key)
        elif key in changes:
            raise ValueError(f"Conflicting identity change {key}")

        if key not in panel:
            raise ValueError(f"Missing panel row for source observation {key} {ticker}")
        panel_ticker, panel_open, panel_close = panel[key]
        if panel_ticker != ticker:
            raise ValueError(f"Panel identity mismatch {key}: {panel_ticker} vs {ticker}")
        if not (positive(opening) and positive(close) and panel_open == opening and panel_close == close):
            raise ValueError(f"Adjusted price mismatch {key} {ticker}")
        if date == SNAPSHOT and identity == identities[stock]:
            matched.add(stock)
        day[stock] = Observation(ticker, series, close, turnover)
        verified_count += 1
    if matched != identities.keys():
        raise ValueError("Panel does not cover all snapshot identities")
    if used_changes != changes.keys():
        raise ValueError("Unverified identity changes have no matching continuous source transition")
    if verified_count != len(panel):
        key = next(key for key in panel if key[1] not in sessions.get(key[0], {}))
        raise ValueError(f"Unmatched panel row {key}")
    return sessions


def load(data=DATA):
    for name, expected in HASHES.items():
        with (data / name).open("rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() != expected:
                raise ValueError(f"Different source vintage: {name}")

    import duckdb

    sectors, identities = read_members(data / "members.csv")
    changes = read_changes(data / "identity_changes.csv")
    panel = read_panel(data / "panel.csv.gz")
    paths = [str(data / name) for name in ("nse_2024.parquet", "nse_2025.parquet")]
    query = """
        SELECT date::VARCHAR, symbol, isin, series,
               open * adj_factor_cumulative, adj_close, turnover
        FROM read_parquet(?)
        WHERE date >= ?::DATE AND series IN ('EQ','BE','BZ') AND volume > 0
        ORDER BY date, symbol
    """
    with duckdb.connect() as connection:
        cursor = connection.execute(query, [paths, FIRST_SESSION])

        def source_rows():
            while batch := cursor.fetchmany(25000):
                yield from batch

        sessions = verify_rows(source_rows(), panel, identities, changes)
    del sectors["TATAMTRDVR"]
    return sectors, sessions


def percent(value, unit="%"):
    return "unavailable" if value is None else f"{value * 100:+.6f}{unit}"


def describe(row):
    turnover = ("unavailable" if row.median_turnover is None
                else f"₹{row.median_turnover:,.2f}")
    market_count = "unavailable" if row.market_count is None else row.market_count
    peer_count = "unavailable" if row.peer_count is None else row.peer_count
    return (
        f"{row.date} {row.stock} ({row.ticker or 'unavailable'}), {row.sector}\n"
        f"  Median turnover {turnover}; "
        f"other market members {market_count}, peers {peer_count}\n"
        f"  Return {percent(row.observed_return)}, market {percent(row.market_return)}, "
        f"peer return {percent(row.peer_return)}\n"
        f"  Contributions: market {percent(row.market_contribution, ' pp')}, "
        f"sector {percent(row.sector_contribution, ' pp')}, residual {percent(row.residual, ' pp')}\n"
        f"  Historical mean {percent(row.historical_mean)}, "
        f"standard deviation {percent(row.historical_std)}, scaled residual "
        f"{row.scaled_residual if row.scaled_residual is not None else row.scale_reason}\n"
        f"  Eligibility: {row.exclusion or 'full comparison'}"
    )


def write_reports(staged, sectors, sessions):
    """Build both files in a temporary directory before replacing any output."""
    counts, history_counts = Counter(), Counter()
    examples = {}
    coverage = []
    first_scaled = None
    examples_to_show = {("2025-01-01", "INFY"), ("2025-01-01", "3MINDIA"),
                        ("2025-04-09", "ZOMATO")}
    with (staged / "comparisons.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(field.name for field in fields(Comparison))
        for rows in decompose(sectors, sessions.items()):
            eligible = sum(row.residual is not None for row in rows)
            if eligible:
                coverage.append(eligible)
            for row in rows:
                counts[row.exclusion or "full comparison"] += 1
                history_counts[row.scale_reason or "scaled"] += 1
                if row.scaled_residual is not None and first_scaled is None:
                    first_scaled = row.date
                if (row.date, row.stock) in examples_to_show:
                    examples[row.date, row.stock] = row
                writer.writerow(astuple(row))
    dates = list(sessions)
    span = f"{dates[0]} to {dates[-1]}" if dates else "no source dates"
    daily_range = f"{min(coverage)}–{max(coverage)}" if coverage else "unavailable"
    lines = [
        "Fixed February 2024 Nifty 500 sample, broad sector labels",
        f"{len(sectors)} securities; {len(dates)} sessions, {span}",
        f"Stock-date rows: {sum(counts.values()):,}",
        "Eligibility:",
        *(f"  {key}: {counts[key]:,}" for key in (
            "calendar warmup", "missing close", "series", "turnover history",
            "low turnover", "small peer group", "full comparison")),
        f"Full comparisons on {len(coverage)} dates; daily range {daily_range}",
        "Scale availability:",
        *(f"  {key}: {history_counts[key]:,}" for key in (
            "no current residual", "insufficient history", "negligible variation", "scaled")),
        f"First scaled residual: {first_scaled or 'unavailable'}",
        "",
        *(describe(row) + "\n" for row in examples.values()),
    ]
    summary = "\n".join(lines)
    (staged / "summary.txt").write_text(summary, encoding="utf-8")
    return summary


@contextmanager
def publication_lock(output):
    """The OS releases this lock even if the writer exits abruptly."""
    if os.name == "nt":
        import msvcrt

        # Windows byte-range locks need a file handle. Keep the lock file in place.
        with (output / ".writer").open("a+b") as lock:
            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error:
                raise RuntimeError("Report publication is in progress") from error
            yield
    else:
        import fcntl

        descriptor = os.open(output, os.O_RDONLY)
        try:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise RuntimeError("Report publication is in progress") from error
            yield
        finally:
            os.close(descriptor)


def restore_reports(previous, output):
    """Keep the complete backup until both restorations finish, even on retry."""
    with TemporaryDirectory(prefix=".run-", dir=output) as folder:
        work = Path(folder)
        for name in REPORTS:
            backup = previous / name
            if backup.exists():
                restored = work / f"{name}.previous"
                copy2(backup, restored)
                restored.replace(output / name)
            else:
                (output / name).unlink(missing_ok=True)
        previous.rename(work / "restored")


def publish_reports(staged, output):
    """A pending backup marks an interrupted publication until both files land."""
    previous = output / ".previous-reports"
    with publication_lock(output):
        if previous.exists():
            restore_reports(previous, output)

        backup = staged / "backup"
        backup.mkdir()
        for name in REPORTS:
            if (output / name).exists():
                copy2(output / name, backup / name)
        # Move the entire backup outside the disposable work directory in one step.
        backup.rename(previous)
        try:
            for name in REPORTS:
                (staged / name).replace(output / name)
            previous.rename(backup)
        except BaseException:
            if previous.exists():
                restore_reports(previous, output)
            raise


def run(output=OUTPUT):
    sectors, sessions = load()
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".run-", dir=output) as folder:
        staged = Path(folder)
        summary = write_reports(staged, sectors, sessions)
        publish_reports(staged, output)
    print(summary)


if __name__ == "__main__":
    run()

"""Optional rebuild of the local panel from two TejHQ Parquet files. Needs DuckDB."""
import csv
import gzip
import hashlib
import sys
from pathlib import Path

import duckdb

DATA = Path(__file__).resolve().parent / "data"
SNAPSHOT = "2024-02-26"
SHA256 = {
    "members.csv": "c5f542379945f52ddf36e17ba38260691f909818386e2ed94a02999890d890a8",
    "2024": "ce42afafe1a9f651149f0504a5c94eaa3d9c6ba9fbec72f23a1123f8de1656dc",
    "2025": "086451a193239095f48be8268c7ec3f67fee5e1d0d4454db1a62036e3cd675e4",
}


def check(path, key):
    with open(path, "rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != SHA256[key]:
            raise ValueError(f"Different {key} data vintage. Review before updating the study.")


def build(paths):
    if len(paths) != 2:
        raise SystemExit("Usage: python3 prepare.py NSE_2024.parquet NSE_2025.parquet")
    for year, path in zip(["2024", "2025"], paths):
        check(path, year)
    check(DATA / "members.csv", "members.csv")
    with (DATA / "members.csv").open(newline="") as src:
        identity = {r["Symbol"]: r["ISIN Code"] for r in csv.DictReader(src)}
    if len(identity) != 501 or len(set(identity.values())) != 501:
        raise ValueError("Unexpected cohort")
    # Sample identifiers only at inception. Follow renames by ISIN and splits
    # that replace the ISIN by unchanged ticker, never by future stock returns.
    query = """
        SELECT date::VARCHAR, symbol, isin, open * adj_factor_cumulative, adj_close
        FROM read_parquet(?)
        WHERE date >= '2024-02-15' AND series IN ('EQ','BE','BZ') AND volume > 0
        ORDER BY date, symbol
    """
    rows = duckdb.connect().execute(query, [paths])
    tickers = {symbol: symbol for symbol in identity}
    ids = {isin: symbol for symbol, isin in identity.items()}
    matched = set()
    seen = set()
    events = []
    target = DATA / "panel.csv.gz"
    with gzip.open(target.with_suffix(".tmp"), "wt", newline="") as out:
        w = csv.writer(out)
        w.writerow(["date", "stock", "ticker", "adj_open", "adj_close"])
        while batch := rows.fetchmany(25000):
            for date, symbol, isin, op, cl in batch:
                stock = tickers.get(symbol) or ids.get(isin)
                if not stock:
                    continue
                if date < SNAPSHOT and (symbol != stock or isin != identity[stock]):
                    continue
                if (date, stock) in seen or ids.get(isin, stock) != stock:
                    raise ValueError(f"Ambiguous identity {stock} {date} {isin}")
                if date == SNAPSHOT and symbol == stock and isin == identity[stock]:
                    matched.add(stock)
                if date > SNAPSHOT and (symbol not in tickers or isin not in ids):
                    events.append((date, stock, symbol, isin))
                    tickers[symbol] = stock
                    ids[isin] = stock
                seen.add((date, stock))
                w.writerow([date, stock, symbol, op, cl])
    if matched != set(identity):
        raise ValueError(f"Unmatched stocks: {set(identity) - matched}")
    target.with_suffix(".tmp").replace(target)
    with (DATA / "identity_changes.csv").open("w", newline="") as out:
        w = csv.writer(out)
        w.writerow(["date", "stock", "ticker", "isin"])
        w.writerows(events)
    print(f"{len(matched)} matched securities, {len(seen)} observations, {len(events)} identity changes")


if __name__ == "__main__":
    build(sys.argv[1:])

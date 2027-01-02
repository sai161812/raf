"""Inspect the pinned candidate history without generating signals or payoffs."""

import csv
import hashlib
import io
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
LOCAL = HERE / "local"
START = "2020-07-01"
END = "2023-12-31"
SERIES = ("EQ", "BE", "BZ")


def verify_sources(folder):
    with (HERE / "sources.csv").open(newline="") as source:
        inventory = list(csv.DictReader(source))
    paths = {}
    for row in inventory:
        name = row["file"]
        path = folder / name
        if name in paths or path.name != name or not path.is_file():
            raise ValueError(f"Missing or invalid source {name}")
        with path.open("rb") as data:
            if hashlib.file_digest(data, "sha256").hexdigest() != row["sha256"]:
                raise ValueError(f"Changed source {name}")
        paths[name] = str(path)
    return paths


def reference(path):
    """Use only the named NSE daily record. No extraction to the filesystem."""
    result = {}
    with ZipFile(path) as archive, archive.open(Path(path).stem) as data:
        for row in csv.DictReader(io.TextIOWrapper(data, encoding="latin-1")):
            if row["SERIES"] not in SERIES or int(row["TOTTRDQTY"]) <= 0:
                continue
            day = datetime.strptime(row["TIMESTAMP"], "%d-%b-%Y").date()
            key = (day, row["SYMBOL"], row["SERIES"])
            if key in result:
                raise ValueError(f"Duplicate exchange key {key}")
            result[key] = (row["ISIN"], float(row["OPEN"]), float(row["CLOSE"]),
                           int(row["TOTTRDQTY"]), float(row["TOTTRDVAL"]))
    if not result or len({key[0] for key in result}) != 1:
        raise ValueError(f"Expected one cash session in {path}")
    return result


def compare_day(db, path):
    expected = reference(path)
    day = next(iter(expected))[0]
    if Path(path).name != f"cm{day.strftime('%d%b%Y').upper()}bhav.csv.zip":
        raise ValueError(f"Exchange report date disagrees with its name: {path}")
    actual = {tuple(row[:3]): tuple(row[3:]) for row in db.execute(
        'SELECT date, symbol, series, isin, open, close, volume, turnover FROM quotes WHERE date=?',
        [day]).fetchall()}
    common = expected.keys() & actual.keys()
    different = sum(actual[key] != expected[key] for key in common)
    return dict(date=str(day), matched=len(common) - different, different=different,
                exchange_only=len(expected) - len(common), candidate_only=len(actual) - len(common))


def inspect(db, paths):
    for kind in ("prices", "actions"):
        files = [paths[f"{kind}_{year}.parquet"] for year in range(2019, 2024)]
        db.read_parquet(files).create_view(kind)
    db.read_parquet(paths["fund.parquet"]).create_view("fund")
    db.read_parquet(paths["rosters.parquet"]).create_view("rosters")
    db.read_csv(paths["changes.csv"]).create_view("changes")
    db.read_csv(paths["validation.csv"]).create_view("captures")
    db.sql("""CREATE TEMP VIEW quotes AS SELECT * FROM prices
              WHERE series IN ('EQ','BE','BZ') AND volume>0""")
    calendar = [str(day) for day, in db.sql("SELECT DISTINCT date FROM quotes ORDER BY date").fetchall()]
    first = calendar.index(START)
    if first < 150 or calendar[-1] > END or calendar[-1][:4] != "2023":
        raise ValueError("Unexpected calendar coverage")
    warmup = calendar[first-150]
    rows, symbols, ids, invalid = db.execute("""
        SELECT count(*), count(DISTINCT (date,symbol)), count(DISTINCT (date,isin)),
               count(*) FILTER (WHERE isin IS NULL OR length(isin)<>12 OR open IS NULL
                 OR close IS NULL OR turnover IS NULL OR least(open,close,turnover)<=0
                 OR NOT isfinite(open+close+turnover))
        FROM quotes WHERE date >= ?""", [warmup]).fetchall()[0]
    if not rows or rows != symbols or rows != ids or invalid:
        raise ValueError("Duplicate keys or invalid prices in cash records")
    checks = sorted((compare_day(db, path) for name, path in paths.items()
                     if name.endswith(".zip")), key=lambda item: item["date"])
    changes = db.execute("""SELECT count(*), count(DISTINCT effective_date),
                        count(DISTINCT source_url_or_file) FROM changes
                        WHERE effective_date BETWEEN ? AND ?""", [warmup, END]).fetchall()[0]
    vedanta = db.sql("""SELECT effective_date, action, symbol FROM changes
                        WHERE source_url_or_file LIKE '%/ind_prs02072020_1.pdf'
                        AND symbol IN ('VEDL','SBICARD') ORDER BY action""").fetchall()
    # The Nifty 500 section of the 2 July notice specifies 31 July. The SME date differs.
    official = [("2020-07-31", "add", "SBICARD"), ("2020-07-31", "remove", "VEDL")]
    observed = [(str(day), action, symbol) for day, action, symbol in vedanta]
    affected = [day for day in calendar if any(
        (old <= day) != (new <= day)
        for (old, action, ticker), (new, act, name) in zip(observed, official)
        if (action, ticker) == (act, name))]
    mismatches = db.execute("""
        WITH a AS (SELECT date::DATE AS d, isin FROM rosters WHERE date BETWEEN ? AND ?),
             b AS (SELECT as_of_date::DATE AS d, isin FROM fund WHERE as_of_date::DATE BETWEEN ? AND ?)
        SELECT d, count(*) FILTER (WHERE b.d IS NULL), count(*) FILTER (WHERE a.d IS NULL)
        FROM a FULL JOIN b USING(d,isin) GROUP BY d ORDER BY d
        """, [warmup, END, warmup, END]).fetchall()
    actions = db.execute("SELECT count(*) FROM actions WHERE ex_date BETWEEN ? AND ?",
                         [warmup, END]).fetchall()[0][0]
    captures = db.execute("SELECT date, result FROM captures WHERE date BETWEEN ? AND ? ORDER BY date",
                          [warmup, END]).fetchall()
    blockers = []
    if any(x["different"] or x["exchange_only"] or x["candidate_only"] for x in checks):
        blockers.append("Exchange quote discrepancies")
    if observed != official:
        blockers.append("July 2020 Nifty 500 effective date conflicts with its source notice")
    if any(a or b for _, a, b in mismatches):
        blockers.append("Different month-end identifier sets in the two reconstructions")
    # Review the evidence supplied by this inventory. Column presence alone cannot admit a source.
    if len(checks) < len(calendar) - first + 150:
        blockers.append("Incomplete independent coverage of sessions and suspensions")
    if len(captures) < len(mismatches) or any(r != "MATCH" for _, r in captures):
        blockers.append("Incomplete independent roster confirmations")
    if not {"sector", "published_at"}.issubset(db.sql("FROM rosters").columns):
        blockers.append("No dated broad sector history with publication evidence")
    if not {"published_at", "revision", "settlement"}.issubset(db.sql("FROM actions").columns):
        blockers.append("No complete publication, revision and settlement records for corporate actions")
    return dict(status="Blocked" if blockers else "Requires source review",
                payoffs_computed=False, blockers=blockers, warmup=warmup,
                quotes=rows, first=START, last_decision=calendar[-6], last_exit=calendar[-1],
                sessions=len(calendar)-first, decisions=len(calendar)-first-5, actions=actions,
                changes=changes, captures=[(str(day), result) for day, result in captures],
                notice_events=observed, affected_sessions=len(affected), months=len(mismatches),
                month_differences=[(str(day), a, b) for day, a, b in mismatches if a or b],
                exchange_checks=checks)


def audit(folder=LOCAL):
    import duckdb
    paths = verify_sources(folder)
    with duckdb.connect() as db:
        result = inspect(db, paths)
    verify_sources(folder)
    return result


if __name__ == "__main__":
    import json
    print(json.dumps(audit(), indent=2))

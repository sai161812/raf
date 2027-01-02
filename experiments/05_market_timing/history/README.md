# Historical reconstruction checks

The [source review](../../../research/04-market-timing/replication.md) found conflicts in the 2019–23 records. The historical comparison is **Blocked**. The source audit and the development replay have separate inputs. Neither calculates returns for the blocked period.

## Reproduce

From the repository root, verify the [recorded versions](versions.sha256) of the protocol, source inventory and implementation. With Python 3.12 or later, run the regular tests, including the 14 new cases in [test_history.py](test_history.py).

```sh
sha256sum --check experiments/05_market_timing/history/versions.sha256
python3 -B -m unittest discover -s experiments/05_market_timing -v
```

For the two [real-data integration tests](check_real_data.py), use DuckDB 2.0.1 and the local files described below. These tests are explicit so a checkout without market data can still run the regular tests.

```sh
uv run --no-project --with duckdb==2.0.1 python -B -m unittest -v experiments.05_market_timing.history.check_real_data
```

To see the source differences and the replay results separately, run the following commands.

```sh
uv run --no-project --with duckdb==2.0.1 python -B -m experiments.05_market_timing.history.audit
uv run --no-project --with duckdb==2.0.1 python -B -m experiments.05_market_timing.history.replay
```

## Inputs and boundaries

- [audit.py](audit.py) reads the 24 files in [sources.csv](sources.csv) from the ignored `local/` directory. Save each source under the corresponding file name. Links may change over time. A different hash requires a new source review. The audit compares positive-volume EQ, BE and BZ rows against ten official NSE reports by session, symbol and series. It checks ISIN, raw open, raw close, quantity and rupee turnover. The month-end differences show the date, the count of identifiers only in the index reconstruction and the count only in the fund portfolio. A failed admission check is an expected audit result.
- [reconstruct.py](reconstruct.py) takes normalized data. A stock key follows one verified security through renames. Issuer keys enforce one primary line. The caller must verify identity transitions, action terms, publication evidence and calendar coverage. The known date comes from the publication timestamp in India. It cannot be inferred from the ex-date. Each adjustment scales earlier closes and is applied only once per event. Unrepresentable actions require source review.
- [pricing.py](pricing.py) uses separate fee schedules for the historical fixtures and the original development replay. It accepts verified quote objects and accounts for the last known mark on an unresolved exit. It blocks a reappearing claim. Its inputs must distinguish verified missing trades from absent reports.
- [replay.py](replay.py) requires the [existing P3 local data and outputs](../../04_stock_selection/README.md#run). It reuses the original fixed roster and adjusted prices to test compatibility. It freezes decisions, dates, order weights and turnover before reading saved accounts. It checks all eligible rows, recomputes both cost cases, compares the money within ₹0.000001 and repeats the original evaluation. This replay leaves the published reports unchanged.

No adapter promotes the rejected candidate files to verified input. Replacing the roster with a fund portfolio or carrying current sector labels back in time would change the experiment.

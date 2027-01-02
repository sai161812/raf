# Quantitative trading research

We are building a system that ranks Indian stocks, estimates what a trade could earn after costs and decides when to hold cash.

Start with [where we are](persistence/README.md) and [what changed](persistence/history.md). The [agent handoff](HANDOFF.md) explains the evidence, the open data problem and how to restore a working checkout.

## Agreed research direction

| Decision | Commitment |
|---|---|
| Market | Indian cash equities |
| Initial universe | Liquid Nifty 500 constituents, using membership and liquidity information available at each decision date |
| Trading style | Quantitative swing and positional trading |
| Initial horizon | Five trading sessions |
| Later horizon comparison | 1, 3, 5, 10 and 20 trading sessions, keeping five as the baseline |
| Prediction approach | Combine cross-sectional ranking with absolute return forecasts. Rank eligible stocks against each other, then estimate whether each opportunity can beat cash after costs. |
| Primary objective | Sustainable returns after costs within acceptable risk, including limits on drawdown, liquidity and concentration |
| Initial exposure | Long-only paper trading without leverage. Holding cash is a valid decision. |

Five sessions is the baseline. The development studies use a fixed February 2024 stock list. From Problem 2 onward we require at least ₹10 crore in median daily turnover over the previous 20 sessions. Historical membership by date, final liquidity and risk limits, model choice and a profitable strategy remain open.

## Progress

- **Problem 1 · Price formation** — Implementation and review complete. See the [worked example](research/01-price-formation/README.md), [replay output](experiments/02_price_formation/outputs/demo.txt) and [review findings](experiments/02_price_formation/README.md).
- **Problem 2 · Return decomposition** — All four fixes passed review. We also added recovery after interrupted report writes and reproduced the historical results. [Implementation and acceptance checks](experiments/03_return_decomposition/README.md) · [Review](research/02-return-decomposition/review.md) · [Data audit](research/02-return-decomposition/data-audit.md)
- **Problem 3 · Stock selection** — Implemented and verified. The locked experiment returned No support because the peer-adjusted portfolio lost money after costs. [Results](experiments/04_stock_selection/README.md) · [Research protocol](research/03-stock-selection/README.md) · [Execution and costs](research/03-stock-selection/execution.md) · [Coding brief](research/03-stock-selection/coding-brief.md)
- **Problem 4 · When to hold cash** — Verified on the development sample. Selective entry averaged +0.097% after costs per decision, including cash dates. Omitting five April signals left a loss. The separate 2020–23 comparison is blocked by historical data gaps. [Results](experiments/05_market_timing/README.md) · [Protocol](research/04-market-timing/README.md) · [Source review and next action](research/04-market-timing/replication.md) · [Real-data tests](experiments/05_market_timing/history/README.md)

We work through one problem at a time. Agree on the design and tradeoffs, prepare a coding brief, implement, review the evidence and refine the component together before moving on.

## Project layout

Research folders hold the reasoning, source evidence and acceptance criteria. Experiments contain runnable Python and tests. Experiment numbers follow the order in which the studies were built, so Problem 1 uses experiment 02.

| Topic | Files |
|---|---|
| Price formation | [Design brief](research/01-price-formation/coding-brief.md) · [BEL evidence](research/01-price-formation/nse-case.md) · [Replay](experiments/02_price_formation/replay.py) · [Tests](experiments/02_price_formation/test_replay.py) |
| Return decomposition | [Design brief](research/02-return-decomposition/coding-brief.md) · [Audit](research/02-return-decomposition/data-audit.md) · [Implementation and results](experiments/03_return_decomposition/README.md) |
| Stock selection | [Decision criteria](research/03-stock-selection/README.md#decision-rule-applied-once) · [Worked trade](research/03-stock-selection/execution.md#worked-example-with-invented-prices) · [Acceptance tests](research/03-stock-selection/coding-brief.md#acceptance-tests) |
| Market timing | [Decision rule](research/04-market-timing/README.md) · [Data and execution](research/04-market-timing/data-and-execution.md) · [Coding brief](research/04-market-timing/coding-brief.md) |
| Earlier five-session study | [Method and results](experiments/01_five_sessions/README.md) |
| Broader research | [Trader judgement](research/trader-judgement/README.md) |

## Run locally

Use Python 3.12 or later from this directory. The tests and order replay use the standard library. One test skips when the local price panel is absent.

For a full rebuild, first follow the [source file and panel instructions](experiments/01_five_sessions/README.md#reproduce-locally). The inputs and detailed trading results stay local. Panel preparation and the historical runs for Problems 2 and 3 require DuckDB. If it is missing, replace `python3` on those commands with `uv run --no-project --with duckdb==2.0.1 python`. Run Problem 3 before Problem 4 to create its required files.

```sh
python3 -B experiments/02_price_formation/replay.py
python3 -B -m unittest discover -s experiments/02_price_formation -v
python3 -B -m unittest discover -s experiments/01_five_sessions -v
python3 -B experiments/01_five_sessions/study.py
python3 -B -m unittest discover -s experiments/03_return_decomposition -v
python3 -B experiments/03_return_decomposition/historical.py
python3 -B -m unittest discover -s experiments/04_stock_selection -v
python3 -B experiments/04_stock_selection/run.py
python3 -B -m unittest discover -s experiments/05_market_timing -v
python3 -B experiments/05_market_timing/run.py
```

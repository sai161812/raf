# Quantitative trading research

We are building a system that ranks Indian stocks, estimates what a trade could earn after costs and decides when to hold cash.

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

The five-session window gives us a common starting point. We have yet to establish a profitable strategy or an optimal holding period. Liquidity thresholds, risk limits and model choices remain open.

## Progress

- **Problem 1 · Price formation** — Implementation and review complete. See the [worked example](research/01-price-formation/README.md), [replay output](experiments/02_price_formation/outputs/demo.txt) and [review findings](experiments/02_price_formation/README.md).
- **Problem 2 · Return decomposition** — [Draft next steps](research/02-return-decomposition/README.md) for separating market, industry and stock-specific movements. Work is paused before implementation.

We work through one problem at a time. Agree on the design and tradeoffs, prepare a coding brief, implement, review the evidence and refine the component together before moving on.

## Project layout

Research folders hold the reasoning, source evidence and acceptance criteria. Experiments contain runnable Python and tests. Experiment numbers follow the order in which the studies were built, so Problem 1 uses experiment 02.

| Topic | Files |
|---|---|
| Price formation | [Design brief](research/01-price-formation/coding-brief.md) · [BEL evidence](research/01-price-formation/nse-case.md) · [Replay](experiments/02_price_formation/replay.py) · [Tests](experiments/02_price_formation/test_replay.py) |
| Earlier five-session study | [Method and results](experiments/01_five_sessions/README.md) |
| Broader research | [Trader judgement](research/trader-judgement/README.md) |

## Run locally

Use Python 3.12 or later from this directory. The replay and tests use the standard library.

```sh
python3 -B experiments/02_price_formation/replay.py
python3 -B -m unittest discover -s experiments/02_price_formation -v
python3 -B -m unittest discover -s experiments/01_five_sessions -v
```

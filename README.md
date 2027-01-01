# Quantitative trading research

**Current work — Problem 1. Why did the price move?** Start with the [worked example](research/01-price-formation/README.md), then follow the [replay output](experiments/02_price_formation/outputs/demo.txt) and [review results](experiments/02_price_formation/README.md).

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

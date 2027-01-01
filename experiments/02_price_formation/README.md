# Problem 1 · Continuous market replay

Run the demonstration and checks from the project root using Python 3.12 or later.

```sh
python3 experiments/02_price_formation/replay.py
python3 -m unittest discover -s experiments/02_price_formation -v
```

[Saved demonstration](outputs/demo.txt) shows the 700-share purchase, identical trades with opposite initiators, and the reduced BEL case.

## Design and review

The [replay](replay.py) processes one event at a time. A dictionary keyed by order ID preserves arrival order and lets a cancellation remove exactly one live order. For each incoming order, the matcher sorts the opposite side once by best price. Equal prices retain arrival order, even after a partial fill. Trades execute at the resting price. Unfilled limit quantities wait in the book and unfilled market quantities expire.

The [brief](../../research/01-price-formation/coding-brief.md) suggested an ordered list. The dictionary keeps the same priority rule and simplifies cancellation. Sorting and saving the visible book for each order is suitable for small examples. Large historical runs would need separate performance testing.

Prices use integer paise. Midpoints and average fill prices use exact fractions until display. Each step saves immutable before and after snapshots. The formatter shows the opening book once, then each new state.

| Check | Result |
|---|---|
| Original example | 700 shares, ₹70,290 gross, ₹100.4143 VWAP |
| 600-share versus 601-share boundary | Last trade changes from ₹100.50 to ₹101 |
| Cancellation and additional depth | Expected price and quantity changes reproduced |
| Limit, equal-price priority, partial fills and exhaustion | Exact fills and balances |
| Identical trades with opposite initiators | Same final book and LTP, different initiators |
| Historical BEL example | All five fills and the seller's 299 active, 2 passive and 4,649 live shares reproduced |
| Invalid inputs, sell symmetry and prefix preservation | Passed |

## Review findings

All 16 [replay tests](test_replay.py) and six earlier study tests passed on Python 3.14.10. The previous checks could miss a fill credited to the wrong order when totals balanced. The tests now reconstruct each order's balance from fills and removals. One new example buys 300 shares immediately, leaves 50 on the bid, fills 15 as a resting buyer and cancels the last 35.

A separate review compared fills, remaining quantities and last prices after 10,000 generated events against a priority-queue implementation (100 runs of 100 events, seed 1027). All matched. The six BEL inputs and five fills also matched the archived records after verifying the archive digest. These were one-time review checks. The local test suite uses the reduced [BEL fixture](../../research/01-price-formation/nse-case.md) and requires no archive.

## What the examples establish

The first 600 shares consume all offers through ₹100.50. The best remaining offer is ₹101, but the last trade is still ₹100.50. Buying one more share executes at ₹101 and changes the last price.

A seller can also initiate an uptick. If a buyer first posts a bid at ₹101 while the last trade was ₹100, a seller can trade against that bid. Reversing the arrivals produces the same trade price and size with a buyer initiating. The order history identifies the initiator. Neither sequence reveals motive or predicts the next move.

No blocking matching defect was found. The review covers a small, fully visible book and a reduced historical example. Full exchange behaviour remains outside scope. Owner discussion and acceptance are open.

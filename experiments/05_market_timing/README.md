# Problem 4 · Five-session market timing

Protocol 1 was implemented and verified on 2 January 2027. The calculation follows the [research protocol](../../research/04-market-timing/README.md) and [coding brief](../../research/04-market-timing/coding-brief.md).

The [later reconstruction](history/README.md) reproduced the development results. The [separate historical review](../../research/04-market-timing/replication.md) found conflicting and incomplete records. No 2020–23 returns were calculated.

## Development results

The replay covers the same 311 decision dates as Problem 3. The rule trades on 147 dates after the eligible stocks declined on average and holds cash on 164 dates. The random comparison buys equally often within each year and starting offset.

| Policy | Net return (bp per decision) | Higher-cost net (bp) |
|---|---:|---:|
| Selective entry (G) | +9.702 | +4.759 |
| Always enter (A) | −31.805 | −42.217 |
| Same-frequency random entry (M) | −15.254 | −20.174 |
| Cash | 0 | 0 |

One basis point is 0.01%. The selective rule improves returns by 41.508 bp against always entering and 24.957 bp against the grouped random expectation. Its approximate 95% interval against cash is −23.719 to +45.394 bp. Its worst date lost 837.050 bp.

Removing the 4–11 April 2025 episode leaves the selective rule at −3.374 bp per remaining decision. Removing all thirteen decision dates whose holding sessions intersect that episode leaves +1.754 bp. The rule fails the cash interval and the simple episode omission requirements.

**Evidence label · Development only.** The sample had already been explored when the rule was chosen. The [historical replication](../../research/04-market-timing/data-and-execution.md) requires separately admitted data. The [full numerical report](outputs/summary.txt) includes all three interval lengths, both costs, adverse spreads, original years and offsets, tail risk and omitted dates.

## Implementation

| File | Responsibility |
|---|---|
| [timing.py](timing.py) | Freeze the eligible-stock mean, raw ranking and entry decision using information through the decision close. |
| [evaluation.py](evaluation.py) | Reconcile accounts, evaluate the four policies and calculate stress, uncertainty and episode sensitivity. |
| [run.py](run.py) | Verify the pinned inputs, replay the development sample and publish the report after acceptance checks. |
| [test_timing.py](test_timing.py) | Synthetic acceptance tests covering signals, statistics, accounting and failure handling. |

The same full-size Problem 3 account supplies each policy's return. The higher-cost case uses Problem 3's separately sized higher-cost accounts. Entry and exit expenses combine fees and slippage in the source. Returns include unused cash and use independent starting capital of ₹1 crore per decision. The random policy's tail statistics describe the distribution of expected five-session returns across decision dates.

## Verification

- All 23 timing tests and all 68 earlier tests passed after review.
- Both final replays produced byte-identical summaries and local audit records.
- An independent calculation from the original price panel verified all 112,028 raw returns, decisions and chosen stock keys. All 311 date comparisons and 54 episode omissions were reconciled against separate counts, profit totals and actual holding-session intersections.
- The grouped random expectation independently reproduced −15.254092 bp. On 30 September 2024 the eligible mean was −0.459836%, so the rule took the R account's loss of ₹370,851.09. On 24 September 2024 the mean was +0.938010%, so the rule kept cash and avoided an R loss of ₹103,535.57.
- Appending corrupt bytes to a temporary copy of the P3 accounts caused the hash check to fail. The last successful report was preserved.

## Review and corrections

On 2 January 2027 we reproduced and fixed the following issues.

- The numerical checks could pass when the episode results were missing or a one-pass iterator had already been read. The evaluator now checks both removal methods for each episode. The replay independently checks coverage of all 27 episodes.
- The random control could assign a positive entry probability to a date with no eligible stocks. Empty dates now have zero probability and stay in the calendar. All 311 development dates had eligible stocks.
- The risk calculation treated any unrecognised cost case as the high-cost case. It now rejects invalid cases. The local report also includes the required year and offset breakdowns for risk and execution.
- Accounts could show fills without buying any shares or imply a negative sale value. The checks now reconcile purchase amounts, turnover, claims and capital. We also verified the identity of the P3 run against its summary and manifest and fixed Python module imports.

The original decisions, date comparisons and episode omission files matched the corrected replay byte for byte. An independent calculation reproduced all nine reported intervals across 15,000 block resamples, all 54 omission results and the 56 new risk rows. The two failed research checks still concern the lower bound against cash and the April episode.

## Run

From the project root, use Python 3.12 or later.

```sh
python3 -B -m unittest discover -s experiments/05_market_timing -v
python3 -B experiments/05_market_timing/run.py
```

The development runner reads the pinned P3 summary, manifest, decisions and paired accounts. If these local files are absent, follow the [P3 reproduction instructions](../04_stock_selection/README.md#run). It checks their hashes and locks the entry decisions before parsing outcome values.

The tracked summary points to a local ignored run directory. Its manifest contains input, code and output hashes, the locked decision hash, versions, counts, seed and numerical requirements that failed. The decisions, date comparisons and omission tables provide the detailed audit.

`risk_by_group.csv` gives returns as fractions and money in rupees by decision year and original offset, for each cost case. The calendar rows include cash dates. The G active rows show both policies on the same dates when G chose to enter. The tail is the average of the worst 5% of observations in that row's sample, rounding the number of observations up.

# Problem 3 · Five-session stock selection

Protocol 1 was implemented and verified on 1 January 2027. The data, trading rules and decision criteria follow the [research protocol](../../research/03-stock-selection/README.md), [execution rules](../../research/03-stock-selection/execution.md) and [coding brief](../../research/03-stock-selection/coding-brief.md).

## Result

**No support.** The peer-adjusted portfolio had the highest net return among the stock portfolios. Its average five-session return was negative after trading costs, triggering the cash criterion.

| Portfolio | Gross (bp) | Net (bp) | Higher-cost net (bp) |
|---|---:|---:|---:|
| Raw (R) | +1.692 | −31.805 | −42.217 |
| Scaled raw (Z) | −4.067 | −37.453 | −47.784 |
| Scaled peer residual (P) | +2.487 | −30.903 | −41.229 |
| Diversified (D) | −12.019 | −48.278 | −57.794 |
| Cost-matched benchmark | −12.689 | −46.069 | −56.394 |
| Cash | 0 | 0 | 0 |

One basis point (bp) is 0.01%. The primary P minus R difference was +0.902 bp, with a 20-session block interval of −3.249 to +5.235 bp. P minus Z was +6.549 bp with an interval of +2.003 to +11.017 bp. All five base reinvestment schedules for P ended below the initial ₹1 crore, with ending values of ₹76.22–83.39 lakh and maximum drawdowns of 20.15–26.66%.

The [full numerical summary](outputs/summary.txt) includes both cost scenarios, the three confidence interval lengths, year and offset results, sector contributions, outstanding claims and all 50 schedule balances.

The [follow-up investigation](../../research/03-stock-selection/investigation.md) explains why the stock picks beat a comparable basket but lost money, and how one April rebound affected the results after declines.

## Implementation

| File | What it does |
|---|---|
| [selection.py](selection.py) | Builds immutable decisions from P2 history. Secures the same eligible set and target sector allocations for all methods. |
| [execution.py](execution.py) | Models whole-share buys and sells, dated fees, slippage, missing prices, and the last marked value of suspended positions. |
| [study.py](study.py) | Evaluates paired returns, probability-weighted tickets, bootstrap intervals and cash-funded schedules. |
| [run.py](run.py) | Checks P2 coverage, joins original dated source quotes and writes the completed report. |

## Verification

- All 24 component tests and 44 earlier tests passed (68 total) using Python 3.14.10 and DuckDB 2.0.1.
- Preflight matched 232,026 quotes, 311 evaluation dates, 112,028 eligible observations and 20,008 targets per ranking method. All expected entry and exit series counts matched.
- An independent DuckDB reconstruction from the original Parquet files, membership and identity intervals reproduced the first date's 371 sets of scores and ranks and 67 picks per ranking. Independent whole-share calculation matched the gross and net profit of all invested portfolios and the expected matched benchmark within ₹0.000001.

  | 24 September 2024 decision | Gross P/L (INR) | Net P/L (INR) |
  |---|---:|---:|
  | R | −70,444.40 | −103,535.57 |
  | Z | −50,788.38 | −83,890.26 |
  | P | −17,937.44 | −51,055.48 |
  | D | −33,814.60 | −70,049.10 |
  | Cost-matched | −33,273.79 | −66,302.82 |

- The independent audit also confirmed IDFC had no entry quote for the 9 October 2024 signal. An eligible ranked-budget ticket for 3 October bought 1,369 shares, then had no fifth-session exit quote. It retained a claim of ₹147,810.93 with zero sale proceeds or exit fees. No symbol-specific trading exception was used.
- The saved ticket audit reconciled all paired date accounts from the decision weights, reproduced the three primary confidence intervals with direct block resampling and checked balances across all 50 schedules.
- Two complete historical runs produced byte-identical summaries and detailed files, verified by SHA-256.

The findings remain subject to the fixed historical membership, broad sectors, retrospective adjustments, approximate fills and settlement, and modeled costs documented in the protocol. The eight unresolved diversified exits include IDFC and PEL.

## Review and corrections

| Reproduced issue | Correction |
|---|---|
| Overlapping cycles could reuse future sale proceeds. A mismatched signal could trade before the decision. | The simulator checks the calendar index, decision date, forward sessions and five-session spacing. Unknown schedule names raise an error. |
| Rounding a one-third weight before multiplying by capital bought 98 shares when 99 were affordable. | Both calculations now multiply the budget by the allocation numerator before dividing. |
| Changing a raw opening price between P2 and P3 could pass the close and series checks. | P3 rechecks the source hashes before computing returns. A modified Infosys open in a temporary file failed this check. |
| A non-finite comparison could produce a positive verdict. | The statistics code rejects non-finite observations, invalid intervals and incomplete offset sets. |
| The recorded checksum excluded the summary's final line. | The manifest covers the complete published file. The account and schedule CSVs flag values tied to unresolved holdings as provisional. |
| Loading both experiments named `study.py` in one interpreter caused eight test errors. | The runner imports the stock selection study by directory. Both test orders passed. |

Compared with the original run, every decision, fill, fee and profit matched across 792,216 ticket records. The largest difference in a ticket budget or unused allocation was ₹1 × 10⁻³⁴. All 3,732 date accounts and 15,550 daily balances matched. The decision remains **No support**.

## Run

From the project root with Python 3.12+ and DuckDB available:

```sh
python3 -B -m unittest discover -s experiments/04_stock_selection -v
python3 -B experiments/04_stock_selection/run.py
```

The runner expects the same local source files as P2. `outputs/summary.txt` points to the completed detail directory under `outputs/runs/`. The local manifest records settings, software versions, input hashes and the CSV hashes. Details include ranks, weights, shared ranked-size and diversified tickets, date and sector accounts, comparisons and daily schedule balances. In the paired ticket file the Matched rows carry the common ranked-size tickets. Reconstruct R, Z and P from their recorded decision weights. Schedule tickets include their portfolio and offset. A complete detail record occupies approximately 594 MiB and stays local. Identical runs reuse the record.

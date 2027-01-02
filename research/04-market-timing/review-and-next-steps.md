# Project review and next steps

**2 January 2027 · Problem 4 · Development only**

The subsequent [historical data review](replication.md) records what happened when we followed this plan.

The experiments reproduce the reported results. The best lead so far is the decision to hold cash. It helped avoid losses on this sample, but we have yet to show that trading reliably earns more than cash. We have a way to test trading ideas. We have yet to train a forecasting model or build the news research, learning and paper trading systems.

## What did the experiments establish?

| Question | Finding |
|---|---|
| [Do recent winners keep winning?](../../experiments/01_five_sessions/README.md) | The strongest fifth lagged the group in both years before costs. The weakest fifth beat the group in 2025 while still losing money. Relative ranking alone cannot decide whether to trade. |
| [What would an order cost?](../../experiments/02_price_formation/README.md) | The example buy filled 700 shares at four prices for ₹70,290. This replay is a separate teaching and testing tool. Problems 3 and 4 use daily opens and closes with estimated trading costs. |
| [Is a move unusual for a stock?](../../experiments/03_return_decomposition/README.md) | We can compare a stock with the market and its broad sector, then measure the remaining move against its own history. This describes past returns. It does not establish their cause or predict a reversal. |
| [Did the peer ranking pay?](../03-stock-selection/investigation.md) | **No support.** The average five-session gain of 2.49 basis points before costs fell to a loss of 30.90 after costs. All five reinvestment schedules lost money. The peer ranking beat the simple ranking by only 0.90 basis points on average. |

## What did holding cash change?

Problem 4 kept the **simple** ranking. It bought the weakest fifth in each eligible sector only when the eligible stocks had fallen on average over the previous five sessions. Decisions used the close, entry used the next open and exit used the fifth close.

| Decision | Dates | Profitable baskets | Losing baskets | Mean basket return after costs |
|---|---:|---:|---:|---:|
| Entered | 147 | 74 | 73 | +0.2053% |
| Skipped, had we entered | 164 | 66 | 98 | −0.7871% |

Holding cash earned zero on the skipped dates. Across all 311 decisions the rule averaged **+0.0970%** after costs, compared with **−0.3181%** for always entering and **−0.1525%** for random entry equally often within each year and starting schedule. Doubling assumed slippage left +0.0476%. The worst decision lost 8.37%.

Two checks explain why we cannot count on the gain.

1. The approximate 95% interval against cash runs from **−0.2372% to +0.4539%**. The intervals against both trading alternatives were positive. Avoiding a losing strategy is easier than establishing a profit.
2. Just five decisions on 4, 7, 8, 9 and 11 April 2025 contributed **+0.1302 percentage points** to the full average. They shared a rebound. Removing those decisions left **−0.0337%** across 306 dates. Removing all 13 dates with overlapping holdings left **+0.0175%** across 298 dates because it also removed three losing entries and five cash dates.

These are overlapping five-session comparisons from 24 September 2024 to 23 December 2025. Each decision starts with a separate ₹1 crore. They cannot be compounded into a portfolio return. The rule was discovered on these dates. We used a [fixed February 2024 stock list and retrospective price adjustments](../02-return-decomposition/data-audit.md). The list misses later changes in membership and sectors. Only the first study included both Tata Motors share classes. The subsequent studies kept one vote per issuer.

## What we checked

- Ran all 91 tests with Python 3.14.10. Rebuilt the panel in a separate working directory from the three local files checked by [prepare.py](../../experiments/01_five_sessions/prepare.py) using DuckDB 2.0.1. Reproduced the initial study, order replay and Problem 2 report. All six Problem 3 and four Problem 4 result tables matched byte for byte.
- The rebuilt gzip header has a different timestamp. The decompressed prices are identical. The compressed file hash changes the run identifiers and the last line pointing to each local manifest. All other lines of both trading summaries matched.
- Recalculated from the original quotes using the rebuilt ticker mapping, independently of the experiment calculations. All 227,500 screening outcomes, 188,086 peer comparisons and 114,502 scaled residuals agreed. All 336,084 ranks matched. Gross and net profit agreed to within ₹0.000001 for all 1,866 date accounts across three rankings and two cost cases.
- Rechecked the 311 entry decisions and four policy returns under both cost cases. Recomputed all nine intervals using 5,000 block samples each at lengths 10, 20 and 40. To check the table above, group the local `date_comparisons.csv` by `active` and count the signs of `base_A`, the return if we always entered. Use `base_G` for the rule's actual mean including cash. The [report](../../experiments/05_market_timing/outputs/summary.txt) gives the detailed numbers and the local run path.

## Proposed next steps

**Stop for owner review here.** The current implementation has passed verification. The [protocol](README.md#decision-rule-for-one-previously-unused-sample) and trading assumptions are unchanged. We have not started the separate historical test.

1. **Check data availability first.** After acceptance, prepare a source and coverage table for the [specified 2020–23 period and 150 earlier sessions](data-and-execution.md#which-dates-can-answer-the-question). Confirm the period did not influence the rule. Record access rights, versions, publication and effective dates, coverage and gaps for the calendar, membership, sectors, identities, quotes, turnover, corporate actions and suspensions. Check the evidence for period-specific fees and settlements. Stop with a list of gaps if reconstruction is unreliable. Keep returns out of this step.
2. **If the records qualify, prepare the implementation brief.** Design how to reconstruct what was known on each day. Define checks for changing membership, late corrections, fees and exits. Review the design before coding. Test on synthetic cases, reconcile the reconstructed universe and freeze decisions before joining outcomes.
3. **Run one separate historical test after review.** Apply the locked criteria once. Record a blocked, inconclusive or negative result as such. Only a result of **Worth forward validation** justifies planning a forward test of this rule. Keep 2026 onward untouched. Paper trading would also require a cash-funded portfolio and risk limits.

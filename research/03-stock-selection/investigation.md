# Why did the five-session strategy lose money?

**2 January 2027 · Exploratory review of [Problem 3](README.md).** The original verdict remains **No support**. The peer ranking picked stocks that held up better than a comparable basket. It added little over the simple ranking, and neither earned enough to cover trading costs.

## Where the money went

Each number below is an average over 311 decision dates, in basis points of starting capital per five-session trade. One basis point (bp) is 0.01%. Each date starts with ₹1 crore. The windows overlap, so these averages do not describe compounded wealth.

| Step | Change (bp) |
|---|---:|
| Expected gross return from choosing the same number of stocks at random within each sector | −12.69 |
| Gross improvement from the peer ranking (P) | +15.18 |
| **P before costs** | **+2.49** |
| Securities transaction tax | −19.83 |
| Other fees and duties | −3.22 |
| Assumed slippage | −10.35 |
| **P after costs** | **−30.90** |

Total costs were 33.39 bp before rounding the components. Adding back only the explicit slippage charge while keeping fills fixed still leaves **−20.56 bp**. Doubling slippage under the [execution rules](execution.md) gave −41.23 bp.

Some recovery came too early. From the decision close to the next open, P's intended holdings rose 14.40 bp on average, compared with 10.32 bp for the matched basket. The strategy could enter only at the open. From there, P's average gross gain at each successive close was −7.70, −6.10, −2.90, +0.29 and +2.49 bp. These are marks on the same holdings. No exit rule changed.

## What stock selection contributed

- **Against random picks in the same sectors**, P gained 15.17 bp net on average. It beat that comparison on 184 dates and still lost money on 88 of them. Its advantage was positive in 11 of 16 calendar months and 12 of 19 sectors. Financial Services and Power supplied 53% of the advantage. Only three sectors contributed positive net returns to P itself.
- **Against buying the weakest stocks by simple five-session return (R)**, P gained just 0.90 bp. The 95% block interval ran from −3.25 to +5.24 bp. The rankings shared 16,155 of 20,008 picks. P beat R in two of the five starting offsets. Keep R as the simpler research benchmark.
- **Against cash**, P lost on average even after dropping any one block of 20 consecutive decision dates. Its remaining mean ranged from −47.60 to −13.75 bp. All five reinvestment schedules lost money, with peak-to-trough declines of 20.15% to 26.66%.

The matched comparison uses the same sector counts, order budgets and costs as P. It includes four unresolved IDFC exits in October 2024 and four PEL exits in September 2025 at their last marks, weighted by selection probability. Valuing them at zero increases P's advantage to 15.91 bp. P and R had no unresolved exits. Both missed two entries, QUESS and PEL.

## Did the previous five sessions matter?

At each decision close, average the previous five-session returns of all 337–378 eligible stocks, weighting each stock equally. Split dates at zero. This measures the stocks in our sample. It is separate from an index return. The grouping was explored after seeing P3's results.

| Prior average move | Dates | P net (bp) | R net (bp) | Matched net (bp) | P minus matched (bp) |
|---|---:|---:|---:|---:|---:|
| Decline | 147 | +21.00 | +20.53 | +0.45 | +20.55 |
| Rise | 164 | −77.43 | −78.71 | −87.77 | +10.34 |
| Decline excluding 4–11 April 2025 | 142 | −5.55 | −7.27 | −24.17 | +18.62 |

The gap between the first two rows was 98.43 bp for P. The matched basket accounted for 88.22 bp of that gap. P's extra advantage changed by only 10.22 bp, with a 95% block interval of −9.45 to +29.29 bp. Most of the difference was shared by the wider basket.

**Five overlapping trades drove the positive average.** The 147 decline dates formed 27 consecutive stretches. Leaving out each stretch in turn, only one reversed the sign for both P and R. The signals on 4, 7, 8, 9 and 11 April 2025 earned an average of 7.75% net for P. All five held positions on 15 April. They are five views of a shared rebound. Across all 147 dates P was profitable on 73, and the interval for its mean was −44.62 to +99.27 bp.

Counting skipped dates as zero, trading R only after declines averaged +9.70 bp across all 311 dates, with an interval of −23.72 to +45.39 bp. Choosing 147 dates uniformly at random would average −15.03 bp across the same calendar in expectation. Leaving out the April stretch brings the decline rule to −3.37 bp across the remaining 306 dates. Avoiding some losses looks worth testing. Profitability remains unproven.

## One proposed question for Problem 4

**On unseen dates, does buying recent fallers only after the eligible basket declines beat cash, always buying and trading equally often on randomly chosen dates after costs?**

Keep R, the five-session lookback and holding period, and the zero cutoff fixed. Before looking at fresh returns, specify the comparisons, cost stress and test for dependence on the strongest stretch. Use membership, sectors and corporate actions as known on each date. The 2024–25 sample is already explored. Problem 4 awaits a decision.

## How to check the numbers

Use the run named at the end of the [saved summary](../../experiments/04_stock_selection/outputs/summary.txt) and the [reproduction instructions](../../experiments/04_stock_selection/README.md#run). The summary, five input files and six output tables matched the manifest hashes.

1. Match base-case independent `Matched` tickets to `decisions.csv` by decision date and original stock key. All 112,028 raw returns and the available holding marks were checked against the price panel. Sum ticket profits for each ranking's picks, or multiply each eligible ticket by its sector selection probability for the matched basket. The daily gross and net totals reconcile to `date_accounts.csv` for P, R, scaled raw and Matched.
2. For the pre-entry gap use target weights and zero contribution for a missing open. For each later close subtract the purchased principal from the saved position mark. Divide by starting capital. Calculate sector contributions by dividing summed contributions by all 311 dates.
3. Group consecutive negative dates in decision-session order. For each omission, remove one whole group and average the remaining dates with equal weight per date. For the random-date expectation, multiply the always-trade mean by 147/311.
4. For the descriptive 95% intervals, use the protocol's 5,000 circular resamples of 20-date blocks with seed 202401. Resample the sign and paired outcomes together across the full calendar, then recalculate each group mean. These intervals cannot resolve the fixed membership, retrospective adjustments or selection of this question after seeing the sample.

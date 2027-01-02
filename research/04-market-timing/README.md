# Problem 4 · When should we hold cash?

**Protocol 1 · 2 January 2027 · Implemented and verified on development data.** See the [development results](../../experiments/05_market_timing/README.md) and [coding brief](coding-brief.md). The [historical review](replication.md) found that the available records fail the [data requirements](data-and-execution.md). The historical test stopped before returns.

## The decision

Does buying the weakest stocks in each sector **only after the eligible stocks have fallen on average** improve the five-session return after costs? To justify another test, the rule must earn money, beat entering every time and beat entering equally often on random dates.

[Problem 3](../03-stock-selection/investigation.md) gave **No support** for the peer strategy. Its best lead was a difference between dates. With the simple ranking, buying after declines and holding cash otherwise averaged +9.70 basis points (bp) per decision. Removing five overlapping April signals changed that to −3.37 bp. Both numbers came from the same explored sample. They give us a software check and a reason to investigate.

## Change only the entry decision

1. Use the [P3 common eligible set and raw ranking R](../03-stock-selection/README.md#one-comparison-five-portfolios). Retain the history and sector screens even though R needs no scaling. Relaxing them would change which stocks we test. Never form the signal from the selected losers alone.
2. For every eligible stock, calculate its adjusted close at session `t` divided by its adjusted close at `t−5`, minus one. Let `m_t` be the arithmetic mean of those returns, one vote per stock. This measures our eligible stocks. It can differ from the published Nifty 500.
3. Define `e_t = 1` when at least one stock can be selected. Set `g_t = 1` only when `e_t = 1` and `m_t < 0`. Otherwise set it to zero. A tie means cash. A verified empty universe has no mean and stays in the calendar. Missing data must be investigated separately.
4. When active, buy the lowest raw-return fifth in each retained sector at the next session's open and exit at the fifth close. For sector size `n`, take `floor(n/5)`, breaking ties by stable stock key. Divide capital equally across all picks before applying execution limits. A later signal never closes an existing trade early.
5. Keep the five-session lookback, holding period, zero cutoff, ranking and costs fixed. No alternative thresholds, models, position changes or exits in this experiment.

## What counts as a gain?

Let `r_t` be the after-cost R return on that decision's full ₹1 crore, including idle money. Use zero for verified empty dates. Reset capital on each of the `N` decision dates. Include cash dates in every primary mean. Positive returns averaged only over buys can make a rarely used rule look better than it is.

| Policy | Return attributed to date t | What it tests |
|---|---|---|
| Selective entry G | `g_t × r_t` | The proposed decision |
| Cash C | `0` | Did taking risk pay? |
| Always enter A | `r_t` | Did skipping dates help? |
| Same-frequency random entry M | `p_h × r_t` | Did the choice of dates help beyond trading less? |

**Primary measure** — Mean G minus cash per decision date. Also require positive paired means for G minus A and G minus M. Store fractions and report bp, where 1 bp equals 0.01%. Show mean on active dates, participation, actual fills, deployed capital, fees, slippage, downside, worst date and mean of the worst `ceil(0.05 × N)` date returns for G and A. Show those tail measures separately on active dates. Report by decision year and by starting offset.

**Fair timing comparison** — Number decisions from zero. Within each calendar year and original offset `index mod 5`, let `p_h = sum(g) / sum(e)`, zero if there are no opportunities. Choose the same number of active dates from that group's opportunities uniformly without replacement. Each opportunity has inclusion probability `p_h`. The table gives the exact expected return, including full-size order costs. The comparison matches entry counts. Actual rupees filled can differ. Never scale the ticket before pricing. This retrospective control cannot place orders.

For comparison with the investigation also report the pooled random expectation `sum(g)/sum(e) × mean(A)`, using zero for an empty opportunity set. It is a blend of cash and always entering. The grouped control is more demanding about *when* we took risk. Only the grouped version enters the verdict.

**Overlapping windows** — These averages measure a decision. Consecutive entries share four holding sessions. Show each of the five offsets separately using every fifth decision with its original spacing, including cash. Never compound the overlapping rows or present offsets as independent trials. A later capital simulation would have to price orders again from available cash.

## How we test reliability

- **Dependence.** Use P3's [circular time blocks](../03-stock-selection/README.md#how-to-judge-the-result), 5,000 draws per block length, 20 sessions for the decision and 10 and 40 for sensitivity. Draw whole paired calendar rows including inactive dates. Keep original year and offset labels and recalculate the grouped probabilities on each draw with multiplicities. Report the 2.5th and 97.5th percentiles of each paired mean. These approximate intervals can be wide even with hundreds of trades.
- **One rebound.** An episode is a maximal run of consecutive decision sessions with `g = 1`. First omit each run in turn, keeping everything else fixed. Then repeat each omission removing every decision whose five holding sessions intersect that run's holding sessions, including skipped dates. For indices `a…b`, remove `a−4…b+4`, clipped to the study. Recompute means and grouped probabilities on the remaining calendar, preserving original offsets. Record the worst remaining mean and omitted dates separately for each comparison and both methods. This avoids counting overlapping exposure to one rebound as repeated evidence.
- **Costs and missing exits.** Repeat all three means with doubled slippage, then separately with the [adverse valuation](data-and-execution.md#pricing-and-unresolved-exits) on base fills. Keep the signals identical.

## Decision rule for one previously unused sample

Apply in order. A return or difference up to `1e−12` in absolute value counts as zero. Do not round for decisions.

1. **Blocked** if source, calendar, causality, coverage or accounting checks fail. Withhold performance conclusions. The known 2024–25 sample always carries **Development only**, irrespective of its numbers. Apply the remaining steps only to a separately admitted replication.
2. **Insufficient variation** if an offset lacks either an active decision or a skipped opportunity, or any episode omission leaves no active decision or no skipped opportunity in the remaining study. Report **Inconclusive**. A date without eligible picks is neither.
3. **No support** if any of the three base paired means is nonpositive. Name the failed comparisons.
4. **Worth forward validation** only if all three 20-session lower bounds are positive, all three differences remain positive under each stress and every omission, and all three base differences are positive together in at least four of five offsets. Otherwise **Inconclusive**.

These are conservative research choices. The comparisons are related, and the result cannot establish a live return or acceptable drawdown. A historical replication can justify a later forward test. It cannot authorise trading. Record the result once and stop for review.

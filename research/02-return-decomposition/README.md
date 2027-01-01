# Problem 2 · What made a stock move differently from its peers?

**Draft for discussion.** The [trading direction](../../README.md#agreed-research-direction) is agreed. The methods below are proposals. Implementation is on hold.

## First question

If a stock rose 4%, how much did it move beyond the market and its industry? Determine whether that difference was unusual for this stock before testing whether it helps predict the next five sessions.

## Proposed baseline

Measure all returns over the same five sessions, from the close five sessions ago to the decision close. For each stock, calculate two equal-weight averages. One covers the other eligible stocks and the second covers only its industry peers. Exclude the stock itself from both.

| Component | Illustrative calculation | Contribution |
|---|---|---:|
| Broad market | Other eligible stocks averaged +1% | +1 percentage point |
| Industry beyond the market | Industry peers averaged +3%, less the market's +1% | +2 percentage points |
| Stock beyond its peers | Stock gained +4%, less its peers' +3% | +1 percentage point |
| Total | Sum of the three components | +4% |

The final percentage point is the unexplained return under this comparison. It could reflect company news, different sensitivity to the market or an imperfect peer group. The arithmetic alone cannot establish a cause.

## Next steps, in order

1. **Check the data.** Inventory historical Nifty 500 membership, industry classifications, adjusted prices and traded values available at each decision date. Document missing coverage and corporate actions. Propose a liquidity rule and a minimum peer count before inspecting outcomes. Keep the [fixed historical group](../../experiments/01_five_sessions/README.md) as a separate baseline.
2. **Choose the comparison.** Contrast the simple calculation above with a model that estimates each stock's sensitivity to market and industry movements from prior observations. The simple method is easy to audit. The fitted method allows different sensitivities but needs more history and can give unstable estimates. Decide how to scale the residual by its past volatility and handle insufficient history.
3. **Write the coding brief and stop for review.** Specify inputs, timing, formulas, missing-data rules, expected outputs and hand-calculated tests. Include a market-wide move, an industry-only move, a single-stock move and a stock without enough peers. Confirm that later observations cannot change earlier calculations.
4. **After approval, implement and verify decomposition only.** Reconcile each stock's return to its components, report coverage and exclusions, and inspect real examples alongside the controlled cases. Review results together before attempting a forecast.

## Follow-up test if the decomposition passes review

Compare the original five-session price ranking with a ranking based on the unexplained return. Keep the eligible stocks, dates, industry weights and execution assumptions identical. Form each ranking after the close, use the next session's open as the entry proxy and the fifth session's close as the exit proxy.

Report relative performance and absolute returns after costs separately. Check turnover, downside, missing exits and uncertainty from overlapping windows. Treat 2024 and 2025 as explored data and reserve unseen dates for validation. A useful result may be that the extra calculation adds no predictive value.

# Problem 2 · What made a stock move differently from its peers?

**Implemented and reviewed.** [Implementation and acceptance results](../../experiments/03_return_decomposition/README.md) · [Review and corrections](review.md) · [Data audit](data-audit.md) · [Coding brief](coding-brief.md) · [Agreed trading direction](../../README.md#agreed-research-direction)

## First question

If a stock rose 4%, how much did it move beyond the market and its peers? Was that difference unusual for this stock? Answer both questions using observations available through the decision close.

## Implemented baseline

Measure the percentage change from the adjusted close five sessions ago to today's adjusted close. For each stock, average the returns of all other eligible stocks, then average just its eligible sector peers. Each peer gets equal weight. Excluding the stock itself prevents a large move from raising its own benchmark.

| Component | Illustrative calculation | Contribution |
|---|---|---:|
| Broad market | Other eligible stocks averaged +1% | +1 percentage point |
| Sector beyond the market | Sector peers averaged +3%, less the market's +1% | +2 percentage points |
| Stock beyond its peers | Stock gained +4%, less its peers' +3% | +1 percentage point |
| Total | Sum of the three components | +4% |

The final percentage point is the residual. It could reflect company news, different market sensitivity or an imperfect peer group. The calculation cannot identify a cause. The residual equals the stock return minus the peer average, so subtracting the market again would double-count it.

## Design choices

| Method | Strength | Limitation | Decision |
|---|---|---|---|
| Equal-weight peer comparison | Every contribution can be checked by hand. No fitting period for raw returns. | Assumes unit sensitivity to the market and sector. A high-sensitivity stock can look unusual on a normal market move. | First implementation |
| Regression on market returns and sector returns above the market | Estimates separate sensitivities from each stock's earlier history. | Estimates can be unstable with short histories, correlated factors or changing exposures. | Revisit if the baseline residuals still move systematically with the factors. Fit only on windows ending before the measured move. |

Keep the residual in percentage points. Also compare it with the stock's own previous 26 non-overlapping five-session residuals. A one-point move may be routine for one company and large for another. The scaled value describes historical context. It has no assigned probability of reversal.

## What the first implementation can establish

The [audit](data-audit.md) supports a controlled historical replay with 188,086 eligible stock-date observations. The available groups are broad sectors. The sample is fixed in February 2024 and misses later index changes. Use it to check the mathematics, timing and missing-data handling.

Before claiming results for liquid Nifty 500 constituents, reconstruct dated membership and peer classifications, reconcile changes against source notices and rerun the coverage checks. Keep the fixed sample as a separate reference. Never fill historical gaps with today's constituents.

**Current state** — The four review findings are resolved and the historical checks passed again. P3 uses these calculations unchanged.

## Follow-up

Ranking by the residual alone preserves the order of returns within a sector. We verified this in all 8,200 sector groups. The [stock selection protocol](../03-stock-selection/README.md) compares raw returns, scaled returns and scaled residuals with matching target sector weights. It asks whether the changed selections earn more after costs.

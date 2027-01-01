# Problem 3 · Does comparing a stock with its peers improve our picks?

**Protocol 1 · 1 January 2027 · Design locked before the experiment.** Implementation and verification are complete. The [results](../../experiments/04_stock_selection/README.md) returned No support under the frozen decision rule. The [coding brief](coding-brief.md) defines the handoff and tests. The [execution rules](execution.md) specify the money, prices and costs.

## The decision

Should we keep the peer comparison from [Problem 2](../02-return-decomposition/README.md) as a candidate for further testing? Buy the weakest fifth within each sector and hold for five sessions. Change only how we measure weakness.

The [first study](../../experiments/01_five_sessions/README.md#results) found that in 2025 the weakest fifth beat the group by 0.074 percentage points on average while losing 0.013% before costs. Beating cash matters as well as beating other stocks. This experiment tests stock selection. A rule for deciding *when* to sit out would need its own test.

In a sector of `n` stocks, subtracting the other stocks’ average gives `n/(n−1) × (stock return − sector average including the stock)`. That preserves the order within a sector. All 8,200 historical sector groups confirmed it. Scaling the difference by each stock’s history changed 3,928 of 20,314 picks across 316 decision dates, including five without a full forward window. The new control below checks whether scaling alone explains any gain.

## One comparison, five portfolios

Decide after the close of session `t`. Use the original stock key across ticker changes. For each stock let `R` be its adjusted close at `t` divided by its adjusted close at `t−5`, minus one. Let `E` be the [P2 residual](../02-return-decomposition/coding-brief.md#calculation), calculated against that date’s screened peers excluding the stock itself.

For either series `X`, use the **same stock’s** 26 observations ending at `t−5, t−10, …, t−130`.

```text
m = sum(X_j) / 26
s = sqrt(sum((X_j − m)²) / 25)
Z(X) = (X_t − m) / s
```

| Portfolio | Choice within each sector | Question |
|---|---|---|
| R · Raw | Lowest R | Do recent fallers recover? |
| Z · Scaled raw | Lowest Z(R) | Does the stock’s own history help? |
| P · Peer candidate | Lowest Z(E) from P2 | Does adding peers help beyond scaling? |
| D · Diversified | All common eligible stocks | What would the same sector allocation earn without ranking? |
| Cash | No positions, zero interest | Is taking risk worthwhile? |

1. Start with P2's 500 stocks, existing series, price, liquidity and peer rules. Require finite R, Z(R) and Z(E), all 26 exact prior windows for both series and both sample deviations above `1e−12`. Never skip a gap or recompute peers on the smaller common set.
2. Keep sectors with at least six common names. For sector `g` with `n_g` names, choose exactly `k_g = floor(n_g / 5)` for each ranked portfolio. Sort ascending by full-precision score then original stock key. No sign filter. The lowest scores can be positive.
3. Let `K = sum(k_g)`. Each pick gets target weight `1/K`. Each D holding gets `k_g/(K × n_g)`. If K is zero, all stay in cash and the date counts. Keep the original weights after missed orders. Report realised exposure separately.
4. On each date also compute a **cost-matched benchmark**. Price every eligible name with the same cash budget as a ranked pick. Multiply each name’s net rupee profit by `k_g/n_g`, sum and divide by starting cash. This is the exact expected return from picking k names uniformly without replacement in each sector. It controls for D placing more, smaller orders and paying more fixed sell fees. Reuse the one-ticket calculations. No random portfolios or sixth account.

## How to judge the result

Use the 311 consecutive decision dates from 24 September 2024 through 23 December 2025, including trades across year-end. Each date starts an independent five-session comparison with the same capital. Use the [execution rules](execution.md) for both these comparisons and five separate reinvestment schedules.

**Primary measure** — Mean of the 311 paired net return differences `P_t − R_t`. Use an arithmetic mean with equal weight per date. Report in basis points per five-session trade, where 1 bp = 0.0001. Keep the original primary comparison even if another looks better.

**Attribution and profitability** — Also calculate P minus Z, D, the cost-matched benchmark and cash. Show Z minus R to explain scaling. Report gross and net means, entry and exit costs, traded value, committed capital, unfilled orders, unresolved value, share of strictly positive dates and the worst date. Show each calendar year by decision date and the largest sector contribution to P minus R. Use the same dates throughout.

**Uncertainty** — Adjacent trades share four sessions. Resample whole rows of paired date results in circular blocks of 20 consecutive dates, wrapping at the end. For each of 5,000 draws sample block starts independently with replacement, concatenate and trim to 311 dates. Use the same indices for all portfolios. Take the 2.5th and 97.5th percentiles of each mean by linear interpolation at `(draws−1) × p`. Repeat with lengths 10 and 40 as sensitivity checks. These intervals describe this explored sample. The five schedules are dependent views of it.

### Decision rule, applied once

- **No support** if P’s base mean net return is zero or negative, or P fails to beat R, Z, D or the cost-matched benchmark on its base mean. Report the failing comparisons. Keep the simpler benchmark for future work.
- **Worth independent validation** only when all five base differences including cash are positive, the 20-date interval lower ends for P minus R, P minus Z and P minus cash are positive, and all five mean differences stay positive under both higher costs and the adverse treatment of unresolved holdings. Require positive average P minus R, P minus Z and P minus cash together in at least four of the five date offsets. Use the independent date returns for these offset checks.
- **Inconclusive** for all remaining valid results. A broken data or accounting check invalidates the run. Do not adjust thresholds, direction, costs or holding period after seeing the results.

Review drawdown, concentration and individual unresolved claims before any further work. This short, [fixed February 2024 sample](../02-return-decomposition/data-audit.md) uses broad sectors and retrospective adjustments. Even a pass only justifies reconstruction of dated membership, classifications and corporate actions followed by a frozen test on unseen data. No paper or live trading decision follows from P3.

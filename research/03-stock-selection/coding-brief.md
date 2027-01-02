# Coding brief · Problem 3

**Scope** — Implement [protocol 1](README.md) and its [execution rules](execution.md) in `experiments/04_stock_selection/`. Stop after the verified historical report. No predictive model, threshold search, new data source or broker connection. Preserve the three earlier experiments and their saved outputs.

## Architecture

Use Python 3.12+, standard library calculations and tests, and the existing DuckDB dependency only for the historical adapter. Keep functions small. The important boundary is that selection never receives future observations.

| File | Responsibility | Contract |
|---|---|---|
| `selection.py` | Consume P2 comparisons one date at a time | Emit immutable decisions with date, original stock key, sector, turnover, three scores, ranks, n, k, K and target weights. Retain all eligible names for controls. |
| `execution.py` | Turn locked budgets and subsequent observations into cash flows | One ticket calculation for every portfolio and cost case. Return fills, daily marks, expenses, gross and net profit, unused cash and any unresolved claim. No ranking here. |
| `study.py` | Assemble tickets into paired date rows and separate reinvestment schedules | Calculate diagnostics, intervals and the decision label. Accept synthetic inputs with no file dependencies. |
| `run.py` | Validate local sources, run the stages and write results | Keep paths, DuckDB, importing P2, output formatting and coverage checks here. |

1. Call [P2's loader](../../experiments/03_return_decomposition/historical.py#L133) once. Feed its ordered sessions and sectors to [decompose](../../experiments/03_return_decomposition/decomposition.py). Use `observed_return`, `scaled_residual` and `median_turnover`. Keep the last 130 P2 reporting dates keyed by original stock for Z(R). Append the current date **after** computing scores. Keep empty dates in the sequence. Exclude names with unavailable scores. Reject non-finite populated values, duplicate keys or out-of-order dates. Do not consume an unchecked copy of the comparison CSV.
2. For prices use the same two hash-verified Parquet files. Match every P2 observation by date and its **then-current ticker** with the loader’s source filters. Read raw open, adjustment factor and adjusted close. Require one match, positive finite prices and factor, and agreement with P2's close and series. Adjusted open = raw open × factor. Preserve the P2 calendar and original stock key, including across renames. A missing observation in P2 is different from a failed join.
3. Materialise decisions through the final signal date **before** attaching outcome prices. Use calendar offsets, never the next available stock row. Keep rows for skipped purchases. In the paired study reuse one ranked-budget ticket per eligible name across R, Z, P and the cost-matched benchmark. D needs its own smaller budget. For the five schedules reuse scores and weights, recalculate tickets from spendable cash and exclude frozen claims from sizing.
4. Use unrounded fractional returns and stable stock order. Use sample standard deviations and accurate sums. For money use decimal arithmetic with at least 28 significant digits, converting source numerics via their decimal strings. Floor quantities only once after applying the buy budget and debit reserve. Keep exact integer counts. Reconcile monetary totals within ₹0.000001 and return/weight checks within `1e−12`. Treat return differences of that size as zero for verdicts.
5. For intervals use a fresh `random.Random(202401)` for each block length. Draw starts using `randrange(N)` in draw order, exactly `ceil(N / length)` starts per draw, including the partial final block. Use protocol 1's 20, 10 and 40 session blocks. Report intervals for the six base paired differences, then apply the locked decision rule. For sector attribution sum each sector’s daily net P minus R profit divided by starting capital, average over all dates including absent sectors as zero and rank by absolute contribution. Verify the contributions sum to the primary mean.

## Preflight checks before calculating returns

Two checks agreed on the common sample and quote availability. One queried P2's saved output with DuckDB and the other rebuilt it with P2's Python functions. No realised P3 payoff was used to choose the rules. Reproduce the following on the pinned files or halt and explain the mismatch.

| Check | Expected |
|---|---|
| P2 | 466 source sessions, 455 reporting sessions, 227,500 rows, 188,086 full comparisons and 114,502 scaled residuals |
| Common universe | All 112,028 stock-dates with a P2 score in included sectors over the 311 evaluation dates have 26 usable prior raw observations and nonzero variation. 423 distinct stocks and 5,325 sector-date groups. |
| Daily size | 337–378 eligible names across 17–18 sectors. Each ranked portfolio has 61–68 targets per date and 20,008 in total. |
| Endpoints | 24 Sep 2024 has 371 names and 67 picks. 23 Dec 2025 has 337 names and 61 picks, entering 24 Dec and exiting 31 Dec. The final five signal dates lack a full window and never enter the study. |
| Offsets | 63, 62, 62, 62, 62 cycles. The first five signal dates are 24, 25, 26, 27 and 30 September 2024. |
| Next session, before affordability | 112,023 EQ observations, three BE and two missing. |
| Fifth session for those 112,023 EQ entries | 112,007 EQ, eight BE, eight missing. Do not expect eight actual failed exits in each portfolio. |

The absences match [NSE’s IDFC suspension](https://nsearchives.nseindia.com/content/circulars/CML64338.pdf) on 10 October 2024 and [PEL suspension](https://nsearchives.nseindia.com/content/circulars/CML70298.pdf) on 23 September 2025. Each has four possible missed exits and one absent entry in the common universe. These are audit examples only. Apply general missing-price rules without symbol exceptions or advance exclusions.

## Acceptance tests

- **History.** Thirteen prior +1% and thirteen −1% windows give a sample deviation of `0.01 × sqrt(26/25)`. Today’s −2% gives `−2/sqrt(26/25)`. Check a missing exact lag, constant history, missing current score and an extreme observation one session off the grid.
- **Different choices.** Supply six stocks A–F in one sector. R in percent is `[−6,−5,−4,1,2,3]`, Z(R) is `[−1,−5,−1,1,2,3]` and Z(E) is `[−1,−1,−6,1,2,3]`. Expect A, B and C respectively. Tie at the cutoff chooses the earlier original key. Reverse input order and preserve the result.
- **Weights.** Groups of 5, 6 and 11 produce 0, 1 and 2 picks. D weights in the retained sectors are 1/18 and 2/33 per name. With a single six-name group and ranked-budget profits of ₹60, ₹0, ₹0, ₹0, ₹0, ₹0, the matched benchmark earns ₹10. Test K = 0.
- **Timing.** Change or append future prices and prove all earlier rankings and target weights stay identical. Test a weekend, a year boundary, a ticker rename, an entry gap, a missing intermediate mark, a suspended exit and a change of series. The invested cash in an unresolved claim cannot fund the next cycle.
- **Money.** Reproduce both [worked trade](execution.md#worked-example-with-invented-prices) values, both sides of the fee and slippage boundaries, the cap and an unaffordable share. For a two-for-one split, use raw open ₹1,000, adjusted open ₹500 and adjusted exit ₹500. Size at ₹1,000 and expect zero gross profit. No sale means no debit fee. Equal unresolved exposures cancel in the adverse spread. Never spend more than available or count the debit twice.
- **Statistics.** Equal portfolios yield zero differences and zero-width intervals. Check wrapping and trimming with hand-picked block starts, deterministic repeats and all three decision labels, including a zero lower bound. For values 100, 110, 90, 105 the maximum drawdown is 18.181818…%. Verify every date belongs to exactly one offset and the next cycle starts with prior settled cash.

## Design review before handoff

On 1 January 2027, all 44 existing tests passed. Independent arithmetic reproduced both dated fee schedules and both worked trade results. Enumerating every possible selection in synthetic sectors of 6–20 stocks confirmed the cost-matched formula. The [implementation and review](../../experiments/04_stock_selection/README.md) record the subsequent tests and historical results.

## Delivery and review

Run `python3 -B -m unittest discover -s experiments/04_stock_selection -v`, the three existing suites and `python3 -B experiments/04_stock_selection/run.py` from the root. Include a short README, tests and a concise tracked summary. Keep detailed decisions, tickets, date comparisons and daily schedule balances local and ignored. Give each run a reproducible record of protocol version, source hashes, software versions, settings, counts and seed. Publish a completed report only after checks pass.

Reconcile a historical date independently from raw inputs, verify a missed trade and an unresolved holding in the eligible-name audit, and repeat the run for identical numerical results. Report limitations, the decision and any discrepancy. Update [the project record](../../persistence/README.md) and stop for review.

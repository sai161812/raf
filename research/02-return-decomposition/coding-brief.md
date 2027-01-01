# Coding brief · Explain a five-session stock return

**Implemented.** See the [acceptance results](../../experiments/03_return_decomposition/README.md). The scope is the [peer comparison](README.md). The [audit](data-audit.md) gives the expected coverage and the limits of the historical sample.

## Deliverable

Use `experiments/03_return_decomposition/` with one calculation module, a test file and a short README. Keep data loading separate from calculation and formatting. Use Python 3.12+ and the standard library for the core and synthetic tests. Load DuckDB only for the historical run. Preserve both earlier experiments. Keep large outputs and source data out of Git.

1. **Input.** Read the existing panel, membership, identity changes and two local Parquet files described in the audit. Verify the three pinned source hashes. Join by date and observed ticker after restricting to positive-volume EQ, BE and BZ rows. Verify the ISIN against the snapshot and dated identity changes. Fail clearly on duplicate keys, conflicting identities, unmatched panel rows or differing adjusted prices.
2. **Calculation.** Process dates in order. Pass only data available through each close into the calculation. Use unrounded fractional returns internally. A display value of 4% is 0.04 internally.
3. **Output.** Show the fixed sample label, data dates, exclusion counts, counts with valid history and a few worked examples. Keep a local table with date, stock, ticker, sector, median turnover, market and peer counts excluding self, observed return, both benchmark returns, all three contributions, historical mean and standard deviation, scaled value and reasons for unavailable fields. Include excluded names so the totals reconcile.

## Eligibility

Use the panel calendar from 15 February 2024, including special sessions. Start reporting on 1 March 2024 and continue through the last observation. Use the snapshot's original stock identifiers and sector labels. Exclude `TATAMTRDVR` from this experiment only. Evaluate the remaining 500 names in the following order, assigning each rejected observation its first failing reason.

1. Require 20 earlier panel sessions.
2. Require six consecutive, finite, positive adjusted closes from session t−5 through t. Never fill a missing day with an older price.
3. Require the current series to be EQ. This is a research restriction on the decision date. Historical trades in the other two source series still count toward turnover.
4. Require a finite, positive raw traded value for every session from t−20 through t−1. Missing days stay missing. Exclude today's turnover from the statistic.
5. Require median traded value of at least ₹10 crore (₹100,000,000). Average the two middle values. This provisional screen reduces the influence of one-day spikes. It gives no guarantee about execution at a particular order size.
6. Freeze the market set here. For a full comparison require at least **five other** members of the same sector in that set. This caps each peer's weight at 20%. Names with too few peers still contribute to the market average. Retain their own and market returns where defined and leave peer-dependent values unavailable.

## Calculation

For a stock with adjusted closes C, let R = C(t) / C(t−5) − 1. Compute the five-session return separately for each stock before averaging.

| Quantity | Definition |
|---|---|
| M | Mean R of all other stocks in the frozen market set |
| P | Mean R of all other eligible stocks in the same sector |
| Market contribution | M |
| Sector contribution beyond the market | P − M |
| Residual E | R − P |

Compute group sums and counts once per date, then subtract the focal return and one member from each relevant total. An empty comparison has no mean. Verify that M + (P − M) + E equals R to an absolute tolerance of 1e−12. The market proxy is an equal-weight comparison, distinct from the published Nifty 500 return.

For scale, take the same stock's residuals ending exactly at t−5, t−10, …, t−130. Each uses its own date's eligible peers. The 26 windows cover about half a year without overlapping return intervals. Never substitute older dates for gaps. With all 26 values, report their mean μ and sample standard deviation s using divisor 25. Report (E − μ) / s only if s exceeds 1e−12. Otherwise record insufficient history or negligible variation and retain the raw result. A scaled value is dimensionless.

## Acceptance cases

For the first four cases use one focal stock, five peers and five other stocks in a second sector. All pass the turnover and series checks. Values below are percentages. Contributions are in percentage points.

| Case | Focal | Each peer | Each outsider | Market | Sector beyond market | Residual |
|---|---:|---:|---:|---:|---:|---:|
| Uniform move | 2 | 2 | 2 | 2 | 0 | 0 |
| Sector moves together | 2 | 2 | 0 | 1 | 1 | 0 |
| Only the focal stock moves | 4 | 0 | 0 | 0 | 0 | 4 |
| Mixed move | 4 | 3 | −1 | 1 | 2 | 1 |

- **Peer boundary.** Remove one peer from the mixed case. Four peers remain. Market return is 7/9 percent, and sector contribution and residual are unavailable. Five peers must pass.
- **Liquidity boundary.** Ten prior days at ₹9 crore and ten at ₹11 crore pass exactly. Lower one ₹11 crore day to ₹10 crore and the median falls to ₹9.5 crore. Changing only today's positive turnover must leave the screen unchanged.
- **History.** For 13 residuals of +1% and 13 of −1%, the mean is zero and s is √(26/25) percent. A current +2% residual scores 2/√(26/25). Check missing windows, constant history and no current residual.
- **Timing and identity.** A missing intermediate close invalidates the window. A rename with a verified identity preserves it. Shuffling same-day rows, appending future dates or changing future prices must preserve earlier results within tolerance. A common positive price multiplier across all six closes leaves the return unchanged.
- **Historical checks.** Reproduce the audit table. On 1 January 2025 expect 429 market members and 425 full comparisons. INFY has 428 other market members, 23 peers and a return of approximately −1.390744%. 3MINDIA has only one peer. On 9 April 2025 follow ZOMATO under ticker ETERNAL.

## Review and stop

Return the run commands, test results, coverage reconciliation, one valid example, one exclusion and any departures from the brief. Independently recompute the example by averaging the other stocks directly. Stop for review before changing thresholds, adding a model or looking at subsequent returns.

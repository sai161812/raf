# Problem 2 · Five-session return decomposition

Implementation and acceptance checks are complete. The [design](../../research/02-return-decomposition/README.md), [data audit](../../research/02-return-decomposition/data-audit.md) and [coding brief](../../research/02-return-decomposition/coding-brief.md) document the scope and decisions.

The independent review reproduced the saved results and found four issues in input handling and report publication. All four have been corrected and retested. [Review and corrections](../../research/02-return-decomposition/review.md)

## Run locally

Use Python 3.12+ from the project root. The synthetic tests need only the standard library. The historical runner also needs DuckDB (tested with 2.0.1) and the existing local files in `experiments/01_five_sessions/data/`.

```sh
python3 -B -m unittest discover -s experiments/03_return_decomposition -v
python3 -B experiments/03_return_decomposition/historical.py
```

Alternatively run the historical entry point in a temporary environment with DuckDB.

```sh
uv run --no-project --with duckdb==2.0.1 python -B experiments/03_return_decomposition/historical.py
```

[decomposition.py](decomposition.py) implements sequential screening, leave-one-out comparisons and scaling. [historical.py](historical.py) validates the source files and dated identities, runs the calculation and writes the [summary](outputs/summary.txt) and a local `outputs/comparisons.csv`. The CSV contains every reporting stock-date, including exclusions. Returns and standard deviations are fractions, traded value is in INR, and the scaled residual is dimensionless. Empty fields indicate unavailable values, with the exclusion and scale reason describing why. Means and turnover are populated as their corresponding eligibility checks are reached.

The loader reconstructs the expected stock-date observations and identity transitions from the pinned source before verifying completeness and prices in the derived panel. The calculation snapshots each session and retains the required rolling history.

**Report recovery.** Read the pair of reports after the run completes. The writer builds both files first, then replaces them individually under an operating system lock. If a replacement fails, it restores the prior files. If the process stops or restoration fails, keep `outputs/.previous-reports/` intact and rerun the command. The next publication restores the saved reports before replacing them. A forced stop may leave a temporary `outputs/.run-*` directory.

## Results

| Check | Observed |
|---|---:|
| Stock-date rows | 227,500 |
| Warm-up | 4,500 |
| Missing close | 1,139 |
| Series restriction | 635 |
| Missing turnover history | 15 |
| Below turnover threshold | 30,275 |
| Small peer group | 2,850 |
| Full decompositions | 188,086 |
| Scaled residuals | 114,502 |
| Eligible residuals with insufficient scaling history | 73,584 |
| Negligible historical variation | 0 |
| First scaled residual | 24 September 2024 |

All counts match the audit. The implementation follows the brief's thresholds and timing.

### Example on 1 January 2025

Infosys returned −1.390744% over five sessions. The other 428 market members averaged +0.913876% and the other 23 technology-sector members averaged +0.883253%.

| Contribution | Percentage points |
|---|---:|
| Market | +0.913876 |
| Sector beyond the market | −0.030623 |
| Unexplained return | −2.273997 |
| Total | −1.390744 |

Infosys's residual was about 1.24 historical standard deviations below its own mean residual. On the same date, 3MINDIA passed the liquidity and price checks but had only one eligible peer. Its own and market returns remain available. On 9 April 2025 the historical loader followed ZOMATO as ETERNAL.

## Verification

All 22 component tests and 22 existing tests passed on Python 3.14.10. Tests cover the hand-calculated contributions, eligibility boundaries, missing data, dated ticker changes, source mismatches, scaling, prefix preservation, reused mappings and report recovery after errors and process termination.

A separate calculation used the original price panel and turnover records to recompute Infosys's return and both benchmarks by averaging the other eligible stocks directly. All matched. Every output row with a full decomposition reconciled to its observed return, with a maximum absolute error of 5.56e−17. An independent recomputation of the 114,502 scaled values using the saved prior residuals and the sample variance formula had a maximum absolute error of 3.56e−15.

After the corrections, both historical files matched the previously reviewed outputs byte for byte. A repeat independent DuckDB calculation matched all 232,026 source observations and all 19 fields across 227,500 output rows within the brief's tolerance.

This is a historical comparison of a fixed sample with broad sector labels. The [audit](../../research/02-return-decomposition/data-audit.md) identifies incomplete dated membership and classification coverage and retrospective price adjustment limitations. A residual measures performance relative to peers under this method. Its causes and predictive value remain open.

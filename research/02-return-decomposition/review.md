# Problem 2 · Implementation review

**1 January 2027 · All four findings resolved and retested.** The supplied historical results agree with an independent calculation. The review originally found four failure cases, the first two of which could silently change the data used for comparisons. All fault tests used temporary copies or synthetic inputs.

## 1. High · A missing panel row can silently change the benchmark

[Corrected source verification](../../experiments/03_return_decomposition/historical.py#L71)

**Reproduction.** Remove only INFY's row for 1 January 2025 from a copy of the compressed price panel. Keep both source files, membership and the identity log intact. The loader accepted the copy. The market set shrank from 429 to 428, and Infosys received a missing-close exclusion even though the verified source contains its price.

**Cause.** The original join started from the panel. It validated rows that existed, and a date survived the calendar check whenever any stock traded that day. The three source hashes covered inputs used to build the panel, allowing a dropped derived row to go undetected.

**Correction.** Scan positive-volume source records in order and reconstruct the expected stock and date keys from the starting roster. Require a matching panel observation, ticker and both adjusted prices for every expected row. Reject additional and duplicate panel rows. The source also supplies the complete trading calendar. A real absence from that source remains a trading gap.

**Verified.** The original Infosys omission now raises `Missing panel row for source observation` before calculation. The synthetic counterpart with a genuine trading gap retains the missing-close exclusion. All 232,026 valid observations matched.

## 2. High · A disconnected identity change can splice prices from different companies

[Corrected identity transition checks](../../experiments/03_return_decomposition/historical.py#L71)

**Reproduction.** On a copy, replace the last INFY observation on 31 December 2025 with ACE's actual ticker and adjusted prices, keeping INFY as the stock key. Add a matching change to ACE's ticker and security identifier in the copy of the event log. Both identifiers are new to this roster. The loader accepted the change. The five-session return became **−40.81%** in place of **−3.17%**.

**Cause.** A matching entry in the local change file originally permitted both identifiers to change together if neither belonged to another registered holding. The original panel builder follows a known ticker or a known ISIN, the security's identifier. [Panel builder](../../experiments/01_five_sessions/prepare.py#L48)

**Correction.** Start from the snapshot and discover transitions from the source itself. At least the current ticker or current ISIN must survive a transition, ownership must be consistent, and the dated identity log must match the observed change. Reject unused log entries. A future event that changes both identifiers needs independent evidence before it can link the old and new series.

**Verified.** The INFY-to-ACE replacement now fails with a conflicting identity change. Deleting the legitimate ZOMATO-to-ETERNAL change and all its subsequent panel observations also fails. The tests exercise a ticker rename, a same-ticker ISIN change, a disconnected replacement and a transition using an obsolete ticker and unrelated ISIN. The 36 genuine changes passed on the historical source.

## 3. Medium · A reusable session dictionary alters the lookback

[Corrected session retention](../../experiments/03_return_decomposition/decomposition.py#L120)

**Reproduction.** Run the mixed-move fixture first with a fresh dictionary for each date. Then yield the same observations from a generator that clears and repopulates one dictionary per date. The focal return changed from **+4% to 0%**. The current historical loader supplies separate dictionaries, so this affects other callers of the calculation function.

**Cause.** Retaining a reference to the caller's dictionary allowed later updates to replace earlier observations. Frozen observation records protected individual values while the mapping containing them remained mutable.

**Correction.** Copy the mapping for each session and keep a rolling history of 21 observation maps and 130 residual maps, covering the exact windows specified in the brief.

**Verified.** A 151-session regression test feeds the same observations using fresh dictionaries and a single reused dictionary. Every comparison, including the scaled residual, is identical.

## 4. Medium · A failed summary can leave outputs from different runs

[Corrected example formatting](../../experiments/03_return_decomposition/historical.py#L168) · [Output publication](../../experiments/03_return_decomposition/historical.py#L278)

**Reproduction.** Seed a temporary output directory with an older CSV and summary. Use a synthetic session with eligible stocks and an INFY exclusion on 1 January 2025. Formatting its unavailable median turnover as a number raised `TypeError`. The CSV already contained the new run and the summary still showed the old one. A run with no complete comparisons also calls `min` and `max` on empty coverage.

**Correction.** Format missing values and empty coverage explicitly. Build both reports in a temporary directory before publication. A short publication lock prevents concurrent replacements. Back up existing reports and restore completed replacements if a publication operation raises an exception.

**Verified.** The zero-coverage fixture produces meaningful output. A forced formatter failure preserves both existing reports byte for byte. A forced failure replacing the second file restores the first when a prior report exists and removes the first when publishing to an initially empty directory. A concurrent publisher also leaves the existing files intact.

**Follow-up.** Stopping the first version of the fix between replacements left a lock that blocked every retry. A second failure while restoring the old files could also erase their backup. The operating system now releases the lock when the process exits. The writer keeps the complete backup until both replacements or both restorations succeed.

Two [recovery tests](../../experiments/03_return_decomposition/test_decomposition.py#L339) force a failed rollback and interrupt a subprocess after the first replacement. On Linux the next publication recovered the prior pair even when a further replacement failed. The Windows lock path remains untested. Readers can still see a mixed pair between replacements, so wait for a successful run before consuming both reports.

## Independent checks on the supplied files

| Check | Method and result |
|---|---|
| Tests after corrections | All 44 passed, including 22 for this component, 16 for the replay and six for the original study. The original review had 35 passing tests. |
| Repeatability | The corrected historical run produced a CSV and summary byte-identical to the independently verified pre-correction files. |
| Source coverage | Built dated ticker and ISIN intervals from the starting roster and 36 changes. Matched these directly to positive-volume source prices. All 232,026 stock-date observations matched the panel, including adjusted opens and closes. |
| Eligibility and arithmetic | Rebuilt the full session-by-stock grid in DuckDB. Used prior-session window statistics, direct averages excluding the current row and five staggered histories for the previous 26 residuals. Repeated the check after the corrections and compared all 19 fields across all 227,500 rows, including missing values and exclusion reasons. No differences exceeded the absolute tolerance of 1e−12. The largest absolute difference in scaled values on the final run was approximately 5.33e−15. |

The independent calculations were review exercises, and the regression tests reproduce the failure cases locally. The data audit documents the fixed membership, sector granularity and adjustment vintage. The component is ready for owner review. Predictive testing remains open. [Regular tests](../../experiments/03_return_decomposition/test_decomposition.py) · [Data audit](data-audit.md)

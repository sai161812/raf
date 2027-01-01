# Problem 2 · Data audit

**Verdict.** The historical files support an arithmetic and coverage check. We cannot yet reconstruct the liquid Nifty 500 on each date. On 28 March 2024 alone, eight securities removed from the index that day still pass the proposed rules in our fixed sample.

## What we verified

The local inputs are in `experiments/01_five_sessions/data/`, excluded from Git. The [earlier study](../../experiments/01_five_sessions/README.md#reproduce-locally) documents the rebuild. The [membership snapshot](https://github.com/rishabhjain0295-web/nifty500-momentum-backtest/blob/dff08afecd12b905b648f7d0107bba885f18c00a/data/membership_snapshots/2024-02-26.csv) and both TejHQ adjusted NSE files ([2024](https://huggingface.co/datasets/tejhq/indian-markets/blob/main/prices_adjusted/nse_2024.parquet), [2025](https://huggingface.co/datasets/tejhq/indian-markets/blob/main/prices_adjusted/nse_2025.parquet)) matched the hashes pinned in [prepare.py](../../experiments/01_five_sessions/prepare.py).

| Input | Finding | Implication |
|---|---|---|
| Membership | One snapshot dated 26 February 2024, 501 distinct symbols and ISINs. Tata Motors ordinary and DVR shares are both included. | Keep the ordinary line and exclude `TATAMTRDVR` throughout this comparison to give the issuer one vote. [NSE Indices documents the two share classes](https://www.niftyindices.com/Press_Release/ind_prs23082024_1.pdf). |
| Groups | 21 labels in the snapshot's `Industry` field, ranging from 2 names in Forest Materials to 87 in Financial Services. | Use the term **sector**. [NSE Indices distinguishes sectors from industries](https://www.niftyindices.com/resources/industry-classification). Historical reclassifications are unavailable here. |
| Prices and sessions | 232,026 unique stock-date rows over 466 observed sessions, 15 February 2024 through 31 December 2025. All source trading dates in this interval are present, including three Saturdays. | Use the ordered session list. A missing stock observation does not shorten the calendar. |
| Identity | 36 changes in the ticker or ISIN, including 12 ticker changes. All matched `identity_changes.csv`. | Follow the original `stock` key. Use the ticker observed on each date for the source lookup. |
| Value traded | The small price panel omits turnover. Every row matched exactly one positive-volume EQ, BE or BZ record by date and ticker in the two source files. | Read raw INR turnover there. All values were finite and positive. Turnover divided by volume fell within the daily low and high, allowing ₹0.01 for rounding. |
| Corporate actions | Adjusted closes and adjusted opens matched the pinned source. Across 439 names there were 1,279 changes in consecutive observed adjustment factors, using a relative tolerance of 1e−9. | Treat these as changes in factors. They do not independently verify the economics of mergers or demergers. |

The [provider's notes](https://huggingface.co/datasets/tejhq/indian-markets) describe retrospective adjustments. A common multiplier cancels in a return ratio, but a revision inside the window can change the return. We have one historical data vintage. Tests that append future rows cannot establish what a vendor published on an earlier day. Keep the source files local.

## Membership check

The [28 February review, section A.3](https://www.niftyindices.com/Press_Release/ind_prs28022024.pdf) listed 34 removals effective 28 March. The [19 March correction](https://niftyindices.com/Press_Release/ind_prs19032024.pdf) retained VGUARD and revoked IREDA's inclusion. Of the remaining 33 removals, BCG, DELTACORP, GRINFRA, INFIBEAM, JAMNAAUTO, POLYPLEX, RAIN and RALLIS still qualify in our fixed sample on 28 March.

This checks one change date. To cover the whole period, obtain a starting roster plus additions, removals, amendments and classification changes with publication and effective dates. Apply each change only once it is public and effective. Reconcile the resulting rosters against independently dated snapshots, including unscheduled changes.

## Coverage under the proposed rules

Count each stock once per decision date. Use the [brief's exclusion order](coding-brief.md#eligibility). These counts come from checks of inputs and eligibility only. No future prices, forecast scores or trading results were used to set the rules.

| Stage | Excluded at this step | Remaining stock-dates |
|---|---:|---:|
| 500 names × 455 decision dates from 1 March 2024 | — | 227,500 |
| Fewer than 20 preceding sessions in the panel | 4,500 | 223,000 |
| Missing one or more of six consecutive closes | 1,139 | 221,861 |
| Current series outside EQ | 635 | 221,226 |
| Missing turnover history | 15 | 221,211 |
| Prior 20-session median turnover below ₹10 crore | 30,275 | 190,936 |
| Fewer than five other eligible sector peers | 2,850 | **188,086** |

Two independent counts using DuckDB and Python agreed. From 14 March 2024, 446 dates have enough history, with 370–462 full comparisons per day. Of those comparisons, 114,502 have all 26 previous comparison windows available before checking for zero variance. The earliest possible scaled result is 24 September 2024.

The earlier study kept 445 signal dates because it required a future exit within the same year. Decomposition needs no exit. It keeps year-end dates and uses nine early dates for turnover warm-up.

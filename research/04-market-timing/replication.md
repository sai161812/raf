# Problem 4 · Historical replication review

**2 January 2027 · Protocol 1 · Blocked before calculating returns.** The owner requested the five steps in the [review](review-and-next-steps.md#proposed-next-steps). The [decision rule](README.md#decision-rule-for-one-previously-unused-sample) and [data requirements](data-and-execution.md) still apply. The work below concerns the historical test. The 2024–25 study remains development evidence.

## 1. Can we reconstruct what a trader knew?

We checked real records. The answer for this set of files is **no**. The [inventory](../../experiments/05_market_timing/history/sources.csv) records retrieval times in UTC, source URLs and SHA-256 hashes. Only the named versions were inspected. Derived research data remain local. Publication dates are distinct from download times.

| Evidence | What we could verify | What still prevents admission |
|---|---|---|
| [NSE reports](https://www.nseindia.com/all-reports) via [TejHQ](https://huggingface.co/datasets/tejhq/indian-markets) | Raw 2019–23 cash files. The candidate calendar starts on 22 November 2019 with 150 prior sessions. It contains 871 sessions from 1 July 2020, giving 866 possible decisions through 21 December 2023 and five exit sessions through 29 December. | These are observed dates. We lack independent reconciliation of every expected session, missing trade and suspension, and the original publication and correction times. |
| [MarketCalls](https://github.com/marketcalls/india-index-pit-universe) | 440 changes on 30 dates, linked to 34 notices. Monthly snapshots include extra securities. | The source is a backwards reconstruction. Its own validation log has only two captures during this window and flags one as stale. At least one event pair conflicts with its cited notice. |
| [Monthly fund portfolios](https://github.com/prathmeshgupta/nifty-pit-universe) | Compared complete sets of security identifiers for all 50 month ends from November 2019 through December 2023. They differed on 18. | Fund holdings can legitimately differ from index membership. Their industry labels cannot establish each day's official broad sector. The [classification changed on 31 March 2022](https://www.niftyindices.com/Press_Release/ind_prs21032022_1.pdf). |
| Actions and identities | 9,097 records with ex-dates in the candidate window, including meetings, dividends, splits and demergers. | Ex-dates and record dates do not establish first publication or revisions. We need dated identity links, [announcements](https://www.nseindia.com/companies-listing/corporate-filings-announcements), [entitlements](https://www.nseindia.com/companies-listing/corporate-filings-actions) and supported settlement values. |
| Costs and settlement | The [fee schedule and sources](data-and-execution.md#historical-cost-assumptions) specify rates for each leg. The [settlement transition](https://nsearchives.nseindia.com/web/sites/default/files/inline-files/T0_SEBI_Circluar.pdf) was phased in through 27 January 2023. | A reference fee model cannot establish settlement for individual interrupted trades. Each comparison resets capital, so it does not assume immediate reuse of proceeds. |

**A concrete failure.** The [2 July 2020 announcement](https://www.niftyindices.com/Press_Release/ind_prs02072020_1.pdf) replaces Vedanta with SBI Cards in the Nifty 500 effective 31 July. The change file assigns both events to 9 July, the date for Nifty SME Emerge in the same notice. That changes the roster for 16 observed sessions. A month-end comparison alone would miss this. No overrides were applied.

**Access and prior use.** The public reconstructions describe MIT terms. [TejHQ](https://github.com/tejhq/tej-bazaar#license) distinguishes research use from exchange data rights. No redistribution or commercial rights are assumed. [NSE Indices](https://www.niftyindices.com/offerings/data-subscription) offers historical constituent data. Its description does not confirm historical [sector assignments](https://www.niftyindices.com/resources/industry-classification) or their publication timestamps. The project record shows development on 2024–25 only. Use outside this project has not been established. No strategy payoffs from 2020–23 were inspected. Reference files spanning other years were filtered to the audit period. No 2026 or later market outcomes were used.

## 2. Reconstruction design and coding brief

Keep the existing experiments unchanged. Separate source inspection, decision construction and evaluation in the [history directory](../../experiments/05_market_timing/history/). A rejected data source must never feed a payoff calculation.

1. **Audit the specific candidate files.** Verify the inventory, calendar bounds and raw keys. Compare month-end identifiers and independently check the July notice. Record blockers without calculating returns. Another provider needs its own source review.
2. **Replay dated changes.** Key each security independently of its ticker. Accept only verified primary lines and broad sectors. Use a change when both effective and known by the end of the exchange date in India. A later correction must preserve earlier decisions. Reconcile to independent rosters on entry, changes, month ends and year boundaries. Reject ambiguous records.
3. **Compute decisions chronologically.** Use verified prices and dated adjustment factors. Only current members contribute comparisons. Allow past prices for turnover and raw price lags, preserve missing historical comparisons and require all 26 windows. Reuse Problem 2 screening, Problem 3 common eligibility and Problem 4 timing. Freeze dates, picks, weights and turnover before accounting. Check against independent coverage and weight records before admitting new history.
4. **Verify execution.** Use separate historical rates and preserve Problem 3's date guard. Check every boundary and both worked profits. On development data, recompute full-size whole-share costs and reconcile every raw-ranking account under both slippage settings. Keep historical outcomes disconnected until the source review passes.
5. **Evaluate once if admitted.** Use the three comparisons, block intervals, omissions, offsets and stresses in the locked protocol. Save the source, code and decision digests and log the first access to outcomes. Stop on failed checks. No replacing dates, sector proxies or tuning.

A replay against the original data checks the software. The original membership snapshot and retrospective adjustments cannot verify a new historical universe.

## 3. What passed implementation and verification?

The [reconstruction and test instructions](../../experiments/05_market_timing/history/README.md) cover the new code. On 2 January 2027 all 105 regular tests and both explicit real-data tests passed using Python 3.14.10 and DuckDB 2.0.1.

- **Historical source test.** Checked 1,907,030 positive-volume EQ, BE and BZ observations, including warm-up, for key uniqueness and valid fields. All 18,480 observations across ten [official exchange reports](https://www.nseindia.com/all-reports) matched for identity, raw open, raw close, volume and turnover. The ten dates include the first warm-up day, first decision, both July dates, the four fee transitions, last decision and last exit. This validates those files only. The audit rejected the candidate bundle.
- **Decision and cost tests.** Checked publication cutoffs, delayed corrections, the July notice, conflicting primary lines, missing checkpoints, membership gaps, adjustment timing and future-price isolation. Verified the two sides of all five fee periods and the [worked sale across the 2023 fee change](data-and-execution.md#historical-cost-assumptions). Net profits matched ₹1,641.57542421449 and ₹1,541.57897104898 on invented prices. The original fee guard is intact.
- **Real development replay.** Rebuilt 112,028 eligible observations and 20,008 targets for 311 dates. All 622 base and higher-cost accounts agreed with P3. Repeated runs produced the same decision and order digest, `3dbb7fbe59f33a32248cef6557e43e616d4cef26b6ed48a616e1f5b471174d83`. The rule entered 147 times and averaged +9.702 basis points after costs per decision, including cash. The lower bound against cash and the April omission still failed.

The normalized reconstruction works on controlled cases and the original development sample. Verification of a complete daily historical universe, its action terms and its settlements remains open. No historical decision file has been approved or locked.

## 4. Independent historical test

**Blocked at source admission.** No five-session payoffs were joined, no comparative return was estimated and no positive or negative finding about 2020–23 follows. The rule, threshold, horizon, cost assumptions and date range are unchanged. We did not substitute another period or use 2026 onward.

## 5. Decision and next action

Keep the timing rule as a research candidate. The evidence does not justify forward validation or paper trading yet. The owner can review this finding without accepting any profitability claim.

The next deliverable is a verified data package. Request the following from a historical data provider before buying or integrating a feed.

1. A sample of the Nifty 500 roster and broad sector history for July 2020 and the March 2022 classification transition. Require stable issuer and security identifiers, publication times, effective dates and correction versions. Verify that the Vedanta replacement first appears on 31 July.
2. If the sample passes, obtain the full warm-up through December 2023, including dated changes, independent rosters at changes and month ends, the session calendar, suspensions, company events and settlement terms. Confirm use rights and any earlier exposure to this period.
3. Reconcile the records, independently check the decision dates and order weights, then freeze and hash the new decisions before joining outcomes once. If any check still fails, record the gap. The existing development result stays separate.

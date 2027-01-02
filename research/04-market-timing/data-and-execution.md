# Problem 4 · Evidence required for historical replication

Part of [protocol 1](README.md). The [implementation handoff](coding-brief.md) uses only synthetic cases and P3. This document fixes the intended historical comparison before we inspect its returns.

## Which dates can answer the question?

| Dates | Permitted use |
|---|---|
| September 2024 to December 2025 P3 decisions | Development and regression checks only. The rule was discovered here. |
| First NSE cash session on or after 1 July 2020 through the last decision whose fifth close falls in 2023 | Proposed single historical replication. Include every intervening session. Confirm the sample was unused for choosing this rule before admitting it. |
| 2026 onward | Leave untouched in this work. Only decisions made after a protocol is locked and logged in real time could later qualify as prospective evidence. |

The earlier period ends before the P3 data begin and starts with the [uniform exchange stamp duty regime](https://www.nseindia.com/static/invest/first-time-investor-sebi-turnover-fees-stt-other-levies). It lets us test a separate period within the project timeline. It runs **backward in research order**, so describe it as historical replication. No claim of forward prediction follows. If its history has already influenced the rule or the records cannot be verified, stop and document the gap. Do not pick convenient replacement dates.

## Source checks before computing outcomes

The local [P2 audit](../02-return-decomposition/data-audit.md) covers one constituent list and retrospective prices. The P3 files cannot supply this sample. These are source leads and acceptance requirements. Access, licensing and field coverage remain unverified.

| Required record | First source to check | Admission test |
|---|---|---|
| Session calendar, symbol, ISIN, series, raw open and close, quantity and rupee turnover | [NSE daily reports](https://www.nseindia.com/all-reports) and dated exchange notices | Reconcile all expected cash sessions, including special sessions, to reports. Distinguish confirmed absence or suspension from missing files. Reject duplicate or conflicting keys. |
| Nifty 500 membership and broad sector | [NSE Indices constituent data](https://www.niftyindices.com/offerings/data-subscription), [classification definitions](https://www.niftyindices.com/resources/industry-classification) and dated constituent notices | Obtain historical sector records separately if necessary. Reconcile an initial roster plus all scheduled and unscheduled changes, corrections and reclassifications to independent dated rosters at changes and month ends. No current-sector backfill. |
| Dated identity changes, splits, dividends, bonuses, mergers, demergers and suspensions | [Company announcements](https://www.nseindia.com/companies-listing/corporate-filings-announcements), [NSE corporate actions](https://www.nseindia.com/companies-listing/corporate-filings-actions) and exchange circulars | Follow the same security through a verified rename. Record effective dates, entitlement terms and when each version was public. Never equate two securities just because a symbol matches. |

1. Freeze a manifest of file names, provider, data vintage, coverage, retrieval time, publication evidence, checksums and field definitions. Keep source data local. Admit the calendar independently of trading outcomes. Record prior exposure to the study period and the frozen protocol and implementation versions.
2. Include **150 preceding trading sessions** for warm-up. The earliest of the 26 historical observations is at t−130 and needs turnover back to t−150. Retain five exit sessions after the last decision within the sample. Count sessions across weekends and year boundaries.
3. Decide after the session close using records available by the end of that exchange date in India, before the next open. Enforce both publication and effective dates. An after-cutoff correction first applies on the next eligible decision. Never revise an older signal. Missing evidence of availability blocks admission. For an exit or mark use observations only as of that session.
4. Reconstruct the roster for every session. Where multiple lines represent one issuer, use its documented primary ordinary share. Resolve ambiguous lines before testing. [P2's screens](../02-return-decomposition/coding-brief.md#eligibility) and [P3's 26-window requirements](../03-stock-selection/README.md#one-comparison-five-portfolios) apply at each relevant date. Use that date's members and sector for each historical comparison. A verified price before index entry may supply a raw price lag. A comparison before membership cannot supply a historical peer residual. Never skip a missing lag.
5. Build adjusted ratios from dated corporate-action records available by each cutoff. Verify adjustments against event terms and raw prices. Count shares using the raw entry open. Check that a future event or later data revision cannot change earlier decisions. Unexplained factor changes or an action whose economic value cannot be represented by the specified accounting block the run. Never drop the affected trade or silently assume a cash settlement.
6. Before inspecting any P4 payoff, reconcile roster, exclusions and weights independently for the first and last decision, each roster change and every year boundary. Record coverage and the date of each decision, entry and exit. Lock the entire decision file and its digest separately from the outcome join. Record any access to payoffs. A failed outcome run cannot justify adjusting the rule and reusing the sample as fresh.

## Pricing and unresolved exits

Use [P3's ticket equations, turnover cap and slippage tiers](../03-stock-selection/execution.md#one-ticket) with the historical rates below. Price R for every date with eligible picks, even when G skips. G either takes the same ticket or holds zero-interest cash. For each date produce both base and doubled-slippage R accounts, resizing whole shares in the second case. An unfilled pick stays in cash without replacement. Verify profit, charges and unused capital in rupees before converting to fractions. Daily bars approximate execution.

For missing interim marks and an absent fifth close follow [P3's rules](../03-stock-selection/execution.md#one-ticket). Report every unresolved claim separately and flag provisional figures. A reappearance of a frozen claim or an unmodelled settlement blocks a final decision pending review.

For each benchmark let `w_t` be its fraction of the same R exposure, respectively 0, 1 or `p_h` for C, A or M. Let `u_t` be the base unresolved mark divided by starting cash. The adverse paired return is

```text
(g_t − w_t) × r_t − max(g_t − w_t, 0) × u_t
```

Identical exposures cancel. On a skipped date, writing down the benchmark alone would help the proposed rule, so leave that mark unchanged. Show the full zero-recovery downside separately for each policy.

## Historical cost assumptions

Use the following reference delivery account for the 2020–23 replication only. For the development check read the saved P3 accounts unchanged. P3 correctly rejects out-of-period fees. Never remove its date guard or silently extend this table.

The model uses zero brokerage, the first cash-market exchange slab and ₹15.34 per stock actually sold, including GST, as standardised assumptions. The [debit reference](https://support.zerodha.com/category/account-opening/resident-individual/ri-charges/articles/what-do-dp-charges-mean) is a modelling choice across the period. Actual broker bills can differ. Costs exclude income tax and contract-note rounding.

| Leg date, inclusive | Exchange ₹/lakh | Fund ₹/crore | SEBI ₹/crore | GST on SEBI | Buy fraction | Sell fraction |
|---|---:|---:|---:|---|---:|---:|
| 1 Jul – 31 Dec 2020 | 3.25 | 0.01 | 5 | No | 0.00118885118 | 0.00103885118 |
| 1 Jan – 31 Mar 2021 | 3.45 | 0.01 | 5 | No | 0.00119121118 | 0.00104121118 |
| 1 Apr 2021 – 17 Jul 2022 | 3.45 | 0.01 | 10 | No | 0.00119171118 | 0.00104171118 |
| 18 Jul 2022 – 31 Mar 2023 | 3.45 | 0.01 | 10 | Yes | 0.00119189118 | 0.00104189118 |
| 1 Apr – 31 Dec 2023 | 3.25 | 10 | 10 | Yes | 0.00119071000 | 0.00104071000 |

Apply each leg's date separately. Exchange and investor fund fees carry 18% GST in the model. Add the SEBI fee with GST only from [18 July 2022](https://www.sebi.gov.in/sebi_data/attachdocs/jul-2022/1658208863370.pdf). The table includes [delivery STT at 0.1% each way and buy stamp duty at 0.015%](https://www.nseindia.com/static/invest/first-time-investor-sebi-turnover-fees-stt-other-levies). Add the fixed debit only on sale. Use [NSE's 2021 slab change](https://nsearchives.nseindia.com/content/circulars/FA46730.pdf), [2023 reversal and fund change](https://nsearchives.nseindia.com/content/circulars/FA56129.pdf) and [SEBI's temporary fee reduction](https://www.sebi.gov.in/media/press-releases/apr-2020/sebi-reduces-broker-turnover-fees-and-filing-fees-for-issuers_46571.html). Do not add a bundled transaction charge.

**Boundary check for a future pricing adapter** — With ₹100,000 budget, ₹100 million turnover, ₹1,000 raw and adjusted entry open before the April 2023 change and ₹1,020 adjusted fifth close after it, expect 99 shares. Net profit is ₹1,641.57542421449 with standard slippage or ₹1,541.57897104898 with doubled slippage. Check both sides of all fee boundaries against the source terms before admitting any historical account.

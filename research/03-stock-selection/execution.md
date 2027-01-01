# Problem 3 · How a decision becomes a return

Part of [protocol 1](README.md). These are research assumptions for the 2024–25 sample. The numbers below are locked before the first outcome run.

## Clock and budget

- At close `t`, lock the names, sectors, scores and rupee budgets. Use consecutive source sessions, including special sessions. The first signal is 24 September 2024, the buy is 25 September and the fifth close is 1 October.
- Simulate a cash purchase at the next open and a complete sale at the fifth close. Every cycle exits and pays fees even for names about to be picked again. No short positions, borrowing, extra contributions, netting, or switches to a later entry.
- Use **₹1 crore (₹10,000,000)** of virtual capital per portfolio. This gives roughly ₹1.47–1.64 lakh per ranked pick before rounding in this sample. It is a reference size for modelling fixed fees, independent of the owner's resources. Record unused cash.
- Only the budget is known at decision time. The simulator converts it to whole shares at the opening price. This is an amount-based fill approximation. Daily bars cannot establish auction fills, queue priority, price limits or the exact closing execution.

## Dated costs

Use a zero-brokerage resident delivery example. Rates here are **fractions of executed value**, per leg. Apply each leg’s own trade date. Use unrounded amounts internally and round displayed money to paise. This estimates costs before income tax. It omits account fees and exact contract-note tax rounding.

| Charge | Buy | Sell | Evidence or assumption |
|---|---:|---:|---|
| Brokerage | 0 | 0 | [Zerodha delivery schedule](https://zerodha.com/charges/) as a reference account |
| Securities transaction tax | 0.001 | 0.001 | [NSE delivery levies](https://www.nseindia.com/static/invest/first-time-investor-sebi-turnover-fees-stt-other-levies) |
| Stamp duty | 0.00015 | 0 | [NSE stamp duty](https://www.nseindia.com/static/invest/first-time-investor-sebi-turnover-fees-stt-other-levies) |
| SEBI turnover | 0.000001 | 0.000001 | [NSE turnover fees](https://www.nseindia.com/static/invest/first-time-investor-sebi-turnover-fees-stt-other-levies) |
| NSE cash transaction fee, through 30 September 2024 | 0.0000322 | 0.0000322 | [Broker’s dated rate change](https://zerodha.com/marketintel/bulletin/391488/revision-in-transactions-charges-from-1st-october-2024) |
| NSE cash transaction fee, from 1 October 2024 | 0.0000297 | 0.0000297 | [NSE circular 64232](https://nsearchives.nseindia.com/content/circulars/FA64232.pdf) |
| Investor Protection Fund Trust | 0.000001 | 0.000001 | [NSE circular 56129](https://nsearchives.nseindia.com/content/circulars/FA56129.pdf) for this period |
| GST | 18% of service fees | Same | Apply to brokerage, exchange, investor fund and SEBI fees only. [Broker fee breakdown](https://zerodha.com/charges/) and [investor fund treatment](https://support.zerodha.com/category/account-opening/resident-individual/ri-charges/articles/ipft-charges) |
| Depository debit | 0 | ₹15.34 | [₹13 before GST in 2024](https://zerodha.com/marketintel/bulletin/391488/revision-in-transactions-charges-from-1st-october-2024) and [one fee per stock sold per day](https://support.zerodha.com/category/account-opening/resident-individual/ri-charges/articles/what-do-dp-charges-mean), GST included |

Use the historical exchange and fund rates separately, without adding any bundled transaction rate. Excluding the fixed debit, the combined buy and sell rates through September are **0.001190356 and 0.001040356**. From October they are **0.001187406 and 0.001037406**. Reject trades outside the supported sample period until rates are reviewed.

**Slippage and liquidity.** [NSE explains why order size matters](https://www.nseindia.com/static/products-services/indices-impact-cost). The following thresholds are experimental assumptions. Let T be P2's median rupee turnover over the 20 sessions before t. Cap the order budget B at the smaller of its target and `0.0025 × T`. Leave any excess idle. Use adverse slippage `s = 0.0005` per side for `B ≤ 0.001 × T`, otherwise `0.0010`. Freeze the tier at t for both legs. The high-cost case doubles s and recomputes affordable quantities. Keep the same picks, charges and starting cash. No separate spread deduction.

## One ticket

Only a positive-volume EQ observation at entry can fill. A true absence, a different series or an unaffordable share leaves its entire allocation in cash with zero fees. A malformed observation or source mismatch fails validation. Never replace an unfilled pick. If q is zero, return an unfilled ticket immediately and skip all subsequent cash flows. Let `O` be the raw entry open, `A` the adjusted entry open, `C_d` the adjusted close on day d, `b` and `e` the percentage charge fractions on entry and exit, and `F = 15.34`.

```text
q = max(0, floor((B − F) / (O × (1+s) × (1+b))))
X = q × O × (1+s)
purchase debit = X × (1+b)
mark_d = q × O × C_d / A
Y = mark_5 × (1−s)
sale credit = Y × (1−e) − F
gross profit = mark_5 − q × O
net profit = sale credit − purchase debit
```

Reserve F for affordability only. Charge it once on an actual sale, never on a missed order. The unspent amount remains cash. Aggregate all idle cash once at portfolio level as starting cash minus total purchase debits. Use raw prices to count shares and adjusted ratios to approximate changes in value. A common adjustment factor cancels. Flag any factor change during the holding period for review. This approximation cannot reproduce exact dividend, split or merger settlements.

A valid EQ, BE or BZ close can value and exit an existing position, even if it no longer qualifies for selection. Missing intermediate marks carry the most recent adjusted close, or the adjusted open until the first mark. Record every stale mark. For a completed trade verify

```text
gross profit − net profit = q × O × s + mark_5 × s + X × b + Y × e + F
```

**Missing fifth close.** Keep the claim at its last mark with no sale or exit charges. Separate that value from cash and flag the return as provisional. In the schedules keep it frozen and unavailable for reinvestment through sample end. Neither suspended stock resumes trading in this panel. Stop for a new settlement rule if an unresolved stock reappears. Never infer a sale, write off a merger automatically or splice in another ticker.

For a downside display set unresolved marks to zero from the missed exit onward without changing cash. For the adverse comparison against each benchmark J, subtract `sum(max(0, U_P − U_J)) / starting cash` from each base P minus J return. U is the unresolved last mark **per original stock on that date**, zero when absent. Include the probability weight in the cost-matched benchmark. This tests the least favourable common recovery between zero and the last mark, cancelling identical exposures. Test higher costs separately with normal marks.

## Worked example with invented prices

For the first calendar window use B = ₹100,000, T = ₹100 million, raw and adjusted open ₹1,000 and adjusted exit ₹1,020. The tier boundary gives 5 bp per side. September buy and October sell charges differ.

| Check | Expected |
|---|---:|
| Whole shares | 99 |
| Buy value X and percentage charges | ₹99,049.50 and ₹117.904166622 |
| Cash remaining after entry | ₹832.595833378 |
| Sale value Y and percentage charges | ₹100,929.51 and ₹104.70487925106 |
| Sale credit after the fixed debit | ₹100,809.46512074894 |
| Gross profit and total friction | ₹1,980 and ₹337.93904587306 |
| Net profit and return on allocated cash | ₹1,642.06095412694 and 1.64206095412694% |
| Net profit under doubled slippage | ₹1,542.06441013388 |

## Two uses of the same accounting

1. **Paired study.** Reset each portfolio to ₹1 crore for each signal. Return = sum of ticket profits / full starting cash, including unused cash in the denominator. When unresolved, substitute the last mark for sale credit and omit all exit friction. Turnover = sum of executed buy and sale values (X and Y) / starting cash. Show break-even all-in cost in bp per rupee bought as `10,000 × sum(gross profit) / sum(q × O)` across all dates. Replacing gross by net gives additional cost headroom at fixed fills. Preserve negative values and report unavailable on zero purchases.
2. **Reinvestment check.** Start five independent schedules on signal indices 0 to 4. Each uses every fifth signal thereafter. Within each schedule run R, Z, P, D and cash separately. Mark at every session close from the first opening trade through the last scheduled exit, including unused cash and frozen claims. On day five process exits before allocating the next cycle’s spendable cash. Assume sale proceeds are available at the next open. No new money. Report ending value, available cash, outstanding claims and maximum drawdown as the largest `1 − value / running peak`, including initial capital in the peak. Run base and high costs. Never compound overlapping study returns or combine these schedules as independent trials.

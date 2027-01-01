# A sell order that took liquidity and then provided it

**BEL, EQ series · 10 April 2024 · NSE public capital market sample**

An order to sell 4,950 shares with a ₹228.85 minimum immediately met buyers willing to pay that price or more. It sold 299 shares. The remaining 4,651 shares then became an offer that later buyers could take. Classifying the entire order as aggressive would misdescribe most of its shares.

The example is historical. It carries no recommendation about BEL. The quantities below come from matching identifiers in the order and trade files. The active and passive roles are deductions from the observed sequence and the [regular-market rules](https://www.nseindia.com/static/products-services/equity-market-trading-system).

## Evidence for the implementation test

The following six orders are sufficient to reproduce the first five fills involving the focal seller in a reduced book. Use the short names shown here in the test. The numbers in the second column are one-based order-file row numbers. The **last six digits** of each order number are shown for readability. In this case the common prefix is `1000000000`. In actual data, always match full identifiers.

| Name | Row | ID suffix | Time in exchange jiffies | Observation |
|---|---:|---|---:|---|
| B | 12,964 | 018472 | 91567344960346 | Bid for 4 at ₹228.90 |
| C | 92,587 | 100222 | 91567349955854 | Bid for 60 at ₹228.90 |
| A | 96,421 | 103977 | 91567350685293 | Bid for 175 at ₹228.95 |
| D | 139,057 | 144716 | 91567365144743 | Bid for 60 at ₹228.85 |
| S | 160,218 | 164734 | 91567403828495 | Regular sell limit for 4,950 at ₹228.85, residual can rest |
| E | 160,533 | 165044 | 91567403828901 | Market buy for 2, immediate or cancel |

The first four orders originated in pre-open. Their identifiers also appear as the buy side of regular-market trades. NSE describes how outstanding orders carry into the normal market in its [pre-open rules](https://www.nseindia.com/static/products-services/equity-market-pre-open). Seed the four remaining bids directly in the order B, C, A, D. No auction calculation is needed. Set the previous LTP to unknown for this test.

Process S, then E. The following table is an independent record of the expected trades. These rows are for comparison only. Supplying them as input to the matching logic would count the executions twice.

| Trade-file row | Buyer | Seller | Initiator | Shares | Price | S remaining |
|---|---|---|---|---:|---:|---:|
| 16,480 | A | S | Seller | 175 | ₹228.95 | 4,775 |
| 16,481 | B | S | Seller | 4 | ₹228.90 | 4,771 |
| 16,482 | C | S | Seller | 60 | ₹228.90 | 4,711 |
| 16,483 | D | S | Seller | 60 | ₹228.85 | 4,651 |
| 16,570 | E | S | Buyer | 2 | ₹228.85 | 4,649 |

Three details make this a good test.

1. A arrived after B and C but offered a higher price. It executed first.
2. B and C offered the same price. B arrived earlier and executed first. Their fills remain separate.
3. S's minimum price was ₹228.85. Its first execution was at ₹228.95 because the resting bid set the price. For the fifth execution, S was resting and E initiated the trade.

The first four fills total **299 shares for ₹68,446.85**. Including E gives **301 shares for ₹68,904.55**. The focal seller's active quantity remains 299. Its passive quantity is now 2. Its original size reconciles as 299 + 2 + 4,649 = 4,950.

The test retains only orders needed to check those fills. Any empty side in this reduced book describes the test input. It says nothing about missing price levels in the full exchange book.

## Independent check against the rest of the sample

Searching the sell-order field for the full ID **1000000000164734** gives 20 executions. The first four are above. The subsequent sixteen quantities at ₹228.85, starting with E, are 2, 58, 20, 200, 8, 1, 1,836, 1,709, 1, 5, 150, 120, 500, 8, 20 and 13. They sum to 4,651.

| Price | Trades | Shares | Gross value |
|---:|---:|---:|---:|
| ₹228.95 | 1 | 175 | ₹40,066.25 |
| ₹228.90 | 2 | 64 | ₹14,649.60 |
| ₹228.85 | 17 | 4,711 | ₹10,78,112.35 |
| **Total** | **20** | **4,950** | **₹11,32,828.20** |

The order's volume-weighted average execution price was about ₹228.8542. This check concerns one order. Several later counterparties had additional conditions or quantities beyond their fills against S. Replaying their full instructions from just this table would be unreliable. Only the five-fill example is in the coding brief.

## How to audit the source

Use the [NSE historical data page](https://www.nseindia.com/static/market-data/eod-historical-data-subscription) and select the CM **Order & Trade** sample. The [archive copy inspected](https://archives.nseindia.com/web/sites/default/files/inline-files/Sample_CMsegment.zip) is 9,201,101 bytes. The file passed the ZIP integrity check. Its SHA-256 digest is `0469792bafa2320814edc526cfb2af50e7144d80c294a535666376b0d647bdb4`. The derived example above is sufficient offline.

| File inside the CM segment folder | Rows | Bytes per record before LF | Pre-open | Regular market |
|---|---:|---:|---:|---:|
| CASH_Orders_DDMMYYYY.txt | 300,000 | 87 | 157,484 | 142,516 |
| CASH_Trades_DDMMYYYY.txt | 300,000 | 100 | 15,122 | 284,878 |

For this sample use [layout v1.11, pp. 6–11](https://archives.nseindia.com/content/press/Hist_Order_data_layout.pdf#page=6). The [v1.14 revision history](https://nsearchives.nseindia.com/web/sites/default/files/inline-files/Hist_Order_Trade_Data_1.14.pdf#page=3) documents later changes in trade number and quantity widths. The [v1.19 specification](https://nsearchives.nseindia.com/web/mediaattachment/2026-09/NSE_Hist_Order_Trade_Data_1.19_20260902144045.pdf) describes other full and trimmed widths. Applying its offsets to this legacy sample would misread the records.

One-based inclusive field positions for hand verification follow. Prices are integer paise. Keep the original time ordering without rounding to seconds.

| Field | Orders | Trades |
|---|---|---|
| Session, segment | 1–2, 3–6 | 1–2, 3–6 |
| Order or trade number | 7–22 | 7–22 |
| Time | 23–36 | 23–36 |
| Side, activity | 37, 38 | See linked orders |
| Symbol, series | 39–48, 49–50 | 37–46, 47–48 |
| Original or executed shares | 59–66 | 57–64 |
| Limit or execution price | 67–74 | 49–56 |
| Market, stop, immediate-or-cancel flags | 83, 84, 85 | See linked orders |
| Buy and sell order numbers | See order number | 65–80, 83–98 |

**Coverage check.** The latest order time is 91567404615343. The latest trade time is 91567426681547. Both files include exchange test symbols. Equal row counts do not guarantee matched coverage. The archive is useful for checking examples, but cannot serve as a complete trading day or a representative sample for training.

[Return to the research decision](README.md) · [Read the implementation brief](coding-brief.md)

# Problem 1 · Why did the price move?

**Decision for the first implementation** — Reconstruct the mechanism of a price change from a small, known sequence of orders. Show what changed, which side initiated each trade, and what the observations leave unknown.

This is the design and evidence for one component. The initial implementation and its checks are documented in the [experiment report](../../experiments/02_price_formation/README.md). Implementation review is complete. Owner discussion and acceptance remain open.

| Read | Purpose |
|---|---|
| [NSE case study](nse-case.md) | Follow a single sell order through 20 trades. See why its role changed midway. |
| [Coding and review brief](coding-brief.md) | Implement the agreed scope, check the calculations against independent examples and return the result for discussion. |

## What we want the trader to understand

When somebody says “the stock went from ₹100 to ₹101”, start by identifying **which price**. The last traded price (LTP) records a transaction. The best bid and ask are the highest price currently offered by a buyer and the lowest currently offered by a seller. Their midpoint is a reference value. A buyer seeking many shares may pay several prices. These measures can move by different amounts.

There are three distinct questions.

| Question | Evidence we would need | What we can establish |
|---|---|---|
| How did this transaction happen? | An initial book and the relevant ordered messages, or unambiguous linked orders and trades | Which incoming order met which resting order, at what price and for how many shares |
| Why did a participant send the order? | Independent information about the decision, holdings or instruction | Usually unknown. A trade compatible with several motives cannot identify one of them uniquely. |
| Did the event leave a profitable opportunity? | Many dated cases, the information available at each decision, feasible entry prices, outcomes and costs | A separate empirical question. A mechanically correct replay supplies no evidence of five-session profitability. |

### One rupee, two opposite explanations

Imagine the last trade was ₹100. A bid for 50 shares at ₹99.95 and an offer for 50 at ₹101.50 remain throughout. There are no other orders at the start.

| Sequence | First message | Second message | Trade | Initiator |
|---|---|---|---|---|
| A | Offer one share at ₹101 | Bid for one at ₹101 | One share at ₹101 | Buyer |
| B | Bid for one share at ₹101 | Offer one at ₹101 | One share at ₹101 | Seller |

The starting book, ending book, trade price, quantity and ₹1 rise are identical. The order of arrival is the distinguishing evidence. Anyone who saw only the print and the two endpoint snapshots would have to give the same answer in both cases. A definite claim about the initiator would be wrong in at least one case.

Now keep sequence A unchanged. A purchase to close a short position and a purchase to build a new holding can produce exactly those same messages. Knowing the initiator still leaves the motive unresolved. With suitable labelled evidence a researcher could estimate probabilities. Our current inputs supply no such labels.

## From economic news to a recorded trade

A surprise can change what somebody thinks the shares are worth, how soon they need to transact, or how much inventory they can tolerate. A passive seller might withdraw a cheap offer. A buyer might improve a bid or accept a higher offer. Either action can change the quotes. Only an execution changes LTP in this continuous-trading example.

For a trader studying global events, the useful discipline is to preserve the distinction between an event, a plausible response and an observed execution. An overseas shutdown can be verified separately. The order sequence might show that offers disappeared. Neither fact alone establishes that the shutdown caused the cancellations. Keep competing explanations, including scheduled execution and ordinary liquidity changes.

## A numerical explanation of our ₹100 example

Use an initial bid of ₹99.95, LTP of ₹100 and the following offers. A buy for 700 shares is willing to transact through ₹101. No other orders arrive during matching.

| Offer | Available | Bought | Value paid | Remaining |
|---:|---:|---:|---:|---:|
| ₹100.00 | 100 | 100 | ₹10,000 | 0 |
| ₹100.20 | 200 | 200 | ₹20,040 | 0 |
| ₹100.50 | 300 | 300 | ₹30,150 | 0 |
| ₹101.00 | 400 | 100 | ₹10,100 | 300 |
| ₹101.50 | 700 | 0 | ₹0 | 700 |
| **Total** | **1,700** | **700** | **₹70,290** | **1,000** |

The first 600 shares exhaust the three cheaper offers. Share 601 is the first to trade at ₹101. Under these exact conditions the last price rises by 1%, while the buyer pays **₹100.4143 per share on average**. Relative to buying all 700 at the initial best ask, the extra cost is ₹290 before fees.

The midpoint moves from ₹99.975 to ₹100.475, a rise of ₹0.50. To account for the other ₹0.50, define the trade's offset as LTP minus midpoint.

**Change in LTP = change in midpoint + change in offset.**

Here the offset moves from ₹0.025 to ₹0.525. This is an accounting identity. It cannot tell us how much of the move will persist, how much was driven by information, or what would have happened without the order.

**Two controls change the interpretation.** If sellers instead cancel the first three offers, the best ask still reaches ₹101 but LTP stays at ₹100. One subsequent purchase can then print ₹101. If 1,000 shares had been available at ₹100 from the start, the same 700-share buy would leave LTP unchanged. Removing liquidity and consuming it have different histories, even when they produce the same final quote.

## Research and choice of approach

The [NSE matching rules](https://www.nseindia.com/static/products-services/equity-market-trading-system) give priority to better prices, then earlier orders at the same price. A crossing order executes at the resting price in the regular continuous market. The [NSE explanation of impact cost](https://www.nseindia.com/static/products-services/indices-impact-cost) explains why the available quantity matters to the price a trader can realise.

[Cont, Kukanov and Stoikov](https://arxiv.org/abs/1011.6402) relate short-interval price changes in US stocks to changes in supply and demand at the best quotes, including cancellations. [Gupta and Kumar](https://digitalcommons.newhaven.edu/americanbusinessreview/vol28/iss1/3/) report short-term information in deeper NSE quotes over 2014–18. These studies motivate looking beyond trading volume. Their findings cannot establish a participant's intent or the returns of our proposed Indian swing trades.

| Possible approach | Advantage | Decision |
|---|---|---|
| Use our existing daily panel | Easy to observe opening gaps and open-to-close returns | Keep for daily research. Its five columns contain no order sequence. |
| Infer the initiator from the latest price change | Requires only prints | Reject as ground truth. The two sequences above defeat it. [Evidence on trade classification](https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/abs/accuracy-of-trade-classification-rulesevidence-from-nasdaq/A2CAD2206B562784527548F5283A9ECB) also documents classification errors. |
| Replay a small, known book and check it against exchange executions | Gives exact, inspectable answers under stated assumptions | **Selected.** We can test it locally without buying a feed or fitting a model. |
| Reconstruct complete NSE sessions | Would support broader historical measurement | Defer. The sample files cover different intervals. Auctions, modifications, undisclosed volume and incomplete messages require additional evidence. |
| Train an AI to recognise trader motives | Could express uncertainty if labelled examples existed | Defer. No reliable labels for motivations are available in this evidence. |

## How we will judge this component

We should be able to explain a price move, reproduce the known fills exactly, change a single assumption and explain the new result, and demonstrate when the evidence runs out. The [acceptance examples and review checks](coding-brief.md) measure those abilities.

For our longer-term trader, this distinction matters at the point of decision. A move from ₹100 to ₹101 does not justify treating ₹100 as an available entry, interpreting every uptick as informed buying, or assuming that a full order can fill at ₹101. We will review the evidence together before choosing another problem.

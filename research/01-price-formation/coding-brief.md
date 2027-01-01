# Coding handoff · Explain a price move

**Status** — Initial implementation and acceptance checks complete. See the [experiment report](../../experiments/02_price_formation/README.md). Implementation review is complete. Owner discussion and acceptance remain open.

> Implement only the single-instrument order replay described here. Read the [worked explanation](README.md) and [BEL evidence](nse-case.md). Use the supplied examples, run the checks, show the traces and stop for review. Preserve the existing five-session experiment.

## What the user should see

Run a local demonstration and follow each action in plain language. For each event show what was waiting, what arrived, which orders matched, the price and quantity of each fill, what remained and which prices changed. Finish with the evidence limits. Someone reading the output should be able to explain why the last price moved and why the participant's motive remains unknown.

## Smallest design that answers the question

Use the project's existing Python 3.12+ standard-library workflow in a new `experiments/02_price_formation/` folder. This is a local choice for one experiment. Keep one replay module with a runnable example, a test file and short run instructions. Use simple in-memory records and ordered lists. Clarity and correctness on small cases matter more than high throughput.

Separate the calculation from the explanation. The calculation takes the initial state and ordered actions and returns a trace. A short text formatter reads the trace without changing state. Test the calculated records directly. The walkthrough and tests must use the same matching logic.

No live or paid feed, raw file parser, broker connection, database, UI, prediction model or trading signals. Do not model auctions, hidden quantities, modifications, stops or exchange risk checks. Reject unsupported instructions explicitly. The controlled examples describe a simplified continuous market. They do not certify full NSE compatibility.

## Input and matching rules

| Input | Meaning |
|---|---|
| Initial state | One instrument, optional previous LTP and zero or more visible resting limit orders. Listing order establishes priority within each price. |
| Resting or new limit order | Unique text ID, buy or sell, positive whole shares and a positive price in integer paise. A new limit may cross. Any unmatched quantity rests at its limit. |
| Market order | Unique ID, side and positive whole shares. Use immediate-or-cancel for these examples. Report any unfilled balance, never invent further liquidity. |
| Cancel | Remove the entire live remainder of a named order. Never undo a prior fill. |
| Sequence | Strictly increasing event numbers. Process as provided. A new order ID cannot reuse an earlier ID, including a completed one. |

1. Validate the opening book. If both sides exist, the highest bid must be below the lowest ask. Validate each event before changing state. Reject invalid input with the offending ID or event number and reason.
2. A buyer takes the cheapest available offer first. A seller takes the highest bid first. At equal prices take the earliest surviving order first. Match only within the incoming limit, including equality.
3. Fill the smaller of the two remaining quantities at the resting order's price. Record the two IDs, incoming side, price, quantity and sequence. Update LTP on every fill. Preserve the priority of a partially filled resting order.
4. Stop when the incoming order is filled or no compatible resting order remains. Apply the stated residual rule. Never leave a completed order on the book.
5. Save independent before and after observations for each action. Include the best bid and ask with total shares at those levels, LTP, spread and midpoint. On an empty side, its quote, spread and midpoint are unavailable. LTP persists until another trade. Keep final outstanding quantities by ID.

Use exact monetary arithmetic. Sum price in paise times shares before dividing by filled shares for the volume-weighted average execution price (VWAP). Preserve half-paise midpoints and unrounded ratios internally. With zero fills the VWAP is unavailable. Show LTP change and midpoint change only where the relevant values exist. Distinguish removed shares, executed shares and unfilled immediate-or-cancel balances.

**Evidence boundary.** The incoming side is known from the event sequence. If given only a trade print or daily prices, the replay has insufficient input. Do not infer aggressor, investor identity, psychology, future direction or expected profit from a price change. A simple limitation in the output is sufficient. No additional classifier is needed.

## Acceptance examples

Run each example from a fresh state. All prices below are rupees. Convert exactly to paise at the boundary. The standard opening state has LTP ₹100, one bid for 500 at ₹99.95 and the five offers in the [worked example](README.md), named O1 to O5 in ascending price order.

| Test | Change to the starting state or action | Required observation |
|---|---|---|
| 1. Original example | Market buy 700 | Fills of 100, 200, 300, 100 at ₹100, ₹100.20, ₹100.50, ₹101. Gross ₹70,290. VWAP ₹100.4143 to four decimals. LTP ₹101. Best ask 300 at ₹101. Midpoint changes from ₹99.975 to ₹100.475. |
| 2. Boundary | Market buy 600, then repeat from fresh state with 601 | At 600 the ask reaches ₹101 while LTP is ₹100.50. At 601 the last share trades at ₹101. |
| 3. Withdrawal | Cancel O1, O2 and O3 in sequence, then market buy 1 | Before the buy there are zero trades, LTP ₹100, ask ₹101. Afterward LTP is ₹101, with 399 shares still offered at ₹101. |
| 4. More depth | Set O1 to 1,000 shares, then market buy 700 | One fill at ₹100. LTP unchanged. O1 retains 300 shares. |
| 5. Limit protection | Buy 350 at a limit of ₹100.20 | 300 fill for ₹30,040. The remaining 50 become the best bid at ₹100.20. The new best ask is ₹100.50. |
| 6. Equal-price queue | Start with two asks of 30 then 40 at ₹100. Buy 10, then 25 at market | The second buy takes the first order's remaining 20 before 5 from the second. The second ask retains 35. |
| 7. Exhausted book | Market buy 1,800 | Exactly 1,700 fill for ₹1,71,640. Unfilled balance 100. Ask, midpoint and spread become unavailable. LTP stays at the last fill of ₹101.50. Another market buy fills zero. |
| 8. Same print, opposite initiators | Run both one-share sequences in the [research decision](README.md) | Both finish with identical book, LTP ₹101 and volume 1. Initiators differ. Neither trace supplies a motive. |
| 9. Historical check | Use only the four initial bids and two new actions in the [BEL example](nse-case.md) | Match all five observed trades in order, including buyer and seller IDs, initiators, prices and sizes. S takes 299, supplies 2 and retains 4,649. Never feed expected executions into the matcher. |
| 10. Invalid events | Duplicate ID, ambiguous sequence, crossed starting book, invalid side, non-positive or fractional shares, invalid limit, cancel of a non-live order or unsupported type | Each gives an explicit failure without partial execution of the offending action. |

### Checks across all examples

- Each order balances exactly. Original quantity equals active fills plus passive fills plus live remainder plus cancelled or expired quantity. Each trade counts once in market volume.
- No negative balances, fill outside a limit, crossed final book or accidental fill on cancellation. Include a sell that exhausts the bid side to check symmetry.
- Replaying the same input twice gives the same trace. Later actions cannot change any earlier observation. Verify this by comparing a prefix with the corresponding portion of a longer run.
- Test a resting limit that improves a quote without trading. The new quote may change the midpoint while LTP remains unchanged.

## Handoff and review

**Coding model** — Return changed files, exact run and test commands, pass/fail results, and readable traces for tests 1, 8 and 9. List any departures from the brief. End the implementation there.

**Review model** — Derive the expected answers from the source tables independently. Check price priority, equal-price priority, order-level balances, the seller's change of role, missing evidence and whether later events alter the past. Try a new case where a partial fill is followed by a cancellation. Report reproducible defects and unresolved assumptions separately. Flag any incorrect fill, broken balance, changed historical observation or unsupported claim about motive as a blocking defect. Verify corrections against all earlier cases.

**Discussion with the owner** — Run the examples together. Explain what changed at the 601st share, why a seller can initiate an uptick and why even an exact reconstruction leaves motive open. Resolve errors and repeat the checks. The component stays open until the owner and reviewer have discussed its limits and the owner agrees it is ready.

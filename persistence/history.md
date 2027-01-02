# What changed

[Current position](README.md) · Newest first

## 2027-01-02 · Prepared the project for another agent

The [handoff](../HANDOFF.md) covers the goal, evidence, unresolved data gaps and next steps. All 107 tests passed locally. Without market data, 104 regular tests passed and one skipped. After restoring the inputs, a clean rebuild reproduced all ten stock selection and timing tables. The historical test remains blocked.

## 2027-01-02 · Checked historical data and rebuilt the trading decisions

We matched 18,480 records against ten NSE reports. A public file moved two stocks 16 sessions too early. Sector and company event records also lacked key dates. The [historical test](../research/04-market-timing/replication.md) stopped before returns. The [new replay](../experiments/05_market_timing/history/README.md) matched all 311 development decisions and 622 accounts. All 105 regular tests and two real-data checks passed.

## 2027-01-02 · Rechecked the project from the source files

All 91 tests passed. We reproduced all five experiments and separately checked the returns for all three rankings. The timing rule avoided 98 losing dates and missed 66 profitable ones. The [review and plan](../research/04-market-timing/review-and-next-steps.md) explains how five April signals changed the result and why we need separate evidence. We clarified the local setup instructions.

## 2027-01-02 · Built and reviewed Problem 4

We [tested selective entry](../research/04-market-timing/README.md) against cash, always entering and random entry. The [review](../experiments/05_market_timing/README.md#review-and-corrections) corrected missing rebound checks, cost handling and accounting, and added risk figures by year and schedule. Returns stayed the same. Damaged inputs left the prior report intact. The result is Development only.

## 2027-01-02 · Investigated why Problem 3 lost money

We checked the saved trades against prices and separated stock selection from costs. Both rankings lost money after declines once we left out five April signals. The [investigation](../research/03-stock-selection/investigation.md) led to Problem 4. The original rules and verdict are unchanged.

## 2027-01-01 · Reviewed and corrected Problem 3

We fixed cases where the simulation could spend cash too early or buy one share too few. It also checks for changed price files and invalid results. All 68 tests passed, and the loss after costs stayed the same. [Review](../experiments/04_stock_selection/README.md#review-and-corrections)

## 2027-01-01 · Designed and implemented Problem 3

We fixed the [trading rules and costs](../research/03-stock-selection/execution.md), including how to handle suspensions, before testing [stock selection](../experiments/04_stock_selection/README.md). The peer ranking lost 0.31% on average after costs. Two runs agreed on the verdict of No support.

## 2027-01-01 · Rechecked Problem 2 and revised the next test

Fixed [report recovery](../experiments/03_return_decomposition/historical.py) after an interrupted run or a failed restore. Results stayed identical. We also found that subtracting the peer average leaves each sector’s ranking unchanged.

## 2027-01-01 · Corrected data and report handling in Problem 2

The [review](../research/02-return-decomposition/review.md) caught missing prices, unrelated companies being joined together, past prices changing when data was reused, and reports from different runs being mixed. We fixed each case and added tests.

## 2027-01-01 · Built Problem 2

We checked the [historical data](../research/02-return-decomposition/data-audit.md) and compared stocks with their peers. The sample uses one February 2024 stock list, so it misses later changes in index membership.

## 2027-01-01 · Chose the market and built Problem 1

We built and tested the [order replay](../experiments/02_price_formation/README.md), put the project in Git and chose liquid Nifty 500 stocks for five-session trades without borrowing.

## 2027-01-01 · Tested the first idea

We outlined [how a trader decides](../research/trader-judgement/README.md). In the [first study](../experiments/01_five_sessions/README.md), recent winners lagged the group in both years. Recent losers sometimes beat the group while still losing money.

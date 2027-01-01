# What changed

[Current position](README.md) · Newest first

## 2027-01-01 · Implemented and verified Problem 3

Built the [stock selection experiment](../experiments/04_stock_selection/README.md) and compared trades with cash. The peer-adjusted portfolio averaged a 0.31% net loss. The original rules gave No support. All 61 tests passed, and two runs reproduced the same results.

## 2027-01-01 · Finalised the Problem 3 design

We set the [trading rules and costs](../research/03-stock-selection/execution.md) before testing returns. Two checks agreed on the stocks available for comparison. We also specified what happens when a stock stops trading so the test can’t spend money tied up in it.

## 2027-01-01 · Rechecked Problem 2 and revised the next test

Fixed [report recovery](../experiments/03_return_decomposition/historical.py) after an interrupted run or a failed restore. Results stayed identical. We also found that subtracting the peer average leaves each sector’s ranking unchanged.

## 2027-01-01 · Corrected four problems

The [review](../research/02-return-decomposition/review.md) caught missing prices, unrelated companies being joined together, past prices changing when data was reused, and reports from different runs being mixed. We fixed each case and added tests.

## 2027-01-01 · Built Problem 2

We checked the [historical data](../research/02-return-decomposition/data-audit.md) and compared stocks with their peers. The sample uses one February 2024 stock list, so it misses later changes in index membership.

## 2027-01-01 · Chose the market and built Problem 1

We built and tested the [order replay](../experiments/02_price_formation/README.md), put the project in Git and chose liquid Nifty 500 stocks for five-session trades without borrowing.

## 2027-01-01 · Tested the first idea

We outlined [how a trader decides](../research/trader-judgement/README.md). In the [first study](../experiments/01_five_sessions/README.md), recent winners lagged the group in both years. Recent losers sometimes beat the group while still losing money.

# Where we are

We want an AI that ranks liquid Indian stocks, estimates returns and risk after costs, and knows when to hold cash. We’re testing the trading decisions first. We haven’t trained a model or started paper trading.

**Latest change · 2 January 2027** — The [agent handoff](../HANDOFF.md) explains where to resume, what the results mean and how to restore the local files. All 107 tests passed with data. A fresh checkout passes 104 and skips one test until the price panel is restored. [Change history](history.md)

## Progress

The [first study](../experiments/01_five_sessions/README.md) found that recent winners lagged the group in both years. Recent losers sometimes beat the group while still losing money.

**[Problem 1 · How orders move prices](../experiments/02_price_formation/README.md)** — Our replay shows why a 700-share buy can fill at four prices. The later simulations use daily prices and estimated costs.

**[Problem 2 · Which moves are unusual?](../experiments/03_return_decomposition/README.md)** — We compare each stock with the market and its sector, then measure the remaining move against the stock’s own history.

**[Problem 3 · Which stocks to buy](../experiments/04_stock_selection/README.md)** — The peer ranking lost 0.309% per five-session decision after costs. The [investigation](../research/03-stock-selection/investigation.md) led us to test when to stay out.

**[Problem 4 · When to hold cash](../experiments/05_market_timing/README.md)** — We used the simpler ranking and bought only after broad declines, on 147 of 311 dates. The rule averaged +0.097% per decision after costs, including cash dates. Always buying averaged −0.318%. Leaving out five April 2025 signals turned the gain into a loss. The holding periods overlap and we discovered the rule on this same sample.

## Open question

Can the rule beat cash on dates we haven’t used? The separate 2020–23 test is **blocked**. We found an incorrect index change date and missing sector history. We stopped before calculating returns. The [findings](../research/04-market-timing/replication.md) await owner review. Next, compare sources that can show what was known on each trading date. Profitability remains unproven.

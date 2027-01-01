# Where we are

We’re building an AI to rank liquid Indian stocks, estimate what a trade could earn after costs and decide when to hold cash. We’ll test it with virtual money first.

**Latest change · 1 January 2027** — We built and verified [Problem 3](../experiments/04_stock_selection/README.md). It compared five-session trades across 311 dates. The peer-adjusted strategy lost money after costs. All 61 tests passed. [Change history](history.md)

## What we’ve built

### [Problem 1 · How orders move prices](../experiments/02_price_formation/README.md)

A trade can cost more than the price on screen. We built a replay that shows how orders match. In one example, buying 700 shares took four different prices. This helps us judge what price a trade could actually get.

### [Problem 2 · How much of a move is unusual?](../experiments/03_return_decomposition/README.md)

A stock can fall because its whole sector fell. We now separate the market move, the sector’s contribution and what’s left for each stock. We also check how unusual that last part is for the stock. The calculations passed [review](../research/02-return-decomposition/review.md).

### [Problem 3 · Which stocks would we buy?](../experiments/04_stock_selection/README.md)

We compared simple price rankings with rankings that consider each stock’s history and peers. The peer-adjusted portfolio performed best among the stock portfolios, but lost about 0.31% per five-session trade after costs. Holding cash did better. Implementation and verification are complete, awaiting review.

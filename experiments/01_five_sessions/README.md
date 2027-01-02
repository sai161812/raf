# Experiment 01 · Do five-session winners keep winning?

**Finding.** The strongest fifth of stocks over the last five sessions lagged the equal-weight group during the next five sessions in both samples. The recent losers' advantage was smaller and less reliable. This is a candidate for filtering long entries. The study has yet to demonstrate a profitable trading rule.

## Learn the calculation

Imagine making the decision after the close on 1 January 2025. For Infosys the four relevant prices in the source were as follows.

| Trading date | Price used | Purpose |
|---|---:|---|
| 24 Dec 2024 | ₹1,909.05 close | Start of the lookback |
| 1 Jan 2025 | ₹1,882.50 close | Decision |
| 2 Jan 2025 | ₹1,887.00 open | Hypothetical entry |
| 8 Jan 2025 | ₹1,933.15 close | Hypothetical exit |

The **signal** was 1,882.50 / 1,909.05 − 1 = **−1.39%**. Infosys ranked 112th out of 497, counting from the weakest. The **outcome** was 1,933.15 / 1,887.00 − 1 = **+2.45%** before costs. Only the first two prices were knowable at the decision. The adjustment factor was constant over this example, so raw and adjusted ratios agree.

Repeat for each eligible security, then rank the signals and outcomes separately. The Spearman rank correlation between them on that date was −0.1401. The daily correlation is also called the rank information coefficient (IC). An IC of +1 means identical rankings, −1 means perfectly reversed rankings, and values near zero indicate little monotonic association. IC is dimensionless. It is neither a return nor a percentage of correct calls.

Subtracting the same market return from each stock on a date leaves the ranking unchanged. This lets us study stock selection separately from market timing. Absolute group returns still matter for the decision to hold cash.

## Results

Simple averages by signal date. Each window runs from the following open through the fifth session's close. Gross returns use adjusted price ratios and equal weights within each group. Comparisons use all eligible stocks with measured outcomes on that date. This is an equal-weight research benchmark, distinct from the capitalisation-weighted Nifty 500 TRI.

| Metric | Mar–Dec 2024 | Jan–Dec 2025 |
|---|---:|---:|
| Signal dates | 201 | 244 |
| Measured stock outcomes | 100,373 | 121,115 |
| Mean rank IC | −0.0340 | −0.0278 |
| Approximate 95% interval for mean IC | [−0.0538, −0.0151] | [−0.0479, −0.0073] |
| Q1, weakest past returns | +0.277% | −0.013% |
| Q2 | +0.173% | +0.037% |
| Q3 | +0.185% | −0.039% |
| Q4 | +0.112% | −0.110% |
| Q5, strongest past returns | −0.051% | −0.309% |
| All measured stocks | +0.140% | −0.087% |
| Q1 minus all, percentage points | +0.138 | +0.074 |
| Q5 minus all, percentage points | −0.190 | −0.223 |

Differences use full precision before rounding. For Q1 minus all, the 2025 interval spans −0.050 to +0.201 percentage points. For Q5 minus all, the 2025 interval spans −0.344 to −0.104 points. The negative relationship shows most clearly among the recent leaders. With a hypothetical 0.30% round-trip charge on every fresh position, Q1's average absolute return falls to −0.023% and −0.313% respectively. This is a cost sensitivity example. Actual costs depend on fills, turnover, size and fees.

## Checks and boundaries

- The starting list is an [archived 26 February 2024 Nifty 500 snapshot](https://github.com/rishabhjain0295-web/nifty500-momentum-backtest/blob/dff08afecd12b905b648f7d0107bba885f18c00a/data/membership_snapshots/2024-02-26.csv) with 501 distinct securities. All matched ticker and ISIN at inception. The study follows this fixed group, including 12 ticker changes. It does not add later index entrants or remove stocks simply because they left the index.
- The [TejHQ data](https://huggingface.co/datasets/tejhq/indian-markets) come from exchange reports. This is a third-party historical reconstruction. The open uses the same adjustment factor as the close. Common later factors cancel in ratios. Some corporate actions, especially demergers, rights and mergers, may have imperfect treatment. See the source's data-use terms before redistribution or commercial use.
- Use sessions in the panel, including special trading days. Require six consecutive observed closes and positive volume. Each name stays in its assigned group even if its outcome is missing. Report measurable outcomes only, without replacing missing names. There were 30 missing outcomes across six tickers, including suspensions and discontinued listings. See [missing.csv](missing.csv). Dropping all affected dates yields ICs of −0.0341 and −0.0266. Lost positions still require real settlement modelling before any trading simulation.
- Entry and exit must fall within the same calendar year as the signal. The 2025 lookback can use 2024 history. The same rule was applied to both years, which are historical comparisons rather than a prospective validation period.
- Consecutive daily outcomes share four sessions. The approximate intervals resample consecutive blocks of 20 signal dates with wraparound, 5,000 draws and a fixed seed. The mean IC remains negative for all five staggered non-overlapping schedules in each year, and its intervals exclude zero with 10- and 40-date blocks too. These checks cannot establish persistence in other market conditions.
- No leverage, short selling, compounding, realistic fill model, capital allocation, risk adjustment or model fitting is involved. Opening and closing prices are proxies. Overlapping group means cannot be compounded as portfolio returns. Sector exposure, liquidity, price limits and changes in volatility could explain the effect.

## Reproduce locally

From this directory, run the following with Python 3.12 or later. The prepared panel is local. The main experiment uses only the standard library.

```sh
python3 -m unittest -v
python3 study.py
```

[study.py](study.py) writes [daily.csv](daily.csv) and [missing.csv](missing.csv). The saved [results.txt](results.txt) contains intervals, the cost calculation and the non-overlapping checks. The CSV stores returns as fractions. The six tests cover known rankings, tied scores, timing, missing values, an undefined correlation, resampling and a real price example.

If the panel is absent, create `data/` in this directory and save the snapshot above as `data/members.csv`. Save the adjusted NSE files for [2024](https://huggingface.co/datasets/tejhq/indian-markets/blob/main/prices_adjusted/nse_2024.parquet) and [2025](https://huggingface.co/datasets/tejhq/indian-markets/blob/main/prices_adjusted/nse_2025.parquet) beside it. With DuckDB available, run the preparation step before the study.

```sh
python3 -B prepare.py data/nse_2024.parquet data/nse_2025.parquet
```

The preparation script checks the three file hashes because the provider sometimes revises history. The local data directory is excluded from version control. We tested with DuckDB 2.0.1.

## Next question

Does the pattern persist **within industries**? Rank each stock against peers in the same industry and give both comparison groups the same industry weights. That will help distinguish stock-specific reversal from whole industries rotating in and out of favour. Preserve the five-session horizon and the next-open entry while changing only this comparison.

The [Problem 2 audit](../../research/02-return-decomposition/data-audit.md) found that this snapshot's `Industry` column contains broad sector groups. [Problem 2](../03_return_decomposition/README.md) used those groups to check the arithmetic. The [Problem 3 protocol](../../research/03-stock-selection/README.md) defines how to measure subsequent returns. The original study and its results remain unchanged. Testing the [agreed universe](../../README.md#agreed-research-direction) still requires dated membership and classification records.

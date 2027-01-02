# Quantitative trading research · Agent handoff

**2 January 2027 · Resume at Problem 4, historical data review.** The next deliverable is a comparison of data sources that can reconstruct the Nifty 500 as traders knew it each day. We have verified the development replay. The separate historical test is blocked before returns. Profitability remains unproven.

Begin with [current status](persistence/README.md), the [latest change](persistence/history.md) and [project instructions](AGENTS.md). This handoff records the state on the date above. Follow newer decisions in persistence.

## What the owner is building

The goal is an AI that ranks liquid Indian cash equities, estimates direction, magnitude and downside after costs, and can choose cash. Sustainable returns within risk limits matter more than prediction accuracy alone. Start with long-only, unleveraged five-session trades and virtual capital. The longer-term [trader decision process](research/trader-judgement/README.md) includes company research, global events, learning from mistakes and missed trades, and portfolio risk. No forecasting model, news system, paper broker or live trading system exists yet.

The original ambition was an institutionally useful research system within eight months. Work on one problem at a time. Explain the mathematics, assumptions and tradeoffs, agree on a coding brief and let the owner choose the model for design, coding and review. Verify the implementation, review it together and record what the owner accepts before advancing. Keep the code simple. Ask only when a decision materially affects the work.

## What the evidence says

| Work | Outcome |
|---|---|
| [Initial study](experiments/01_five_sessions/README.md) | Recent winners lagged in both years. A basket can beat its peers while losing money. |
| [P1 · Order replay](experiments/02_price_formation/README.md) | A standalone order book demonstrates fills across prices. Later simulations approximate execution with daily prices, fees and slippage. |
| [P2 · Return decomposition](experiments/03_return_decomposition/README.md) | Separates market, sector and stock moves. Standardizes the residual against 26 prior five-session windows. |
| [P3 · Stock selection](research/03-stock-selection/investigation.md) | **No support.** The peer ranking earned +0.025% before costs and lost 0.309% after costs per decision. The investigation suggested testing entry timing. |
| [P4 · Market timing](experiments/05_market_timing/outputs/summary.txt) | **Development only.** Selective entry averaged +0.097% net including cash dates, versus −0.318% for always entering and −0.153% for matched random timing. |

P4 uses the simple raw ranking. After the close, take the equal-weight mean of the eligible stocks’ previous five-session returns. If negative, buy the weakest fifth within each retained sector at the next open and exit at the fifth close. Otherwise hold cash. Preserve the [full protocol](research/04-market-timing/README.md), including eligibility, costs, controls and failure criteria.

The rule entered on 147 of 311 dates from 24 September 2024 to 23 December 2025. We discovered it on this same sample, using a fixed February 2024 stock list. Five-session windows overlap and each comparison starts with a fresh ₹1 crore. Do not compound these means. The approximate 95% interval against cash crosses zero. [Removing five April signals](research/04-market-timing/review-and-next-steps.md#what-did-holding-cash-change) turned the gain into a loss. Removing all 13 overlapping dates also removed three losses and left a small gain.

## Where to resume

1. **Review the [failed source checks](research/04-market-timing/replication.md) with the owner.** All 18,480 quote records checked against ten NSE reports matched. Membership sources differed at 18 of 50 month ends. One source applied the Vedanta and SBI Cards replacement 16 sessions early. Dated sectors, corporate actions and publication evidence remain incomplete.
2. **Evaluate alternative sources before building an importer.** Compare coverage, cost, use rights, identifiers, effective dates, publication timestamps and corrections. Test July 2020 against the [official 31 July replacement](https://www.niftyindices.com/Press_Release/ind_prs02072020_1.pdf) and check the March 2022 classification transition. Record evidence and gaps for each candidate. Confirm whether the owner used 2020–23 outcomes outside this project. Get approval before purchasing data or contacting providers.
3. **If the sources qualify**, design the import and verification step for the [existing reconstruction code](experiments/05_market_timing/history/README.md#inputs-and-boundaries). Follow the [admission and execution rules](research/04-market-timing/data-and-execution.md). Include 150 warm-up sessions before July 2020 and require the fifth close by year-end 2023. Reconcile the roster, calendar, exclusions, actions and weights. Freeze and hash the decisions before joining outcomes once. No 2020–23 strategy returns have been calculated. Leave 2026 onward untouched.
4. Apply the [locked verdict](research/04-market-timing/README.md#decision-rule-for-one-previously-unused-sample) and stop for review. Keep the study blocked if evidence is missing. Do not substitute today's sectors, tune the rule or switch dates. Even a pass would justify planning a forward test only.

## Restore and verify

Use Python 3.12+ from the repository root. We verified Python 3.14.10 and DuckDB 2.0.1. Enable the [commit hook](.githooks/pre-commit) in a new clone without existing hooks. Run the following checks in a shell that supports the commands.

```sh
git config --local core.hooksPath .githooks
sha256sum --check experiments/05_market_timing/history/versions.sha256
for suite in experiments/0*; do
  python3 -B -m unittest discover -s "$suite" -q || exit 1
done
```

Git contains code, summaries and hashes. The following inputs stay local.

- **Development replay** — Restore the [three pinned files and panel](experiments/01_five_sessions/README.md#reproduce-locally) under `experiments/01_five_sessions/data/`. Follow the [run order](README.md#run-locally). Problem 3 generates the detailed accounts required by Problem 4. Rebuilding the gzip panel can change run identifiers through its timestamp. Compare the data and numerical tables before diagnosing a mismatch.
- **Historical audit** — Restore the [24 inventoried files](experiments/05_market_timing/history/sources.csv) under `experiments/05_market_timing/history/local/`. Check hashes before use. [Audit and replay](experiments/05_market_timing/history/README.md) are separate. The audit checks the rejected bundle. The replay uses only 2024–25. No verified historical feed is connected.

Expect 105 regular tests, one skipped without the price panel. With the local inputs, run the [two integration tests](experiments/05_market_timing/history/check_real_data.py) as well.

```sh
uv run --no-project --with duckdb==2.0.1 python -B -m unittest -v experiments.05_market_timing.history.check_real_data
```

All 107 passed locally. One integration test explicitly expects the historical inputs to be rejected. Update both persistence pages in the same commit as each change and use descriptive commit subjects.

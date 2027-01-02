# Coding brief · Problem 4

**Implemented and verified.** See the [acceptance results](../../experiments/05_market_timing/README.md#verification). Build the entry decision, paired comparisons, robustness checks and development replay in `experiments/05_market_timing/`. Follow [protocol 1](README.md). Stop after verification and review of the development report. The [separate historical replication](data-and-execution.md) requires dated source evidence that is absent locally. Do not fetch that sample, implement a data vendor integration, train a model or run a search for parameters.

## Architecture

Use Python 3.12+, the standard library and `unittest`. A calendar of decisions and the corresponding full-size R accounts are sufficient. Reusing the verified accounts keeps the stock picks, entry windows and execution identical. Replaying orders is necessary only when an upstream data set, fill or budget changes.

| File | Responsibility |
|---|---|
| `timing.py` | Pure decision function. Accept date, original session index and eligible stock records. Return immutable date, index, count, pick count, mean raw return, opportunity flag, active flag and reason. No outcome argument or price lookup. |
| `evaluation.py` | Join locked decisions to paired R accounts by date, calculate the four policies, comparisons, risk summaries, intervals, offsets and omissions. Keep the numerical criteria separate from the evidence label. No file access. |
| `run.py` | Verify P3 files, adapt their columns to the two inputs, write a deterministic development report and local audit files. No live or historical-validation mode. |
| `test_timing.py`, `README.md` | Synthetic tests, reproduction commands, scope, interpretation and known limits. Keep synthetic tests runnable without local data. |

Keep P1–P3 and their outputs unchanged. Avoid importing their runners or copying their execution engines. A future dated-data adapter must provide the same inputs after passing the source checks. No command-line switch or edited CSV may promote a development run to independent evidence.

## Input and processing order

1. Resolve the final detail pointer in [P3's summary](../../experiments/04_stock_selection/outputs/summary.txt) under its local `outputs/runs/` directory. Check protocol 1, capital ₹10 million, five sessions, base and high cost settings, date limits, summary digest and manifest digests for both consumed files. Check the pinned SHA-256 values below. Reject missing files, unexpected paths, version mismatches and changed bytes with a clear error. Use the [P3 reproduction command](../../experiments/04_stock_selection/README.md#run) only as a separate prerequisite if the local files are missing.
2. Read `decisions.csv` first. Require unique original stock keys per date, finite raw returns, nonempty sectors and a complete ordered calendar. Recompute sector sizes, k, total K, raw ranks and weights from `raw, stock` and reconcile `n, k, K, rank_R, weight_R`. Use the mean of **all** eligible rows, ordered by original key, with `math.fsum` divided by count. Use the unrounded sign. Exact zero means cash. A valid empty decision requires an explicit calendar record. Never infer one from a missing group.
3. Freeze the full decision sequence and its digest before reading any account values. An earlier file hash check may read bytes only. Use zero-based original indices throughout. For development, the pinned P3 file and its 311 dates define the calendar. In synthetic cases supply it separately.
4. From `date_accounts.csv` take only `portfolio = R`, exactly one `base` and one `high` row per date. Require matching dates even on skipped decisions. Check targets equal K, fills plus misses equal targets, unresolved count is at most fills, claim value is nonnegative, and provisional flags agree. Reject non-finite values, negative counts, duplicates, extra dates and inconsistent balances.
5. Reconcile `gross_profit − entry_cost − exit_cost = net_profit = cash + claim_value − capital`. Match `gross`, `net` and `downside_net` to the rupee totals divided by capital, deducting the claim for downside. Use decimal strings and precision 40 for money. Tolerances are ₹0.000001 and `1e−12` in return or weight units. For development report combined trading costs by leg because P3's date accounts combine fees and slippage. Keep the two cost cases separate.
6. Evaluate the locked decisions on the full calendar. Recompute same-frequency probabilities **inside** each resample and omission. For annual and offset breakdowns keep the original group definitions. Report unavailable for empty conditional summaries. Never substitute zero for a missing account or missing statistic. When no opportunities exist, report the pooled random expectation as zero.

| Pinned P3 input | SHA-256 |
|---|---|
| `decisions.csv` | `34637fd2a0b9bbe26dfae8ebda0643b6921310a1a7a68f1a1788cdfa61174889` |
| `date_accounts.csv` | `942f4f20a226220cd328a815d7aeb86dda0476e07c9016a75682af2f280fced5` |

## Statistics and test cases

Use a fresh `random.Random(202401)` for each block length. Each draw takes `ceil(N / length)` successive `randrange(N)` starts. Wrap each block modulo N, concatenate and trim to N. Share the indices across policies. For each of the three base paired means, sort the 5,000 replicates and linearly interpolate at `(4999 × p)`. Resample the full calendar. Let the active count vary with the draw. Preserve repeated observations when calculating each group's probability.

| Test | Expected behaviour |
|---|---|
| Signal and selection | Six raw returns `[−0.06, −0.02, −0.01, 0.01, 0.02, 0.06]` give mean zero. R chooses the first stock and G holds cash. Change the last value to 0.05 or 0.07 to get buy or cash. A positive mean despite a negative selected stock must skip. Unequal sector sizes must give one vote per stock. |
| Causality | Reverse stock order, change every future outcome and append dates. Earlier means, flags and raw picks remain unchanged. A verified empty set means no opportunity. A valid decision with all buys missed still counts as an attempted entry. |
| Random control | Feed two example groups directly to the aggregation function. R returns in bp are `[5, −2, 3]` and `[2, −4]`. Active flags are `[1, 0, 1]` and `[1, 0]`. Means over five decisions are G 2.00, A 0.80, M 0.60 and pooled random 0.48 bp. G minus cash, A and M are 2.00, 1.20 and 1.40 bp. Enumerate the six possible matched schedules to confirm M. |
| Dependence | For N = 7, length 3 and starts 6, 2, 5 expect indices `[6,0,1,2,3,4,5]`. Also test repeated starts, changing group counts, a group absent in a draw, a constant series, percentile interpolation and fixed-seed repeatability. |
| Episodes | On indices 0–19, an active run 6–8 removes 6–8 alone, then 2–12 inclusive with overlap removed. Test a weekend, a run crossing year end, clipping at both boundaries, two runs with overlapping holding periods and an omission leaving no variation. Keep original offsets. |
| Accounting | With R net +30 bp, unresolved value 10 bp and random weight 0.4, active G minus M is +18 bp and adverse +12 bp. For skipped G the spread stays −12 bp in the adverse case. Equal exposures cancel. Verify high-cost accounts actually enter the high-cost calculation. |
| Verdict and errors | Test every branch, zero bounds, identical policies, three positive offsets versus four, a single failed omission and no variation. Invalid data must halt before publication. A favourable synthetic case or a replay must never produce a validated historical result. |

## Development acceptance

These values were independently checked from the existing P3 price panel, decisions and account rows. Assert comparisons against the displayed values to within 0.001 bp. The April dates are a regression case only. Production calculations must discover all runs from their flags.

| Check | Expected |
|---|---|
| Input | 311 decisions from 24 Sep 2024 to 23 Dec 2025, 112,028 eligible rows, 20,008 R targets and 622 R accounts |
| Participation | 147 active dates in 27 runs, 164 skipped, no exact zero, five offsets of 63, 62, 62, 62 and 62 decisions |
| All-date means | G +9.702 bp, A −31.805 bp, cash 0, grouped random M −15.254 bp, pooled random −15.033 bp. G beats A by 41.508 bp and M by 24.957 bp. |
| Active dates only | R +20.527 bp. On skipped dates R would have averaged −78.713 bp. |
| Uncertainty and costs | G minus cash 20-session interval −23.719 to +45.394 bp. High-cost G +4.759 bp. |
| Simple omission | Remove the run on 4, 7, 8, 9 and 11 April 2025. The remaining 142 active dates average −7.271 bp and all 306 remaining decisions average −3.374 bp. |
| Evidence label | **Development only**. No fresh-sample verdict. |

## Design checks completed before handoff

On 2 January 2027 all 68 existing tests passed. The P3 summary, six detail files and five source files matched the manifest. Recomputing 112,028 raw returns from prices reproduced the decline dates. The calendar, ranks, weights, 20,008 picks and 622 R accounts reconciled. A per-date calculation and an independent sum over ten year and offset groups agreed on M. Enumerating all subset sizes for groups of 1–12 dates confirmed the random-entry expectation in 90 cases. Both worked trade profits and all ten dated fee fractions were checked with decimal arithmetic. These checks covered the design and existing evidence. The [implementation review](../../experiments/05_market_timing/README.md#verification) records the subsequent tests.

## Delivery

Run all four existing suites and `python3 -B -m unittest discover -s experiments/05_market_timing -v`. Run `python3 -B experiments/05_market_timing/run.py` twice from the root. Reconcile the grouped expectation by a second calculation from group counts and R totals. Independently check one active date, one skipped date and both types of omission. Confirm identical numerical results. A damaged input must leave the last successful report intact.

Track a concise `outputs/summary.txt` prominently marked **Development only**. Keep detailed decisions, date comparisons, episode omissions and a run manifest local and ignored. Record protocol, input and output hashes, versions, counts, seed, block lengths and all failed checks. Publish only after verification. Update [persistence](../../persistence/README.md) and stop for owner review before historical data work.

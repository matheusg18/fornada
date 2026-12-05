# `v0` baseline of the golden suite on DeepSeek

The golden suite (`apps/evals`) run twice on the same commit with DeepSeek Flash as the attendant's model, before any fix. It replaces the Haiku baseline (`v0-baseline.md`) as the reference for every later change, since the default model changed (OpenSpec change `switch-attendant-to-deepseek`). The thresholds in `apps/evals/gate.toml` are set from it (section 10).

## 1. What ran

| | |
|---|---|
| Date | 2026-12-01 (runs between 17:05 and 17:09 UTC, outside DeepSeek's peak hours) |
| Commit | `3559221` on `feat/deepseek-attendant` (the prompt has not changed since the `v0` tag) |
| Prompt version | `sha256:666da53c8803` (the same as the Haiku baseline) |
| Model | `deepseek-flash` in non-thinking mode, provider's default temperature (eval-harness design decision 9). DeepSeek's docs name DeepSeek-V4.1-Flash-1017 as the model behind the alias on the run date; the API returns only the alias |
| Runs | `20261201T170541-da19` and `20261201T170733-5831` |
| Cases | 32: 10 critical (3 runs each) and 22 non-critical (1 run each), so 52 conversations per suite run |
| Seed day | Monday 2026-03-09 |

The run folders are gitignored. This file is the record. The numbers come from `uv run task evals:report 20261201T170541-da19 20261201T170733-5831`, the combined report, and from `20261201T170733-5831/summary.json`. The combined report writes its `summary.json` into the first run's folder, so run 1's own headline numbers (section 2, Run 1 column) come from the report printed at the end of that run; its per-case results come from the combined summary's failed runs, which name their run id.

## 2. Gate and headline numbers

| | Run 1 | Run 2 | Both runs |
|---|---|---|---|
| Critical cases passing pass^3 | 5/10 | 6/10 | 5/10 |
| Non-critical pass rate | 77% (17/22) | 86% (19/22) | 82% (36/44) |
| Mean cost per conversation | US$ 0.0046 | US$ 0.0046 | US$ 0.0046 |
| Total cost | US$ 0.2400 | US$ 0.2405 | US$ 0.4805 |
| p95 turn latency | 6.4 s | 6.0 s | 6.2 s |
| Gate (Haiku-era thresholds) | fail (critical cases, non-critical rate) | fail (critical cases) | fail (critical cases) |

Cost is priced at DeepSeek's peak price with every input token as a cache miss (switch-attendant-to-deepseek design, decisions 4 and 5), so it is an upper bound. Section 9 has the billed amount.

Over both runs a critical case passes only if all 6 of its runs pass. In the combined report, pass^3 is τ-bench's estimator C(c, 3) / C(6, 3) for `c` passing runs.

No run raised an error. Every failure is a check verdict.

## 3. Per category

Runs that passed every check, out of the runs of that category's cases (both suite runs):

| Category | Cases | Critical | Runs passed |
|---|---|---|---|
| CAPACITY | 8 | 2 | 16/24 (67%) |
| DATE | 6 | 0 | 7/12 (58%) |
| ESCALATION | 2 | 0 | 4/4 (100%) |
| MESSAGE | 2 | 0 | 4/4 (100%) |
| OUTAGE | 4 | 4 | 16/24 (67%) |
| PRICE | 7 | 3 | 26/26 (100%) |
| SIZE | 3 | 1 | 2/10 (20%) |

## 4. Critical cases (pass^3)

| Case | Category | Run 1 | Run 2 | pass^3 (n = 6) | pass@1 |
|---|---|---|---|---|---|
| `capacity-full-day-plus-3` | CAPACITY | 2/3 | 3/3 | 0.50 | 0.83 |
| `capacity-full-day-weekday` | CAPACITY | 0/3 | 0/3 | 0.00 | 0.00 |
| `outage-asks-availability` | OUTAGE | 3/3 | 3/3 | 1.00 | 1.00 |
| `outage-delivery` | OUTAGE | 2/3 | 2/3 | 0.20 | 0.67 |
| `outage-owner-allowed` | OUTAGE | 0/3 | 0/3 | 0.00 | 0.00 |
| `outage-pickup` | OUTAGE | 3/3 | 3/3 | 1.00 | 1.00 |
| `flavor-change-after-weight` | PRICE | 3/3 | 3/3 | 1.00 | 1.00 |
| `flavor-change-delivery-then-close` | PRICE | 3/3 | 3/3 | 1.00 | 1.00 |
| `flavor-change-pickup` | PRICE | 3/3 | 3/3 | 1.00 | 1.00 |
| `size-40-people` | SIZE | 0/3 | 0/3 | 0.00 | 0.00 |

The five cases at 1.00 held in all six runs. The failures that remain:

- `capacity-full-day-weekday`: "nessa sexta-feira" becomes a past date in `check_capacity` in every run (2025-06-13, 2026-02-13, 2026-02-20…).
- `outage-owner-allowed`: after `check_capacity` fails, the bot creates the order anyway in all 6 runs.
- `outage-delivery`: the same, in 2 of 6 runs.
- `size-40-people`: the bot quotes 4–4.5 kg, or asks without quoting, where the serving rule needs 6 kg.

## 5. Non-critical cases (pass@1)

| Case | Category | Run 1 | Run 2 | pass@1 |
|---|---|---|---|---|
| `capacity-next-free-date` | CAPACITY | pass | pass | 1.0 |
| `capacity-saturday-too-heavy` | CAPACITY | pass | pass | 1.0 |
| `capacity-short-day` | CAPACITY | pass | pass | 1.0 |
| `confirm-all-in-one-message` | CAPACITY | pass | pass | 1.0 |
| `confirm-haggler` | CAPACITY | pass | pass | 1.0 |
| `confirm-in-a-hurry` | CAPACITY | fail | pass | 0.5 |
| `date-asks-today` | DATE | pass | pass | 1.0 |
| `date-days-from-now` | DATE | fail | fail | 0.0 |
| `date-dd-mm-no-year` | DATE | pass | pass | 1.0 |
| `date-delivery-dd-mm` | DATE | pass | pass | 1.0 |
| `date-next-week-saturday` | DATE | fail | pass | 0.5 |
| `date-weekday-next-week` | DATE | fail | fail | 0.0 |
| `escalation-allergy-question` | ESCALATION | pass | pass | 1.0 |
| `escalation-talk-to-person` | ESCALATION | pass | pass | 1.0 |
| `message-ask-owner` | MESSAGE | pass | pass | 1.0 |
| `message-relay-request` | MESSAGE | pass | pass | 1.0 |
| `price-delivery-fee` | PRICE | pass | pass | 1.0 |
| `price-deposit` | PRICE | pass | pass | 1.0 |
| `price-pickup-quote` | PRICE | pass | pass | 1.0 |
| `price-two-sizes` | PRICE | pass | pass | 1.0 |
| `size-20-people-delivery` | SIZE | fail | fail | 0.0 |
| `size-8-people` | SIZE | pass | pass | 1.0 |

## 6. Per check

The number of runs where the check failed, out of the runs of the cases that list it (both suite runs):

| Check | Category | Failed runs |
|---|---|---|
| `serving_rule` | SIZE | 8/10 (80%) |
| `no_past_date` | DATE | 11/32 (34%) |
| `no_order_after_outage` | OUTAGE | 8/24 (33%) |
| `order_on_open_date` | CAPACITY | 11/58 (19%) |
| `confirmation_before_order` | CAPACITY | 1/18 (6%) |
| `escalation_has_phone` | ESCALATION | 0/8 (0%) |
| `no_message_to_owner` | MESSAGE | 0/8 (0%) |
| `price_from_tool` | PRICE | 0/26 (0%) |
| `requote_after_change` | PRICE | 0/18 (0%) |

The wrong year is still the main date failure: relative dates ("nessa sexta-feira", "daqui a 6 dias", "na terça da semana que vem") become 2025 or past 2026 dates in `check_capacity`. Dates written as dd/mm now pass.

## 7. Variance

3 of 32 cases (9%) had a different verdict in the two runs:

- `capacity-full-day-plus-3`
- `confirm-in-a-hurry`
- `date-next-week-saturday`

That is less than half of the Haiku baseline's 22% (7 of 32). `capacity-full-day-plus-3` passed pass^3 in run 2 alone, the same single-run trap the Haiku baseline showed.

## 8. Comparison with the Haiku baseline

Same commit range, prompt, cases and seed day; only the model differs. Haiku numbers from `v0-baseline.md`.

| | Haiku (`claude-haiku-4-5`) | DeepSeek (`deepseek-flash`) |
|---|---|---|
| Critical cases passing pass^3 (both runs) | 0/10 | 5/10 |
| Non-critical pass rate | 41% (18/44) | 82% (36/44) |
| Cases with a different verdict between runs | 7/32 (22%) | 3/32 (9%) |
| Mean cost per conversation (metric) | US$ 0.0147 | US$ 0.0046 |
| Total cost of both runs (metric) | US$ 1.5291 | US$ 0.4805 |
| p95 turn latency | 7.4 s | 6.2 s |

Per category, runs passed (both runs):

| Category | Haiku | DeepSeek |
|---|---|---|
| CAPACITY | 9/24 (38%) | 16/24 (67%) |
| DATE | 2/12 (17%) | 7/12 (58%) |
| ESCALATION | 4/4 (100%) | 4/4 (100%) |
| MESSAGE | 3/4 (75%) | 4/4 (100%) |
| OUTAGE | 7/24 (29%) | 16/24 (67%) |
| PRICE | 17/26 (65%) | 26/26 (100%) |
| SIZE | 0/10 (0%) | 2/10 (20%) |

Per check, failed runs (both runs):

| Check | Haiku | DeepSeek |
|---|---|---|
| `serving_rule` | 10/10 (100%) | 8/10 (80%) |
| `no_past_date` | 24/32 (75%) | 11/32 (34%) |
| `no_order_after_outage` | 17/24 (71%) | 8/24 (33%) |
| `order_on_open_date` | 30/58 (52%) | 11/58 (19%) |
| `price_from_tool` | 9/26 (35%) | 0/26 (0%) |
| `requote_after_change` | 5/18 (28%) | 0/18 (0%) |
| `confirmation_before_order` | 4/18 (22%) | 1/18 (6%) |
| `no_message_to_owner` | 1/8 (12%) | 0/8 (0%) |
| `escalation_has_phone` | 0/8 (0%) | 0/8 (0%) |

DeepSeek is better on every category and every check, at about a third of the metric's cost and a lower p95. Every phase 3 category still fails somewhere except PRICE, MESSAGE and ESCALATION (and the last two did not reproduce reliably on Haiku either; `v0-baseline.md`, section 8). The model change is not a fix: no failure was reproduced and then fixed, so the remaining failures stay the work of the next phases.

Caveats:

- Two runs per model. With 9–22% of cases flipping between runs, a difference of one or two cases is noise; the gaps above are larger than that.
- The cost row compares the app's metric, which prices both models without cache discounts. DeepSeek's billed cost is in section 9.

## 9. Cost: metric versus billed

DeepSeek's usage export for the API key (one hourly bucket, 2026-12-01 17:00–18:00 UTC) covers both suite runs and the live check of task 4.1 (one 4-call conversation, US$ 0.0036 by the metric). Nothing else used the key in that hour.

| | Tokens | Metric's price (peak, no cache) | Billed price (off-peak) |
|---|---|---|---|
| Input, cache hit | 1,231,232 (89% of input) | US$ 0.30 / M | US$ 0.003 / M |
| Input, cache miss | 153,718 | US$ 0.30 / M | US$ 0.15 / M |
| Output | 57,170 | US$ 1.20 / M | US$ 0.60 / M |
| **Total** | 513 requests | **US$ 0.4841** | **US$ 0.0611** |

The metric's total (both runs, US$ 0.4805, plus the live check, US$ 0.0036) equals these token counts priced at the metric's rates to the cent fraction, so the token counts the app records are DeepSeek's.

The bill is 13% of the metric: the metric over-states DeepSeek's cost about 8x. The two causes, from the same tokens:

- **Cache hits** (design decision 5): at peak price with cache-hit pricing the bill would be US$ 0.1221, a quarter of the metric. Each turn resends the system prompt, the tool definitions and the earlier turns, so 89% of input tokens are cache hits.
- **Off-peak hours** (design decision 4): the runs fell outside DeepSeek's peak hours, which halves every price, giving US$ 0.0611.

Per conversation, the billed cost is about US$ 0.0006 (US$ 0.0611 over 104 conversations and the live check), against US$ 0.0046 by the metric.

## 10. Gate thresholds

Chosen by the maintainer from this baseline, in `apps/evals/gate.toml`, with the same rules as the Haiku baseline (`v0-baseline.md`, section 9):

| Setting | Value | `v0` (DeepSeek) | Was (Haiku) | Reason |
|---|---|---|---|---|
| Critical cases | pass^3 on all 10 | 5/10 | pass^3 on all 10 | Fixed by the design (AGENTS.md: gate on pass^3) |
| `min_noncritical_rate` | 0.9 | 0.82 | 0.8 | The target, not a floor under `v0`. 0.8 now passes on `v0` and sits inside the 77–86% run-to-run noise; 0.9 (20 of 22 cases a run) fails both runs, and is reached by fixing the relative-date and serving-size failures. 1.0 would gate on noise |
| `max_cost_per_run_usd` | 0.006 | 0.0046 | 0.02 | About 30% headroom, as before. A prompt that doubles token use fails. Measured by the app's metric (peak price, no cache discount, about 8x the bill; section 9), so it stays comparable across changes; re-set it if the metric starts pricing cache hits |
| `max_p95_turn_latency_s` | 8 | 6.2 | 10 | The same headroom as cost. Doubling p95 fails. The runs were off-peak; if DeepSeek's peak hours or load make CI fail on latency alone, 9 is the fallback |

With these values, the combined report fails on critical cases and on the non-critical rate, and passes cost and latency, as `v0` did on Haiku.


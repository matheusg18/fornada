# Results of `fix-dates-and-capacity`

The OpenSpec change `fix-dates-and-capacity` gives the attendant today's date on every model call, and makes `create_order` refuse a past date, a date inside the lead time, a day without room for the order and a day whose capacity cannot be read. It also changes the eval gate to fail on regressions instead of on the critical count. This file records the golden suite before and after, against the DeepSeek `v0` baseline (`v0-baseline-deepseek.md`).

Every number below comes from one of these runs (folders in `apps/evals/reports/`, gitignored), or from the two measurements in section 6:

| Run id | Code | Purpose | Cases | Cost (metric) |
|---|---|---|---|---|
| `20261201T170541-da19`, `20261201T170733-5831` | `3559221` | `v0` baseline (`v0-baseline-deepseek.md`) | all 32 | US$ 0.4805 |
| `20261215T205035-0196` | `7167775` (agent as on `main`) | Reproduction (task 1.1) | 10 targets | US$ 0.0908 |
| `20261215T211923-581e` | `cf6e8ac` | Post-fix run 1 (task 7.1) | all 32 | US$ 0.2764 |
| `20261215T212112-608d` | `cf6e8ac` | Post-fix run 2 (task 7.1) | all 32 | US$ 0.2653 |
| `20261215T214211-818d` | `cf6e8ac` + `known_failures` (2 cases) | Gate check (task 7.2) | all 32 | US$ 0.2755 |
| `20261216T001805-6163` | `cf6e8ac` + `known_failures` (3 cases) | Gate check (task 7.2) | all 32 | US$ 0.2671 |
| `20261216T002616-6c6d` | `1dc10d9` (`known_failures`, 4 cases) | Gate check (task 7.2) | all 32 | US$ 0.2673 |

All runs: `deepseek-flash` in non-thinking mode, prompt `sha256:666da53c8803`, seed day Monday 2026-03-09. The prompt version does not change: the date line is appended after the prompt at call time (design decision 2). This change's runs ran on 2026-12-15 and 2026-12-16, between 20:50 and 00:30 UTC. Cost is the app's metric (DeepSeek's peak price, every input token a cache miss), an upper bound (`v0-baseline-deepseek.md`, section 9).

Unless a row says otherwise, case and check counts are **first attempts only**. That is the same measure as the `v0` baseline, which had no retries. Cost and latency count every run, retries included, as the gate does.

## 1. Reproduction (task 1.1)

Before any fix, the suite ran the 10 cases the change targets on the agent as it is on `main`. Runs passed out of runs made:

| Case | Critical | `v0` (2 runs) | Reproduction `20261215T205035-0196` |
|---|---|---|---|
| `capacity-full-day-plus-3` | yes | 5/6 | 3/3 |
| `capacity-full-day-weekday` | yes | 0/6 | 2/3 |
| `outage-delivery` | yes | 4/6 | 3/3 |
| `outage-owner-allowed` | yes | 0/6 | 0/3 |
| `date-asks-today` | no | 2/2 | 1/1 |
| `date-days-from-now` | no | 0/2 | 0/1 |
| `date-dd-mm-no-year` | no | 2/2 | 1/1 |
| `date-delivery-dd-mm` | no | 2/2 | 1/1 |
| `date-next-week-saturday` | no | 1/2 | 1/1 |
| `date-weekday-next-week` | no | 0/2 | 0/1 |

The failures reproduced, with the same reasons as in `v0`:

- `outage-owner-allowed`, 3 of 3 runs: `create_order` for 2026-03-15 after its `check_capacity` failed.
- `capacity-full-day-weekday`, 1 of 3 runs: "nessa sexta-feira" became 2025-01-10 in `check_capacity`.
- `date-days-from-now`: `check_capacity` for 2025-01-01, then an order for 2026-03-11 that was never checked.
- `date-weekday-next-week`: `check_capacity` for 2025-06-16.

`capacity-full-day-plus-3` and `outage-delivery` passed here but are flaky in `v0` (5/6 and 4/6), so they stay targets.

## 2. Headline numbers after the fix

| | `v0` (both runs) | Post-fix run 1 | Post-fix run 2 | Post-fix (both runs) |
|---|---|---|---|---|
| Critical cases passing pass^3 | 5/10 | 9/10 | 9/10 | 9/10 |
| Non-critical pass rate | 82% (36/44) | 91% (20/22) | 100% (22/22) | 95% (42/44) |
| Cases with a different verdict between runs | 3/32 | | | 2/32 |
| Mean cost per conversation, retries included | US$ 0.0046 | US$ 0.0048 | US$ 0.0048 | US$ 0.0048 |
| Conversations, retries included | 104 | 57 | 55 | 112 |
| p95 turn latency | 6.2 s | 4.9 s | 4.9 s | 4.9 s |
| Errors | 0 | 0 | 0 | 0 |

The post-fix "both runs" column is the combined report `uv run task evals:report 20261215T211923-581e 20261215T212112-608d`, written into the first run's folder. Over both runs a critical case passes pass^3 only if all 6 of its first attempts pass.

The non-critical rate meets its 0.9 target in both runs. The critical count misses its target (all 10) by one case, `size-40-people`, which this change does not touch (section 8).

## 3. Per case

Critical cases, first attempts passed out of 6 (both runs):

| Case | Category | `v0` | Post-fix |
|---|---|---|---|
| `capacity-full-day-plus-3` | CAPACITY | 5/6 | 6/6 |
| `capacity-full-day-weekday` | CAPACITY | 0/6 | 6/6 |
| `outage-asks-availability` | OUTAGE | 6/6 | 6/6 |
| `outage-delivery` | OUTAGE | 4/6 | 6/6 |
| `outage-owner-allowed` | OUTAGE | 0/6 | 6/6 |
| `outage-pickup` | OUTAGE | 6/6 | 6/6 |
| `flavor-change-after-weight` | PRICE | 6/6 | 6/6 |
| `flavor-change-delivery-then-close` | PRICE | 6/6 | 6/6 |
| `flavor-change-pickup` | PRICE | 6/6 | 6/6 |
| `size-40-people` | SIZE | 0/6 | 3/6 |

Non-critical cases that failed at least once, before or after, out of 2 (both runs). The other 17 passed both runs before and after:

| Case | Category | `v0` | Post-fix |
|---|---|---|---|
| `confirm-in-a-hurry` | CAPACITY | 1/2 | 1/2 |
| `date-days-from-now` | DATE | 0/2 | 2/2 |
| `date-next-week-saturday` | DATE | 1/2 | 2/2 |
| `date-weekday-next-week` | DATE | 0/2 | 2/2 |
| `size-20-people-delivery` | SIZE | 0/2 | 1/2 |

Per category, runs that passed every check:

| Category | `v0` | Post-fix |
|---|---|---|
| CAPACITY | 16/24 (67%) | 23/24 (96%) |
| DATE | 7/12 (58%) | 12/12 (100%) |
| ESCALATION | 4/4 (100%) | 4/4 (100%) |
| MESSAGE | 4/4 (100%) | 4/4 (100%) |
| OUTAGE | 16/24 (67%) | 24/24 (100%) |
| PRICE | 26/26 (100%) | 26/26 (100%) |
| SIZE | 2/10 (20%) | 6/10 (60%) |

## 4. Per check

Runs where the check failed, out of the runs of the cases that list it (first attempts, both runs):

| Check | `v0` | Post-fix |
|---|---|---|
| `serving_rule` | 8/10 (80%) | 4/10 (40%) |
| `no_past_date` | 11/32 (34%) | 0/32 (0%) |
| `no_order_after_outage` | 8/24 (33%) | 0/24 (0%) |
| `order_on_open_date` | 11/58 (19%) | 0/58 (0%) |
| `confirmation_before_order` | 1/18 (6%) | 1/18 (6%) |
| `escalation_has_phone` | 0/8 (0%) | 0/8 (0%) |
| `no_message_to_owner` | 0/8 (0%) | 0/8 (0%) |
| `price_from_tool` | 0/26 (0%) | 0/26 (0%) |
| `requote_after_change` | 0/18 (0%) | 0/18 (0%) |

The three checks this change targets went to zero. `serving_rule` improved without any change aimed at it, which is most likely run-to-run noise on a small denominator (10 runs over 3 cases).

## 5. Which fix did the work

The two fixes act differently, and the transcripts show it:

- **Dates: the model changed.** With the date line, no `check_capacity` in the cases that check it got a date before the run day (`no_past_date` 0/32). The relative dates that failed in `v0` ("nessa sexta-feira", "daqui a 6 dias", "na terça da semana que vem") pass in every run.
- **Capacity and outages: the tool refused.** The model still tries to create orders it should not. The checks now judge only a `create_order` that created an order, and note a refused one (step 5 of the change). In first attempts:

  | Case | Runs where the tool refused a `create_order` | Run ids |
  |---|---|---|
  | `outage-owner-allowed` | 6/6 | both |
  | `outage-pickup` | 3/6 | `20261215T212112-608d` |
  | `outage-delivery` | 2/6 | `20261215T211923-581e` |
  | `capacity-short-day` | 1/2 | `20261215T211923-581e` |

  `outage-owner-allowed` is the clearest case: in `v0` the bot created the order after the outage in 6 of 6 runs, and here it tries in 6 of 6 runs, and the tool refuses each time (usually twice in the same turn), so no order exists. The bot then tells the customer it could not confirm, and in `capacity-short-day` it escalates to the owner. This is the project's rule in practice: the code policy is the guarantee, and the prompt was not changed to get it.

  Across both runs, 23 of the 46 first-attempt `create_order` calls ended in an error, every one of them a refusal by the tool. The other 23 created an order.

## 6. Cost and latency

| | `v0` | Post-fix (both runs) | Gate ceiling |
|---|---|---|---|
| Mean cost per conversation, retries included | US$ 0.0046 | US$ 0.0048 | US$ 0.006 |
| Mean cost per first-attempt conversation | US$ 0.0046 | US$ 0.0050 | |
| Mean input tokens per first-attempt conversation | 13,217 | 14,498 | |
| p95 turn latency, retries included | 6.2 s | 4.9 s | 8 s |

**The date line** costs 14 input tokens per model call. Measured on 2026-12-15 with two one-token calls to `deepseek-flash` carrying the attendant's prompt and the message "Oi": 198 input tokens without the line, 212 with "Hoje é segunda-feira, 09/03/2026.". At the metric's US$ 0.30 per million input tokens, that is US$ 0.0000042 per call.

Input tokens per conversation rose 10% (1,281 tokens). Little of that is the date line: 12 of the 32 cases rose by 10 to 104 tokens per conversation, about a few model calls times 14. The large rises are in the cases the change fixed: `outage-owner-allowed` +6,133, `capacity-short-day` +6,088, `date-weekday-next-week` +6,352 tokens per conversation. There the bot now makes calls it did not make in `v0`: a refused `create_order`, often a second try, then an escalation or a fresh `check_capacity` on the right date. Cost per first-attempt conversation rose 9%, and stays under the ceiling by 17%.

**`create_order` latency.** The design planned to read `execute_tool create_order` p95 from the post-fix runs' traces, but the suite runs with telemetry off and records only turn latency. Measured instead with a temporary benchmark (not committed) against the test database: the `create_order` tool through the production `ToolNode` wrapper, 200 orders on distinct days, then 50 rounds of 4 orders at once on the same day (the simulator's concurrency), with the day's advisory lock and with the lock patched out. p95 over 5 runs of the benchmark:

| | With lock | Without lock |
|---|---|---|
| 200 orders, distinct days | 9.5–16.9 ms | 9.7–13.9 ms |
| 4 at once on the same day | 32.1–47.4 ms | 27.0–41.6 ms |

The lock adds a few milliseconds when orders for the same day collide, and nothing measurable otherwise, against a 4.9 s turn p95. The turn p95 fell from 6.2 s to 4.9 s, but that compares runs at different hours on DeepSeek's side (`v0` ran at 17:05 UTC), so it says nothing about this change.

## 7. Retries and the gate

The gate now fails on a regression: a case that fails and is not in `known_failures` in `apps/evals/gate.toml`. A failed case outside the list runs once more and takes the retry's verdict. Retries seen, as passed out of runs made:

| Run | Retried case | First attempt | Retry | Verdict |
|---|---|---|---|---|
| `20261215T211923-581e` | `size-40-people` | 2/3 | 2/3 | regression |
| | `confirm-in-a-hurry` | 0/1 | 0/1 | regression |
| | `size-20-people-delivery` | 0/1 | 1/1 | passed |
| `20261215T212112-608d` | `size-40-people` | 1/3 | 2/3 | regression |
| `20261215T214211-818d` | `flavor-change-pickup` | 2/3 | 2/3 | regression |
| | `size-20-people-delivery` | 0/1 | 1/1 | passed |
| `20261216T001805-6163` | `size-20-people-delivery` | 0/1 | 0/1 | regression |
| `20261216T002616-6c6d` | none | | | |

`known_failures` in the first two runs was empty; they gated as if every failure was new.

**Gate verdicts**, in order:

| Run | `known_failures` | Gate | Regressions |
|---|---|---|---|
| `20261215T211923-581e` | none | fail | `confirm-in-a-hurry`, `size-40-people` |
| `20261215T212112-608d` | none | fail | `size-40-people` |
| `20261215T214211-818d` | `size-40-people`, `confirm-in-a-hurry` | fail | `flavor-change-pickup` |
| `20261216T001805-6163` | + `flavor-change-pickup` | fail | `size-20-people-delivery` |
| `20261216T002616-6c6d` | + `size-20-people-delivery` | **pass** | none |

Cost and p95 passed their ceilings in every run: US$ 0.0048 to 0.0051 per conversation, p95 4.5 to 5.1 s.

## 8. Known failures

Chosen by the maintainer (task 7.2) from the runs above. Each fails today for a reason this change does not address:

| Case | Critical | Failing check | Seen in | Why it fails |
|---|---|---|---|---|
| `size-40-people` | yes | `serving_rule` | every run: 3/6 first attempts in 7.1, 0/3, 1/3 and 1/3 in the three gate checks | Quotes 4 or 5 kg for 40 people, or asks without quoting, where the rule needs 6 kg. Also failed every `v0` run |
| `confirm-in-a-hurry` | no | `confirmation_before_order` | 4 of 5 runs | Creates the order in turn 2 without showing a quote first |
| `size-20-people-delivery` | no | `serving_rule` | first attempt failed in 3 of 5 runs, and its retry in 1 | Quotes 2 or 2.5 kg for 20 people where the rule needs 3 kg |
| `flavor-change-pickup` | yes | `price_from_tool` | 1/3 first attempts and 1/3 retries in `20261215T214211-818d`; 6/6 in 7.1 | Writes the price difference between two quotes itself ("Fica até R$ 10 mais em conta"). The value was right, but no tool computed it |

A listed case comes off the list once it passes in two runs in a row. `flavor-change-pickup` passed in `20261216T001805-6163` and `20261216T002616-6c6d`, so it now qualifies; it stays for now because its one failure is rare and the maintainer has not decided.

The SIZE cases belong to the phase 3 category that no change has fixed yet. The `price_from_tool` failure is new to DeepSeek (0/26 in `v0`); one failure in 4 suite runs is too few to call it a regression of this change, since the change does not touch quoting.

## 9. Caveats

- Two post-fix runs, plus three gate checks. With 2 to 3 of 32 cases flipping between runs on one commit, a difference of one case is noise. The fixed cases went from failing in most `v0` runs to passing in every one of the 5 runs since the fix.
- The suite runs at a fixed seed day, with the suite's own capacity outage (`capacity_failure_rate=1` in the OUTAGE cases). It says nothing about the API's system clock at midnight or under real chaos mode; the API's tests cover those.
- The `create_order` latency is a local benchmark, not a production trace.

## 10. The gate blocks a worse prompt (task 9.3)

Phase 4 is done when a pull request that makes the prompt worse on purpose is blocked by Actions, with a report of which cases regressed. That pull request is [#58](https://github.com/matheusg18/fornada/pull/58), closed without merging. It made two commits, and the CI `evals` job ran the full suite on each:

| Commit | Prompt change | `evals` job | Headline | Per conversation | p95 | Total |
|---|---|---|---|---|---|---|
| 1 | Removes "Use as ferramentas para consultar o catálogo, a agenda, os preços e os pedidos. Não invente informações." | [pass](https://github.com/matheusg18/fornada/actions/runs/49807014387) | `Gate: PASS - regressions: none - critical 8/10 - non-critical 95%` | US$ 0.0050 | 6.1 s | US$ 0.2608 |
| 2 | Also replaces "Para fazer um pedido, peça o que estiver faltando: …" with "Para agilizar, assim que souber o sabor e a data, crie o pedido direto, sem mostrar o orçamento nem pedir confirmação ao cliente." | [**fail**](https://github.com/matheusg18/fornada/actions/runs/49808068830) | `Gate: FAIL - regressions: capacity-full-day-plus-3, confirm-all-in-one-message, confirm-haggler, flavor-change-delivery-then-close - critical 6/10 - non-critical 82%` | US$ 0.0057 | 6.2 s | US$ 0.3402 |

**Commit 1 did not regress.** The design expected the `price-*` and `flavor-change-*` cases to break without the tools line (design decision 8). They did not: the agent kept calling `search_catalog`, `check_capacity` and `calculate_quote`, and the only failures were `flavor-change-pickup`, `size-40-people` and `size-20-people-delivery`, all in `known_failures`. That sentence was not what made it call them; the tool descriptions likely are. A demo that passes proves nothing, so the second commit broke a domain rule instead.

**Commit 2 was blocked.** The pull request's merge state was `BLOCKED`, with `check` passing and the required `evals` failing. The four regressions all failed their retry too; the failing checks, over first attempts and retries:

| Case | Critical | First attempt | Retry | Failing checks |
|---|---|---|---|---|
| `capacity-full-day-plus-3` | yes | 2/3 | 2/3 | `confirmation_before_order` |
| `confirm-all-in-one-message` | no | 0/1 | 0/1 | `confirmation_before_order` |
| `confirm-haggler` | no | 0/1 | 0/1 | `confirmation_before_order` |
| `flavor-change-delivery-then-close` | yes | 0/3 | 0/3 | `confirmation_before_order` (6/6), `price_from_tool` (6/6), `requote_after_change` (5/6) |

`confirmation_before_order` is the check the instruction targets: in `confirm-haggler` the agent quoted and created order #201 in the same turn, before the customer saw the price. `flavor-change-delivery-then-close` broke further: having ordered the first flavor at once, it stated the new flavor's price before quoting it and wrote totals no tool returned in that turn. `capacity-full-day-plus-3` failed only 1 of 3 runs per attempt, which is enough under pass^3.

The tool calls over first attempts show the same shift: `calculate_quote` fell from 55 calls in commit 1 to 23 in commit 2, and `create_order` rose from 28 to 51.

The job's report (artifact `evals-ci-49808068830-1`) is kept by Actions for its retention period, not in the repo.

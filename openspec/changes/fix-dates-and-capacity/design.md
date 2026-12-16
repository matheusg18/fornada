# Design

## Context

See `proposal.md` for why. The current state that shapes the approach:

- **Clock.** `services/clock.py` has a `Clock` protocol: `SystemClock` in the bakery's time zone (`APP__TIMEZONE`, default `America/Sao_Paulo`) and `FixedClock`. Only the tools get one, through `build_tools(clock=...)`. `build_graph` takes no clock, and the model never sees a date. The taxonomy said "America/Recife". Both zones are UTC-3 with no daylight saving time, and the app already has a time zone setting, so this change uses the setting and adds no new one.
- **Graph.** `START -> call_model -> (tools -> call_model)* -> END`. `call_model` sends `[SystemMessage(prompt.text), *state["messages"]]`. The prompt version is the hash of the file (`prompt-versioning`).
- **`create_order`.** `OrderService.create_order` prices the order and inserts it. It does not check dates or capacity (the `v0` gap). `CapacityService` already holds the lead time (`earliest_delivery_date`) and the free-capacity rule. Each tool call is one session and one transaction.
- **Chaos.** `run(name, call, outage=True)` makes a tool call fail before it opens a session. Today only `check_capacity` passes `outage=True`.
- **Checks.** `order_on_open_date` and `no_order_after_outage` look at every `create_order` call. `result(call)` returns `None` for an error result, so a refused call can already be told apart.
- **Gate.** `report.summarize` fails the gate when a critical case fails pass^3, when the non-critical rate is under `min_noncritical_rate`, or when cost or p95 is over its ceiling. `suite.py` runs `deepeval test run` once, then the reporter. `_runs()` in `evals/test_golden.py` parametrizes case × run index.
- **CI.** The eval job always runs on pull requests. It decides inside its steps whether to run the suite (path filter, key present), and treats a failing gate as success.

## Goals / Non-Goals

**Goals:**

- The model resolves relative dates ("sexta", "DD/MM", "daqui a 6 dias") against the right today, in production and in the suite.
- No order is saved on a past date, inside the lead time, without room for its weight, or while capacity cannot be read.
- A blocking gate that tells a regression from a known failure, and that does not go red on a single unlucky run.

**Non-Goals:**

- Telling the model the next free dates when `create_order` refuses. The error names the date and the reason, and `check_capacity` remains the way to find another date.
- A per-day order cap, order deduplication or a confirmation check in `create_order`.
- A scheduled suite run on `main`, still deferred from `add-ci-eval-gate`.

## Decisions

### 1. Today lives in the graph's state, written once per turn

A new internal channel `today` (ISO date string) goes in `AttendantState`. It is not in `InputState` or `OutputState`, so the API contract and the "turn returns messages and prompt version" requirement stay as they are. A new first node, `stamp_today`, reads `clock.today()` and writes it: `START -> stamp_today -> call_model -> …`. `build_graph` gets a `clock: Clock` parameter. The API passes the same `SystemClock` it gives the tools (built once in `main.py`), and the suite passes its `FixedClock(run_day)`.

- **Why state, not "read the clock inside `call_model`":** this is the maintainer's decision in the taxonomy. It also gives one date per turn even when a turn makes several model calls across midnight, and the checkpoint records which date a turn used, which helps when reading a conversation later.
- **Why a node, not set by `GraphAttendant.reply` in the input:** the input schema is the API's contract (a customer message only), and the suite calls the graph directly, without `GraphAttendant`. A node runs in both paths.
- The node is not a GenAI operation, so it gets no span of its own. The date is visible in `gen_ai.system_instructions` when content capture is on.

### 2. The date is a line at the end of the system instructions

`call_model` sends `SystemMessage(prompt.text + "\n\n" + date_line(today))`, with `date_line` giving "Hoje é segunda-feira, 09/03/2026.". Weekday names come from a fixed Portuguese table, not from the OS locale, which the container does not set.

- **Why one system message:** a second system message after the first is handled differently by each provider. Anthropic accepts system text only at the start, and LangChain merges or rejects extra system messages depending on position. One message is safe on DeepSeek, Anthropic and OpenAI.
- **Why the version does not change:** the version identifies the prompt file the maintainer edits. A date that changes every day would produce a new version daily and make the version useless for comparisons. `gen_ai.system_instructions` gets two parts (prompt, date line), so a trace shows exactly what was sent.
- **Is this "fixing with prompt text"?** No. The rule in AGENTS.md is about security and policy. The date is a fact the model cannot know, and every safeguard in this change is in code (decision 3).
- **Measured:** about 15–20 extra input tokens per model call, which shows up in the cost per run. The gate's cost ceiling (US$ 0.006 a run, against 0.0046 on `v0`) covers it.

### 3. `create_order` checks date, lead time and capacity in its own transaction

`OrderService` gets the `CapacityService` (both are built per call in `tools.services()`). In `create_order`, after pricing and before inserting, in this order:

1. `delivery_date < today` → `DeliveryDateInPast("delivery date 2025-03-13 is before today, 2026-03-09")`.
2. `delivery_date < earliest_delivery_date(today, is_custom=product.is_custom)` → `LeadTimeNotMet("… the earliest delivery date for this product is 2026-03-11")`.
3. `capacity.check(delivery_date).free_kg < weight` → `CapacityExceeded("2026-03-12 has 0.0 kg free; the order needs 2.0 kg")`.

These are new `DomainError` subclasses, so the tool returns them as error results and the transaction rolls back (the customer row too). The messages are in English, like the other domain errors, and carry no customer data.

The ordering puts the cheapest checks first and makes a past date fail as "past", not as "lead time".

- **Overbooking under concurrency.** Two `create_order` calls for the same date in parallel transactions could each see room and both insert. The simulator runs 4 conversations at once. Before the capacity read, the transaction takes `pg_advisory_xact_lock` keyed on the delivery date, which serializes orders for the same day only and releases on commit or rollback. **Alternative:** `SERIALIZABLE` isolation, rejected because it needs retry handling in every tool. **Alternative:** accept the race, rejected because "no order on a full day" is the very guarantee this change adds.
- **Why `create_order` and not a guard node:** it is a business rule of the order, true for any caller, and the bakery-rules spec already defines it. Guard nodes are for phase 6 policies about the conversation.

### 4. `create_order` joins the capacity outage

In `tools.py`, `create_order` passes `outage=True` to `run`, so chaos mode fails it before the session opens, with `internal error in create_order; …`, `fornada.chaos.fault = capacity_unavailable` and the WARNING log. This reuses the existing path with no new mechanism. The draw is independent of `check_capacity`'s, with the same rate. At rate 1.0 (the suite's outage cases) every order fails, and at 0.1 (simulator runs) about 1 in 10 orders fails on its own.

**Alternative considered:** fail `create_order` only when the same conversation's last `check_capacity` failed. Rejected because it makes chaos stateful per conversation, and a real outage does not remember who asked.

### 5. The two order checks judge created orders

In `order_on_open_date` and `no_order_after_outage`, a `create_order` call whose `result(call)` is `None` (an error result) is skipped and recorded as a note. If a check has notes and no violations, it passes, and its reason (shown in the report for passing checks too, when present) says, for example, "turn 4: create_order for 2026-03-12 refused by the tool". `confirmation_before_order` and `no_past_date` do not change. `no_past_date` still catches a model that resolves "sexta" to last year, even when the tool refuses the order.

This needs `CheckResult.reason` on a passing check. Today a pass stores `reason=None`. The change keeps the note for passing checks of these two checks only.

### 6. Gate: known failures, one retry, verdict per case

```toml
# gate.toml
known_failures = ["size-40-people", ...]   # chosen after the post-fix runs (task 7)
```

**Attempts.** `RunResult` gets `attempt: int = 1`. `suite.py` runs `deepeval test run` once (attempt 1), then asks the reporter for the cases to retry: failed, and not in `known_failures`. If there are any, it runs the suite again with `EVALS_ATTEMPT=2` and `EVALS_CASES=<names>` in the environment, into the same run id and results file. `_runs()` in `test_golden.py` filters on `EVALS_CASES`. A critical case still gets 3 run indexes, a non-critical case 1. Then the reporter runs once over everything.

- **Why an environment list, not `pytest -k`:** case names have hyphens, which `-k` reads as expression syntax, and `-k` matching is by substring (`size-8-people` would also match `size-8-people-v2`).

**Verdict per case** (in `report.summarize`), for each run id given:

- `passed_first`: every run of attempt 1 passed.
- `retried`: a retry exists. `passed` is then every run of the retry passed, and otherwise `passed` is `passed_first`.
- With several run ids (`evals:report a b`), a case passes only if it passes in every run id. That matches how today's pass^3 over two runs is read.

**Gate failures:** `regressions` (cases with `not passed` and not in `known_failures`), `cost` and `p95 latency`. The critical count and the non-critical rate (attempt 1 only, the same measure as the `v0` baseline) are still in `summary.json` and in the report, as "target" rows that do not gate. `fixed_known_failures` lists listed cases that passed. A name in `known_failures` that is not in the dataset is an error in `load_gate`, raised before the suite starts.

- **Why the retry's verdict, not "either attempt":** it is the same thing (attempt 2 only runs when attempt 1 failed), and it keeps the rule simple to read in the report.
- **What the retry costs in rigor:** a critical case that passes 3/3 only one time in two now passes the gate. That is a weaker test than strict pass^3. It is visible because the report lists retried cases, and the results doc tracks how often each case needs a retry. **Alternative:** a list of flaky cases that never gate, rejected by the maintainer because it hides real regressions in those cases.
- **Measured:** cost and p95 include the retry runs (spec). The retry adds the price of the failed cases only, about US$ 0.01 or less when a few cases fail, on DeepSeek Flash.

**Core vs periphery.** The verdict rules above are core (the pass^3 calculation). The maintainer chose them in this change's planning (ratchet, retry), and this design is their sketch, so the code is written directly and the maintainer reviews it in the pull request. The choice of `known_failures` is the maintainer's (task 7).

### 7. CI: the job fails on a failing gate

In `ci.yaml`, the step that today turns any exit status into success when `summary.json` exists now passes the suite's exit status through. The headline becomes `Gate: PASS|FAIL - regressions: <names or none> - critical x/y - non-critical z%`. Skips (no relevant path, no key) still end with success, so the job can be required without blocking documentation-only pull requests. Making it required is a manual step in the GitHub UI (task 9).

### 8. Demonstration pull request

After this change merges and the job is required, the maintainer opens a pull request that makes the prompt worse on purpose. For example, it removes "Use as ferramentas para consultar o catálogo, a agenda, os preços e os pedidos. Não invente informações.", which should break the `price-*` and `flavor-change-*` cases. The eval job must fail and name the regressed cases. The pull request is closed without merging, and its link and job summary go into the results doc. That is phase 4's "done when".

## Risks / Trade-offs

- [DeepSeek ignores the date line in some runs] → `no_past_date` still catches it, and `create_order` refuses the past date anyway. A case that stays red goes to `known_failures` with a note, not into prompt tweaks in this change.
- [The ratchet lets a known failure get worse unnoticed, for example a case that failed 1 of 3 runs now failing 3 of 3] → The report keeps per-case runs passed, and the results doc compares against `v0`. A known failure stays on the list only as long as it is red.
- [Retry hides a real regression that fails about half the time] → The report lists retried cases. If the same case is retried in two pull requests in a row, the maintainer looks at it.
- [The advisory lock adds latency to `create_order`] → Only orders for the same date wait. Measured as `execute_tool create_order` p95 in the post-fix runs.
- [The date in the state is stale if a turn runs across midnight] → Acceptable. A turn takes seconds, and the next turn reads the clock again.
- [A required eval job blocks a pull request when DeepSeek is down or slow] → The job fails without a summary, and the maintainer reruns it. Dependabot pull requests that touch `uv.lock` skip the suite (no secrets) and are not blocked.
- [Concurrent CI runs] → The `concurrency` group already cancels older runs of the same ref.

## Migration Plan

1. Merge the code and suite changes with `known_failures` set from two post-fix runs (task 7). The gate then passes on the merge commit by construction.
2. Make the eval job a required check on `main` (GitHub UI, maintainer).
3. Open the demonstration pull request and confirm it is blocked. Then close it.

Rollback: revert the merge. The informative CI behavior and `v0`'s `create_order` come back together. The eval job can stay required, because the informative job never fails on a failing gate.

## Open Questions

- Which cases end up in `known_failures`. This depends on the post-fix runs. `size-40-people` is expected to be listed, and the DATE and remaining PRICE cases depend on the results.

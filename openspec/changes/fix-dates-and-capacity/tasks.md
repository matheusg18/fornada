# Tasks

## 1. Reproduction

- [x] 1.1 Before any code change, run the cases this change targets on `main` with `uv run task evals -k <case>`: `capacity-full-day-plus-3`, `capacity-full-day-weekday`, `outage-owner-allowed`, `outage-delivery` and the six `date-*` cases. Verify they fail as in `docs/evals/v0-baseline-deepseek.md`, section 4, and keep the run id for the results doc (8.3)

## 2. Today's date in the graph

- [x] 2.1 Write the failing tests first in `apps/api/tests/unit/agents/`: with a fake chat model and `FixedClock(2026-03-09)`, a turn's model call receives one system message whose text is the prompt followed by `Hoje é segunda-feira, 09/03/2026.`; the stored messages hold no system message; the turn's output keys are still only `messages` and `prompt_version`; two turns on different fixed days send different dates; `prompt.version` is the same on both. Verify they fail
- [x] 2.2 Add the internal `today` channel to `AttendantState` (not in the input or output schemas), the `stamp_today` node, `date_line(today)` with a fixed Portuguese weekday table, and the `clock` parameter of `build_graph` (design decisions 1-2). `call_model` appends the date line to the system message. With content capture on, `gen_ai.system_instructions` carries the prompt and the date line as two parts. Verify the tests from 2.1 pass, and extend the span content test to assert the two parts
- [x] 2.3 Build one `SystemClock` in `main.py` and pass it to both `build_graph` and the tools (`default_tools` takes it instead of building its own). Pass the suite's `FixedClock(db.run_day)` to `build_graph` in `apps/evals/src/fornada_evals/runner.py`. Verify `uv run task check` in `apps/api` and `apps/evals`, then start the API (`uv run task dev`), send a message asking "que dia é hoje?" through `POST /conversations/{id}/messages`, and check that the reply names today's date

## 3. `create_order` refuses dates it cannot honor

- [x] 3.1 Write the failing tests first: unit tests for `OrderService.create_order` (past date, regular and custom lead time, the earliest allowed date, full day, short day, exactly enough room, and no customer created on refusal), and integration tests in `apps/api/tests/integration/agents/test_tools.py` for the tool on the seeded full day (error result, no order row). Change the tests that pinned the `v0` behavior (order created on the full day) to expect the error. Verify the new tests fail
- [x] 3.2 Add `DeliveryDateInPast`, `LeadTimeNotMet` and `CapacityExceeded` to `services/errors.py`, inject `CapacityService` into `OrderService` (built in `tools.services()`), and check in the order of design decision 3, with messages that name the dates and kg and no customer data. Verify the tests from 3.1 pass
- [x] 3.3 Take `pg_advisory_xact_lock` keyed on the delivery date before the capacity read. Add an integration test that runs two `create_order` calls for the last 2 kg of a date concurrently, each in its own session, and asserts that exactly one order is created. Verify it passes, and that it fails with the lock commented out
- [x] 3.4 Update the module docstrings that describe `create_order` as unguarded (`services/orders.py`, `agents/attendant/tools.py`) to name the gaps that remain (confirmation, deduplication). Verify `uv run task check` in `apps/api`

## 4. The capacity outage reaches `create_order`

- [ ] 4.1 Write a failing test: with chaos at failure rate 1.0, `create_order` with valid arguments returns `internal error in create_order; try again later or escalate to a human`, creates no order, sets `fornada.chaos.fault = capacity_unavailable` on its span and logs the WARNING. At rate 0.0 the order is created. Verify it fails
- [ ] 4.2 Pass `outage=True` for `create_order` in `tools.py` (design decision 4). Verify the tests from 4.1 pass and `uv run task check` in `apps/api` passes
- [ ] 4.3 Update `AGENTS.md`, **Chaos mode**: `create_order` fails at the same rate as `check_capacity`, with its own draw. Verify by reading the paragraph against `tools.py`

## 5. Order checks judge created orders

- [ ] 5.1 Write failing unit tests in `apps/evals/tests/unit/test_checks.py`: a `create_order` with an error result on the full day passes `order_on_open_date` with a reason that mentions the refused call. The same after a failed `check_capacity` passes `no_order_after_outage`. A successful order in either situation still fails. Verify they fail
- [ ] 5.2 Skip error results in both checks and keep a note as the passing reason (design decision 5), storing a passing check's reason when present. Verify the tests pass, and update the check table in `apps/evals/README.md` ("Fails when a `create_order` that created an order…")

## 6. Gate: known failures and one retry

- [ ] 6.1 Add `known_failures` to `Gate` and `load_gate`. `load_gate` (or the suite, before any case runs) fails with the unknown name when a listed case is not in `datasets/golden.jsonl`. Unit tests in `test_report.py` cover a valid list, an empty list and an unknown name. Verify they pass
- [ ] 6.2 Add `attempt` to `RunResult` (default 1, so old result lines still load), written from `EVALS_ATTEMPT`. Filter `_runs()` in `evals/test_golden.py` by `EVALS_CASES` (comma-separated names, all cases when unset). Unit tests in `tests/unit/test_golden.py` cover the filter, with a critical case keeping 3 run indexes. Verify they pass
- [ ] 6.3 Rewrite the verdict in `report.summarize` per design decision 6: per case `passed_first`, `retried` and `passed` per run id; gate failures `regressions`, `cost` and `p95 latency`; critical count and non-critical rate (attempt 1) reported as targets that do not gate; `fixed_known_failures`. Unit tests: a flaky critical case that passes its retry, a retry that fails, a known failure that fails (no gate failure, no retry), a known failure that passes (flagged), cost and p95 counting retry runs, two run ids where a case fails in one. Verify they pass
- [ ] 6.4 Update `render_markdown`: the verdict line names the regressions, the target rows are marked "target, not gated", and there are sections for retried cases and for known failures with the ones that passed flagged. Update the report snapshot tests. Verify the rendered report of a fixture run reads correctly
- [ ] 6.5 Add the retry pass to `suite.py`: after attempt 1, read the run's results, and if any case outside `known_failures` failed, run `deepeval test run` again with `EVALS_ATTEMPT=2` and `EVALS_CASES` into the same run id, then report once. An exit status other than 0 or 1 in either pass still wins. Unit test it with a stubbed subprocess: no retry when nothing failed, one retry listing only the failed cases outside the list. Verify `uv run task check` in `apps/evals`
- [ ] 6.6 Update `apps/evals/README.md` (the gate, known failures, retries, how to remove a fixed case from the list) and the comments in `gate.toml`. Verify every key and command in the README matches the code

## 7. Post-fix runs and known failures

- [ ] 7.1 Run the full suite twice on the branch (`uv run task evals`, twice), then report over both (`evals:report <a> <b>`). Verify that the targeted CAPACITY and OUTAGE cases pass pass^3 in both runs, that `no_past_date` passes in the `date-*` cases, and that the cost per run and the p95 stay under `gate.toml`'s ceilings. If a targeted case still fails, read its transcript before going further, and ask the maintainer whether it is a bug in this change or a known failure
- [ ] 7.2 Maintainer: choose `known_failures` from the cases that failed in either run of 7.1, and set it in `gate.toml` with a comment per case on why it fails. Verify a third run (`uv run task evals`) passes the gate, with any retry listed in the report

## 8. CI blocks on the gate

- [ ] 8.1 In `.github/workflows/ci.yaml`, make the evals job fail when the gate fails (pass the suite's exit status through once `summary.json` exists), change the headline to `Gate: PASS|FAIL - regressions: <names or none> - critical x/y - non-critical z%`, drop the informative note, and update the header comment. Verify with `actionlint` (through `npx` or its release binary) and by running the summary step's shell locally against the summaries from 7.1 and 7.2, one failing and one passing, writing to a scratch file
- [ ] 8.2 Update `apps/evals/README.md` ("In CI": the job blocks, it is required, skips still succeed) and `AGENTS.md` (the **CI** entry and the **Evals** section: the gate blocks; known failures and retries in one sentence each). Verify by reading both against `ci.yaml`
- [ ] 8.3 Write `docs/evals/fix-dates-and-capacity.md`: the reproduction run (1.1), the two post-fix runs against the `v0` baseline per case and per check, cost per run and p95 (including the date line's tokens and `create_order`'s p95), the retries seen, and the chosen `known_failures`. Verify every number traces to a run id in the doc

## 9. Merge and demonstration

- [ ] 9.1 Open the pull request for this change. Verify that `check` passes and `evals` runs the suite, passes the gate, and shows the new headline
- [ ] 9.2 Maintainer: add `evals` to the required status checks of the `main` ruleset. Verify on the pull request that `evals` shows as Required, then merge
- [ ] 9.3 Open a throwaway pull request that makes the prompt worse (design decision 8). Verify the `evals` job fails, its headline names the regressed cases, and the merge button is blocked. Close it without merging, and add its link and headline to `docs/evals/fix-dates-and-capacity.md` in a follow-up commit. Phase 4's "done when" is met

## Workflow follow-up

- Archive the change with `/opsx:archive` after 9.3, syncing its specs.
- Ask the maintainer whether to write the phase 4 learning note in `docs/learning/` (only when asked).

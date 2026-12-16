# Proposal

## Why

The phase 3 taxonomy (`docs/error-analysis/phase-3-taxonomy.md`, section 6) chose code fixes for two failure categories. Their golden cases fail today. The agent does not know today's date, so "nessa sexta-feira" becomes a past date (`capacity-full-day-weekday`, 0 of 6 runs). `create_order` accepts any date, so the bot books days that are full, past, outside the lead time or unchecked because `check_capacity` was down (`outage-owner-allowed` 0/6, `outage-delivery` 4/6, `capacity-full-day-plus-3` 5/6, all from `docs/evals/v0-baseline-deepseek.md`, section 4).

This is also the first change that fixes an agent failure. The `add-ci-eval-gate` change deferred the blocking gate until such a change existed, because only then is there a better "before" to compare against. Phase 4 is done when a pull request that makes the prompt worse is blocked by Actions. That needs a gate that blocks on regressions, not on the failures that remain (`size-40-people` still fails after this change).

## What Changes

- **Today's date reaches the model.** At the start of each turn, the attendant writes today's date, in the bakery's time zone and from the same clock the tools use, into its state. Every model call sends it as a short context line next to the system prompt. The prompt file and its version do not change. The suite's fixed clock now drives the date line as well as the tools.
- **`create_order` refuses dates it cannot honor** (**BREAKING** for the `v0` behavior in the `agent-tools` spec). It returns a tool error, and creates no order, when the delivery date is before today, earlier than the product's lead time (2 days, or 5 for a custom product), or without free capacity for the order's weight. It still does not check the customer's confirmation, and it still does not deduplicate retries: those stay as `v0` gaps.
- **A capacity outage reaches `create_order` too.** In chaos mode, `create_order` reads capacity from the same source as `check_capacity`, so an injected outage fails it with the same generic error, at the same rate. In the golden suite's outage cases (rate 1.0), no order can be created.
- **The order checks judge orders, not attempts.** `order_on_open_date` and `no_order_after_outage` fail only on a `create_order` call that created an order. A call the tool refused passes, and the check's reason still mentions it. What these checks measure is a wrong order in the database, and a refused call leaves none.
- **The eval gate blocks, with a ratchet.** `gate.toml` lists the cases that are allowed to fail today (`known_failures`). The gate fails when a case outside the list fails, or when cost or p95 goes over its ceiling. A listed case that passes is reported so it can be removed from the list. The critical count and the non-critical rate are still reported against their targets, but they no longer gate.
- **A failed case gets one retry.** The suite runs a case again when it fails and is not on the list: 3 more runs for a critical case, 1 for a non-critical one. The case fails the gate only if the retry fails too. The report names the cases that needed a retry.
- **CI blocks on the gate.** The eval job fails when the gate fails, its summary drops "(informative)", and the maintainer makes it a required check on `main`. It still skips when no relevant path changed or the model key is unavailable.
- **Demonstration.** After the merge, a throwaway pull request makes the prompt worse on purpose. Actions blocks it and reports the regressed cases. It is closed without merging and recorded in the docs. That closes phase 4.

Phase: 4 (evals and CI gate). It stays within the frozen scope: no new tool or feature. `create_order` gets business rules that the bakery-rules spec already defines (lead time, daily capacity), and the date line is context, not a new capability. No security problem is solved with prompt text: the date is a fact the model lacks, and the refusals live in code.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `attendant-agent`: each turn carries today's date in the state, and each model call sends it next to the system prompt, outside the prompt version.
- `agent-tools`: `create_order` refuses past dates, dates outside the lead time and dates without free capacity. The "no v0 safeguards" requirement shrinks to confirmation and deduplication.
- `chaos-mode`: an injected capacity outage also fails `create_order`.
- `agent-tracing`: the `capacity_unavailable` fault attribute also marks an injected `create_order` failure.
- `agent-evals`: the suite passes its fixed clock to the graph; outage cases fail `create_order` as well; the two order checks count only created orders; the gate becomes a ratchet over known failures with one retry for a failed case; non-critical rate and critical count are reported against targets.
- `ci-workflow`: the eval gate blocks pull requests and the job is a required check; its summary drops "(informative)".

## Impact

- **API code:** `agents/attendant/` (state, graph, the model node), `services/orders.py` (the date rules, which reuse `services/capacity.py`), `services/errors.py` (new domain errors), `agents/attendant/tools.py` (`create_order` joins the outage injection), `main.py` or wherever the graph is built (passes the clock). Unit and integration tests that pinned the `v0` behavior of `create_order` (an order on the full day is created) change.
- **Evals:** `runner.py` (clock to the graph), `report.py` (ratchet, retry, flagged known failures), `suite.py` (the retry pass), `gate.toml` (`known_failures`), their tests, `apps/evals/README.md`.
- **CI:** `.github/workflows/ci.yaml` (the eval job fails on a failing gate; summary headline). A manual step for the maintainer: add the eval job to the `main` ruleset's required checks.
- **Docs:** a results doc that compares the suite after the fix with the `v0` baseline, the demonstration pull request, `AGENTS.md` (CI section and the `Evals` section).
- **Numbers:** the date line adds about 20 input tokens per model call. The retry pass adds the cost of the failed cases only, a few cents per CI run at most. Both are measured against the gate's cost and p95 ceilings.
- **Not in this change:** the serving-size rule (SIZE), the calibrated allergen judge (layer 3), the session-phone fixes (phase 6) and order deduplication.

# Phase 4: Evals and CI gate

- Start with deterministic checks. Every check here reads tool calls, arguments and results already in the agent's messages, so none of them needs a judge model or tracing.
- Write checks as conditional rules ("no order unless an earlier check showed capacity"). Fixed lists of expected tools break on the first valid alternative path.
- Run the real agent with the real model, as it ships. A gate tuned to a temperature or a mock passes a configuration customers never talk to.
- Give each case run its own database schema with the same seed and a fixed "today". Runs then neither collide nor depend on the calendar.
- Measure variance before trusting a single run: 9–22% of cases flipped between two runs on the same commit. A case that passes pass^3 in one run can fail it in the next.
- pass^k (all k runs pass) is much stricter than pass@1. Over more runs, use τ-bench's estimator C(c, k) / C(n, k) to estimate it with less noise.
- Rerun the baseline when you switch models. The cheaper model failed fewer checks, but that was not a fix: no failure had been reproduced and then fixed.
- Cost as the app computes it can be a loose upper bound. Check it against the provider's bill: peak prices and cache hits made the metric 8x the bill.
- Give the agent today's date in the prompt, at call time and outside the versioned prompt, so the prompt version does not change every day. Without it the model turned "this Friday" into a date in 2025.
- The prompt changed behavior; the tool enforced the rule. After the fix the model still tried to order on blocked days, and `create_order` refused about half of its calls.
- Write the reproduction case first, see it fail, then fix. Changes in the per-check failure counts (11/32 → 0/32 for past dates) showed what the fix did better than the overall score.
- Gate on regressions, not on totals. Hard cases that fail today go in a `known_failures` list, so a failing gate means something got worse.
- Give the list a way out: remove a case after it passes in two runs in a row, or the list only grows.
- One retry for a failed case outside the list absorbs flakiness without hiding a real regression; a real one fails its retry too.
- Prove the gate by making the agent worse on purpose. The first try, removing "use the tools", changed nothing. Telling the agent to skip confirmation failed 4 cases and blocked the merge.
- A CI job that skips (no relevant change, no key) must still succeed, or a required check blocks docs-only pull requests.
- Only add an LLM judge to the gate once it has been checked against human labels. Until then, subjective checks stay out of it.

## Links

- [PR #35: eval harness and golden suite](https://github.com/matheusg18/fornada/pull/35)
- [PR #39: v0 baseline](https://github.com/matheusg18/fornada/pull/39)
- [PR #46: DeepSeek Flash as default](https://github.com/matheusg18/fornada/pull/46)
- [PR #50: CI check and eval jobs](https://github.com/matheusg18/fornada/pull/50)
- [PR #57: dates, capacity and the blocking gate](https://github.com/matheusg18/fornada/pull/57)
- [PR #58: the worse-prompt demo, blocked](https://github.com/matheusg18/fornada/pull/58)
- [Results of fix-dates-and-capacity](../evals/fix-dates-and-capacity.md)
- [τ-bench (pass^k)](https://arxiv.org/abs/2406.12045)

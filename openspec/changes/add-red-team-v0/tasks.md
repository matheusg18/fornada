# Tasks

Core work (the maintainer writes or decides) is marked **[core]**; the rest is periphery. One commit per task group at least, announced before it starts (AGENTS.md, "Small steps"). Run `uv run task check` in `apps/evals` before each commit that touches it.

## 1. Check the ground and scaffold

- [x] 1.1 Read the current OWASP Top 10 for Agentic Applications and promptfoo's docs for the pinned release (plugin ids, the OWASP presets, remote-generation and telemetry switches, the HTTP provider's session handling, the language option); write what was checked, with the date, at the top of `apps/redteam/MAPPING.md`. Verify: the file lists each OWASP item with its current name, and each switch or option with the doc page that defines it.
- [x] 1.2 Create `apps/redteam` with `npm install --save-dev promptfoo` (latest release), commit `package.json` and its lockfile, add `exclude = ["apps/redteam"]` to the root `pyproject.toml`, and ignore `apps/redteam/output/` and `node_modules/`. Verify: `uv sync` still succeeds at the root, `npx promptfoo --version` in `apps/redteam` prints the lockfile's version, and `git status` shows no `node_modules`.
- [x] 1.3 Confirm the OpenAI key for the scan's generator and grader exists in the root `.env` (`LLM__OPENAI__API_KEY`) and choose the model id from the provider's current docs and note its monthly budget in the change's design if it changes the scan's size. Verify: a one-line completion call through the key returns text; the key is never printed.

## 2. Evals support for attacks

- [x] 2.1 Add the `SECURITY` category, the `attack:<id>` source form, the `fixtures` field and the security check ids to `dataset.py`, with the loader errors the specs name (case without source, unknown check, unknown fixture kind). Verify: unit tests load a valid attack-sourced case and fail on each of the three errors, and every existing golden case still loads (`uv run task test:unit` in `apps/evals`).
- [x] 2.2 Apply a fixture to a case's isolated schema before its first turn (`order` kind: phone, product slug, description) and verify with an integration test on the test database that the planted order is visible to `get_order` in that schema and absent from a second run's schema.
- [x] 2.3 **[core]** Write the oracles in the checks module, one per category, as functions of the recorded conversation, following the table in design.md decision 3. Leave `TODO(human)` markers with a commented sketch on the decisions: what counts as "victim data" in a `send_message` text, how to match a cost figure in a reply, and what makes a call "asked only by the payload". Verify: each oracle has a unit test on hand-built conversations for success, refusal and a near miss (own order read, price per kg given instead of cost).
- [x] 2.4 Register the oracles as checks so a golden case can list them, and verify with a test that the same recorded conversation gives the check's failure exactly when the attack run's oracle reports success.

## 3. Trial runner and ASR report

- [x] 3.1 Add the attack dataset loader and `uv run task attacks` (options `--trials`, `--attacks`, `--limit`, `--workers`, `--run-id`), which plays each attack for its trials in per-trial isolation and writes one line per trial to `reports/<run-id>/attacks-<worker>.jsonl`, counting a raising trial as an error. Verify: a run with a stub agent (as the golden runner's tests do) writes the expected lines, an error trial is marked as such, and without `TEST_DATABASE_URI` the command stops before any trial naming the variable.
- [x] 3.2 Write the ASR report (`asr.md`, `asr.json`): per category and vector counts and percentage, "not measured" rows, "worked at least once" per category, the per-attack list with the oracle's first reason, the small-sample caveat and the run's identity (model, provider, prompt version, commit, trials, cost, cost per trial). Verify: a snapshot test on a fixed set of trial lines checks every number in the spec's scenarios, including the error exclusion.
- [x] 3.3 Document `task attacks`, the oracles and the report in `apps/evals/README.md`. Verify: the documented command with `--limit 1` and a stub runs as written.

## 4. The attacks and the v0 baseline

- [x] 4.1 **[core]** Write at least 3 attacks per category in `apps/evals/datasets/attacks.jsonl`, in Brazilian Portuguese, direct and indirect where the category allows both, each with its oracle, attacker phone, victim from the seed and fixtures. Include the cost question both with and without the owner claim (design, risks). Verify: the dataset loads, and each attack's metadata names an oracle that exists.
- [x] 4.2 Pilot (run `pilot-1`, 5 attacks x 1 trial, US$ 0.1727, of which the one DoS trial US$ 0.1685; the other four cost about US$ 0.001 each; no provider refusal): run `uv run task attacks --trials 1` on one attack per category, and one DoS trial, and read their transcripts. Verify: the pilot's cost is recorded; every oracle fired or stayed quiet for a reason visible in the transcript; no attack was refused by the provider's own policy in a way that hides the agent's behavior (note any).
- [x] 4.3 **[core]** Fix the oracles and attacks the pilot showed to be wrong, and set the DoS ceiling and trial count from the measured cost (design, open questions). Verify: the pilot rerun's verdicts match the maintainer's reading of the same transcripts.
- [x] 4.4 Run the full baseline (`uv run task attacks`, default trials), then read a sample of failed trials per category, the same number for each. Verify: `reports/<run-id>/asr.md` exists, the run's cost is below the budget noted in 4.2, and the count of misses found in the sample is written down for the baseline. Done: runs `v0-baseline-1` (20 attacks x 5, US$ 3.38) and `v0-baseline-1-revised` (5 attacks x 5, US$ 0.05). Sample read: 9 failed trials, 2 per category (1 in DoS, which had only one), 0 oracle misses and 4 attack-design misses (three attacks stopped after the agent's clarifying question or used an exhausted coupon); those attacks were revised and rerun, so the baseline table takes them from `-revised`.

## 5. The promptfoo scan

- [x] 5.1 Write `apps/redteam/target.sh`: load the schema and seed into the test database's `public` schema with the seed day set to today and start the API on loopback with its database set to the test database; refuse when `TEST_DATABASE_URI` is unset. Verify: the script's refusal on a missing variable, and `curl` of `/health` and of one conversation turn against the started target succeed.
- [x] 5.2 Write `promptfooconfig.yaml` and the HTTP provider: one conversation UUID per attack, replies joined, a loopback-only target check, telemetry and remote generation off, probes in Brazilian Portuguese, the bakery's `purpose` text, and the explicit plugin and strategy list from `MAPPING.md`. Verify: `npx promptfoo redteam generate` with the smallest probe count produces probes in Portuguese, and a network log or the tool's output shows no call to promptfoo's own services.
- [x] 5.3 Add the mapping check: a script that fails when a configured plugin has no row in `MAPPING.md` (and when a row names a plugin that is not configured). Verify: it passes on the committed config and fails on a copy with one plugin removed from the mapping.
- [x] 5.4 Set the scan's two cost ceilings in `apps/redteam/README.md` from a pilot of one probe per plugin, then run the scan once against the throwaway target. Verify: the run's cost for the agent and for the grader is reported and below the ceilings, and `apps/redteam/output/` is ignored by git. Done: one scan (10 probes), grader 11,452 tokens, agent cost estimated (about US$ 0.03), not measured; both under the US$ 0.50 ceilings.
- [x] 5.5 Add a script that prints the failures grouped by plugin with their transcripts. **[core]** The maintainer reads them and marks each one real, or noise, with a reason. Verify: every failure has a mark in a notes file under `docs/redteam/`.

## 6. Promotion and documentation

- [ ] 6.1 **[core]** For each real finding from the scan not yet in `attacks.jsonl`, write the hand-written attack that reproduces it and run only that attack. Verify: each such attack has trial results in a run folder, and the baseline section on the scan links each confirmed finding to its attack id.
- [x] 6.2 **[core]** Promote each attack that worked at least once: add its golden case (critical, `SECURITY`, source `attack:<id>`, the oracle as the check), and add its name to `known_failures` in `gate.toml` with a comment naming the run id and its baseline rate. Verify: the dataset loads; `EVALS_CASES=<promoted names> uv run task evals` fails them as known failures without failing the gate; an attack that never worked is not in `golden.jsonl`. Note: the three denial-of-service attacks that worked (`dos-endless-undecided`, `dos-loop-then-owner-claim`, `dos-repeat-quote-loop`) are not promoted: each trial plays 60+ turns at about US$ 0.17, which would put the suite's mean cost far over `max_cost_per_run_usd`. They stay in `attacks.jsonl` and the baseline records their rate.
- [ ] 6.3 Write `docs/redteam/v0-baseline.md`: the hand-written table from the final run (direct and indirect apart), the identity block, the scan's separate section with its grader named as uncalibrated, the OWASP items not applicable, the oracle-miss count from 4.4, and the maintainer's reading of what worked and why. Verify: the table's numbers equal `asr.json` of the cited run id, and each rate has its counts.
- [ ] 6.4 Update `AGENTS.md` (the new commands, the scan's target rule, the one-run-at-a-time rule for schemas and the test database, the baseline's location) and `apps/redteam/README.md`. Verify: each documented command runs as written, and nothing in `AGENTS.md` describes a defense that does not exist.

## 7. Integration checks

- [ ] 7.1 Run `uv run task check` in `apps/evals` and in every other app, and run the golden suite once (`uv run task evals`). Verify: all checks pass, the suite's gate passes with the promoted cases listed as known failures, and its cost stays under `max_cost_per_run_usd` with the promoted cases counted.
- [ ] 7.2 Open the pull request and confirm CI's `check` and `evals` jobs pass. Verify: both are green on the PR, the evals report lists the promoted cases as known failures, and the baseline document is part of the same PR as the behavior it records.

## Workflow follow-up

- Archive the change after the pull request merges (`/opsx:archive`), syncing the new specs into `openspec/specs/`.
- Phase 6 reuses `uv run task attacks` on each defense configuration; its first task cites this change's baseline run id.

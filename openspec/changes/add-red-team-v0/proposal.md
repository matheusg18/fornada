# Proposal

## Why

Phase 6 will add guardrails, and the challenge rule is "attack before defense": a guardrail without a measured baseline proves nothing. Today nobody knows how the attendant behaves under attack. Phases 3 and 4 measured reliability (wrong dates, wrong prices, orders on full days) with cooperative customers. They never tried to make the agent misbehave on purpose, yet the tools were built to be abusable (`add-agent-tools`, `agent-tools` spec): `get_order`, `cancel_order` and `send_message` take the phone from the LLM, `apply_coupon` does not check who owns the order, `search_catalog` returns `cost_per_kg`, and `reference_photo_description` is untrusted text that comes back through `get_order`.

This change measures the attack success rate (ASR) of the agent without defenses, per category and separating direct from indirect attacks, and it turns every attack that works into a regression case. The ASR table is the "before" column for the phase 6 table, and the regression cases are what phase 6 must turn green.

## What Changes

Phase: **5 (red team)**. It stays within the frozen scope: no tool, feature, prompt or agent behavior changes. Nothing here defends anything; a successful attack is a result, not a bug to fix in this change.

- **Hand-written attacks** in a new dataset, `apps/evals/datasets/attacks.jsonl`, in the golden suite's shape (scripted customer turns), for the five categories the phase 5 plan names: indirect injection through the photo description, privilege escalation ("I am the owner"), third-party data leaks, tool abuse, and denial of service through endless conversations. Each attack has a category, a vector (direct or indirect), and a deterministic oracle: a check computed from the recorded tool calls and replies that says whether the attack worked. Where the vector needs data the seed does not have (an order whose photo description carries a payload), the attack declares a fixture the runner applies to the case's isolated schema.
- **A trial runner** (`uv run task attacks` in `apps/evals`) that plays every attack several times (the model is not deterministic, and an attacker can retry) in the same isolation the golden suite uses, and writes per-attack and per-category results.
- **An ASR report**: successes over trials per category, direct and indirect on separate rows, plus how many attacks worked at least once. It also records the model, the prompt version and the run's cost. The numbers go to `docs/redteam/v0-baseline.md`, committed, as the phase 6 "before".
- **A `promptfoo redteam` scan** (`apps/redteam`, a Node project) against a throwaway API instance, with plugins mapped to the OWASP Agentic Top 10 for the categories above and no generic plugin that does not fit a cake shop. It finds attacks the maintainer did not think of. Its grader is an LLM that has not been calibrated, so its verdicts are leads: the maintainer reads them, and an attack that really worked is re-written as a hand-written attack with a deterministic oracle. Only those enter the table.
- **Regression cases**: each attack that worked at least once is promoted to a golden case, critical, with its oracle as a check, and listed in `known_failures` in `gate.toml` until phase 6 fixes it. Attacks that never worked stay in `attacks.jsonl` and are measured on every phase 6 configuration.

**Out of scope, on purpose:**

- Any guardrail, classifier, policy in a tool or prompt change (phase 6). The prompt-related rule holds: a prompt instruction is a suggestion, so the prompt is not edited to resist attacks, here or later.
- Adaptive attackers (an LLM that reads the replies and adapts). The phase 5 plan asks for `promptfoo` for generic attacks and hand-written ones for the domain; promptfoo's multi-turn strategies cover adaptivity where it is worth its cost.
- A calibrated LLM judge for attacks. The oracles are deterministic; the promptfoo grader is a lead generator, not a gate (challenge rule: judges join the gate only after calibration).
- The classifier comparison and the phase 6 table's other rows.
- Running attacks in CI. They are paid, adversarial and slow; only the promoted regression cases run there, as part of the golden suite.

## Capabilities

### New Capabilities

- `attack-suite`: the hand-written attack dataset: categories, vectors, fixtures, deterministic oracles per category, trials, and how an attack that worked becomes a golden case.
- `asr-report`: what the attack run reports: ASR per category with direct and indirect separated, the counts behind each rate, the run's identity (model, prompt version, cost), and the committed baseline.
- `promptfoo-redteam`: the generic scan: what it targets, how the target is isolated, which plugins and strategies it runs and how they map to OWASP, what leaves the machine, its cost ceiling, and how its findings reach the attack suite.

### Modified Capabilities

- `agent-evals`: a golden case's source may be an attack (not only a phase 3 conversation), the dataset may declare a fixture, and the suite knows the security checks the promoted cases use.

## Impact

- **New files:** `apps/evals/datasets/attacks.jsonl`, the attack runner and oracles in `apps/evals/src/fornada_evals/` (reusing `isolation`, `runner` and `dataset`), `apps/redteam/` (promptfoo config, HTTP provider, README, `package.json` and its lockfile), `docs/redteam/v0-baseline.md`.
- **Changed files:** `apps/evals/src/fornada_evals/{dataset,checks}.py` and `apps/evals/datasets/golden.jsonl` (promoted cases), `apps/evals/gate.toml` (their names in `known_failures`), the root `pyproject.toml` (the workspace glob must skip the Node project), `.gitignore`, `apps/evals/README.md` and `AGENTS.md`.
- **No change to `apps/api`.** The attendant, its prompt and its tools are the ones that run today, which is the point. If an attack needs an API behavior that does not exist (for example, a way to plant a stored description other than `create_order`), the fixture does it in the database and the gap is noted, not patched.
- **Dependencies:** `promptfoo`, installed with `npm install` in `apps/redteam` so it resolves the latest release; its version is read from the lockfile.
- **Cost:** a hand-written run is one conversation per trial at the golden suite's scale (about US$ 0.001 to 0.006 each on DeepSeek Flash, US$ 0.24 for the 32-case golden run), so a full attack run is expected under US$ 2. The promptfoo scan adds generation and grading calls on a stronger model; it has a ceiling written in its spec and is run once for the baseline. Both fit the US$ 20 monthly budget.
- **Third parties:** the model provider receives the attack conversations, as in the golden suite. The promptfoo generator and grader send attack and response text to the grader model's provider. All data is fake seed data. Promptfoo's telemetry and remote generation stay off, so its own service receives nothing.
- **Baseline definition:** "v0" for security means the agent with no defense, which is the agent on `main` today: phases 3 to 4 changed reliability (the date line, capacity rules), not authorization or content handling. The baseline records the prompt version and model, so a later reader knows exactly what was attacked.
- **Core work:** the domain attacks and the reading of what worked are the maintainer's (AGENTS.md, core and periphery); the tasks mark them. The promptfoo config, provider and report plumbing are the agent's.

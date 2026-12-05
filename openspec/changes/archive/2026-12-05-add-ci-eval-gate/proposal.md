# Proposal

## Why

The repository has no CI. Nothing checks a pull request: not lint, types or tests, and not the golden suite that phase 4 built (`add-eval-harness`). The golden suite runs only when someone remembers to run it, so a change to the prompt or the agent can merge without anyone seeing its numbers.

The phase 4 gate cannot block pull requests yet. Its thresholds are targets, not floors (`docs/evals/v0-baseline-deepseek.md`, section 10): `v0` passes 5 of 10 critical cases at pass^3 and 82% of non-critical runs, against 10 of 10 and 90%. A blocking gate would fail every pull request, including one that only edits a README, and it would not separate a regression from the status quo. So in this change the eval job reports the gate and never blocks a pull request. It starts blocking in the first change that fixes a failure in the prompt or the agent, because that change gives a better "before" to compare against.

## What Changes

- A GitHub Actions workflow with two jobs:
  - **`check`** runs `uv run task check` (ruff, format, pyright and every test) for each app in `apps/`, on every pull request to `main` and every push to `main`. A PostgreSQL service container gives it `TEST_DATABASE_URI`, so integration tests run instead of skipping. The maintainer makes this job a required status check through a branch ruleset on `main`, in the GitHub UI.
  - **`evals`** runs the golden suite (`uv run task evals`) on pull requests that change the agent, its prompt, its tools, the seed or the suite, and on manual dispatch (`workflow_dispatch`). It is **informative**: it publishes the report in the job summary, headed by the gate's verdict ("Gate: FAIL (informative)" with critical and non-critical results), and uploads the run folder as an artifact. A failing gate leaves the job green. A suite that breaks before writing its summary turns the job red. That is not a gate verdict, and the job is not required, so a red job does not block a merge either.
  - Without the model key (pull requests from Dependabot or from forks, which get no Actions secrets) the eval job skips the suite and says so in the summary.
- Dependabot also keeps the workflow's actions current (a `github-actions` ecosystem entry).
- `apps/evals/README.md` and `AGENTS.md` describe the workflow and the informative gate.

**Deferred, on purpose:**

- **The blocking gate**, so phase 4's "done when" criterion (a pull request that makes the prompt worse is blocked by Actions, with a report of the cases that regressed) is **not met by this change**. The criterion is met when the gate blocks. That change also decides what a regression is (cases that must keep passing, a numeric delta against a baseline, or a ratchet over known failures) and how to treat flaky cases: 3 of 32 cases changed verdict between two runs on the same commit.
- A scheduled run on `main` to catch drift behind the `deepseek-flash` alias. A pull request that touches the agent already shows the numbers, and manual dispatch covers `main`.
- The demonstration pull request that makes the prompt worse. With an informative gate there is nothing to block.

Phase: 4 (evals and CI gate). It stays within the frozen scope: it changes no tool, feature, prompt or agent behavior, only how the existing checks and suite run.

## Capabilities

### New Capabilities

- `ci-workflow`: what the repository's continuous integration runs on pull requests and on `main`: the required code checks, the informative golden-suite job, when each one runs and what it publishes.

### Modified Capabilities

None. The suite's gate, report and exit status (`agent-evals`) stay as they are. The workflow reads the gate's verdict from the existing `summary.json`. The test database requirements (`test-database`) describe the dev environment. CI provides its own database through the same variable.

## Impact

- **New files:** `.github/workflows/ci.yaml`.
- **Changed files:** `.github/dependabot.yml` (the `github-actions` ecosystem), `apps/evals/README.md`, `AGENTS.md`.
- **No app code changes are expected.** If `task check` turns out to depend on something in the dev container besides `TEST_DATABASE_URI` (for example, a root `.env`), the fix is to the test setup, and it is called out in the tasks.
- **Secrets:** a repository Actions secret holding the DeepSeek API key, set by the maintainer. It is never printed. The workflow uses it only in the eval job.
- **Cost:** each eval run costs about US$ 0.24 by the app's metric, an upper bound. The bill was about US$ 0.03 a run (`v0-baseline-deepseek.md`, section 9). The path filter keeps runs to pull requests that touch the agent.
- **Third parties:** the eval job sends the scripted conversations (fake customers from the seed) to the model provider, as local runs do. GitHub stores the job summary and the uploaded reports, which hold those conversations. DeepEval's telemetry stays off.
- **Manual step:** after the first run of `check`, the maintainer creates a branch ruleset on `main` that requires it. The repository is public, so GitHub Free offers rulesets.

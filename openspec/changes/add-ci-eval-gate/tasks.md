# Tasks

## 1. Preconditions

- [x] 1.1 Clone the repo into the scratchpad (no root `.env`), run `uv sync --locked` there, and run `uv run --directory apps/<app> task check` for each of the four apps with only `TEST_DATABASE_URI` set (`env -u DATABASE_URI`, and no `LLM__*` or `DB__URL`). Verify all four pass with no test skipped for a missing `TEST_DATABASE_URI`. If a test depends on the dev container's `.env` or on another service, fix that test so it builds or patches its own settings (design decision 4), and run `task check` in that app again to verify the fix
- [x] 1.2 Confirm the latest releases of `actions/checkout`, `astral-sh/setup-uv` and `actions/upload-artifact` (`gh api repos/<repo>/releases/latest`) and resolve each tag to its commit SHA (`gh api repos/<repo>/commits/<tag> --jq .sha`). Verify each SHA resolves to the tag on GitHub

## 2. `check` job

- [x] 2.1 Create `.github/workflows/ci.yaml` with triggers `pull_request` (branches `main`), `push` (branches `main`) and `workflow_dispatch`, `permissions: contents: read`, and a `concurrency` group per ref that cancels superseded runs. Verify with `actionlint` (run through `npx` or its release binary, not installed into the repo) that the file has no errors
- [x] 2.2 Add the `check` job: SHA-pinned `actions/checkout`, `astral-sh/setup-uv` with uv `0.13.9`, Python from `.python-version` and the uv cache on, and `uv sync --locked`. Verify with `actionlint`
- [x] 2.3 Add the `postgres` service (`docker.io/postgres:18.6-trixie`, `fornada_test` user, password and database, a `pg_isready` health check, port 5432) and set `TEST_DATABASE_URI` for the job. Add a guard step that fails when `TEST_DATABASE_URI` is empty or `pg_isready` cannot reach it (design decision 3). Verify with `actionlint`
- [x] 2.4 Add the step that loops over `apps/*/`, runs `uv run --directory <app> task check` per app inside a `::group::`, keeps going after a failure, and exits non-zero at the end naming the failed apps (design decision 2). Verify the loop's shell locally: run it in the dev container with one app's check made to fail (for example, `ruff check` on a temporary file with an unused import) and confirm it runs the other apps, names the failing one and exits 1, then remove the temporary file
- [x] 2.5 Add the drift step that compares the workflow's Postgres image with the `postgres-test` image in `.devcontainer/compose.yaml` and fails on a mismatch. Verify locally by running the step's command against the current files (passes) and against a copy of `compose.yaml` with another tag (fails with both tags in its message)
- [x] 2.6 Extend the drift step to compare the workflow's uv version with the `ghcr.io/astral-sh/uv` tag in `.devcontainer/Dockerfile` (design decision 8). Verify the same way as 2.5

## 3. `evals` job

- [x] 3.1 Ask the maintainer to add the repository Actions secret `LLM__DEEPSEEK__API_KEY` holding the DeepSeek key. Verify with `gh secret list` that it exists (the value is never read)
- [x] 3.2 Add the `evals` job (`pull_request` and `workflow_dispatch` only), with the same checkout (enough history for the merge base), uv setup and `postgres` service as `check`. Its first step runs the path filter of design decision 1 for `pull_request` and sets an output; `workflow_dispatch` always matches. Its second step sets a `has_key` output (`true`/`false`, never the value). Verify the filter's shell locally against real diffs: a commit touching `apps/api/src/fornada_api/agents/attendant/prompts/system.md` matches, and one touching only `docs/` does not
- [x] 3.3 Add the skip path: when there is no match, the job ends with a summary line saying no path the suite depends on changed. When there is a match but no key, it ends with the "Evals skipped: the model key is not available…" summary (design decision 7). Verify with `actionlint`. The real skip is observed in 5.2
- [x] 3.4 Add the suite step with the key only in that step's `env`, plus `LLM__PROVIDER=deepseek`, `DB__URL` and `TEST_DATABASE_URI` set to the service URI, and `TELEMETRY__ENABLED=false`. It runs `uv run --directory apps/evals task evals --run-id ci-${{ github.run_id }}-${{ github.run_attempt }}` with `set +e` and records the exit status (design decision 5). Verify with `actionlint`
- [x] 3.5 Add the summary step: when `apps/evals/reports/<run-id>/summary.json` is missing, it fails the job and names the suite's exit status. Otherwise it writes the headline (`Gate: PASS|FAIL (informative) - critical <passed>/<cases> - non-critical <rate>%`, from `gate.passed`, `critical.passed`, `critical.cases` and `noncritical.rate`), the note that the gate does not block merges, and `report.md` (or the headline and an artifact pointer when the report exceeds 1 MiB) to `$GITHUB_STEP_SUMMARY`. Verify the step's shell locally against the summary of an existing run in `apps/evals/reports/`, writing to a scratch file in place of `$GITHUB_STEP_SUMMARY`, and once with the folder missing (exits non-zero)
- [x] 3.6 Add `actions/upload-artifact` for `apps/evals/reports/<run-id>/` when the suite ran, named after the run id. Verify with `actionlint`

## 4. Dependabot and docs

- [x] 4.1 Add a `github-actions` ecosystem entry to `.github/dependabot.yml` (directory `/`, weekly, one group), with a comment in the file's style. Verify the file parses (`python -c "import yaml; yaml.safe_load(open('.github/dependabot.yml'))"`) and, after merge, that the repo's Insights, Dependency graph, Dependabot page lists the new ecosystem
- [x] 4.2 In `apps/evals/README.md`, add a "In CI" section: when the eval job runs (the path list), what the job summary and artifact hold, that the gate is informative until the first prompt or agent fix, why a single run's critical result can flip, and that forks and Dependabot skip the suite. Verify every path and command in the section matches `ci.yaml`
- [x] 4.3 In `AGENTS.md`, add a short CI entry to the dev environment section (the two jobs, `check` required through a `main` ruleset set in the UI, `evals` informative, the secret's name, Postgres and uv pinned to the dev container's versions with the drift step), and update the "Evals" section's line that the suite is not part of any `task check` to mention the CI job. Verify by reading the diff against `ci.yaml`

## 5. First runs

- [x] 5.1 Open the PR for this change (it touches `ci.yaml`, so the eval job runs). Verify that `check` passes with the integration tests run (the API's and the suite's counts in the log, none skipped for `TEST_DATABASE_URI`), that `evals` ends green with the headline and report in its summary and the artifact attached, and that the headline's numbers are within the baseline's run-to-run range (`docs/evals/v0-baseline-deepseek.md`, section 2). Note the numbers and the run link in the PR description
- [x] 5.2 Check the artifact for the key: download it (`gh run download`) and search it for the key's value in a way that never prints the key (for example, `grep -rqF -- "$KEY"` with `KEY` set in the shell from the local `.env`). Verify no match
- [ ] 5.3 Verify the filter's negative path on GitHub after merge: on the first pull request that changes only files under `docs/`, confirm `evals` ends green with the "no path changed" summary while `check` runs. It cannot be seen before merge: a commit on this change's branch is diffed with the whole pull request, which includes `ci.yaml`, and a branch cut from `main` has no workflow yet (tried on this PR, then reverted). The filter's shell was verified locally against real commits in 3.2
- [ ] 5.4 Maintainer: create a branch ruleset on `main` (Settings, Rules, Rulesets, New branch ruleset: target `main`, "Require status checks to pass" with `check`, no bypass actors). Verify on the PR that `check` shows as Required and `evals` does not

## Workflow follow-up

- After merge, record 5.3's result and that Dependabot's page lists the `github-actions` ecosystem (4.1), then archive the change, sync the `ci-workflow` spec and note in the archive the date the ruleset was turned on.
- The change that first fixes a failure in the prompt or the agent makes the eval gate blocking: it decides what counts as a regression and how flaky cases are handled, and it closes phase 4's "done when" criterion.

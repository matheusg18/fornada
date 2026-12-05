# Design

## Context

See proposal.md (Why) for the motivation and specs/ci-workflow/spec.md for the requirements. The current state that shapes the approach:

- **No workflow exists.** `.github/` holds only `dependabot.yml`, which covers the Dockerfile, the compose images and the dev container features. It does not cover GitHub Actions.
- **Each app checks itself.** `apps/{api,chat,simulator,evals}` each define `task check` (`ruff check`, `ruff format --check`, `pyright`, `pytest`), run from the app's directory. The workspace has one lockfile and one virtualenv at the root (`uv sync`).
- **Integration tests need `TEST_DATABASE_URI`.** The API's and the suite's integration tests skip without it (`test-database` spec). The API's session recreates the app tables in the database's `public` schema and loads `.devcontainer/db/{schema,seed}.sql`. The suite's runs use their own `eval_*` schemas. Both connect with the URI's role and need it to own the database (create tables and schemas).
- **Settings come from the environment and a root `.env`** (`core/config.py`). `DB__URL` and the active provider's API key are required: `Settings()` fails without them. The suite builds the agent from these settings, as the API does.
- **The suite's exit status** (`fornada_evals.suite`): any pytest status other than 0 or 1 (interrupted, usage error, missing `TEST_DATABASE_URI`) is returned as is. Otherwise the reporter runs, writes `reports/<run-id>/{report.md,summary.json}` and returns 1 when the gate fails. The reporter also returns 1 if it crashes, so the exit status alone cannot tell a failed gate from a broken run, but the presence of `summary.json` can.
- **Versions on 2026-12-05:** `actions/checkout` v7.0.1, `astral-sh/setup-uv` v10.4.2, `actions/upload-artifact` v7.0.2. uv is 0.13.9 in the dev container (`.devcontainer/Dockerfile`). Python comes from `.python-version` (3.13). The test database image is `docker.io/postgres:18.6-trixie` (`.devcontainer/compose.yaml`).

## Goals / Non-Goals

**Goals:**

- One workflow file the maintainer can read top to bottom, with two jobs: `check` and `evals`.
- CI runs the same commands a developer runs (`uv run task check`, `uv run task evals`), so CI adds no checks of its own and a red job can be reproduced locally.
- The eval job's summary makes the gate's verdict readable from the PR's checks tab, without downloading anything.

**Non-Goals:**

- Anything that makes the eval gate block a merge (proposal: Deferred).
- Caching the Postgres image, splitting the suite across jobs, or other runtime tuning. A suite run is about 2 minutes and `check` is a few.
- A sticky PR comment with the report. The job summary is enough while the gate is informative.
- Running the Elastic, Langfuse or Collector stack in CI. Telemetry is off in both jobs.

## Decisions

### 1. One workflow, two jobs, plain triggers

`.github/workflows/ci.yaml` triggers on `pull_request` (to `main`), `push` (to `main`) and `workflow_dispatch`. `check` runs on all three. `evals` runs on `pull_request` and `workflow_dispatch` only.

The eval job's path filter cannot live in the workflow's `on.pull_request.paths`, since that would also skip `check`. It needs a job-level condition. GitHub has no native per-job path filter, so a first step of the eval job compares the PR's changed files (`git diff --name-only origin/<base>...HEAD`, with a checkout deep enough for the merge base) against the list below, and the remaining steps run only on a match. For `workflow_dispatch` the filter is bypassed.

Paths that run the suite:

- `apps/api/src/**`: the agent, its prompt (`agents/attendant/prompts/system.md`), its tools and its settings;
- `apps/evals/**`: the suite, its dataset, `gate.toml`;
- `.devcontainer/db/**`: schema and seed;
- `pyproject.toml`, `uv.lock`, `apps/api/pyproject.toml`, `.python-version`: dependencies (a `langchain-deepseek` bump can change the agent);
- `.github/workflows/ci.yaml`: the job itself.

*Alternatives:* a third-party paths action (`dorny/paths-filter`). Rejected because it is one more action to pin and trust for what `git diff` and a short list do. Two workflow files, each with its own `paths`. Rejected because the decision to split later (when the gate blocks, a required check skipped by `paths` stays pending) would then have to be undone. With one file and a job-level filter, the job always reports, so making it required later needs no restructuring.

### 2. `check` loops over `apps/*` in one job

One job, one `uv sync --locked`, then a loop over `apps/*/` that runs `uv run --directory <app> task check` for each app. It runs every app even after one fails, prints a `::group::` per app, and fails at the end, listing the apps that failed.

*Alternative:* a matrix with one job per app. Rejected for now. Each matrix leg would repeat `uv sync` and start its own Postgres for one app's tests. A failure is already named per app by the loop. A new app is picked up by the glob, as the spec requires, without editing a matrix list.

### 3. Postgres as a service container, same image as the dev test database

Both jobs declare `services.postgres` with `docker.io/postgres:18.6-trixie`, a health check (`pg_isready`), and `POSTGRES_USER`/`POSTGRES_PASSWORD`/`POSTGRES_DB` set to a throwaway `fornada_test` triple. The superuser owns the database, so it can create tables and schemas. The jobs get `TEST_DATABASE_URI=postgresql://fornada_test:<pw>@localhost:5432/fornada_test`. The password is a literal in the workflow: the service lives only for the job and publishes only on the runner's loopback.

`.devcontainer/postgres-test/init-test-database.sh` is not reused. It exists to create a non-superuser role next to the server's own superuser, which a disposable CI database does not need.

**Skips count as failures (spec).** The conftests skip only when `TEST_DATABASE_URI` is unset. A step before the checks fails the job when the variable is empty or `pg_isready` cannot reach it, so the reason for a skip cannot arise. Skips for other reasons stay allowed.

**The image tag cannot drift.** Dependabot's `docker-compose` ecosystem bumps the tag in `compose.yaml` but does not read workflow files. A step in `check` compares the workflow's Postgres image with the `postgres-test` image in `compose.yaml` and fails on a mismatch. The PR that bumps the compose tag then shows a red `check`, and the fix is a one-line edit in the same PR.

*Alternative:* run `docker compose up postgres-test` in the job. Rejected because compose interpolates secrets from `.devcontainer/.env`, which CI does not have, and a service container is the documented path.

### 4. Settings for CI come from the job's environment

No `.env` exists in CI. Settings are read from the environment.

- `check`: `TEST_DATABASE_URI` only. Unit tests that need settings build or patch them already. Task 1.1 confirms this by running each app's `task check` from a clean clone with no root `.env`. If a test depends on the dev container's `.env`, that test is fixed so it does not (proposal: Impact).
- `evals`: `LLM__PROVIDER=deepseek`, `LLM__DEEPSEEK__API_KEY` from the repository secret of the same name (the setting's name, so the mapping reads as an identity), `DB__URL` set to `TEST_DATABASE_URI` (required by `Settings`; the suite never uses it for data, per `agent-evals`), `TELEMETRY__ENABLED=false`, `TEST_DATABASE_URI`. The cost prices stay at their defaults, so the metric is the same as the baseline's.

The key is passed as `env:` on the suite's step only, not at job level, so the filter and summary steps never see it. Actions masks secret values in logs. The suite writes no settings into its reports: `results-*.jsonl` holds model names and prompt versions, not keys. Task 3.4 checks the artifact for the key.

### 5. The eval job's exit: gate verdict versus broken run

```
uv run task evals  -->  exit status s, run id R (passed as --run-id)
        |
        v
reports/R/summary.json exists?
   no  --> job fails ("suite broke before reporting", s in log)
   yes --> job succeeds; summary step reads gate.passed, critical, noncritical
```

The step that runs the suite sets `continue-on-error`-like behavior by hand (`set +e`, record `s`), so that a later step always runs. The job's result is decided by `summary.json`, not by `s`. The run id is generated in the workflow (`--run-id ci-<run_id>-<attempt>`), so the later steps know the folder without parsing output.

*Alternative:* `continue-on-error: true` on the job. Rejected because it also hides a broken run, which the spec says must fail.

### 6. The job summary

A step writes to `$GITHUB_STEP_SUMMARY`:

```
## Gate: FAIL (informative) - critical 5/10 - non-critical 82%
_The eval gate does not block merges yet (see apps/evals/README.md)._

<report.md, as the reporter wrote it>
```

The headline is built with `jq` from `summary.json` (`gate.passed`, the critical passed and total counts, the non-critical rate). Nothing new goes into the reporter: the `agent-evals` report stays the single source, and the headline is one line of presentation. `report.md` includes the failed runs' conversations in `<details>` blocks. GitHub caps a step summary at 1 MiB. If a report exceeds it, the step writes the headline and a pointer to the artifact instead.

`actions/upload-artifact` uploads `apps/evals/reports/<run-id>/` on success and on failure (`if: always()` once the suite ran), with the default retention.

### 7. Missing key: skip with a notice

The first step after the filter checks whether the secret is non-empty (`if: secrets...` is not allowed in step conditions, so the secret is mapped to a job-level boolean through an env variable that holds `true`/`false`, never the value). Without it, the job writes "Evals skipped: the model key is not available to this run (pull requests from forks and Dependabot get no Actions secrets)" to the summary and ends successfully. Dependabot secrets are not configured (decided in exploration).

### 8. Actions pinned to exact versions, kept current by Dependabot

Each action is pinned to its full commit SHA with the version tag in a trailing comment (`actions/checkout@<sha> # v7.0.1`). A tag can be moved, and a SHA cannot. Dependabot updates both the SHA and the comment. `.github/dependabot.yml` gains a `github-actions` entry (weekly, grouped, like the others). `setup-uv` pins uv to the dev container's version (`0.13.9`). The Dockerfile's bump PR then shows a mismatch that the same "same as the dev container" rule asks to fix, and task 2.6 adds that comparison to the tag-drift step of decision 3.

*Alternative:* major-version tags (`@v7`). Rejected because the AGENTS.md rule pins images to exact versions so Dependabot can bump them, and the same reasoning applies to actions.

### 9. Required status check through the UI

After `check` has run once on a PR, the maintainer creates a branch ruleset on `main` (Settings, Rules, Rulesets) with "Require status checks to pass" listing `check`, and no bypass actor. The ruleset is not in the repo, so the README records it, and the archive notes the date it was turned on.

## Risks / Trade-offs

- [A test depends on the dev container's root `.env` or on a service other than Postgres] → Task 1.1 runs every `task check` from a clean clone with only `TEST_DATABASE_URI` before the workflow is written. A failing test is fixed, not skipped.
- [The suite's numbers in CI differ from the dev container's: other network path to DeepSeek, peak hours] → The gate is informative, so a slower p95 does not block anything. The baseline notes 9 s as the latency fallback if CI runs hit peak hours. The first CI run is compared with the baseline in the PR description.
- [Run-to-run variance (9% of cases flip) makes the informative numbers look like regressions] → The job summary is not a verdict on the PR. The README states that a single run's critical result can differ from the next. Reading two runs together (`evals:report a b`) stays the way to compare.
- [The secret leaks through a PR that edits the workflow] → `pull_request` from forks gets no secrets. A same-repo branch can read them by design, and only the maintainer pushes branches. `pull_request_target` is not used.
- [A step summary over 1 MiB fails the step] → Decision 6 falls back to the headline plus the artifact.
- [Running the suite on every matching PR spends the budget] → The bill is about US$ 0.03 a run (metric US$ 0.24). Even 100 runs a month stay inside the US$ 20 budget by the metric.

## Migration Plan

1. Merge the workflow through a PR, which is itself the first run of both jobs. It touches `.github/workflows/ci.yaml`, so the eval job runs. Before that the maintainer adds the repository secret `LLM__DEEPSEEK__API_KEY`.
2. The maintainer creates the ruleset requiring `check` (decision 9).
3. Rollback: delete the ruleset, then revert the workflow commit. Nothing else depends on it.

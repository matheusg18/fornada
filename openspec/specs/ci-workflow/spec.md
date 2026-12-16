# ci-workflow Specification

## Purpose

Defines what the repository's continuous integration runs on pull requests and on `main`: the required code checks, the informative golden-suite job, when each runs and what each publishes.

## Requirements

### Requirement: Code checks run on every pull request and on `main`
CI SHALL run each app's full check (lint, format check, type check and every test) for every app in `apps/`, on every pull request to `main` and on every push to `main`. The job SHALL fail when any app's check fails, and SHALL name that app.

#### Scenario: Lint error in one app
- **WHEN** a pull request adds a lint error to `apps/chat`
- **THEN** the checks job fails and its log shows the `apps/chat` check failing

#### Scenario: New app
- **WHEN** a new app is added under `apps/` with a `check` task
- **THEN** the checks job runs that app's check without a change to the workflow

### Requirement: Integration tests run in CI, never skip
The checks job SHALL provide a test-only PostgreSQL through `TEST_DATABASE_URI`, with the same image and tag as the dev environment's test database, so the integration tests run. A run in which an integration test skips because `TEST_DATABASE_URI` is missing SHALL count as a failure.

#### Scenario: Integration tests executed
- **WHEN** the checks job runs on a pull request
- **THEN** the API's and the suite's integration tests run against the service database, and none is reported as skipped for a missing `TEST_DATABASE_URI`

### Requirement: Code checks need no secrets
The checks job SHALL NOT read any repository secret and SHALL NOT call a model provider, so it runs the same for pull requests from forks and from Dependabot.

#### Scenario: Dependabot pull request
- **WHEN** Dependabot opens a pull request that bumps a dependency
- **THEN** the checks job runs in full and passes or fails on the code alone

### Requirement: The golden suite runs when the agent may change
CI SHALL run the golden suite on pull requests to `main` that change the agent's code, its prompt, its tools, the seed data, the suite or the workspace's dependencies, and on manual dispatch. Pull requests that change none of these SHALL NOT run it.

#### Scenario: Prompt change
- **WHEN** a pull request edits the attendant's system prompt
- **THEN** the eval job runs the golden suite

#### Scenario: Documentation only
- **WHEN** a pull request changes only files under `docs/`
- **THEN** the eval job does not run

#### Scenario: Manual run on `main`
- **WHEN** the maintainer dispatches the workflow on `main`
- **THEN** the eval job runs the golden suite on `main`

### Requirement: The eval job publishes its report
The eval job SHALL write the run's Markdown report to the job summary, headed by the gate's verdict, the cases that fail the gate, the critical cases passing at pass^3 out of all critical cases, and the non-critical pass rate. It SHALL upload the run's report folder as a build artifact.

#### Scenario: Reading the result
- **WHEN** the eval job finishes a run that fails the gate
- **THEN** the job summary begins with a line like "Gate: FAIL - regressions: outage-pickup - critical 8/10 - non-critical 86%", followed by the full report, and the run folder is attached to the workflow run

### Requirement: The eval job skips without the model key
When the model provider's key is not available to the run, the eval job SHALL skip the suite, end successfully and say in the job summary that the suite did not run and why.

#### Scenario: Pull request from a fork
- **WHEN** a pull request from a fork changes the prompt
- **THEN** the eval job ends successfully without calling the model, and its summary says the suite was skipped because the model key is unavailable

### Requirement: The model key stays secret
The model key SHALL be read from a repository secret, exposed only to the step that runs the suite, and never written to logs, the job summary or uploaded artifacts.

#### Scenario: Report artifact
- **WHEN** the uploaded report folder is searched for the key's value
- **THEN** it is not found

### Requirement: The eval gate blocks pull requests
The eval job SHALL fail when the gate fails, and when a run ends without a summary. It SHALL end successfully when the gate passes, and when it skips the suite (no relevant path changed, or no model key). The eval job SHALL be a required status check on `main`, next to the code checks.

#### Scenario: Prompt made worse
- **WHEN** a pull request edits the system prompt and a case that is not a known failure fails its first attempt and its retry
- **THEN** the eval job fails, and the pull request cannot merge

#### Scenario: Only known failures fail
- **WHEN** the suite completes and every failed case is a known failure
- **THEN** the eval job succeeds

#### Scenario: Suite breaks
- **WHEN** the suite stops before writing its summary, for example because the test database is unreachable
- **THEN** the job fails

#### Scenario: Documentation only
- **WHEN** a pull request changes only files under `docs/`
- **THEN** the eval job skips the suite and succeeds, so the required check does not block the pull request

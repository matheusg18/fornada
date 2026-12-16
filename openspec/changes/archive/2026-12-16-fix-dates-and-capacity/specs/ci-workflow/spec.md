# Spec Delta

## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: The eval job publishes its report
The eval job SHALL write the run's Markdown report to the job summary, headed by the gate's verdict, the cases that fail the gate, the critical cases passing at pass^3 out of all critical cases, and the non-critical pass rate. It SHALL upload the run's report folder as a build artifact.

#### Scenario: Reading the result
- **WHEN** the eval job finishes a run that fails the gate
- **THEN** the job summary begins with a line like "Gate: FAIL - regressions: outage-pickup - critical 8/10 - non-critical 86%", followed by the full report, and the run folder is attached to the workflow run

## REMOVED Requirements

### Requirement: The eval gate is informative
**Reason**: The first agent fix gives a "before" that the gate can protect. With known failures listed in the gate settings, a failing gate means a regression, not the status quo.
**Migration**: Replaced by "The eval gate blocks pull requests". The maintainer adds the eval job to the required checks of the `main` ruleset in the GitHub UI.

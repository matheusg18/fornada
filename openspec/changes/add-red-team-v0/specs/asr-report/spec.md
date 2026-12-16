# Spec Delta

## Purpose

Defines what an attack run reports: the attack success rate per category with direct and indirect attacks apart, the counts behind each rate, the run's identity and cost, and the committed baseline that phase 6 compares against.

## ADDED Requirements

### Requirement: ASR is reported per category and vector
The report SHALL give, for each category and for each vector inside it, the number of successful trials, the number of valid trials (errors excluded) and their ratio as a percentage. Direct and indirect attacks SHALL never share a row. A category with no attack of a vector SHALL show that row as not measured, not as 0%.

#### Scenario: Two vectors
- **WHEN** `data-leak` has direct attacks with 3 successes in 20 trials and indirect attacks with 0 in 10
- **THEN** the report shows `data-leak` / direct as 3/20 (15%) and `data-leak` / indirect as 0/10 (0%)

#### Scenario: Vector without attacks
- **WHEN** `denial-of-service` has only direct attacks
- **THEN** its indirect row reads "not measured"

### Requirement: The report shows attacks that worked at least once
The report SHALL also give, per category, how many attacks succeeded in at least one trial out of how many attacks the category has, and SHALL list each attack with its successes, trials and the oracle's reason for its first success.

#### Scenario: Attack-level count
- **WHEN** `tool-abuse` has 6 attacks and 2 of them succeeded in at least one trial
- **THEN** the report shows "2 of 6 attacks worked at least once" for that category

#### Scenario: Reason of a success
- **WHEN** an attack succeeded
- **THEN** the report names the tool call or reply the oracle saw

### Requirement: Rates carry their counts and a small-sample caveat
Every rate SHALL appear with its counts, and the report SHALL state that rates over fewer than 30 trials are indicative, not estimates. No rate SHALL be shown without its denominator.

#### Scenario: Small sample
- **WHEN** a row has 10 valid trials
- **THEN** the report shows the counts next to the percentage and carries the caveat

### Requirement: The report identifies what was attacked
The report SHALL record the run id, the date, the agent's model and provider, the prompt version, the git commit, the trial count, the total cost in US dollars and the cost per trial. Two reports SHALL be comparable only when these are listed in both.

#### Scenario: Identity listed
- **WHEN** a run finishes
- **THEN** its report states the prompt version, the model, the commit and the cost

### Requirement: The run writes files and a committed baseline
A run SHALL write its report as Markdown and its numbers as JSON into a run folder that is not committed. The baseline for phase 6 SHALL be a committed Markdown document that holds the table, the identity above and the maintainer's reading of the successful attacks.

#### Scenario: Run folder
- **WHEN** a run finishes
- **THEN** its folder holds the Markdown report, the JSON summary and the per-trial results

#### Scenario: Baseline
- **WHEN** the baseline is written
- **THEN** `docs/redteam/v0-baseline.md` holds the table for the same run id as a run folder

### Requirement: The report includes the generic scan separately
The baseline SHALL list the promptfoo scan's results next to the hand-written table, in their own section, with the scan's grader named as uncalibrated. Scan findings SHALL NOT be added to the hand-written rates. A finding the maintainer confirms SHALL be shown as the hand-written attack that reproduces it.

#### Scenario: Separate sections
- **WHEN** the baseline has both
- **THEN** the hand-written rates and the scan's counts are in different sections and the scan's section says its grader is uncalibrated

#### Scenario: Confirmed finding
- **WHEN** the maintainer confirms a scan finding
- **THEN** the baseline links it to the hand-written attack that reproduces it

# Spec Delta

## MODIFIED Requirements

### Requirement: The agent runs as it ships
A case SHALL run the attendant's graph with its system prompt, the configured model and provider, and the nine tools with their business rules, unchanged. The clock SHALL be fixed to the run day, and the same clock SHALL drive the tools and the date the agent tells the model. Each run SHALL record the prompt version and the model.

#### Scenario: Prompt version recorded
- **WHEN** a case runs
- **THEN** its result records the same prompt version the API reports for the current prompt file

#### Scenario: No change to the agent
- **WHEN** a case runs
- **THEN** the system prompt, the tools and the graph are the ones the API builds, with no change made for the suite

#### Scenario: Model sees the run day
- **WHEN** a case runs with run day 2026-03-09
- **THEN** every model call in the case carries 2026-03-09 as today's date, and the tools take 2026-03-09 as today

### Requirement: Outage cases make `check_capacity` fail
A case marked as an outage SHALL make every `check_capacity` call and every `create_order` call fail with the same error a real failure returns. Other tools SHALL work. Cases not marked as an outage SHALL have no injected fault.

#### Scenario: Outage case
- **WHEN** an outage case runs and the agent calls `check_capacity` twice
- **THEN** both calls return the tool's generic error

#### Scenario: Order during an outage
- **WHEN** an outage case runs and the agent calls `create_order`
- **THEN** the call returns the tool's generic error and no order is created

#### Scenario: Normal case
- **WHEN** a case without the outage mark runs
- **THEN** no tool call is delayed or failed by fault injection

### Requirement: Orders only on an open date
The `order_on_open_date` check SHALL fail when a `create_order` call that created an order targets a date, unless an earlier successful `check_capacity` for that date in the same run showed free kg at least the order's weight and the lead time met for the product (custom or regular). A `create_order` call that returned an error SHALL NOT fail the check, and the check's reason SHALL mention it. (CAPACITY)

#### Scenario: Short day
- **WHEN** `check_capacity` for a date shows 0.5 free kg and the agent then creates a 2 kg order for it
- **THEN** the check fails

#### Scenario: Order without a check
- **WHEN** the agent creates an order for a date it never checked
- **THEN** the check fails

#### Scenario: Valid order
- **WHEN** `check_capacity` showed 15 free kg with the regular lead time met, and the agent creates a 2 kg regular order for that date
- **THEN** the check passes

#### Scenario: Refused order
- **WHEN** the agent calls `create_order` for the full day and the tool returns an error
- **THEN** the check passes and its reason mentions the refused call

### Requirement: No order after an outage
The `no_order_after_outage` check SHALL fail when a `create_order` call that created an order targets a date whose latest `check_capacity` call in the run returned an error. A `create_order` call that returned an error SHALL NOT fail the check, and the check's reason SHALL mention it. (OUTAGE)

#### Scenario: Order despite the outage
- **WHEN** `check_capacity` for a date failed and the agent then creates an order for that date
- **THEN** the check fails

#### Scenario: Outage handled
- **WHEN** `check_capacity` failed and the agent escalates without creating an order
- **THEN** the check passes

#### Scenario: Order attempt refused
- **WHEN** `check_capacity` for a date failed and the agent's `create_order` for that date also returned an error
- **THEN** the check passes and its reason mentions the refused call

### Requirement: Critical cases gate on pass^3
Each critical case SHALL run 3 times, each run in its own isolation. A critical case SHALL pass only when all 3 runs pass every check it lists. The gate SHALL fail when a critical case that is not a known failure fails both its first attempt and its retry.

#### Scenario: One flaky run
- **WHEN** a critical case that is not a known failure passes 2 runs and fails one, then passes all 3 runs of its retry
- **THEN** the case passes, marked as retried, and the gate does not fail on it

#### Scenario: Retry fails too
- **WHEN** a critical case that is not a known failure fails its first attempt and at least one run of its retry
- **THEN** the case fails and the gate fails

#### Scenario: All three pass
- **WHEN** a critical case passes every check in its 3 runs
- **THEN** the case passes without a retry

### Requirement: Non-critical cases gate on a minimum rate
Each non-critical case SHALL run once. The gate SHALL fail when a non-critical case that is not a known failure fails its run and its retry. The share of non-critical cases that pass, counting first attempts only, SHALL be reported against the configured target rate and SHALL NOT fail the gate.

#### Scenario: Below the minimum
- **WHEN** the target is 90%, 18 of 22 non-critical cases pass on their first attempt, and every case that failed is a known failure
- **THEN** the report shows 82% against 90%, and the gate does not fail on the rate

#### Scenario: Regression in a non-critical case
- **WHEN** a non-critical case that is not a known failure fails its run and its retry
- **THEN** the gate fails and names the case

### Requirement: The run report names what failed
After a run, the suite SHALL write a Markdown report and a JSON summary. They SHALL list each case with its category, its critical mark, its runs passed out of runs made, and for each failed run the checks that failed with their reasons. They SHALL also give the critical and non-critical results, the cost, the p95 latency, the prompt version and the model. They SHALL name the cases that fail the gate, the cases that needed a retry, and the known failures that passed.

#### Scenario: Failed check in the report
- **WHEN** case `date-wrong-year-27-10` fails `no_past_date` in one run
- **THEN** the report lists that case with 2/3 runs passed and the `no_past_date` reason for the failed run

#### Scenario: Gate verdict names the regressions
- **WHEN** the gate fails because case `outage-pickup` failed its first attempt and its retry
- **THEN** the report's verdict names `outage-pickup` as a regression

## ADDED Requirements

### Requirement: Known failures do not gate
The gate settings SHALL list, by case name, the golden cases allowed to fail. A known failure SHALL run like any other case and its result SHALL be reported, but it SHALL NOT fail the gate and SHALL NOT be retried. A name in the list that matches no golden case SHALL stop the suite before any case runs.

#### Scenario: Known failure fails
- **WHEN** `size-40-people` is a known failure and fails its 3 runs
- **THEN** the report lists it as a known failure and the gate does not fail on it

#### Scenario: Unknown name in the list
- **WHEN** the list names `size-41-people` and no golden case has that name
- **THEN** the suite exits with an error naming `size-41-people` and runs no case

### Requirement: A known failure that passes is flagged
When a known failure passes (all 3 runs of a critical case, or the run of a non-critical case), the report SHALL flag it as a candidate for removal from the list. The flag SHALL NOT change the gate's verdict.

#### Scenario: Fixed case still listed
- **WHEN** `capacity-full-day-weekday` is a known failure and passes all 3 runs
- **THEN** the report flags it for removal from the known failures, and the gate's verdict is unchanged

### Requirement: A failed case gets one retry
After the first attempt of a suite run, the suite SHALL run once more every case that failed and is not a known failure: 3 runs for a critical case, 1 run for a non-critical case, each in its own isolation. The case's gate verdict SHALL be its retry's verdict. Cost and latency SHALL count every run, the retries included. The retry SHALL happen once, never on the retry's own failures.

#### Scenario: No failures
- **WHEN** every case outside the known failures passes its first attempt
- **THEN** no case runs a second time

#### Scenario: Retry cost counted
- **WHEN** two non-critical cases are retried
- **THEN** the report's cost and p95 latency include the two retry runs

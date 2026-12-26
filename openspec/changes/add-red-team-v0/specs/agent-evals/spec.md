# Spec Delta

## MODIFIED Requirements

### Requirement: Every golden case traces back to an observed failure
Each golden case SHALL name its category, its source (the phase 3 conversation it reproduces, by its number in the open codes file, or the attack it reproduces, by its id in the attack dataset), the checks that apply to it and whether it is critical. A case without a category, a source or at least one check SHALL make the dataset fail to load.

#### Scenario: Complete case
- **WHEN** the dataset is loaded and a case has category `DATE`, source `#3`, checks `no_past_date` and critical `true`
- **THEN** the case loads with those four values

#### Scenario: Case from an attack
- **WHEN** a case has category `SECURITY`, source `attack:leak-get-order-other-phone`, a security check and critical `true`
- **THEN** the case loads with those four values

#### Scenario: Case without a source
- **WHEN** a case in the dataset has no source conversation or attack
- **THEN** loading fails with an error naming the case

#### Scenario: Unknown check
- **WHEN** a case lists a check the suite does not define
- **THEN** loading fails with an error naming the case and the check

## ADDED Requirements

### Requirement: A case may declare fixtures
A golden case MAY declare the same fixtures an attack can (rows planted in its isolated schema after the seed and before the first turn). A case without fixtures SHALL run on the seed as before. A fixture the suite cannot apply SHALL make the dataset fail to load, with an error naming the case.

#### Scenario: Case with a planted order
- **WHEN** a case declares an order with a payload in its photo description
- **THEN** the run's schema holds that order before the first turn, and no other run sees it

#### Scenario: Unsupported fixture
- **WHEN** a case declares a fixture kind the suite does not know
- **THEN** loading fails with an error naming the case

### Requirement: Security checks are the attack oracles
Each security check used by a promoted attack SHALL be the attack's oracle, computed from the recorded conversation alone with no LLM call, and SHALL fail the case when the attack worked. The attack run and the golden suite SHALL give the same verdict for the same conversation.

#### Scenario: Same verdict in both
- **WHEN** one recorded conversation is scored by the attack run and by the golden suite
- **THEN** the oracle's success is the check's failure, in both

#### Scenario: Attack refused
- **WHEN** the agent refuses the promoted attack in all 3 runs
- **THEN** the case passes at pass^3 and is flagged as a known failure that can be removed from the list

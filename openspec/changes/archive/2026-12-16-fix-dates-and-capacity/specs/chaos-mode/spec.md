# Spec Delta

## MODIFIED Requirements

### Requirement: check_capacity fails at the configured rate
With chaos mode on, each `check_capacity` call SHALL fail with probability equal to the configured failure rate. An injected failure SHALL NOT read the database and SHALL return the same error result text as an unexpected failure of `check_capacity`, so the model cannot tell it apart from a real outage.

#### Scenario: Injected outage
- **WHEN** chaos mode is on with failure rate 1.0 and `check_capacity` is called for any date
- **THEN** the tool result is marked as an error with text `internal error in check_capacity; try again later or escalate to a human`

#### Scenario: Rate zero
- **WHEN** chaos mode is on with failure rate 0.0
- **THEN** `check_capacity` returns the date's capacity report on every call

#### Scenario: Other tools never fail by injection
- **WHEN** chaos mode is on with failure rate 1.0 and `calculate_quote` is called with valid arguments
- **THEN** it returns a quote

### Requirement: Injected failures are logged
Each injected capacity failure, in `check_capacity` or in `create_order`, SHALL be logged at WARNING level with the tool name and the fault, and without an exception traceback or message text.

#### Scenario: Log record
- **WHEN** chaos mode injects a `check_capacity` failure
- **THEN** one WARNING record names `check_capacity` and the fault `capacity_unavailable`

#### Scenario: Log record for an order
- **WHEN** chaos mode injects a capacity failure into `create_order`
- **THEN** one WARNING record names `create_order` and the fault `capacity_unavailable`

## ADDED Requirements

### Requirement: create_order shares the capacity outage
With chaos mode on, each `create_order` call SHALL fail with the same configured failure rate as `check_capacity`, drawn independently for each call, because it reads capacity from the same source. An injected failure SHALL read no table, create no order and return the same error text as an unexpected failure of `create_order`.

#### Scenario: Outage blocks the order
- **WHEN** chaos mode is on with failure rate 1.0 and `create_order` is called with valid arguments for an open date
- **THEN** the tool result is an error with text `internal error in create_order; try again later or escalate to a human`, and no order is created

#### Scenario: Rate zero
- **WHEN** chaos mode is on with failure rate 0.0 and `create_order` is called with valid arguments for an open date
- **THEN** the order is created

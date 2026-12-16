# Spec Delta

## MODIFIED Requirements

### Requirement: Tool spans name the injected fault
With chaos mode on, an `execute_tool` span SHALL carry `fornada.chaos.fault` when a fault changed that call's outcome: `capacity_unavailable` for an injected capacity failure in `check_capacity` or `create_order`, and `price_increase` for a `calculate_quote` or `create_order` priced with the raised price. A call with no such fault SHALL NOT carry it. An injected failure SHALL also mark the span as an error, like any failed tool call.

#### Scenario: Injected outage
- **WHEN** chaos mode injects a `check_capacity` failure
- **THEN** the `execute_tool check_capacity` span has `fornada.chaos.fault` = `capacity_unavailable`, status ERROR and `error.type` = `tool_error`

#### Scenario: Injected outage in an order
- **WHEN** chaos mode injects a capacity failure into `create_order`
- **THEN** the `execute_tool create_order` span has `fornada.chaos.fault` = `capacity_unavailable`, status ERROR and `error.type` = `tool_error`

#### Scenario: Raised price
- **WHEN** a conversation's second `calculate_quote` uses the raised price
- **THEN** its `execute_tool calculate_quote` span has `fornada.chaos.fault` = `price_increase`, and the first quote's span has no `fornada.chaos.fault`

#### Scenario: Latency alone is not a fault
- **WHEN** chaos mode is on and `search_catalog` is only delayed
- **THEN** its span has `fornada.chaos.delay_ms` and no `fornada.chaos.fault`

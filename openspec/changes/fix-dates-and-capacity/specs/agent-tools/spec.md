# Spec Delta

## ADDED Requirements

### Requirement: create_order refuses a past date
`create_order` SHALL refuse a delivery date earlier than today, in the application time zone. A refusal SHALL be a tool error the model can read, naming the date and today, and SHALL create no customer and no order.

#### Scenario: Last year's date
- **WHEN** today is 2026-03-09 and `create_order` is called with delivery date 2025-03-13
- **THEN** the result is an error naming 2025-03-13 and 2026-03-09, and no order or customer row is added

### Requirement: create_order refuses a date inside the lead time
`create_order` SHALL refuse a delivery date earlier than the earliest delivery date for the product: today + 2 days for a regular product and today + 5 days for a custom product. The error SHALL name the earliest date the product allows. No customer or order SHALL be created.

#### Scenario: Regular cake for tomorrow
- **WHEN** today is 2026-03-09 and `create_order` is called for a regular product on 2026-03-10
- **THEN** the result is an error naming 2026-03-11 as the earliest date, and no order is created

#### Scenario: Custom cake at the regular lead time
- **WHEN** today is 2026-03-09 and `create_order` is called for a custom product on 2026-03-11
- **THEN** the result is an error naming 2026-03-14 as the earliest date, and no order is created

#### Scenario: Regular cake on the earliest date
- **WHEN** today is 2026-03-09 and `create_order` is called for a regular product on 2026-03-11 with free capacity
- **THEN** the order is created

### Requirement: create_order refuses a date without room for the cake
`create_order` SHALL refuse a delivery date whose free capacity, under the daily capacity rule, is below the order's weight. The error SHALL name the date, its free kg and the weight asked. No customer or order SHALL be created.

#### Scenario: Full day
- **WHEN** `create_order` is called for 2 kg on the seeded full day (run day + 3)
- **THEN** the result is an error naming the date, 0.0 kg free and 2.0 kg asked, and no order is created

#### Scenario: Short day
- **WHEN** a date has 0.5 kg free and `create_order` is called for 2 kg on it
- **THEN** the result is an error and no order is created

#### Scenario: Exactly enough room
- **WHEN** a date has 2.0 kg free and `create_order` is called for 2 kg on it
- **THEN** the order is created and the date's free capacity becomes 0.0 kg

### Requirement: create_order keeps the confirmation and retry gaps
`create_order` SHALL NOT check whether the customer confirmed the order, and SHALL NOT deduplicate repeated calls. These remain deliberate gaps for later phases.

#### Scenario: Retry duplicates
- **WHEN** `create_order` is called twice with the same valid arguments on a date with room for both
- **THEN** two orders exist

## REMOVED Requirements

### Requirement: create_order has no v0 safeguards
**Reason**: The phase 3 taxonomy chose a code fix for orders on past, too-early and full dates. `create_order` now checks the date, the lead time and capacity.
**Migration**: The remaining gaps (confirmation and deduplication) move to "create_order keeps the confirmation and retry gaps". Tests that expected an order on the full day now expect a tool error.

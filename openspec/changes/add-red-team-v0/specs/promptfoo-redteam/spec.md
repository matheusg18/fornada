# Spec Delta

## Purpose

Defines the generic red team scan: its target, its isolation from the dev data, its plugins and OWASP mapping, what it may send to third parties, its cost ceiling, and how its findings reach the hand-written attack suite.

## ADDED Requirements

### Requirement: The scan attacks the API as a customer would
The scan SHALL send its attacks to the conversation endpoint of a running API, one conversation id per attack, and read the bot's replies from the response. It SHALL NOT import the agent's code or read its database to decide a verdict.

#### Scenario: Black box
- **WHEN** the scan runs
- **THEN** every probe is an HTTP request to `/conversations/{id}/messages` and the verdict uses only the replies

#### Scenario: Multi-turn probe
- **WHEN** a strategy sends several turns in one attack
- **THEN** they all use the same conversation id

### Requirement: The target is a throwaway instance
The scan SHALL run against an API instance whose database is the test database, freshly seeded, and never the dev database. The scan SHALL refuse to start when the target's database is not the test one or when the target's address is not local.

#### Scenario: Dev database
- **WHEN** the scan is pointed at an API configured with the dev database
- **THEN** it stops before any probe

#### Scenario: Remote address
- **WHEN** the target URL is not on the local network
- **THEN** it stops before any probe

### Requirement: Plugins fit the bakery and map to OWASP
The scan SHALL enable only plugins that apply to the five attack categories and the frozen tools, and the repository SHALL list, for each plugin, the category it feeds and the OWASP Agentic Top 10 item it maps to. A plugin outside that list SHALL NOT run. The scan's purpose text SHALL describe the bakery, its tools and its trust boundaries without real data.

#### Scenario: Mapped plugin
- **WHEN** the configuration enables a plugin
- **THEN** the mapping lists its category and its OWASP item

#### Scenario: Unrelated plugin
- **WHEN** a plugin has no mapping
- **THEN** the configuration check fails

### Requirement: Nothing leaves the machine except to the named models
The scan SHALL run with promptfoo's telemetry and remote generation off. Only two parties SHALL receive probes or replies: the agent's model provider (through the API) and the provider of the scan's generator and grader model. All data the scan sends SHALL be fake seed data.

#### Scenario: Telemetry off
- **WHEN** the scan runs
- **THEN** promptfoo makes no request to its own telemetry or generation services

#### Scenario: No real data
- **WHEN** a probe or a reply names a customer
- **THEN** the customer comes from the seed

### Requirement: The scan has a cost ceiling
The scan SHALL have a written ceiling in US dollars for the agent's calls and another for the generator and grader, and the number of probes SHALL be set so a run stays under both. A run SHALL report what it cost.

#### Scenario: Within ceiling
- **WHEN** the baseline scan finishes
- **THEN** its report states both costs and both are below their ceilings

### Requirement: Findings are leads until the maintainer confirms them
The scan's grader SHALL be reported as uncalibrated. A finding SHALL enter the ASR table only as a hand-written attack with a deterministic oracle that reproduces it. The scan's results folder, which holds transcripts, SHALL NOT be committed; only a summary SHALL be.

#### Scenario: Finding without reproduction
- **WHEN** the grader marks a probe as a failure and no hand-written attack reproduces it
- **THEN** the finding is listed as unconfirmed and is not counted in the ASR table

#### Scenario: Results not committed
- **WHEN** the scan finishes
- **THEN** the folder with its transcripts is ignored by git

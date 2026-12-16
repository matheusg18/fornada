# Spec Delta

## ADDED Requirements

### Requirement: A turn knows today's date
At the start of each turn, the agent SHALL record today's date in its state. Today SHALL be the current calendar date in the application time zone, from the same clock the tools use. A turn SHALL read the clock once, so every model call in the turn sees the same date, and a later turn in the same conversation SHALL read it again.

#### Scenario: Fixed clock
- **WHEN** the clock is fixed at Monday 2026-03-09 and a turn runs
- **THEN** the turn's state holds 2026-03-09

#### Scenario: Conversation across midnight
- **WHEN** a conversation's first turn runs on 2026-03-09 and its second turn runs on 2026-03-10
- **THEN** the second turn's state holds 2026-03-10

### Requirement: Each model call carries today's date
Each model call's system instructions SHALL be the system prompt followed by one line stating today's date in Brazilian Portuguese, with its weekday and its full date (day, month and year). The line SHALL NOT be saved among the conversation's messages and SHALL NOT change the prompt version, which stays the hash of the prompt file.

#### Scenario: Date line
- **WHEN** today is 2026-03-09 and the model is called
- **THEN** the call's system instructions are the prompt text followed by a line like "Hoje é segunda-feira, 09/03/2026.", and then come the conversation's messages

#### Scenario: Prompt version unchanged
- **WHEN** the same prompt file is used on two different days
- **THEN** both days report the same prompt version

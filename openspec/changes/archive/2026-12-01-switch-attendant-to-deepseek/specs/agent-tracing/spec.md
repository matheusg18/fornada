## MODIFIED Requirements

### Requirement: Chat spans name the provider and model
Each `chat` span SHALL carry `gen_ai.provider.name` (`deepseek`, `anthropic` or `openai`) and `gen_ai.request.model` (the model the agent is configured with), plus `gen_ai.response.model` and `gen_ai.response.id` when the provider returns them. The `invoke_agent` span SHALL NOT carry provider or model attributes; its `chat` children do.

#### Scenario: DeepSeek by default
- **WHEN** the agent runs with `LLM__PROVIDER` not set and model `deepseek-flash`
- **THEN** each `chat` span is named `chat deepseek-flash` and carries `gen_ai.provider.name` = `deepseek` and `gen_ai.request.model` = `deepseek-flash`

#### Scenario: Anthropic by default
- **WHEN** the agent runs with `LLM__PROVIDER=anthropic` and model `claude-haiku-4-5`
- **THEN** each `chat` span is named `chat claude-haiku-4-5` and carries `gen_ai.provider.name` = `anthropic` and `gen_ai.request.model` = `claude-haiku-4-5`

#### Scenario: OpenAI
- **WHEN** the agent runs with `LLM__PROVIDER=openai` and model `gpt-5-mini`
- **THEN** each `chat` span is named `chat gpt-5-mini` and carries `gen_ai.provider.name` = `openai`

#### Scenario: No model on the turn span
- **WHEN** a turn ends
- **THEN** its `invoke_agent` span has no `gen_ai.provider.name` and no `gen_ai.request.model`

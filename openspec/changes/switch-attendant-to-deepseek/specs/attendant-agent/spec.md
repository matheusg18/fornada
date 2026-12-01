## MODIFIED Requirements

### Requirement: The chat model follows the LLM settings
The agent SHALL use the provider selected by `LLM__PROVIDER`, with that provider's model name and API key from the settings. With the `deepseek` provider, each model call SHALL ask DeepSeek for non-thinking mode.

#### Scenario: DeepSeek by default
- **WHEN** `LLM__PROVIDER` is not set and `LLM__DEEPSEEK__MODEL` is not set
- **THEN** the agent calls the DeepSeek model `deepseek-flash`

#### Scenario: DeepSeek without thinking
- **WHEN** the active provider is `deepseek`
- **THEN** each model call asks DeepSeek for non-thinking mode

#### Scenario: Anthropic by default
- **WHEN** `LLM__PROVIDER=anthropic` and `LLM__ANTHROPIC__MODEL` is not set
- **THEN** the agent calls the Anthropic model `claude-haiku-4-5`

#### Scenario: OpenAI
- **WHEN** `LLM__PROVIDER=openai` and `LLM__OPENAI__MODEL=gpt-5-mini`
- **THEN** the agent calls the OpenAI model `gpt-5-mini`

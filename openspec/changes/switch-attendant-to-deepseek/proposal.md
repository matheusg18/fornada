# Proposal

## Why

The monthly token budget is about US$ 20, and the attendant's model is the largest line in it. `claude-haiku-4-5` costs US$ 1.00 / 5.00 per million input/output tokens; DeepSeek's Flash model (`deepseek-flash`, served by DeepSeek-V4.1-Flash) costs US$ 0.30 / 1.20 at peak and half that off-peak. That is about 4x cheaper per token. Phases 5 and 6 run many conversations (red team, classifier comparisons, online judge sampling), so switching now buys room for them.

Phase: this change sits between phase 4 (evals and CI gate, done) and phase 5 (red team). It changes the model under test, so it also re-records the `v0` baseline on the new model: every later before/after number must compare the same model.

Scope: the change stays within the frozen scope. It adds no tool and no feature. It adds a third model provider and makes it the default. The nine tools, the system prompt and the graph do not change.

## What Changes

- A third LLM provider, `deepseek`, selectable with `LLM__PROVIDER=deepseek`, with its own `LLM__DEEPSEEK__API_KEY`, `LLM__DEEPSEEK__MODEL` (default `deepseek-flash`) and token prices (default: the published peak prices, US$ 0.30 / 1.20 per million tokens).
- **BREAKING**: the default provider changes from `anthropic` to `deepseek`. A deployment that relies on the default and only has `LLM__ANTHROPIC__API_KEY` must set `LLM__PROVIDER=anthropic` or add a DeepSeek key. Anthropic and OpenAI stay available.
- DeepSeek runs in non-thinking mode, the closest match to a Haiku-class model and the cheapest. Thinking mode is not offered in this change (see design.md, decision 3).
- `chat` spans and metrics carry `gen_ai.provider.name` = `deepseek` for this provider (the GenAI semconv's well-known value).
- The golden suite is run twice on the unchanged `v0` prompt with DeepSeek. The result is recorded as the `v0` baseline on DeepSeek, next to the Haiku baseline, and the maintainer re-sets the thresholds in `apps/evals/gate.toml` from it.
- The persona simulator does not change: it keeps its own provider settings (`SIMULATOR__*`).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `app-config`: `LLM__PROVIDER` accepts `deepseek` and defaults to it; the `deepseek` provider has its own key, model and prices.
- `attendant-agent`: the default chat model is DeepSeek's `deepseek-flash` in non-thinking mode; the other providers stay selectable.
- `agent-tracing`: `chat` spans name `deepseek` as the provider when it is active, and the default scenario names the new default model.

## Impact

- **Code**: `apps/api/src/fornada_api/core/config.py` (new `DeepSeekSettings`, provider literal, default), `agents/attendant/model.py` (build `ChatDeepSeek`), API unit tests for config, model, tracing and metrics.
- **Dependencies**: `langchain-deepseek` added to `fornada-api` (it builds on `langchain-openai`, already a dependency).
- **Configuration**: `.env.example` gets the `LLM__DEEPSEEK__*` block and the new default provider. The maintainer's `.env` needs `LLM__DEEPSEEK__API_KEY`.
- **Evals**: no code change. A new baseline document under `docs/evals/` and new thresholds in `apps/evals/gate.toml`.
- **Telemetry**: Langfuse computes cost only for models it has a price for; `deepseek-flash` may show tokens without cost until a model definition is added in Langfuse. The app's own `fornada.gen_ai.cost` metric is unaffected.
- **Data**: customer messages now go to DeepSeek instead of Anthropic. This belongs in the phase 7 LGPD map (a third party outside our infrastructure processes conversation content).
- **Docs**: `AGENTS.md` mentions of the default model and the cost section.

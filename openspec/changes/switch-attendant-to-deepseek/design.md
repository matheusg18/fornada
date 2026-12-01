# Design

## Context

The attendant's model comes from `LlmSettings` (`core/config.py`): a `provider` literal (`anthropic` | `openai`, default `anthropic`), one `ProviderSettings` subclass per provider with key, model and per-million-token prices, and a validator that requires the active provider's key. `agents/attendant/model.py` turns the active settings into a LangChain chat model. Everything downstream is provider-agnostic:

- `nodes.make_call_model` reads `gen_ai.provider.name` and `gen_ai.request.model` from `model._get_ls_params()` (`ls_provider`, `ls_model_name`), and the response model, id and finish reason from `response_metadata` (`model_name`, `id`, `finish_reason`).
- Cost is `input_tokens × input price + output_tokens × output price` from `usage_metadata`, with the active provider's prices (`metrics.TokenPrices`).
- The golden suite (`apps/evals`) builds the graph from `get_settings()`, so it evaluates whatever provider the root `.env` selects.

Facts checked for this design (2026-12-01):

- DeepSeek's API docs: the Flash model id is `deepseek-flash`, served today by DeepSeek-V4.1-Flash-1017; the legacy id `deepseek-v4-flash` is still accepted and served by the same model. Prices per million tokens: input cache miss US$ 0.30 peak / 0.15 off-peak, cache hit 0.006 / 0.003, output 1.20 / 0.60. Peak hours are 01:00–04:00 and 06:00–10:00 UTC on weekdays. Thinking mode is on by default; `{"thinking": {"type": "disabled"}}` in the request body turns it off. Tool calls work in both modes. The API is OpenAI-compatible at `https://api.deepseek.com`.
- `langchain-deepseek` 1.2.1 (latest on PyPI): `ChatDeepSeek` extends `langchain-openai`'s base class. `_get_ls_params()` returns `ls_provider = "deepseek"` and the configured model name. It copies DeepSeek's `prompt_cache_hit_tokens` into `usage_metadata.input_token_details.cache_read`. It reads `reasoning_content` from responses but does not send it back in later requests.

## Goals / Non-Goals

**Goals:**
- DeepSeek is a first-class provider behind the same settings shape as the other two, and the default.
- Traces, metrics and eval reports identify it with no change to the telemetry code.
- A `v0` baseline on DeepSeek exists before any later change is measured.

**Non-Goals:**
- Thinking mode (decision 3).
- Pricing cache hits or off-peak hours separately in the cost metric (decision 5).
- Changing the persona simulator's or the eval judge's provider.
- Changing the system prompt to suit DeepSeek. The `v0` prompt is re-measured as is; any fix follows the usual rule (a failing case first).

## Decisions

### 1. A third provider, not a replacement

Add `"deepseek"` to the `LlmProvider` literal, a `DeepSeekSettings(ProviderSettings)` with `model = "deepseek-flash"` and its prices, and a `deepseek` field on `LlmSettings`; change the default provider to `deepseek`. Anthropic and OpenAI stay.

*Alternative:* replace the `anthropic` provider. Rejected: the Haiku baseline must stay reproducible (`LLM__PROVIDER=anthropic`), and phase 6 may compare models again.

The existing validator already names `LLM__DEEPSEEK__API_KEY` when it is missing, since it builds the name from the provider. `prices_match_model` works unchanged.

### 2. `ChatDeepSeek` from `langchain-deepseek`, not `ChatOpenAI` with a base URL

`build_chat_model` builds `ChatDeepSeek(model=…, api_key=…, extra_body=…)`.

*Alternative:* `ChatOpenAI(base_url="https://api.deepseek.com", …)`, with no new dependency. Rejected because:
- `ChatOpenAI` reports `ls_provider = "openai"`, so every span and metric would say `gen_ai.provider.name = openai` for a DeepSeek call, and the cost series would mix with real OpenAI calls. `ChatDeepSeek` reports `deepseek`, the semconv's well-known value.
- `ChatOpenAI` does not read DeepSeek's top-level cache fields; `ChatDeepSeek` does, which decision 5 may need later.

The package depends only on `langchain-core` and `langchain-openai`, both already in the lockfile. Install with `uv add --package fornada-api langchain-deepseek`.

### 3. Non-thinking mode, fixed in code

Every DeepSeek call sends `extra_body={"thinking": {"type": "disabled"}}`. There is no setting for it.

- The maintainer chose non-thinking: it is the Haiku-class match, and the cheapest and fastest.
- A setting to turn thinking on was considered and dropped. With thinking on and tool calls, DeepSeek expects the assistant's `reasoning_content` to be sent back on later turns. `ChatDeepSeek` 1.2.1 does not send it, and the checkpointed history would need it, so the mode would likely fail on the second tool round. A setting that is known to break should not ship. If thinking is wanted later, it is its own change, with a test of a multi-round tool conversation.

### 4. Default prices are the peak prices

`input_usd_per_mtok = 0.30`, `output_usd_per_mtok = 1.20`, with the source and date in a comment, as for the other providers.

*Alternative:* the off-peak prices. Peak hours fall around 22:00–01:00 and 03:00–07:00 in Brasília time on weekdays, so most real traffic would be off-peak. The peak price is still the safe default: the cost metric is an upper bound and never under-reports against the US$ 20 budget. Both price variables can be overridden.

### 5. Cache hits are priced as input, for now

DeepSeek caches prompt prefixes automatically. In a multi-turn conversation the system prompt, the tool definitions and earlier turns are a repeated prefix, so many input tokens are cache hits, billed at about 2% of the miss price. The cost metric keeps pricing every input token at the input price (the `app-metrics` requirement is unchanged), so for DeepSeek it over-states cost.

Why not fix it here: it changes the `app-metrics` cost requirement and the eval cost calculation for every provider, and the Haiku baseline did not price caching either, so leaving it out keeps the two baselines comparable. The baseline task measures the gap once (decision 6); if it is large, a follow-up change adds a cache-read price.

### 6. Re-baselining

Same procedure as `docs/evals/v0-baseline.md`: the golden suite twice on the same commit, with the `v0` prompt, `LLM__PROVIDER=deepseek` and the provider's default temperature (as the Haiku baseline did, eval-harness decision 9). The result goes in a new `docs/evals/v0-baseline-deepseek.md` with the same sections, plus a side-by-side table against Haiku (critical pass^3, non-critical rate, cost per conversation, p95 latency, per-category rates) and the cache-hit share from DeepSeek's usage console for the run's time window (decision 5).

The thresholds in `apps/evals/gate.toml` are the maintainer's decision (phase 4 core work). The tasks leave that step to them, with the new numbers in hand.

## Risks / Trade-offs

- [Customer messages go to a provider hosted outside Brazil, with different data-use terms] → Record it in the phase 7 LGPD map. Seed and simulated data are fake, so nothing real is sent today.
- [`deepseek-flash` is an alias; DeepSeek can move it to a new snapshot] → DeepSeek returns the alias, not the snapshot, as the response model (`gen_ai.response.model` = `deepseek-flash`, seen in task 4.1), so traces cannot tell snapshots apart. The baseline document records the snapshot DeepSeek's docs name on the run date. A baseline comparison across snapshots is flagged, not trusted.
- [Tool-calling quality differs from Haiku (wrong tool args, skipped tools)] → That is what the re-baseline measures. Nothing is fixed before a failing case exists.
- [Langfuse has no price for `deepseek-flash`, so its cost column may be empty] → The app's own `fornada.gen_ai.cost` metric and the eval report do not depend on Langfuse. A Langfuse model definition can be added in its UI; it is not repo state.
- [Removing the default `anthropic` breaks a `.env` that sets only the Anthropic key] → The startup error names `LLM__DEEPSEEK__API_KEY`; `.env.example` and AGENTS.md document both ways out.
- [Peak-price default and cache-blind cost over-state DeepSeek cost] → Accepted: it is conservative against the budget. Measured once in the baseline.

## Migration Plan

1. Add `LLM__DEEPSEEK__API_KEY` to the root `.env`, and remove `LLM__PROVIDER=anthropic` from it (or set it to `deepseek`).
2. Rollback: `LLM__PROVIDER=anthropic` restores Haiku with no code change.

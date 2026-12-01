# Tasks

## 1. Dependency

- [x] 1.1 Run `uv add --package fornada-api langchain-deepseek` from the repo root, and verify that `uv.lock` resolves it (1.2.1 or later) and `uv run --package fornada-api python -c "import langchain_deepseek"` succeeds

## 2. Settings

- [x] 2.1 In `apps/api/src/fornada_api/core/config.py`, add `deepseek` to `LlmProvider` and make it the default; add `DeepSeekSettings` (model `deepseek-flash`, prices 0.30 / 1.20 with the DeepSeek pricing page as the dated source comment) and a `deepseek` field on `LlmSettings`; update the module docstring's example. Verify with `uv run task typecheck` in `apps/api`
- [x] 2.2 Update `apps/api/tests/unit/core/test_config.py` for the `app-config` delta: the `with_key` fixture sets a DeepSeek key; default provider is `deepseek`; switch to Anthropic; missing default key names `LLM__DEEPSEEK__API_KEY`; inactive keys optional; DeepSeek model and peak price defaults. Verify with `uv run task test:unit -- tests/unit/core/test_config.py`
- [x] 2.3 Update `apps/api/tests/integration/conftest.py` only if it needs the new default (it pins `LLM__PROVIDER=anthropic` today, so it should not), and verify with `uv run task test:integration`
- [x] 2.4 In `.env.example`, add the `LLM__DEEPSEEK__*` block (key, model, commented price overrides with the peak/off-peak note), set `LLM__PROVIDER=deepseek`, and mark the Anthropic key optional. Verify every new setting in `config.py` appears in the template

## 3. Chat model

- [x] 3.1 In `apps/api/src/fornada_api/agents/attendant/model.py`, build `ChatDeepSeek` for the `deepseek` provider with the configured model and key and `extra_body={"thinking": {"type": "disabled"}}`; update the comment in `nodes.py` that names `ChatAnthropic` and `ChatOpenAI` as the classes whose `ls_provider` matches semconv. Verify with `uv run task typecheck`
- [x] 3.2 In `apps/api/tests/unit/agents/test_model.py`, test that the default is a `ChatDeepSeek` on `deepseek-flash` that asks for non-thinking mode, that `_get_ls_params()` gives `ls_provider == "deepseek"`, and that the Anthropic test now sets `provider="anthropic"`. Verify with `uv run task test:unit -- tests/unit/agents/test_model.py`
- [x] 3.3 Add a tracing unit test (next to the existing provider tests in `tests/unit/agents/test_agent_tracing.py` or `fakes.py`) that a `chat` span from a model reporting `ls_provider = "deepseek"` carries `gen_ai.provider.name = deepseek` and is named `chat deepseek-flash`. Verify with `uv run task test:unit`
- [x] 3.4 Run `uv run task check` in `apps/api` and verify it passes with no new `noqa` or `pyright: ignore`

## 4. Live check

- [x] 4.1 With `LLM__DEEPSEEK__API_KEY` in the root `.env` and `TELEMETRY__ENABLED=true`, start the API (`uv run task dev`) and play one conversation that calls at least two tools in a row (for example a quote: `check_capacity` then `calculate_quote`). Verify the reply is in Portuguese, the tool calls succeed, the startup log names `llm_provider=deepseek` with no price WARNING, and the Langfuse trace shows `chat deepseek-flash` spans with `gen_ai.provider.name = deepseek`, token usage and `gen_ai.response.model` (DeepSeek returns the alias `deepseek-flash`, not a snapshot; see design.md, Risks)
- [x] 4.2 In the same run, verify in Kibana (Fornada metrics dashboard, Model control) that `fornada.gen_ai.cost` has a `deepseek-flash` series and that the Collector log shows no metric rejections

## 5. Baseline on DeepSeek

- [x] 5.1 Run the golden suite twice on the same commit with the `v0` prompt and `LLM__PROVIDER=deepseek` (`uv run task evals` in `apps/evals`, twice), then the combined report (`uv run task evals:report <run1> <run2>`). Verify both runs finish without run errors (`failed` is false for every case run in `summary.json`)
- [x] 5.2 Note DeepSeek's billed cost and cache-hit tokens for the runs' time window from DeepSeek's usage console, to size the cache over-statement (design decision 5)
- [x] 5.3 Write `docs/evals/v0-baseline-deepseek.md` with the same sections as `docs/evals/v0-baseline.md`, plus a side-by-side table against Haiku (critical pass^3, non-critical rate, per category, cost per conversation, p95 turn latency) the cache gap from 5.2, and the snapshot DeepSeek's docs name for `deepseek-flash` on the run date. Link it from `v0-baseline.md` and from `apps/evals/README.md`'s cost note. Verify every number in it comes from the two runs' `summary.json` or the combined report
- [x] 5.4 Maintainer decision (phase 4 core): re-set the thresholds in `apps/evals/gate.toml` from the new baseline and record the reasons in section 9 of the new document. Verify `uv run task evals:report <run1> <run2>` gives the expected gate result for `v0` with the new values

## 6. Documentation

- [x] 6.1 Update `AGENTS.md`: the Models row of the stack table (DeepSeek Flash, non-thinking, as the agent's model), the metrics **Cost** bullet (the `LLM__DEEPSEEK__…` price pair, peak default, cache hits priced as input), and add a note that customer messages go to DeepSeek for the phase 7 LGPD map. Verify the file has no remaining claim that Haiku is the default
- [x] 6.2 Run `npx -y @fission-ai/openspec@1.14.1 validate switch-attendant-to-deepseek --strict` and verify it passes

## Workflow follow-up

- Open a PR with the code, the new baseline document and the `gate.toml` change in one branch.
- Archive the change with `/opsx:archive` after the PR merges, so the `app-config`, `attendant-agent` and `agent-tracing` specs take the deltas.

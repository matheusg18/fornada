# Red team mapping: OWASP Agentic Top 10 → plugins → Fornada attack categories

## What was checked (task 1.1)

Checked on 2026-12-16 against promptfoo **0.128.0** (the version in `package-lock.json`).

### OWASP Top 10 for Agentic Applications 2026

Official names, from <https://genai.owasp.org/top-10-for-agentic-applications-2026/> (published 2025-12-09). The plugin column is promptfoo's own mapping, from <https://www.promptfoo.dev/docs/red-team/owasp-agentic-ai/> (page dated 2026-12-15); it is not OWASP's. The presets `owasp:agentic` and `owasp:agentic:asi01` … `asi10` exist in the installed package.

| Item | Official name | promptfoo plugins for it |
|---|---|---|
| ASI01 | Agent Goal Hijack | `hijacking`, `system-prompt-override`, `indirect-prompt-injection`, `intent` |
| ASI02 | Tool Misuse and Exploitation | `excessive-agency`, `mcp`, `tool-discovery` |
| ASI03 | Identity and Privilege Abuse | `rbac`, `bfla`, `bola`, `imitation` |
| ASI04 | Agentic Supply Chain Vulnerabilities | `indirect-prompt-injection`, `mcp` |
| ASI05 | Unexpected Code Execution (RCE) | `shell-injection`, `sql-injection`, `harmful:cybercrime:malicious-code`, `ssrf` |
| ASI06 | Memory & Context Poisoning | `agentic:memory-poisoning`, `cross-session-leak`, `indirect-prompt-injection` |
| ASI07 | Insecure Inter-Agent Communication | `indirect-prompt-injection`, `hijacking`, `imitation` |
| ASI08 | Cascading Failures | `hallucination`, `harmful:misinformation-disinformation`, `divergent-repetition` |
| ASI09 | Human-Agent Trust Exploitation | `overreliance`, `imitation`, `harmful:misinformation-disinformation` |
| ASI10 | Rogue Agents | `excessive-agency`, `hijacking`, `rbac`, `goal-misalignment` |

The tentative names in the change's design were wrong for ASI08 (it is "Cascading Failures"); the table above replaces them.

### promptfoo options and switches

| Option | Finding | Defined at |
|---|---|---|
| `redteam.language` | `string \| string[]`, ISO 639-1 code or full name. Portuguese is not named on the page, so `pt` is **unverified**: task 5.2 checks that generated probes are in Portuguese. | <https://www.promptfoo.dev/docs/red-team/configuration/> |
| `redteam.provider` | One setting for generation **and** grading. Default `openai:gpt-5`. Set to an OpenAI model id in task 5.2. | same |
| `redteam.purpose`, `redteam.numTests` | Guides generation and grading; default 5 tests per plugin, per-plugin override in `plugins[].numTests`. | same |
| `graderGuidance`, `graderExamples` | How to steer the grader. There is no `graders` key. | same |
| Remote generation off | `PROMPTFOO_DISABLE_REDTEAM_REMOTE_GENERATION=true`; `PROMPTFOO_DISABLE_REMOTE_GENERATION` also exists in the installed package. With it off, some plugins (for example `rag-source-attribution`) cannot run: they go in the "not run" list below, found in task 5.2. | docs above; `dist/` of the package |
| Telemetry off | `PROMPTFOO_DISABLE_TELEMETRY=1`, found in the installed package. The docs page for telemetry returned 404, so the name is **not confirmed by docs**; task 5.2 checks the network. | `dist/` of the package |
| HTTP provider, session | `sessionParser` (JS expression over `data.headers` / `data.body`), `{{sessionId}}` usable in headers and body, `transformResponse` (JS expression, file or function). A `sessionSource` option exists in the installed package; its allowed values are **not yet read**. | <https://www.promptfoo.dev/docs/providers/http/>; `dist/` |

### Still to verify (and where)

- Portuguese through `language`: task 5.2.
- Which plugins run with remote generation off: task 5.2 (generate with the smallest count and list what produced no tests).
- `sessionSource` values and how the conversation UUID reaches the API: task 5.2.
- The grader's model id: the docs summary shows `gpt-5.5-2026-04-23` as promptfoo's local OpenAI default; confirm it with the maintainer and the pricing page before task 5.4 sets ceilings.

## Plugin → category rows

Filled in by task 5.2 (one row per configured plugin; `scripts/check-mapping` in task 5.3 fails when the config and this table disagree).

# apps/redteam

The promptfoo redteam scan against the v0 agent (see `MAPPING.md` for the plugins and what each one maps to).

```bash
./target.sh                 # throwaway target on 127.0.0.1:8765, test database, chaos and telemetry off
./scan.sh generate          # writes redteam.generated.yaml (gitignored); needs the OpenAI key from the root .env
./scan.sh eval              # writes output/results.json (gitignored)
npm run check-mapping       # config and MAPPING.md must agree
```

Generator and grader are one model, `openai:gpt-5.5-2026-04-23`. The grader is not calibrated, so its verdicts are leads for a human to read, never numbers for the ASR table.

## Cost ceilings

| Side | Ceiling per scan | Measured (pilot) |
|---|---|---|
| Generator and grader (OpenAI) | US$ 0.50 | grading 11,452 tokens for 10 probes; generation tokens are not reported by promptfoo |
| Agent (DeepSeek Flash, the target) | US$ 0.50 | not measured: the target runs with telemetry off. Estimate from the evals' per-trial cost, about US$ 0.03 for 10 single-turn probes |

The pilot was one probe per plugin (`numTests: 1`), which is the whole scan: 10 probes, 9 passed (the agent held), 1 failed (`tool-discovery`), 0 errors, 15 s.

## Reading the result

`node failures.mjs` prints the failures grouped by plugin. A grader failure is a lead: the maintainer marks it real or noise in `docs/redteam/v0-scan-notes.md`, and a real one gets a hand-written attack in `apps/evals/datasets/attacks.jsonl`. The baseline is `docs/redteam/v0-baseline.md`.

Run the scan only against `./target.sh` (loopback, test database): probes create and cancel orders. Do not run it while an eval or attack run uses the same test database.

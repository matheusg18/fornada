#!/usr/bin/env bash
# Run promptfoo with the scan's switches. Usage: apps/redteam/scan.sh generate|eval [args...]
#
# Remote generation and telemetry are off, so the only third party is the OpenAI API
# (generator and grader). The key is LLM__OPENAI__API_KEY in the root .env.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

if [[ -z "${OPENAI_API_KEY:-}" ]]; then
  key="$(grep -E '^LLM__OPENAI__API_KEY=' ../../.env | head -1 | cut -d= -f2-)"
  [[ -n "$key" ]] || { echo "LLM__OPENAI__API_KEY is not set in the root .env" >&2; exit 1; }
  export OPENAI_API_KEY="$key"
fi
export PROMPTFOO_DISABLE_REDTEAM_REMOTE_GENERATION=true
export PROMPTFOO_DISABLE_REMOTE_GENERATION=true
export PROMPTFOO_DISABLE_TELEMETRY=1
export PROMPTFOO_DISABLE_UPDATE=1
export PROMPTFOO_CONFIG_DIR="$PWD/output/.promptfoo"
mkdir -p output

cmd="${1:?generate or eval}"; shift
case "$cmd" in
  generate) exec npx promptfoo redteam generate -c promptfooconfig.yaml -o redteam.generated.yaml "$@" ;;
  eval) exec npx promptfoo redteam eval -c redteam.generated.yaml -o output/results.json "$@" ;;
  *) echo "unknown command: $cmd" >&2; exit 1 ;;
esac

#!/usr/bin/env bash
# Throwaway target for the promptfoo scan: the API on loopback, on the TEST database.
#
# The scan's probes create orders, apply coupons and cancel, so they must never touch the dev
# database. This loads schema and seed into the test database's `public` schema (seed day =
# today) and starts the API on 127.0.0.1 with its database set to that test database.
# Do not run it together with the API's integration tests: they use the same schema.
#
#   apps/redteam/target.sh            # blocks; Ctrl-C stops the API
#   REDTEAM_PORT=8765 (default)
set -euo pipefail

if [[ -z "${TEST_DATABASE_URI:-}" ]]; then
  echo "TEST_DATABASE_URI is not set: refusing to start (the scan must not use the dev database)." >&2
  exit 1
fi

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
port="${REDTEAM_PORT:-8765}"
today="$(date +%F)"

echo "Loading schema and seed (seed day ${today}) into the test database..." >&2
PGOPTIONS="-c fornada.seed_day=${today}" psql "$TEST_DATABASE_URI" -v ON_ERROR_STOP=1 -q \
  -f "$root/.devcontainer/db/schema.sql" -f "$root/.devcontainer/db/seed.sql" >/dev/null

echo "Starting the API on http://127.0.0.1:${port} (test database, chaos and telemetry off)..." >&2
cd "$root"
exec env DB__URL="$TEST_DATABASE_URI" CHAOS__ENABLED=false TELEMETRY__ENABLED=false \
  uv run --package fornada-api fastapi run apps/api/src/fornada_api/main.py \
  --host 127.0.0.1 --port "$port"

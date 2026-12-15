"""`uv run task evals`: run the golden suite with DeepEval, then the reporter on its results.

    uv run task evals [--run-id ID] [--workers N] [pytest args]
    EVALS_CASES=size-40-people,date-dd-mm-no-year uv run task evals

After the first pass, every case that failed and is not in `known_failures` (`gate.toml`)
runs once more, into the same run id (`EVALS_ATTEMPT=2`, `EVALS_CASES` set to those
cases); the reporter then gives each the retry's verdict. Runs from the repo root, so the
agent reads the root `.env` as the API does.
"""

import argparse
import datetime as dt
import os
import subprocess
import sys
import uuid
from collections.abc import Sequence
from pathlib import Path

from fornada_evals import report

APP_DIR = Path(__file__).parents[2]
REPO_ROOT = APP_DIR.parents[1]
WORKERS_ENV = "EVALS__WORKERS"
DEFAULT_WORKERS = 4  # about 4 conversations in flight, within the provider's rate limits
# Read by `evals/test_golden.py`.
ATTEMPT_ENV = "EVALS_ATTEMPT"
CASES_ENV = "EVALS_CASES"


def new_run_id() -> str:
    return f"{dt.datetime.now(dt.UTC):%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:4]}"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="evals", description="Run the golden suite.")
    parser.add_argument("--run-id", default=new_run_id())
    parser.add_argument(
        "--workers", type=int, default=int(os.environ.get(WORKERS_ENV, DEFAULT_WORKERS))
    )
    args, pytest_args = parser.parse_known_args(argv)
    # Before any paid call: a typo in `known_failures` would stop a case from gating.
    try:
        gate = report.load_gate(report.GATE_FILE)
    except report.GateError as error:
        parser.error(str(error))

    deepeval = Path(sys.executable).parent / "deepeval"
    command = [
        str(deepeval), "test", "run", str(APP_DIR / "evals"),
        "-n", str(args.workers), "-id", args.run_id, "-d", "failing",
        *pytest_args,
    ]  # fmt: skip
    env = os.environ | {"DEEPEVAL_TELEMETRY_OPT_OUT": "1", "EVALS_RUN_ID": args.run_id}
    status = _run(command, env | {ATTEMPT_ENV: "1"})
    if status not in (0, 1):
        return status

    results = report.load_runs(report.REPORTS_DIR, [args.run_id])
    if retry := report.cases_to_retry(results, gate):
        print(f"retrying {len(retry)} failed cases: {', '.join(retry)}")
        status = _run(command, env | {ATTEMPT_ENV: "2", CASES_ENV: ",".join(retry)})
        if status not in (0, 1):
            return status
    return report.main([args.run_id])


def _run(command: list[str], env: dict[str, str]) -> int:
    # pytest exits 1 when a critical run failed; the gate decides then. Anything else
    # (an interruption, a usage error such as a missing TEST_DATABASE_URI) wins.
    return subprocess.run(command, cwd=REPO_ROOT, env=env, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())

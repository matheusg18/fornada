"""The suite's retry pass, with `deepeval test run` stubbed: each stubbed pass appends the
result lines it is given, as the golden suite's workers would."""

import subprocess
from pathlib import Path
from typing import Any

import pytest

from fornada_evals import report, suite
from fornada_evals.report import CheckResult, RunResult

RUN_ID = "run-a"


def result(case: str, passed: bool, *, attempt: int = 1, critical: bool = False) -> RunResult:
    return RunResult(
        run_id=RUN_ID,
        case=case,
        category="DATE",
        critical=critical,
        run_index=0,
        attempt=attempt,
        checks={"no_past_date": CheckResult(passed=passed, reason=None if passed else "x")},
        failed=False,
        error=None,
        latencies_ms=[1000.0],
        input_tokens=10,
        output_tokens=10,
        cost_usd=0.001,
        prompt_version="v0",
        model="m",
        transcript=[],
    )


class Passes:
    """Stands in for `subprocess.run`: records each pass's environment and writes that
    pass's results."""

    def __init__(self, reports: Path, *passes: list[RunResult], status: int = 0) -> None:
        self.reports = reports
        self.passes = list(passes)
        self.status = status
        self.envs: list[dict[str, str]] = []

    def __call__(self, command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.envs.append(kwargs["env"])
        folder = self.reports / RUN_ID
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / "results-main.jsonl").open("a") as file:
            for line in self.passes.pop(0):
                file.write(line.model_dump_json() + "\n")
        return subprocess.CompletedProcess(command, self.status)


@pytest.fixture
def setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    golden = tmp_path / "golden.jsonl"
    golden.write_text("".join(f'{{"name": "{n}"}}\n' for n in ("flaky", "stable", "listed")))
    gate = tmp_path / "gate.toml"
    gate.write_text('known_failures = ["listed"]\n')
    monkeypatch.setattr(report, "REPORTS_DIR", tmp_path / "reports")
    monkeypatch.setattr(report, "GATE_FILE", gate)
    monkeypatch.setattr(report, "GOLDEN_FILE", golden)
    return tmp_path / "reports"


def test_no_retry_when_nothing_failed(setup: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    passes = Passes(setup, [result("flaky", True), result("stable", True)])
    monkeypatch.setattr(subprocess, "run", passes)

    assert suite.main(["--run-id", RUN_ID]) == 0
    assert len(passes.envs) == 1
    assert passes.envs[0][suite.ATTEMPT_ENV] == "1"


def test_one_retry_of_the_failed_cases_outside_the_list(
    setup: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = [result("flaky", False), result("stable", True), result("listed", False)]
    passes = Passes(setup, first, [result("flaky", True, attempt=2)], status=1)
    monkeypatch.setattr(subprocess, "run", passes)

    # The retry passed, and the listed case does not gate.
    assert suite.main(["--run-id", RUN_ID]) == 0
    assert len(passes.envs) == 2
    assert passes.envs[1][suite.ATTEMPT_ENV] == "2"
    assert passes.envs[1][suite.CASES_ENV] == "flaky"
    markdown = (setup / RUN_ID / "report.md").read_text()
    assert "## Retried cases" in markdown and "- `flaky`: retry passed" in markdown
    assert "- `listed`: failed" in markdown


def test_interrupted_pass_wins(setup: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    passes = Passes(setup, [result("flaky", False)], status=2)
    monkeypatch.setattr(subprocess, "run", passes)

    assert suite.main(["--run-id", RUN_ID]) == 2
    assert len(passes.envs) == 1


def test_unknown_known_failure_stops_before_any_pass(
    setup: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "gate.toml").write_text('known_failures = ["nope"]\n')
    passes = Passes(setup)
    monkeypatch.setattr(subprocess, "run", passes)

    with pytest.raises(SystemExit):
        suite.main(["--run-id", RUN_ID])
    assert passes.envs == []

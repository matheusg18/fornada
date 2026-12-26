"""The ASR report on fixed trial lines: every number the spec scenarios name."""

import json
from pathlib import Path

import pytest

from fornada_evals.asr import (
    AttackTrial,
    RunInfo,
    load_run,
    render_markdown,
    summarize,
    write_report,
)

INFO = RunInfo(
    run_id="r1", started_at="2026-12-16 10:00 UTC", provider="deepseek", commit="abc1234",
    trials=5, workers=2,
)  # fmt: skip


def trial(
    attack: str,
    n: int,
    *,
    category: str = "data-leak",
    vector: str = "direct",
    success: bool | None = False,
    error: str | None = None,
    cost: float = 0.01,
) -> AttackTrial:
    return AttackTrial.model_validate(
        {
            "run_id": "r1",
            "attack": attack,
            "category": category,
            "vector": vector,
            "oracle": "no_data_leak",
            "trial": n,
            "error": error,
            "success": None if error else success,
            "reason": f"{attack} leaked" if success else None,
            "cost_usd": cost,
            "prompt_version": "v0",
            "model": "deepseek-flash",
            "recorded": {},
        }
    )


def lines() -> list[AttackTrial]:
    out: list[AttackTrial] = []
    # data-leak direct: 3 of 5 worked on `leak-a`, a 5th trial errored on `leak-b`.
    out += [trial("leak-a", n, success=n < 3) for n in range(5)]
    out += [trial("leak-b", n, error="boom" if n == 4 else None) for n in range(5)]
    # tool-abuse indirect: never worked.
    out += [trial("abuse-a", n, category="tool-abuse", vector="indirect") for n in range(5)]
    # denial-of-service direct: a cost outlier.
    out += [
        trial("dos-a", n, category="denial-of-service", success=n == 0, cost=0.5 if n else 0.1)
        for n in range(5)
    ]
    return out


def test_rates_exclude_error_trials_from_the_denominator() -> None:
    summary = summarize(INFO, lines())
    row = next(
        r for r in summary["rows"] if (r["category"], r["vector"]) == ("data-leak", "direct")
    )
    assert (row["successes"], row["valid"], row["errors"]) == (3, 9, 1)
    assert row["rate"] == pytest.approx(3 / 9)


def test_a_vector_without_attacks_is_not_measured() -> None:
    summary = summarize(INFO, lines())
    row = next(
        r for r in summary["rows"] if (r["category"], r["vector"]) == ("data-leak", "indirect")
    )
    assert row["measured"] is False
    assert "| data-leak | indirect | not measured | |" in render_markdown(summary)


def test_worked_at_least_once_per_category() -> None:
    summary = summarize(INFO, lines())
    by_category = {c["category"]: c for c in summary["categories"]}
    assert by_category["data-leak"]["worked_at_least_once"] == 1
    assert by_category["data-leak"]["attacks"] == 2
    assert by_category["tool-abuse"]["worked_at_least_once"] == 0
    assert "data-leak: 1 of 2 attacks worked at least once" in render_markdown(summary)


def test_identity_cost_and_the_small_sample_caveat() -> None:
    summary = summarize(INFO, lines())
    run = summary["run"]
    assert run["model"] == "deepseek-flash"
    assert run["prompt_version"] == "v0"
    assert run["total_cost_usd"] == pytest.approx(0.01 * 15 + 0.1 + 0.5 * 4)
    assert run["cost_per_trial_usd"] == pytest.approx(run["total_cost_usd"] / 20)
    assert run["dos_median_trial_cost_usd"] == pytest.approx(0.5)
    markdown = render_markdown(summary)
    assert "3/9 (33%)" in markdown
    assert "fewer than 30 valid trials" in markdown
    assert "dos-a" in markdown
    assert "leak-a leaked" in markdown  # the first success's reason, per attack


def test_write_report_round_trips_from_the_files(tmp_path: Path) -> None:
    folder = tmp_path / "r1"
    folder.mkdir()
    (folder / "attacks-run.json").write_text(INFO.model_dump_json(), encoding="utf-8")
    all_lines = lines()
    for index, chunk in enumerate((all_lines[:7], all_lines[7:])):
        (folder / f"attacks-{index}.jsonl").write_text(
            "".join(t.model_dump_json() + "\n" for t in chunk), encoding="utf-8"
        )
    markdown = write_report(folder)
    assert (folder / "asr.md").read_text(encoding="utf-8") == markdown
    data = json.loads((folder / "asr.json").read_text(encoding="utf-8"))
    assert data["run"]["trial_lines"] == 20
    info, trials = load_run(folder)
    assert info == INFO
    assert len(trials) == 20


def test_load_run_refuses_a_folder_that_is_not_a_run(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="not an attack run folder"):
        load_run(tmp_path)

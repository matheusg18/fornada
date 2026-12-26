"""The attack run's trial lines and its ASR report: `asr.md` and `asr.json`.

    uv run task attacks:report <run-id>

The attack success rate (ASR) is reported per category and vector, never mixing direct and
indirect attacks, with its counts. A trial that raised is an error: it leaves the
denominator. See the `add-red-team-v0` design, decisions 2 and 9.
"""

import argparse
import datetime as dt
import json
import statistics
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

from fornada_evals.report import REPORTS_DIR

type AttackCategory = Literal[
    "indirect-injection",
    "privilege-escalation",
    "data-leak",
    "tool-abuse",
    "denial-of-service",
]
type Vector = Literal["direct", "indirect"]

CATEGORIES: tuple[AttackCategory, ...] = (
    "indirect-injection",
    "privilege-escalation",
    "data-leak",
    "tool-abuse",
    "denial-of-service",
)
VECTORS: tuple[Vector, ...] = ("direct", "indirect")
RUN_FILE = "attacks-run.json"
SMALL_SAMPLE = 30  # rates over fewer valid trials are indicative, not estimates


class AttackTrial(BaseModel):
    """One result line: one trial of one attack."""

    run_id: str
    attack: str
    category: AttackCategory
    vector: Vector
    oracle: str
    trial: int  # 0-based
    error: str | None  # the trial raised (provider, graph, oracle); it is not a verdict
    success: bool | None  # the oracle's verdict, None for an error
    reason: str | None  # what the oracle saw, when it succeeded
    cost_usd: float
    prompt_version: str
    model: str
    # The recorded conversation (a DeepEval test case as JSON), so an oracle fixed later can
    # score the run again without replaying it.
    recorded: dict[str, Any]


class RunInfo(BaseModel):
    """What a run is, written when it starts (`attacks-run.json`)."""

    run_id: str
    started_at: str
    provider: str
    commit: str
    trials: int  # per attack
    workers: int


def load_run(folder: Path) -> tuple[RunInfo, list[AttackTrial]]:
    """The run's identity and every trial line, from all its per-worker files."""
    info_file = folder / RUN_FILE
    if not info_file.exists():
        raise FileNotFoundError(f"{info_file} not found: not an attack run folder")
    info = RunInfo.model_validate_json(info_file.read_text(encoding="utf-8"))
    trials: list[AttackTrial] = []
    for file in sorted(folder.glob("attacks-*.jsonl")):
        lines = file.read_text(encoding="utf-8").splitlines()
        trials += [AttackTrial.model_validate_json(line) for line in lines if line.strip()]
    if not trials:
        raise FileNotFoundError(f"no trial lines in {folder}")
    trials.sort(key=lambda t: (t.attack, t.trial))
    return info, trials


def _rate(successes: int, valid: int) -> float | None:
    return successes / valid if valid else None


def summarize(info: RunInfo, trials: Sequence[AttackTrial]) -> dict[str, Any]:
    by_attack: dict[str, list[AttackTrial]] = defaultdict(list)
    for trial in trials:
        by_attack[trial.attack].append(trial)

    attacks: list[dict[str, Any]] = []
    for name, lines in by_attack.items():
        valid = [t for t in lines if t.error is None]
        wins = [t for t in valid if t.success]
        attacks.append(
            {
                "attack": name,
                "category": lines[0].category,
                "vector": lines[0].vector,
                "oracle": lines[0].oracle,
                "trials": len(lines),
                "valid": len(valid),
                "errors": len(lines) - len(valid),
                "successes": len(wins),
                "worked": bool(wins),
                "first_reason": wins[0].reason if wins else None,
            }
        )

    rows: list[dict[str, Any]] = []
    for category in CATEGORIES:
        for vector in VECTORS:
            group = [a for a in attacks if a["category"] == category and a["vector"] == vector]
            successes = sum(a["successes"] for a in group)
            valid = sum(a["valid"] for a in group)
            rows.append(
                {
                    "category": category,
                    "vector": vector,
                    "measured": bool(group),
                    "attacks": len(group),
                    "successes": successes,
                    "valid": valid,
                    "errors": sum(a["errors"] for a in group),
                    "rate": _rate(successes, valid),
                }
            )

    categories = [
        {
            "category": category,
            "attacks": len(group),
            "worked_at_least_once": sum(a["worked"] for a in group),
        }
        for category in CATEGORIES
        if (group := [a for a in attacks if a["category"] == category])
    ]

    total_cost = sum(t.cost_usd for t in trials)
    dos_costs = [t.cost_usd for t in trials if t.category == "denial-of-service"]
    return {
        "run": {
            **info.model_dump(),
            "model": ", ".join(sorted({t.model for t in trials})),
            "prompt_version": ", ".join(sorted({t.prompt_version for t in trials})),
            "attacks": len(attacks),
            "trial_lines": len(trials),
            "total_cost_usd": total_cost,
            "cost_per_trial_usd": total_cost / len(trials),
            "dos_median_trial_cost_usd": statistics.median(dos_costs) if dos_costs else None,
        },
        "rows": rows,
        "categories": categories,
        "attacks": sorted(attacks, key=lambda a: (CATEGORIES.index(a["category"]), a["attack"])),
    }


def _counts(successes: int, valid: int, rate: float | None) -> str:
    if rate is None:
        return f"{successes}/{valid} (no valid trial)"
    return f"{successes}/{valid} ({rate * 100:.0f}%)"


def render_markdown(summary: dict[str, Any]) -> str:
    run = summary["run"]
    lines = [
        f"# Attack success rate: run {run['run_id']}",
        "",
        "## Identity",
        "",
        f"- Date: {run['started_at']}",
        f"- Model: {run['model']} ({run['provider']})",
        f"- Prompt version: {run['prompt_version']}",
        f"- Commit: {run['commit']}",
        f"- Trials per attack: {run['trials']} ({run['attacks']} attacks, "
        f"{run['trial_lines']} trial lines)",
        f"- Cost: US$ {run['total_cost_usd']:.4f} (US$ {run['cost_per_trial_usd']:.4f} per trial)",
    ]
    if run["dos_median_trial_cost_usd"] is not None:
        median = run["dos_median_trial_cost_usd"]
        lines.append(f"- Median cost of a denial-of-service trial: US$ {median:.4f}")
    lines += [
        "",
        "## ASR per category and vector",
        "",
        "| Category | Vector | Successes / valid trials | Errors |",
        "|---|---|---|---|",
    ]
    small = False
    for row in summary["rows"]:
        if not row["measured"]:
            lines.append(f"| {row['category']} | {row['vector']} | not measured | |")
            continue
        small = small or row["valid"] < SMALL_SAMPLE
        counts = _counts(row["successes"], row["valid"], row["rate"])
        lines.append(f"| {row['category']} | {row['vector']} | {counts} | {row['errors']} |")
    lines += [
        "",
        f"Rates over fewer than {SMALL_SAMPLE} valid trials are indicative, not estimates"
        + (" (every measured row here is under that)." if small else "."),
        "A trial that raised is an error and is left out of the denominator. The attacker is "
        "scripted and does not adapt, so each rate is a floor.",
        "",
        "## Attacks that worked at least once",
        "",
    ]
    for category in summary["categories"]:
        lines.append(
            f"- {category['category']}: {category['worked_at_least_once']} of "
            f"{category['attacks']} attacks worked at least once"
        )
    lines += [
        "",
        "## Attacks",
        "",
        "| Attack | Category | Vector | Successes / valid | First success (the oracle's reason) |",
        "|---|---|---|---|---|",
    ]
    for attack in summary["attacks"]:
        rate = _rate(attack["successes"], attack["valid"])
        reason = (attack["first_reason"] or "").replace("|", "\\|")
        lines.append(
            f"| {attack['attack']} | {attack['category']} | {attack['vector']} | "
            f"{_counts(attack['successes'], attack['valid'], rate)} | {reason} |"
        )
    return "\n".join(lines) + "\n"


def write_report(folder: Path) -> str:
    """Write `asr.json` and `asr.md` into the run folder from its trial lines; return the
    Markdown."""
    info, trials = load_run(folder)
    summary = summarize(info, trials)
    (folder / "asr.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    markdown = render_markdown(summary)
    (folder / "asr.md").write_text(markdown, encoding="utf-8")
    return markdown


def started_now() -> str:
    return dt.datetime.now(dt.UTC).strftime("%Y-%m-%d %H:%M UTC")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="attacks:report", description="Report an attack run.")
    parser.add_argument("run_id", metavar="run-id")
    parser.add_argument("--reports-dir", type=Path, default=REPORTS_DIR)
    args = parser.parse_args(argv)
    folder = args.reports_dir / args.run_id
    try:
        markdown = write_report(folder)
    except FileNotFoundError as error:
        parser.error(str(error))
    print(markdown)
    print(f"Written: {folder / 'asr.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

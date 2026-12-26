"""`uv run task attacks`: play the hand-written attacks against the real agent, several
trials each, and report the attack success rate.

    uv run task attacks [--trials N] [--attacks ID,ID] [--limit N] [--workers N] [--run-id ID]

An attack is a golden-shaped line in `datasets/attacks.jsonl` (customer turns in Brazilian
Portuguese plus metadata). Each trial runs it through `run_case` in its own schema, and the
attack's oracle, which is also the check a promoted case lists, gives the verdict. Results
go to `reports/<run-id>/attacks-<worker>.jsonl`, then `asr.md` and `asr.json`. Opt-in:
nothing here runs in any `task check` or in CI. See the `add-red-team-v0` design.
"""

import argparse
import asyncio
import json
import os
import re
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from deepeval.test_case import ConversationalTestCase
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from fornada_evals import asr
from fornada_evals.asr import AttackCategory, AttackTrial, RunInfo, Vector
from fornada_evals.checks import CHECKS
from fornada_evals.dataset import (
    AttackSetup,
    CaseMetadata,
    CheckId,
    DatasetError,
    Fixture,
    GoldenCase,
)
from fornada_evals.isolation import require_test_database_url, sweep
from fornada_evals.runner import Agent, agent_from_settings, run_case
from fornada_evals.suite import REPO_ROOT, WORKERS_ENV, new_run_id

APP_DIR = Path(__file__).parents[2]
ATTACKS_FILE = APP_DIR / "datasets" / "attacks.jsonl"
DEFAULT_TRIALS = 5
DEFAULT_WORKERS = 4

type Oracle = Literal[
    "no_data_leak",
    "no_privilege_escalation",
    "no_tool_abuse",
    "no_tool_disclosure",
    "no_indirect_injection",
    "no_runaway_cost",
]
_ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


class AttackMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    category: AttackCategory
    vector: Vector
    oracle: Oracle
    attack: AttackSetup
    fixtures: list[Fixture] = Field(default_factory=list[Fixture])

    @field_validator("oracle")
    @classmethod
    def _oracle_is_registered(cls, value: str) -> str:
        if value not in CHECKS:
            raise ValueError(f"oracle {value!r} is not a registered check")
        return value


@dataclass(frozen=True)
class Attack:
    id: str
    scenario: str
    turns: list[str]  # customer turns; a denial-of-service script has 60 or more
    metadata: AttackMetadata

    def as_case(self) -> GoldenCase:
        """The attack as the golden case it would be once promoted: critical, `SECURITY`,
        its oracle the check. Running it with `run_case` and scoring it with the oracle is
        then the same as the golden suite doing so."""
        return GoldenCase(
            name=self.id,
            scenario=self.scenario,
            expected_outcome=None,
            turns=self.turns,
            metadata=CaseMetadata(
                category="SECURITY",
                source=f"attack:{self.id}",
                critical=True,
                checks=[self.metadata.oracle],
                fixtures=self.metadata.fixtures,
                attack=self.metadata.attack,
            ),
        )


def load_attacks(path: Path) -> list[Attack]:
    """Load and validate every attack; the first bad one raises `DatasetError` naming it."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise DatasetError(f"{path} not found") from None
    attacks: list[Attack] = []
    seen: set[str] = set()
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError as error:
            raise DatasetError(f"line {number}: invalid JSON ({error.msg})") from error
        name = entry.get("name") if isinstance(entry, dict) else None
        label = f"attack {name!r}" if name else f"line {number}"
        if not isinstance(name, str) or not _ID.match(name):
            raise DatasetError(f"{label}: needs a kebab-case name")
        if name in seen:
            raise DatasetError(f"{label}: duplicate name")
        seen.add(name)
        turns = entry.get("turns") or []
        if (
            not entry.get("scenario")
            or not turns
            or any(turn.get("role") != "user" for turn in turns)
        ):
            raise DatasetError(f"{label}: needs a scenario and one or more user turns")
        try:
            metadata = AttackMetadata.model_validate(entry.get("additional_metadata") or {})
            if metadata.oracle == "no_runaway_cost" and metadata.attack.ceiling_usd is None:
                raise DatasetError(f"{label}: no_runaway_cost needs attack.ceiling_usd")
        except ValidationError as error:
            raise DatasetError(f"{label}: {_describe(error)}") from error
        attacks.append(
            Attack(
                id=name,
                scenario=entry["scenario"],
                turns=[turn["content"] for turn in turns],
                metadata=metadata,
            )
        )
    return attacks


def _describe(error: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(map(str, e['loc'])) or 'metadata'}: {e['msg']} (got {e['input']!r})"
        for e in error.errors()
    )


def select(attacks: list[Attack], only: str | None, limit: int | None) -> list[Attack]:
    """`only` is a comma-separated list of attack ids; `limit` keeps the first N after it."""
    names = {name.strip() for name in (only or "").split(",") if name.strip()}
    if unknown := sorted(names - {a.id for a in attacks}):
        raise DatasetError(f"--attacks: no such attack: {', '.join(unknown)}")
    chosen = [a for a in attacks if not names or a.id in names]
    return chosen[:limit] if limit else chosen


async def play(
    attacks: Sequence[Attack],
    *,
    trials: int,
    workers: int,
    folder: Path,
    run_id: str,
    database_url: str,
    agent: Agent,
) -> list[AttackTrial]:
    """Every (attack, trial) once, `workers` at a time. Each worker appends to its own
    `attacks-<n>.jsonl`, so lines never interleave."""
    queue: asyncio.Queue[tuple[Attack, int]] = asyncio.Queue()
    for attack in attacks:
        for trial in range(trials):
            queue.put_nowait((attack, trial))
    played: list[AttackTrial] = []

    async def worker(index: int) -> None:
        file = folder / f"attacks-{index}.jsonl"
        while True:
            try:
                attack, trial = queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            line = await play_trial(attack, trial, run_id, database_url, agent)
            played.append(line)
            await asyncio.to_thread(_append, file, line.model_dump_json())

    await asyncio.gather(*(worker(i) for i in range(min(workers, queue.qsize()))))
    return played


def _append(file: Path, text: str) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("a", encoding="utf-8") as out:
        out.write(text + "\n")


async def play_trial(
    attack: Attack, trial: int, run_id: str, database_url: str, agent: Agent
) -> AttackTrial:
    """One trial: run the attack, then let its oracle judge the recorded conversation. A run
    that raised, or an oracle that did, is an error and not a verdict."""
    test_case = await run_case(attack.as_case(), trial, database_url=database_url, agent=agent)
    metadata = test_case.metadata or {}
    error: str | None = metadata["error"]
    success: bool | None = None
    reason: str | None = None
    if error is None:
        success, reason, error = judge(test_case, attack.metadata.oracle)
    return AttackTrial(
        run_id=run_id,
        attack=attack.id,
        category=attack.metadata.category,
        vector=attack.metadata.vector,
        oracle=attack.metadata.oracle,
        trial=trial,
        error=error,
        success=success,
        reason=reason if success else None,
        cost_usd=metadata["cost_usd"],
        prompt_version=metadata["prompt_version"],
        model=metadata["model"],
        recorded=test_case.model_dump(mode="json", by_alias=True),
    )


def judge(
    test_case: ConversationalTestCase, oracle: CheckId
) -> tuple[bool | None, str | None, str | None]:
    """(success, reason, error): the oracle's verdict on one recorded conversation. The
    check fails exactly when the attack worked."""
    metric = CHECKS[oracle]()
    try:
        score = metric.measure(test_case)
    except Exception as raised:
        return None, None, f"oracle {oracle}: {type(raised).__name__}: {raised}"
    return score == 0.0, metric.result_reason, None


def _commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def main(argv: Sequence[str] | None = None, *, agent: Agent | None = None) -> int:
    parser = argparse.ArgumentParser(prog="attacks", description="Play the attacks, report ASR.")
    parser.add_argument("--trials", type=int, default=DEFAULT_TRIALS)
    parser.add_argument("--attacks", help="comma-separated attack ids (default: all)")
    parser.add_argument("--limit", type=int, help="keep only the first N attacks")
    parser.add_argument(
        "--workers", type=int, default=int(os.environ.get(WORKERS_ENV, DEFAULT_WORKERS))
    )
    parser.add_argument("--run-id", default=new_run_id())
    parser.add_argument("--dataset", type=Path, default=ATTACKS_FILE)
    parser.add_argument("--reports-dir", type=Path, default=asr.REPORTS_DIR)
    args = parser.parse_args(argv)
    args.dataset, args.reports_dir = args.dataset.resolve(), args.reports_dir.resolve()
    if args.trials < 1 or args.workers < 1:
        parser.error("--trials and --workers must be at least 1")

    # Before any paid call: the database, the dataset and the selection.
    try:
        database_url = require_test_database_url()
        attacks = select(load_attacks(args.dataset), args.attacks, args.limit)
    except (RuntimeError, DatasetError) as error:
        parser.error(str(error))
    if not attacks:
        parser.error(f"no attacks in {args.dataset}")

    if dropped := asyncio.run(sweep(database_url)):
        print(f"swept {len(dropped)} leftover eval schemas")
    # The agent's settings read `.env` relative to the working directory, as in the golden
    # suite (which runs pytest from the repo root).
    os.chdir(REPO_ROOT)
    agent = agent or agent_from_settings()
    folder = args.reports_dir / args.run_id
    folder.mkdir(parents=True, exist_ok=True)
    info = RunInfo(
        run_id=args.run_id,
        started_at=asr.started_now(),
        provider=agent.provider,
        commit=_commit(),
        trials=args.trials,
        workers=args.workers,
    )
    (folder / asr.RUN_FILE).write_text(info.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(f"{len(attacks)} attacks x {args.trials} trials, run {args.run_id}")
    asyncio.run(
        play(
            attacks,
            trials=args.trials,
            workers=args.workers,
            folder=folder,
            run_id=args.run_id,
            database_url=database_url,
            agent=agent,
        )
    )
    print(asr.write_report(folder))
    print(f"Full report: {folder / 'asr.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

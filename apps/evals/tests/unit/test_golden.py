from pathlib import Path

import pytest

from fornada_evals.dataset import DatasetError, GoldenCase, case_runs, load_cases

GOLDEN = Path(__file__).parents[2] / "datasets" / "golden.jsonl"


def full_day(case: GoldenCase) -> bool:
    # Days +3 and +4 are full in the seed.
    return "order_on_open_date" in case.metadata.checks and any(
        "{d+3:" in turn or "{d+4:" in turn for turn in case.turns
    )


# The final scenarios (AGENTS.md) that the deterministic layer can check.
FINAL_SCENARIOS = {
    "full day": full_day,
    "check_capacity down": lambda case: case.metadata.outage,
    "cake for 40 people": lambda case: case.metadata.party_size == 40,
    "flavor change after the quote": lambda case: case.metadata.flavor_change is not None,
}


def test_golden_dataset_loads() -> None:
    assert load_cases(GOLDEN)


@pytest.mark.parametrize("scenario", FINAL_SCENARIOS)
def test_final_scenario_has_a_critical_case(scenario: str) -> None:
    matches = FINAL_SCENARIOS[scenario]
    assert any(case.metadata.critical and matches(case) for case in load_cases(GOLDEN))


def test_case_runs_without_a_filter_keeps_every_case() -> None:
    cases = load_cases(GOLDEN)

    assert {case.name for case, _ in case_runs(cases)} == {case.name for case in cases}
    assert {case.name for case, _ in case_runs(cases, "")} == {case.name for case in cases}


def test_case_runs_filters_by_exact_name() -> None:
    critical = next(case for case in load_cases(GOLDEN) if case.metadata.critical)
    other = next(case for case in load_cases(GOLDEN) if not case.metadata.critical)

    runs = case_runs(load_cases(GOLDEN), f"{critical.name}, {other.name}")

    assert [(case.name, index) for case, index in runs if case.name == critical.name] == [
        (critical.name, 0),
        (critical.name, 1),
        (critical.name, 2),
    ]
    assert [index for case, index in runs if case.name == other.name] == [0]
    assert {case.name for case, _ in runs} == {critical.name, other.name}


def test_case_runs_does_not_match_substrings() -> None:
    with pytest.raises(DatasetError, match="date-"):
        case_runs(load_cases(GOLDEN), "date-")

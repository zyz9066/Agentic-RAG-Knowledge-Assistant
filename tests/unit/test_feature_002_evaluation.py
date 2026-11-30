from dataclasses import replace
from pathlib import Path

import pytest

from app.evaluation import (
    SuccessfulRunEvidence,
    load_evaluation_cases,
    validate_evaluation_cases,
    validate_successful_run_evidence,
)

_DATASET = Path(__file__).parents[2] / "evaluation" / "feature_002" / "cases.jsonl"


def test_bundled_dataset_has_required_case_types_and_sources() -> None:
    cases = load_evaluation_cases(_DATASET)

    validate_evaluation_cases(cases)
    assert len(cases) >= 5
    assert sum("answerable" in case.categories for case in cases) >= 3
    assert sum("unanswerable" in case.categories for case in cases) >= 1
    assert sum("multi_source" in case.categories for case in cases) >= 1
    assert all(case.expected_answer_points or case.no_support for case in cases)


def test_case_validation_rejects_invalid_multisource_points() -> None:
    cases = load_evaluation_cases(_DATASET)
    multi = next(case for case in cases if "multi_source" in case.categories)
    multi.expected_answer_points = [
        {"point": "one point", "source": "same.txt"},
        {"point": "another point", "source": "same.txt"},
    ]

    with pytest.raises(ValueError):
        validate_evaluation_cases(cases)


def test_successful_run_evidence_classification_is_mutually_exclusive() -> None:
    confirmed = SuccessfulRunEvidence(
        classification="confirmed",
        revision="a" * 40,
        working_tree="clean",
        case_id="orchard-hives",
        request_id="r" * 32,
        trace_id="t" * 32,
        trace_url=None,
        destination="http://127.0.0.1:3000",
        execution_time={
            "start": "2026-01-01T00:00:00Z",
            "end": "2026-01-01T00:00:01Z",
        },
        inspection_time="2026-01-01T00:00:02Z",
        answer_status="complete",
        citations=({"filename": "orchard.txt", "chunk_id": "0"},),
        observation_coverage={"root": True},
        retained_evidence="sanitized-summary.txt",
        scope_and_limitations="one authorized request",
        blockers=(),
        approvals={
            "model_run": True,
            "destination_export": True,
            "metadata_scope": True,
            "evaluation_fields": True,
            "inspection": True,
            "retention": True,
        },
        persistence_status="confirmed",
        coverage_status="complete",
    )
    assert validate_successful_run_evidence(confirmed) == "confirmed"

    lost = replace(
        confirmed,
        classification="failed",
        coverage_status="incomplete",
        retained_evidence=None,
    )
    assert validate_successful_run_evidence(lost) == "failed"

    missing = replace(
        confirmed,
        classification="unverified",
        persistence_status="unconfirmed",
        trace_id=None,
    )
    assert validate_successful_run_evidence(missing) == "unverified"

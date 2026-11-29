import json
from pathlib import Path

import pytest

from scripts import rag_evaluation_report as report

METRICS = (
    "Recall@k",
    "Precision@k",
    "Hit Rate@k",
    "MRR",
    "nDCG",
    "context relevance",
    "chunk coverage",
    "faithfulness/groundedness",
    "answer relevance",
    "context utilization",
    "citation correctness",
    "citation completeness",
    "unsupported-claim rate",
    "correctness against expected answer points",
    "abstention quality",
    "human preference or rubric score",
    "task success rate",
    "tool/retrieval failure rate",
    "number of retries",
    "trace completeness",
    "step latency",
    "end-to-end latency",
    "cost/token usage",
    "upload success rate",
    "indexing latency",
    "query throughput",
    "error rate",
    "resource usage",
    "prompt-injection detection rate",
    "data leakage checks",
    "secret exposure",
    "PII handling",
)


def _readiness(**changes: object) -> dict[str, object]:
    result: dict[str, object] = {
        "implementation": "verified",
        "testing": "verified",
        "revision_match": True,
        "confirmed": False,
        "test_outcome": "failed",
    }
    result.update(changes)
    return result


def _payload() -> dict[str, object]:
    return {
        "readiness": _readiness(),
        "sections": {
            "scope": "Synthetic scope",
            "evidence": "Synthetic evidence",
            "data_quality": "No reviewed outcomes",
            "privacy": "Synthetic data only",
            "experiments": "Collect reviewed outcomes",
        },
        "read_failures": ["Optional synthetic input unavailable"],
        "metrics": [
            {
                "metric": metric,
                "status": "Unavailable",
                "guidance": "Collect appropriate evidence.",
            }
            for metric in METRICS
        ],
    }


def _measured(
    metric: str, retrieval: dict[str, object] | None = None
) -> dict[str, object]:
    return {
        "metric": metric,
        "status": "Measured",
        "result": "0.5" if metric == "Precision@k" else "1.0",
        "sample_size": 1,
        "method": "Reviewed synthetic observations",
        "limitations": "One synthetic case",
        "sources": [
            {
                "reference": "Source A",
                "evidence_type": "human review",
                "scope": "one synthetic case",
                "disclosure_permitted": True,
            }
        ],
        "retrieval": retrieval,
    }


def _retrieval(**changes: object) -> dict[str, object]:
    case: dict[str, object] = {
        "ranking": [1, 0],
        "ranking_complete": True,
        "cutoff": 2,
        "relevant_total": 1,
        "ideal_grades": [1, 0],
        "context_grades": [1, 0],
    }
    case.update(changes)
    return {
        "granularity": "chunk",
        "pool_scope": "fully judged synthetic pool",
        "cases": [case],
    }


def _replace_metric(payload: dict[str, object], entry: dict[str, object]) -> None:
    metrics = payload["metrics"]
    assert isinstance(metrics, list)
    index = METRICS.index(str(entry["metric"]))
    metrics[index] = entry


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({}, "ready"),
        ({"revision_match": False}, "confirmation_required"),
        ({"revision_match": False, "confirmed": True}, "ready"),
        ({"testing": "unknown", "test_outcome": "unknown"}, "confirmation_required"),
        ({"implementation": "not_done", "confirmed": True}, "blocked"),
        ({"testing": "not_done", "confirmed": True}, "blocked"),
    ],
)
def test_readiness_does_not_confuse_confirmation_or_failed_run_with_pass(
    fields: dict[str, object], expected: str
) -> None:
    result = report.check_readiness(_readiness(**fields))
    assert result["decision"] == expected
    assert result["test_outcome"] == fields.get("test_outcome", "failed")


def test_confirmation_does_not_hide_unverified_prerequisites() -> None:
    payload = _payload()
    payload["readiness"] = _readiness(implementation="unknown", confirmed=True)
    assert "relied on evaluator confirmation" in report.render_report(payload)
    with pytest.raises(report.ReportError, match="structured input"):
        report.check_readiness(_readiness(testing="unknown", confirmed=True))


def test_metric_inventory_privacy_and_status_validation() -> None:
    payload = _payload()
    report.render_report(payload)
    metrics = payload["metrics"]
    assert isinstance(metrics, list)
    metrics.pop()
    with pytest.raises(report.ReportError, match="metric inventory"):
        report.render_report(payload)

    payload = _payload()
    measured = _measured("answer relevance")
    measured["sources"] = [
        {
            "reference": "private",
            "evidence_type": "human review",
            "scope": "test",
            "disclosure_permitted": False,
        }
    ]
    _replace_metric(payload, measured)
    with pytest.raises(report.ReportError, match="disclosure"):
        report.render_report(payload)

    measured["sources"] = []
    with pytest.raises(report.ReportError, match="source"):
        report.render_report(payload)

    payload = _payload()
    _replace_metric(
        payload,
        {
            "metric": "answer relevance",
            "status": "Not applicable",
            "guidance": "Not relevant.",
        },
    )
    assert "| answer relevance | Not applicable |" in report.render_report(payload)


def test_blank_required_report_content_is_rejected() -> None:
    payload = _payload()
    payload["sections"] = {
        "scope": " ",
        "evidence": "Evidence",
        "data_quality": "Limitations",
        "privacy": "Privacy",
        "experiments": "Experiments",
    }
    with pytest.raises(report.ReportError, match="structured input"):
        report.render_report(payload)


@pytest.mark.parametrize(
    ("metric", "changes"),
    [
        ("Precision@k", {"ranking": [1, None]}),
        ("Hit Rate@k", {"ranking": [0, None]}),
        ("Recall@k", {"relevant_total": None}),
        ("chunk coverage", {"relevant_total": None}),
        ("MRR", {"ranking": [None, 1]}),
        ("nDCG", {"ideal_grades": None}),
        ("context relevance", {"context_grades": [None]}),
    ],
)
def test_insufficient_retrieval_inputs_are_unavailable(
    metric: str, changes: dict[str, object]
) -> None:
    payload = _payload()
    _replace_metric(payload, _measured(metric, _retrieval(**changes)))
    output = report.render_report(payload)
    line = next(
        line for line in output.splitlines() if line.startswith(f"| {metric} |")
    )
    assert "| Unavailable |" in line
    assert "Collect" in line
    assert "| 1.0 |" not in line


@pytest.mark.parametrize(
    "metric",
    [
        "Recall@k",
        "Precision@k",
        "Hit Rate@k",
        "MRR",
        "nDCG",
        "context relevance",
        "chunk coverage",
    ],
)
def test_sufficient_retrieval_inputs_remain_measured(metric: str) -> None:
    payload = _payload()
    _replace_metric(payload, _measured(metric, _retrieval()))
    output = report.render_report(payload)
    line = next(
        line for line in output.splitlines() if line.startswith(f"| {metric} |")
    )
    expected = "0.5" if metric == "Precision@k" else "1.0"
    assert f"| Measured | {expected} |" in line


def test_hit_can_be_known_without_classifying_unjudged_as_irrelevant() -> None:
    payload = _payload()
    _replace_metric(payload, _measured("Hit Rate@k", _retrieval(ranking=[1, None])))
    output = report.render_report(payload)
    assert "| Hit Rate@k | Measured |" in output


def test_ndcg_ideal_must_cover_judgments_beyond_cutoff() -> None:
    payload = _payload()
    _replace_metric(
        payload,
        _measured(
            "nDCG",
            _retrieval(ranking=[0, 0, 3], cutoff=2, ideal_grades=[1, 0]),
        ),
    )
    line = next(
        line
        for line in report.render_report(payload).splitlines()
        if line.startswith("| nDCG |")
    )
    assert "| Unavailable |" in line
    assert "conflict" in line.lower()


@pytest.mark.parametrize(
    ("ranking", "ideal_grades", "status"),
    [
        ([3, 2], [3, 1], "Unavailable"),
        ([3, None, 2], [3, 1], "Unavailable"),
        ([3, 2], [3], "Measured"),
        ([3, 2, 1], [3, 2], "Measured"),
    ],
)
def test_ndcg_checks_supplied_ideal_tail_without_inventing_missing_positions(
    ranking: list[int | None], ideal_grades: list[int], status: str
) -> None:
    payload = _payload()
    _replace_metric(
        payload,
        _measured(
            "nDCG",
            _retrieval(ranking=ranking, cutoff=1, ideal_grades=ideal_grades),
        ),
    )
    line = next(
        line
        for line in report.render_report(payload).splitlines()
        if line.startswith("| nDCG |")
    )
    assert f"| {status} |" in line
    if status == "Unavailable":
        assert "conflict" in line.lower()


@pytest.mark.parametrize("metric", ["Recall@k", "chunk coverage", "nDCG"])
def test_excluded_case_needs_no_ranking_when_other_cases_are_sufficient(
    metric: str,
) -> None:
    payload = _payload()
    retrieval = _retrieval()
    cases = retrieval["cases"]
    assert isinstance(cases, list)
    cases.append(
        {"ranking": None, "ideal_grades": [0, 0]}
        if metric == "nDCG"
        else {"ranking": None, "relevant_total": 0}
    )
    _replace_metric(payload, _measured(metric, retrieval))
    line = next(
        line
        for line in report.render_report(payload).splitlines()
        if line.startswith(f"| {metric} |")
    )
    assert "| Measured |" in line
    assert "excluded undefined denominators: 1" in line
    assert "evaluated cases: 1" in line


@pytest.mark.parametrize("metric", ["Recall@k", "chunk coverage", "nDCG"])
def test_excluded_case_with_relevant_judgment_is_a_conflict(metric: str) -> None:
    payload = _payload()
    retrieval = _retrieval()
    cases = retrieval["cases"]
    assert isinstance(cases, list)
    cases.append(
        {
            "ranking": [0, 1],
            "ranking_complete": True,
            "cutoff": 1,
            **({"ideal_grades": [0]} if metric == "nDCG" else {"relevant_total": 0}),
        }
    )
    _replace_metric(payload, _measured(metric, retrieval))
    line = next(
        line
        for line in report.render_report(payload).splitlines()
        if line.startswith(f"| {metric} |")
    )
    assert "| Unavailable |" in line
    assert "conflict" in line.lower()


def test_recall_relevant_total_must_cover_judgments_beyond_cutoff() -> None:
    payload = _payload()
    _replace_metric(
        payload,
        _measured(
            "Recall@k", _retrieval(ranking=[1, 1, 1], cutoff=2, relevant_total=2)
        ),
    )
    line = next(
        line
        for line in report.render_report(payload).splitlines()
        if line.startswith("| Recall@k |")
    )
    assert "| Unavailable |" in line
    assert "conflict" in line.lower()


@pytest.mark.parametrize(
    ("metric", "changes"),
    [
        ("Recall@k", {"ranking": None}),
        ("Precision@k", {"ranking": [0], "ranking_complete": False}),
        ("Hit Rate@k", {"ranking": [1], "ranking_complete": False}),
        ("MRR", {"ranking": [0], "ranking_complete": False}),
        ("nDCG", {"ranking": [0], "ranking_complete": False}),
        ("chunk coverage", {"ranking_complete": False}),
        ("context relevance", {"ranking": None}),
    ],
)
def test_missing_or_incomplete_rankings_are_unavailable_with_guidance(
    metric: str, changes: dict[str, object]
) -> None:
    payload = _payload()
    _replace_metric(payload, _measured(metric, _retrieval(**changes)))
    line = next(
        line
        for line in report.render_report(payload).splitlines()
        if line.startswith(f"| {metric} |")
    )
    assert "| Unavailable |" in line
    assert "Collect" in line


@pytest.mark.parametrize("flag", ["pending_review", "unresolved_conflict"])
def test_zero_denominator_and_unresolved_review_are_not_passed(flag: str) -> None:
    payload = _payload()
    _replace_metric(
        payload, _measured("Recall@k", _retrieval(ranking=[0, 0], relevant_total=0))
    )
    result = report.render_report(payload)
    assert "| Recall@k | Unavailable |" in result
    assert "excluded undefined denominators: 1" in result
    assert "Optional synthetic input unavailable" in result
    assert "failed" in result

    payload = _payload()
    measured = _measured("citation correctness")
    measured[flag] = True
    _replace_metric(payload, measured)
    with pytest.raises(report.ReportError, match="review"):
        report.render_report(payload)


def test_flush_alone_does_not_confirm_delivery() -> None:
    payload = _payload()
    payload["trace_delivery"] = {
        "confirmed": True,
        "destination_evidence": False,
    }
    with pytest.raises(report.ReportError, match="delivery"):
        report.render_report(payload)


def test_publish_requires_readiness_and_preserves_appearing_target(
    tmp_path: Path,
) -> None:
    target = tmp_path / "report.md"
    absent = report.snapshot(target)
    target.write_text("other writer", encoding="utf-8")
    with pytest.raises(report.ReportError, match="changed"):
        report.publish(target, _payload(), absent, approved=False)
    assert target.read_text(encoding="utf-8") == "other writer"

    payload = _payload()
    payload["readiness"] = _readiness(revision_match=False)
    with pytest.raises(report.ReportError, match="readiness"):
        report.publish(target, payload, report.snapshot(target), approved=True)
    assert target.read_text(encoding="utf-8") == "other writer"


def test_approval_is_bound_to_snapshot_and_failed_replace_preserves_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "report.md"
    target.write_text("original", encoding="utf-8")
    old = report.snapshot(target)
    with pytest.raises(report.ReportError, match="approval"):
        report.publish(target, _payload(), old, approved=False)
    target.write_text("changed", encoding="utf-8")
    with pytest.raises(report.ReportError, match="changed"):
        report.publish(target, _payload(), old, approved=True)

    current = report.snapshot(target)

    def fail_replace(*_args: object) -> None:
        raise OSError("private failure")

    monkeypatch.setattr(report.os, "replace", fail_replace)
    with pytest.raises(report.ReportError, match="publication"):
        report.publish(target, _payload(), current, approved=True)
    assert target.read_text(encoding="utf-8") == "changed"
    assert list(tmp_path.iterdir()) == [target]


def test_staging_failure_preserves_existing_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "report.md"
    target.write_text("original", encoding="utf-8")
    current = report.snapshot(target)

    def fail_sync(_fd: int) -> None:
        raise OSError("private failure")

    monkeypatch.setattr(report.os, "fsync", fail_sync)
    with pytest.raises(report.ReportError, match="publication"):
        report.publish(target, _payload(), current, approved=True)
    assert target.read_text(encoding="utf-8") == "original"
    assert list(tmp_path.iterdir()) == [target]


def test_publication_creates_and_replaces_after_approval(tmp_path: Path) -> None:
    target = tmp_path / "report.md"
    report.publish(target, _payload(), report.snapshot(target), approved=False)
    assert "# RAG Evaluation Report" in target.read_text(encoding="utf-8")
    target.write_text("approved old version", encoding="utf-8")
    report.publish(target, _payload(), report.snapshot(target), approved=True)
    assert "# RAG Evaluation Report" in target.read_text(encoding="utf-8")
    assert list(tmp_path.iterdir()) == [target]


def test_target_created_during_no_clobber_publication_is_preserved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "report.md"
    original_link = report.os.link

    def competing_link(source: str | Path, destination: str | Path) -> None:
        target.write_text("competing report", encoding="utf-8")
        original_link(source, destination)

    monkeypatch.setattr(report.os, "link", competing_link)
    with pytest.raises(report.ReportError, match="changed"):
        report.publish(target, _payload(), report.snapshot(target), approved=False)
    assert target.read_text(encoding="utf-8") == "competing report"
    assert list(tmp_path.iterdir()) == [target]


def test_no_clobber_publication_and_unsupported_link(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "report.md"
    absent = report.snapshot(target)

    def fail_link(*_args: object) -> None:
        raise OSError("unsupported")

    monkeypatch.setattr(report.os, "link", fail_link)
    with pytest.raises(report.ReportError, match="publication"):
        report.publish(target, _payload(), absent, approved=False)
    assert not target.exists()
    assert list(tmp_path.iterdir()) == []


def test_skill_metadata_and_helper_wiring() -> None:
    skill = Path(".agents/skills/rag-evaluation-report/SKILL.md").read_text(
        encoding="utf-8"
    )
    assert "user-invocable: true" in skill
    assert "disable-model-invocation: true" in skill
    assert "scripts.rag_evaluation_report" in skill


def test_cli_readiness_accepts_json_without_echoing_input(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import io

    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(_readiness())))
    assert report.main(["readiness"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["decision"] == "ready"


def test_cli_publishes_only_to_its_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import io

    target = tmp_path / "report.md"
    monkeypatch.setattr(report, "TARGET", target)
    request = {
        "report": _payload(),
        "snapshot": report.snapshot(target),
        "approved": False,
    }
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(request)))
    assert report.main(["publish"]) == 0
    assert json.loads(capsys.readouterr().out) == {"status": "written"}
    assert target.read_text(encoding="utf-8").startswith("# RAG Evaluation Report")

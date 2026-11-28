import time
from pathlib import Path

import pytest

from app.config import AppConfig
from app.question_jobs import (
    QuestionJobRegistry,
    QuestionRequest,
    run_question_request,
)
from app.question_workflow import AnswerOutcome, Citation, SupportedClaim
from app.retrieval import VersionedEvidence, new_operation_id
from app.storage import Chunk, SQLiteKnowledgeStore


def _delayed_outcome(delay: float) -> AnswerOutcome:
    time.sleep(delay)
    return AnswerOutcome(status="complete")


def test_registry_rejects_overlap_and_correlates_results() -> None:
    registry = QuestionJobRegistry(worker_timeout=10)

    assert registry.submit("session", "request-1", _delayed_outcome, 0.3)
    assert not registry.submit("session", "request-2", _delayed_outcome, 0)
    assert registry.poll("session", "request-2") is None

    deadline = time.monotonic() + 10
    snapshot = registry.poll("session", "request-1")
    while snapshot is not None and snapshot.state == "running":
        assert time.monotonic() < deadline
        time.sleep(0.05)
        snapshot = registry.poll("session", "request-1")

    assert snapshot is not None
    assert snapshot.request_id == "request-1"
    assert snapshot.state == "complete"
    assert snapshot.outcome == AnswerOutcome(status="complete")


def test_worker_deadline_terminates_and_marks_failure() -> None:
    registry = QuestionJobRegistry(worker_timeout=0.1)

    assert registry.submit("session", "request", _delayed_outcome, 2)
    time.sleep(0.15)
    snapshot = registry.poll("session", "request")

    assert snapshot is not None
    assert snapshot.state == "failed"
    assert snapshot.outcome == AnswerOutcome(
        status="failed", error_code="worker_timeout"
    )


def test_empty_index_returns_no_knowledge_without_loading_embeddings(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    def unexpected_embeddings(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("Empty knowledge must not initialize embeddings.")

    monkeypatch.setattr("app.embeddings.LocalEmbeddings", unexpected_embeddings)
    config = AppConfig(
        knowledge_dir=tmp_path / "knowledge",
        model_cache_dir=tmp_path / "models",
        embedding_model="test-embedding",
        answer_model="test-answer-model",
        ollama_host="http://127.0.0.1:11434",
        ollama_executable="ollama",
        trace_host=None,
        trace_public_key=None,
        trace_secret_key=None,
    )

    outcome = run_question_request(
        QuestionRequest(
            request_id=new_operation_id(),
            question="What is in this empty index?",
            config=config,
        )
    )

    assert outcome.status == "no_knowledge"
    assert outcome.error_code is None


def test_source_changed_during_generation_is_removed_before_publication(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    config = AppConfig(
        knowledge_dir=tmp_path / "knowledge",
        model_cache_dir=tmp_path / "models",
        embedding_model="test-embedding",
        answer_model="test-answer-model",
        ollama_host="http://127.0.0.1:11434",
        ollama_executable="ollama",
        trace_host=None,
        trace_public_key=None,
        trace_secret_key=None,
    )
    store = SQLiteKnowledgeStore(config.knowledge_dir / "knowledge.sqlite3")
    store.replace(
        "facts.txt",
        "test-embedding-v1",
        [Chunk("0", "The lake is north.", (1.0, 0.0), None)],
    )

    class StubEmbeddings:
        model_id = "test-embedding-v1"
        dimension = 2
        max_tokens = 32

        def __init__(
            self,
            _model_name: str,
            _cache_dir: Path,
            *,
            local_files_only: bool,
        ) -> None:
            assert local_files_only

        def token_count(self, text: str) -> int:
            return len(text.split()) + 2

        def embed(self, texts: list[str]) -> list[list[float]]:
            return [[1.0, 0.0] for _ in texts]

    class StubModel:
        def validate_model(self) -> None:
            pass

    class StubWorkflow:
        def __init__(self, _model: StubModel) -> None:
            pass

        def run(
            self,
            _question: str,
            evidence: list[VersionedEvidence],
            *,
            trace_operation: object | None = None,
        ) -> AnswerOutcome:
            citation_source = evidence[0]
            store.replace(
                "facts.txt",
                "test-embedding-v1",
                [Chunk("0", "The lake is south.", (1.0, 0.0), None)],
            )
            return AnswerOutcome(
                status="complete",
                supported_claims=[
                    SupportedClaim(
                        "The lake is north.",
                        [
                            Citation(
                                filename=citation_source.evidence.filename,
                                chunk_id=citation_source.evidence.chunk_id,
                                revision=citation_source.revision,
                                digest=citation_source.digest,
                                document_id=citation_source.document_id,
                            )
                        ],
                    )
                ],
            )

    monkeypatch.setattr("app.embeddings.LocalEmbeddings", StubEmbeddings)
    monkeypatch.setattr("app.local_model.get_local_model", lambda _config: StubModel())
    monkeypatch.setattr("app.question_jobs.QuestionWorkflow", StubWorkflow)

    outcome = run_question_request(
        QuestionRequest(
            request_id=new_operation_id(),
            question="Where is the lake?",
            config=config,
        )
    )

    assert outcome.status == "abstained"
    assert outcome.supported_claims == []
    assert "source changed" in (outcome.missing_explanation or "")

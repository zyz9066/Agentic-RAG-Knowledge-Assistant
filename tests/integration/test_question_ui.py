from pathlib import Path
from typing import ClassVar, Self

import pytest
from streamlit import config as streamlit_config
from streamlit.testing.v1 import AppTest

from app import embeddings
from app.question_jobs import JobSnapshot
from app.question_workflow import AnswerOutcome, Citation, SupportedClaim
from app.retrieval import new_operation_id, retrieve_versioned
from app.storage import Chunk, SQLiteKnowledgeStore

pytestmark = pytest.mark.allow_loopback
_APP = Path(__file__).parents[2] / "app" / "ui.py"


class StubLocalEmbeddings:
    model_id = "test-embedding-v1"
    dimension = 16
    max_tokens = 32
    sends_text_externally = False
    provider_id = "local-fake"
    data_description = "Document text is processed locally."
    instances: ClassVar[list["StubLocalEmbeddings"]] = []

    def __init__(self, _model_name: str, _cache_dir: Path) -> None:
        self.calls: list[list[str]] = []
        self.instances.append(self)

    def token_count(self, text: str) -> int:
        return len(text.split()) + 2

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(texts.copy())
        return [[1.0] + [0.0] * (self.dimension - 1) for _ in texts]


@pytest.fixture(autouse=True)
def _loopback_streamlit_config():
    previous = streamlit_config.get_option("server.address")
    streamlit_config.set_option("server.address", "127.0.0.1")
    yield
    streamlit_config.set_option("server.address", previous)


def _configure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("STREAMLIT_SERVER_ADDRESS", "127.0.0.1")
    monkeypatch.setenv("KNOWLEDGE_DIR", str(tmp_path / "knowledge"))
    monkeypatch.setenv("EMBEDDING_CACHE_DIR", str(tmp_path / "models"))
    monkeypatch.delenv("LANGFUSE_HOST", raising=False)
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)
    monkeypatch.setattr(embeddings, "LocalEmbeddings", StubLocalEmbeddings)


def test_ask_questions_is_separate_and_does_not_run_on_rerun(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _configure(monkeypatch, tmp_path)
    app = AppTest.from_file(str(_APP)).run()
    assert not app.exception

    app.segmented_control(key="app_view").set_value("Ask questions").run()

    assert not app.exception
    assert app.text_area(key="question_input")
    assert not app.button(key="submit_question").value


def test_blank_question_never_starts_a_workflow(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _configure(monkeypatch, tmp_path)
    app = AppTest.from_file(str(_APP)).run()
    app.segmented_control(key="app_view").set_value("Ask questions").run()
    app.button(key="submit_question").click().run()

    assert not app.exception
    assert any("Enter a question" in item.value for item in app.info)


@pytest.mark.parametrize("blank_question", ["", " \n\t "])
def test_blank_submission_clears_previous_failure_and_trace_warning(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, blank_question: str
) -> None:
    _configure(monkeypatch, tmp_path)
    app = AppTest.from_file(str(_APP)).run()
    app.segmented_control(key="app_view").set_value("Ask questions").run()
    app.session_state["question_request_id"] = "previous-request"
    app.session_state["question_submitted_text"] = "Previous question"
    app.session_state["question_outcome"] = AnswerOutcome(
        status="failed",
        error_code="workflow_failed",
        trace_warnings=("Previous request trace warning",),
    )
    app.text_area(key="question_input").set_value(blank_question).run()
    assert app.error
    assert any("previous-request" in item.value for item in app.caption)

    app.button(key="submit_question").click().run()

    assert not app.exception
    assert any("Enter a question" in item.value for item in app.info)
    assert not app.error
    assert all("previous-request" not in item.value for item in app.caption)
    assert all("Previous request trace warning" != item.value for item in app.warning)
    assert not app.session_state.get("question_outcome")
    assert not app.session_state.get("question_request_id")
    assert not app.session_state.get("question_submitted_text")
    app.run()
    assert not app.exception
    assert not app.error


def test_input_edit_does_not_repeat_or_submit_question(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _configure(monkeypatch, tmp_path)
    app = AppTest.from_file(str(_APP)).run()
    app.segmented_control(key="app_view").set_value("Ask questions").run()
    app.text_area(key="question_input").set_value("A question").run()

    assert not app.exception
    assert not app.session_state.get("question_request_id")
    assert not app.button(key="submit_question").value


@pytest.mark.parametrize("runtime_error", [None, "local_model_unavailable"])
def test_submission_emits_progress_before_startup_and_clears_it_afterward(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    runtime_error: str | None,
) -> None:
    from streamlit.proto.ForwardMsg_pb2 import ForwardMsg
    from streamlit.runtime.scriptrunner_utils.script_run_context import ScriptRunContext

    from app.config import AppConfig

    _configure(monkeypatch, tmp_path)
    store = SQLiteKnowledgeStore(tmp_path / "knowledge" / "knowledge.sqlite3")
    store.replace(
        "facts.txt",
        "test-embedding-v1",
        [Chunk("0", "A test fact.", (1.0,) + (0.0,) * 15, None)],
    )
    alerts: list[str] = []
    original_enqueue = ScriptRunContext.enqueue

    def record_enqueue(context: ScriptRunContext, message: ForwardMsg) -> None:
        original_enqueue(context, message)
        if message.HasField("delta") and message.delta.new_element.HasField("alert"):
            alerts.append(message.delta.new_element.alert.body)

    def ensure_runtime(_config: AppConfig) -> str | None:
        return runtime_error

    class Registry:
        def submit(self, *_args: object) -> bool:
            return True

        def poll(self, session_id: str, request_id: str) -> JobSnapshot:
            if runtime_error is not None:
                return JobSnapshot(
                    session_id,
                    request_id,
                    "failed",
                    AnswerOutcome(status="failed", error_code=runtime_error),
                )
            return JobSnapshot(session_id, request_id, "running", None)

    registry = Registry()
    monkeypatch.setattr(ScriptRunContext, "enqueue", record_enqueue)
    monkeypatch.setattr("app.local_model.ensure_ollama_runtime", ensure_runtime)
    monkeypatch.setattr("app.question_jobs.get_question_job_registry", lambda: registry)
    app = AppTest.from_file(str(_APP)).run()
    app.segmented_control(key="app_view").set_value("Ask questions").run()
    app.text_area(key="question_input").set_value("A question").run()
    app.button(key="submit_question").click().run()

    assert not app.exception
    if runtime_error is not None:
        assert all("Preparing your question..." not in item.value for item in app.info)
        assert any(
            "local answer model is unavailable" in item.value for item in app.error
        )
        assert all("Processing your question..." not in item.value for item in app.info)
    else:
        assert any(
            "Preparing your question..." in item.value
            or "Processing your question..." in item.value
            for item in app.info
        )


def test_consecutive_questions_reuse_app_owned_runtime_and_registry(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from app import local_model, question_jobs
    from app.local_model import LocalModelError, OllamaRuntimeManager
    from app.question_jobs import QuestionRequest

    _configure(monkeypatch, tmp_path)
    store = SQLiteKnowledgeStore(tmp_path / "knowledge" / "knowledge.sqlite3")
    store.replace(
        "facts.txt",
        "test-embedding-v1",
        [Chunk("0", "A test fact.", (1.0,) + (0.0,) * 15, None)],
    )
    starts: list[object] = []
    requests: list[QuestionRequest] = []
    registries: list[object] = []

    class FakeRuntime:
        def __init__(self, _executable: str, _host: str) -> None:
            self.is_running = False

        def __enter__(self) -> Self:
            if starts:
                raise LocalModelError(
                    "Port already occupied", "local_model_config_invalid"
                )
            starts.append(self)
            self.is_running = True
            return self

        def __exit__(self, *_args: object) -> None:
            self.is_running = False

    class FakeRegistry:
        def __init__(self) -> None:
            registries.append(self)

        def submit(
            self,
            _session_id: str,
            _request_id: str,
            _worker: object,
            request: QuestionRequest,
        ) -> bool:
            requests.append(request)
            return True

        def poll(self, session_id: str, request_id: str) -> JobSnapshot:
            return JobSnapshot(
                session_id,
                request_id,
                "no_knowledge",
                AnswerOutcome(status="no_knowledge"),
            )

    monkeypatch.setattr("app.local_model.OllamaRuntime", FakeRuntime)
    manager = OllamaRuntimeManager()
    monkeypatch.setattr(local_model, "_runtime_manager", manager)
    monkeypatch.setattr(question_jobs, "_shared_registry", None)
    monkeypatch.setattr("app.question_jobs.QuestionJobRegistry", FakeRegistry)

    app = AppTest.from_file(str(_APP)).run()
    app.segmented_control(key="app_view").set_value("Ask questions").run()
    for question in ("First question", "Second question"):
        app.text_area(key="question_input").set_value(question).run()
        app.button(key="submit_question").click().run()
        assert not app.exception

    second_session = AppTest.from_file(str(_APP)).run()
    second_session.segmented_control(key="app_view").set_value("Ask questions").run()
    second_session.text_area(key="question_input").set_value("Another session").run()
    second_session.button(key="submit_question").click().run()
    assert not second_session.exception

    assert len(requests) == 3
    assert all(request.runtime_error_code is None for request in requests)
    assert len(starts) == 1
    assert len(registries) == 1
    manager.close()


@pytest.mark.parametrize("second_question", ["Second question", " \n\t "])
def test_active_question_shows_progress_and_rejects_another_submission(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    second_question: str,
) -> None:
    _configure(monkeypatch, tmp_path)

    class RunningRegistry:
        def __init__(self) -> None:
            self.accepted_request_id: str | None = None
            self.submission_attempts: list[str] = []
            self.poll_requests: list[tuple[str, str]] = []
            self.complete = False

        def submit(
            self,
            _session_id: str,
            request_id: str,
            *_args: object,
        ) -> bool:
            self.submission_attempts.append(request_id)
            if self.accepted_request_id is not None:
                return False
            self.accepted_request_id = request_id
            return True

        def poll(self, session_id: str, request_id: str) -> JobSnapshot | None:
            self.poll_requests.append((session_id, request_id))
            if request_id != self.accepted_request_id:
                return None
            if self.complete:
                return JobSnapshot(
                    session_id,
                    request_id,
                    "no_knowledge",
                    AnswerOutcome(status="no_knowledge"),
                )
            if len(self.poll_requests) > 4:
                return JobSnapshot(
                    session_id,
                    request_id,
                    "failed",
                    AnswerOutcome(status="failed", error_code="workflow_failed"),
                )
            return JobSnapshot(session_id, request_id, "running", None)

    registry = RunningRegistry()
    monkeypatch.setattr("app.question_jobs.get_question_job_registry", lambda: registry)

    app = AppTest.from_file(str(_APP)).run()
    app.segmented_control(key="app_view").set_value("Ask questions").run()
    app.text_area(key="question_input").set_value("First question").run()
    app.button(key="submit_question").click().run()

    assert not app.exception
    assert any(
        "Preparing your question..." in item.value
        or "Processing your question..." in item.value
        for item in app.info
    )
    assert len(registry.poll_requests) == 1
    first_request_id = registry.accepted_request_id
    assert first_request_id is not None
    assert app.session_state["question_request_id"] == first_request_id

    app.text_area(key="question_input").set_value(second_question).run()
    app.button(key="submit_question").click().run()

    assert not app.exception
    assert len(registry.submission_attempts) == (2 if second_question.strip() else 1)
    assert len(registry.poll_requests) == 3
    assert all(
        request_id == first_request_id for _, request_id in registry.poll_requests
    )
    assert app.session_state["question_request_id"] == first_request_id
    prompt = (
        "A question is already processing"
        if second_question.strip()
        else "Enter a question"
    )
    assert any(prompt in item.value for item in app.info)

    registry.complete = True
    app.run()

    assert not app.exception
    assert app.session_state["question_request_id"] == first_request_id
    assert any("No indexed knowledge is available." in item.value for item in app.info)


def test_displayed_claim_is_removed_after_source_changes_on_app_rerun(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _configure(monkeypatch, tmp_path)
    database = tmp_path / "knowledge" / "knowledge.sqlite3"
    store = SQLiteKnowledgeStore(database)
    store.replace(
        "facts.txt",
        "test-embedding-v1",
        [Chunk("0", "The lake is north.", (1.0,) + (0.0,) * 15, None)],
    )
    evidence = retrieve_versioned(
        store,
        StubLocalEmbeddings("unused", tmp_path),
        "Where is the lake?",
        5,
        new_operation_id(),
    )[0]
    citation = Citation(
        filename=evidence.evidence.filename,
        chunk_id=evidence.evidence.chunk_id,
        revision=evidence.revision,
        digest=evidence.digest,
        document_id=evidence.document_id,
    )
    app = AppTest.from_file(str(_APP)).run()
    app.segmented_control(key="app_view").set_value("Ask questions").run()
    app.session_state["question_request_id"] = "request"
    app.session_state["question_outcome"] = AnswerOutcome(
        status="complete",
        supported_claims=[
            SupportedClaim("The lake is north.", [citation]),
        ],
    )

    store.replace(
        "facts.txt",
        "test-embedding-v1",
        [Chunk("0", "The lake is south.", (1.0,) + (0.0,) * 15, None)],
    )
    app.run()

    outcome = app.session_state["question_outcome"]
    assert outcome.status == "abstained"
    assert outcome.supported_claims == []
    assert "source changed" in outcome.missing_explanation


@pytest.mark.parametrize("interaction", ["question-edit", "navigation", "submission"])
def test_state_changing_question_interactions_refresh_citations(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    interaction: str,
) -> None:
    _configure(monkeypatch, tmp_path)
    store = SQLiteKnowledgeStore(tmp_path / "knowledge" / "knowledge.sqlite3")
    store.replace(
        "facts.txt",
        "test-embedding-v1",
        [Chunk("0", "The lake is north.", (1.0,) + (0.0,) * 15, None)],
    )
    evidence = retrieve_versioned(
        store,
        StubLocalEmbeddings("unused", tmp_path),
        "Where is the lake?",
        5,
        new_operation_id(),
    )[0]
    citation = Citation(
        filename=evidence.evidence.filename,
        chunk_id=evidence.evidence.chunk_id,
        revision=evidence.revision,
        digest=evidence.digest,
        document_id=evidence.document_id,
    )
    app = AppTest.from_file(str(_APP)).run()
    app.segmented_control(key="app_view").set_value("Ask questions").run()
    app.session_state["question_request_id"] = "request"
    app.session_state["question_outcome"] = AnswerOutcome(
        status="complete",
        supported_claims=[
            SupportedClaim("The lake is north.", [citation]),
        ],
    )
    store.replace(
        "facts.txt",
        "test-embedding-v1",
        [Chunk("0", "The lake is south.", (1.0,) + (0.0,) * 15, None)],
    )

    if interaction == "question-edit":
        app.text_area(key="question_input").set_value("Edited question").run()
    elif interaction == "submission":
        app.button(key="submit_question").click().run()
    else:
        app.segmented_control(key="app_view").set_value("Upload").run()

    assert not app.exception
    if interaction == "submission":
        assert app.session_state.get("question_outcome") is None
        assert not app.session_state.get("question_request_id")
        assert any("Enter a question" in item.value for item in app.info)
        assert all("The lake is north." != item.value for item in app.text)
        return
    outcome = app.session_state["question_outcome"]
    assert outcome.status == "abstained"
    assert outcome.supported_claims == []
    assert "source changed" in outcome.missing_explanation
    assert app.session_state["question_request_id"] == "request"
    if interaction == "question-edit":
        assert not app.button(key="submit_question").value


def test_supported_claims_render_readable_source_references(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _configure(monkeypatch, tmp_path)
    store = SQLiteKnowledgeStore(tmp_path / "knowledge" / "knowledge.sqlite3")
    store.replace(
        "facts.txt",
        "test-embedding-v1",
        [Chunk("0", "The lake is north.", (1.0,) + (0.0,) * 15, None)],
    )
    evidence = retrieve_versioned(
        store,
        StubLocalEmbeddings("unused", tmp_path),
        "Where is the lake?",
        5,
        new_operation_id(),
    )[0]
    citation = Citation(
        filename=evidence.evidence.filename,
        chunk_id=evidence.evidence.chunk_id,
        revision=evidence.revision,
        digest=evidence.digest,
        document_id=evidence.document_id,
    )
    app = AppTest.from_file(str(_APP)).run()
    app.segmented_control(key="app_view").set_value("Ask questions").run()
    app.session_state["question_request_id"] = "request"
    app.session_state["question_outcome"] = AnswerOutcome(
        status="complete",
        supported_claims=[
            SupportedClaim("The lake is north.", [citation]),
        ],
    )

    app.run()

    assert not app.exception
    assert any(item.value == "The lake is north." for item in app.text)
    assert any(item.value == "Sources: facts.txt (chunk 0)" for item in app.text)
    app.button(key="submit_question").click().run()
    assert not app.exception
    assert any("Enter a question" in item.value for item in app.info)
    assert all(item.value != "The lake is north." for item in app.text)
    assert all(item.value != "Sources: facts.txt (chunk 0)" for item in app.text)


def test_failed_outcome_renders_safe_guidance_and_operation_id(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _configure(monkeypatch, tmp_path)
    app = AppTest.from_file(str(_APP)).run()
    app.segmented_control(key="app_view").set_value("Ask questions").run()
    operation_id = "a" * 32
    app.session_state["question_request_id"] = operation_id
    app.session_state["question_outcome"] = AnswerOutcome(
        status="failed",
        error_code="workflow_failed",
    )

    app.run()

    assert not app.exception
    assert any("contact the maintainer" in item.value for item in app.error)
    assert any(operation_id in item.value for item in app.caption)
    assert all("workflow_failed" not in item.value for item in app.error)

"""Own one request-correlated, terminable worker per application session."""

import multiprocessing
import sqlite3
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from multiprocessing.connection import Connection
from pathlib import Path
from typing import Any, Literal, Protocol

from app.config import AppConfig
from app.observability import TraceRecord
from app.question_workflow import AnswerOutcome, Citation, QuestionWorkflow

JobState = Literal[
    "running", "complete", "partial", "abstained", "no_knowledge", "failed"
]
Worker = Callable[..., AnswerOutcome]


class _WorkerConnection(Protocol):
    def poll(self, timeout: float = 0.0) -> bool: ...

    def recv(self) -> Any: ...

    def close(self) -> None: ...


class _WorkerProcess(Protocol):
    def is_alive(self) -> bool: ...

    def terminate(self) -> None: ...

    def join(self, timeout: float | None = None) -> None: ...

    def close(self) -> None: ...


@dataclass(frozen=True, slots=True)
class QuestionRequest:
    request_id: str
    question: str
    config: AppConfig
    evaluation_case_id: str | None = None
    evaluation_fields_confirmed: bool = False
    runtime_error_code: str | None = None


@dataclass(frozen=True, slots=True)
class JobSnapshot:
    session_id: str
    request_id: str
    state: JobState
    outcome: AnswerOutcome | None


@dataclass(frozen=True, slots=True)
class TraceEnvelope:
    kind: Literal["trace_update", "trace_loss", "terminal"]
    version: int
    request_id: str
    trace_id: str
    root_observation_id: str
    sequence: int
    observation: Any | None = None
    loss_reason: str | None = None
    outcome: AnswerOutcome | None = None
    evaluation_candidates: tuple[Any, ...] = ()


@dataclass(slots=True)
class OwnedTraceRecord:
    trace_record: TraceRecord | None = None
    start_stamp: int | None = None
    permission_context: Any | None = None
    evaluation_verifier: Any | None = None
    outcome: AnswerOutcome | None = None
    dispatch_attempted: bool = False
    last_user_activity_monotonic_ns: int | None = None
    retention_deadline_monotonic_ns: int | None = None
    private_context_released: bool = False
    retention_state: Literal["active", "terminal_retained", "expired", "disposed"] = (
        "active"
    )
    last_trace_sequence: int = 0
    terminal_seen: bool = False


@dataclass(slots=True)
class _OwnedJob:
    session_id: str
    request_id: str
    process: _WorkerProcess | None
    connection: _WorkerConnection | None
    started_at: float
    state: JobState = "running"
    outcome: AnswerOutcome | None = None
    owner_trace: OwnedTraceRecord | None = None
    request: QuestionRequest | None = None


def _freshen_outcome(store: Any, outcome: AnswerOutcome) -> AnswerOutcome:
    if not outcome.supported_claims:
        return outcome
    citations: list[Citation] = []
    for claim in outcome.supported_claims:
        for citation in claim.citations:
            if citation not in citations:
                citations.append(citation)
    try:
        from app.storage import CitationStamp

        current = store.citations_are_current(
            [
                CitationStamp(
                    document_id=citation.document_id,
                    filename=citation.filename,
                    chunk_id=citation.chunk_id,
                    revision=citation.revision,
                    digest=citation.digest,
                )
                for citation in citations
            ]
        )
    except (OSError, sqlite3.Error):
        return replace(
            outcome,
            status="failed",
            supported_claims=[],
            missing_explanation=None,
            error_code="storage_unavailable",
        )
    current_by_citation = dict(zip(citations, current))
    claims = [
        claim
        for claim in outcome.supported_claims
        if claim.citations
        and all(current_by_citation[item] for item in claim.citations)
    ]
    if len(claims) == len(outcome.supported_claims):
        return outcome
    if not claims:
        return replace(
            outcome,
            status="abstained",
            supported_claims=[],
            missing_explanation=(
                "A cited source changed. Submit the question again to retrieve "
                "current evidence."
            ),
            error_code=None,
        )
    return replace(
        outcome,
        status="partial",
        supported_claims=claims,
        missing_explanation=(
            "A cited source changed, so affected claims were removed. Submit the "
            "question again to retrieve current evidence."
        ),
    )


def run_question_request(request: QuestionRequest) -> AnswerOutcome:
    """Run retrieval and answer work inside the owned child process."""
    from app.embeddings import EmbeddingError, LocalEmbeddings
    from app.evaluation import (
        EvaluationSourceVerifier,
        load_evaluation_cases,
        validate_evaluation_cases,
    )
    from app.local_model import LocalModelError, get_local_model
    from app.observability import (
        EvaluationTracePayload,
        TraceDiagnosticChannel,
        WorkflowTracer,
    )
    from app.retrieval import RetrievalError, retrieve_versioned
    from app.storage import SQLiteKnowledgeStore

    config = request.config
    database = config.knowledge_dir / "knowledge.sqlite3"
    diagnostics = TraceDiagnosticChannel()
    tracer = WorkflowTracer(None, diagnostics)

    outcome = AnswerOutcome(status="failed", error_code="workflow_failed")
    with tracer.operation(
        request.request_id, "question", model_id=config.answer_model
    ) as operation:
        try:
            store = SQLiteKnowledgeStore(database)
            if store.has_documents():
                try:
                    embeddings = LocalEmbeddings(
                        config.embedding_model,
                        config.model_cache_dir,
                        local_files_only=True,
                    )
                except EmbeddingError:
                    outcome = AnswerOutcome(
                        status="failed", error_code="provider_unavailable"
                    )
                    operation.set_status("failed")
                    embeddings = None
            else:
                embeddings = None
                with operation.step("retrieval"):
                    pass
                outcome = AnswerOutcome(status="no_knowledge")
            evaluation_case = None
            if embeddings is not None and request.evaluation_case_id:
                dataset = (
                    Path(__file__).parents[1]
                    / "evaluation"
                    / "feature_002"
                    / "cases.jsonl"
                )
                cases = load_evaluation_cases(dataset)
                validate_evaluation_cases(cases)
                evaluation_case = next(
                    (case for case in cases if case.id == request.evaluation_case_id),
                    None,
                )
                if evaluation_case is not None:
                    EvaluationSourceVerifier(
                        store,
                        embeddings,
                        cases,
                        dataset.parent / "sources",
                    )

            if embeddings is not None:
                with operation.step("retrieval", model_id=embeddings.model_id):
                    evidence = retrieve_versioned(
                        store,
                        embeddings,
                        request.question,
                        5,
                        request.request_id,
                    )
                if evidence:
                    operation.set_sources(
                        [
                            {
                                "source_ref": f"{request.request_id}{rank:02x}",
                                "similarity_score": item.evidence.score,
                                "cited_claim_ordinals": (),
                            }
                            for rank, item in enumerate(evidence, start=1)
                        ]
                    )
                    if request.runtime_error_code is not None:
                        outcome = AnswerOutcome(
                            status="failed",
                            error_code=request.runtime_error_code,
                        )
                    else:
                        model = get_local_model(config)
                        model.validate_model()
                        outcome = QuestionWorkflow(model).run(
                            request.question, evidence, trace_operation=operation
                        )
                else:
                    outcome = AnswerOutcome(status="no_knowledge")
                with operation.step("freshness-check"):
                    outcome = _freshen_outcome(store, outcome)
                source_roles: list[dict[str, Any]] = []
                for rank, item in enumerate(evidence, start=1):
                    claim_ordinals: list[int] = []
                    for claim_ordinal, claim in enumerate(
                        outcome.supported_claims, start=1
                    ):
                        if any(
                            citation.filename == item.evidence.filename
                            and citation.chunk_id == item.evidence.chunk_id
                            for citation in claim.citations
                        ):
                            claim_ordinals.append(claim_ordinal)
                    source_roles.append(
                        {
                            "source_ref": f"{request.request_id}{rank:02x}",
                            "similarity_score": item.evidence.score,
                            "cited_claim_ordinals": tuple(claim_ordinals),
                        }
                    )
                operation.set_sources(source_roles)
                if (
                    evaluation_case is not None
                    and request.evaluation_fields_confirmed
                    and request.question == evaluation_case.question
                ):
                    source_ids = tuple(
                        dict.fromkeys(
                            (citation.filename, citation.chunk_id)
                            for claim in outcome.supported_claims
                            for citation in claim.citations
                        )
                    )
                    operation.set_evaluation_payload(
                        EvaluationTracePayload(
                            case_id=evaluation_case.id,
                            question=request.question,
                            source_ids=source_ids,
                            fields_confirmed=True,
                        )
                    )
                if outcome.status == "failed":
                    operation.set_status("failed")
            with operation.step("outcome"):
                pass
            operation.set_outcome(outcome.status)
        except RetrievalError as exc:
            outcome = AnswerOutcome(status="failed", error_code=exc.code)
            operation.set_status("failed")
            with operation.step("outcome"):
                pass
        except LocalModelError as exc:
            outcome = AnswerOutcome(status="failed", error_code=exc.code)
            operation.set_status("failed")
            with operation.step("outcome"):
                pass
        except (OSError, sqlite3.Error):
            outcome = AnswerOutcome(status="failed", error_code="storage_unavailable")
            operation.set_status("failed")
            with operation.step("outcome"):
                pass
    record = tracer.get_record(request.request_id)
    warnings = tuple(item.message for item in diagnostics.get(request.request_id))
    return AnswerOutcome(
        status=outcome.status,
        supported_claims=outcome.supported_claims,
        missing_explanation=outcome.missing_explanation,
        error_code=outcome.error_code,
        trace_record=record,
        trace_warnings=warnings,
    )


def _worker_entry(sender: Connection, target: Worker, args: tuple[Any, ...]) -> None:
    try:
        outcome = target(*args)
        if not isinstance(outcome, AnswerOutcome):
            outcome = AnswerOutcome(status="failed", error_code="workflow_failed")
    except Exception:  # noqa: BLE001 - worker failures become a safe terminal result.
        try:
            request = args[0] if args and isinstance(args[0], QuestionRequest) else None
            sender.send(
                TraceEnvelope(
                    kind="trace_loss",
                    version=1,
                    request_id=request.request_id if request else "",
                    trace_id=request.request_id if request else "",
                    root_observation_id="1" * 16,
                    sequence=0,
                    loss_reason="worker_exception",
                )
            )
        except (BrokenPipeError, EOFError, OSError):
            pass
        outcome = AnswerOutcome(status="failed", error_code="workflow_failed")
    try:
        if outcome.trace_record is not None:
            for sequence, observation in enumerate(outcome.trace_record.steps, start=1):
                try:
                    sender.send(
                        TraceEnvelope(
                            kind="trace_update",
                            version=1,
                            request_id=args[0].request_id
                            if args and isinstance(args[0], QuestionRequest)
                            else "",
                            trace_id=outcome.trace_record.trace_id
                            or outcome.trace_record.operation_id,
                            root_observation_id=(
                                outcome.trace_record.root_observation_id or "1" * 16
                            ),
                            sequence=sequence,
                            observation=observation,
                        )
                    )
                except (BrokenPipeError, EOFError, OSError):
                    break
        envelope = TraceEnvelope(
            kind="terminal",
            version=1,
            request_id=args[0].request_id
            if args and isinstance(args[0], QuestionRequest)
            else "",
            trace_id=args[0].request_id
            if args and isinstance(args[0], QuestionRequest)
            else "",
            root_observation_id="1" * 16,
            sequence=1,
            outcome=outcome,
        )
        sender.send(envelope)
    except (BrokenPipeError, EOFError, OSError):
        pass
    finally:
        sender.close()


class QuestionJobRegistry:
    """Atomically reject overlap and discard results from non-owning requests."""

    def __init__(self, *, worker_timeout: float = 300) -> None:
        if worker_timeout <= 0:
            raise ValueError("worker_timeout must be positive")
        self._worker_timeout = worker_timeout
        self._lock = threading.RLock()
        self._jobs: dict[str, _OwnedJob] = {}
        self._context = multiprocessing.get_context("spawn")
        self._maintenance_stop = threading.Event()
        self._maintenance_thread: threading.Thread | None = None

    def start_maintenance(self) -> None:
        with self._lock:
            if (
                self._maintenance_thread is not None
                and self._maintenance_thread.is_alive()
            ):
                return
            self._maintenance_stop.clear()
            self._maintenance_thread = threading.Thread(
                target=self._maintenance_loop,
                name="question-trace-maintenance",
                daemon=True,
            )
            self._maintenance_thread.start()

    def close_maintenance(self) -> None:
        self._maintenance_stop.set()
        thread = self._maintenance_thread
        if thread is not None:
            thread.join(timeout=1)
        self._maintenance_thread = None
        with self._lock:
            for job in tuple(self._jobs.values()):
                if job.owner_trace is not None:
                    job.owner_trace.trace_record = None
                    job.owner_trace.permission_context = None
                    job.owner_trace.evaluation_verifier = None
                    job.owner_trace.private_context_released = True
                    job.owner_trace.retention_state = "disposed"

    def _maintenance_loop(self) -> None:
        while not self._maintenance_stop.wait(1):
            now_ns = time.monotonic_ns()
            with self._lock:
                for job in tuple(self._jobs.values()):
                    owner = job.owner_trace
                    if (
                        owner is not None
                        and owner.retention_deadline_monotonic_ns is not None
                        and now_ns >= owner.retention_deadline_monotonic_ns
                    ):
                        owner.retention_state = "expired"
                        owner.trace_record = None
                        owner.private_context_released = True
                    if job.state == "running":
                        self._collect(job)

    def note_explicit_activity(self, session_id: str, request_id: str) -> None:
        now_ns = time.monotonic_ns()
        with self._lock:
            job = self._jobs.get(session_id)
            if job is None or job.request_id != request_id:
                return
            owner = job.owner_trace
            if owner is None:
                owner = OwnedTraceRecord(
                    start_stamp=now_ns,
                    last_user_activity_monotonic_ns=now_ns,
                )
                job.owner_trace = owner
            if owner.retention_state in {"expired", "disposed"}:
                return
            owner.last_user_activity_monotonic_ns = now_ns
            owner.retention_deadline_monotonic_ns = now_ns + 1_800 * 1_000_000_000

    def get_trace_view(self, session_id: str, request_id: str) -> TraceRecord | None:
        with self._lock:
            job = self._jobs.get(session_id)
            if job is None or job.request_id != request_id or job.owner_trace is None:
                return None
            owner = job.owner_trace
            if owner.retention_state in {"expired", "disposed"}:
                return None
            return owner.trace_record

    def dispose(self, session_id: str, request_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(session_id)
            if job is None or job.request_id != request_id:
                return False
            if job.owner_trace is not None:
                job.owner_trace.trace_record = None
                job.owner_trace.permission_context = None
                job.owner_trace.evaluation_verifier = None
                job.owner_trace.private_context_released = True
                job.owner_trace.retention_state = "disposed"
            return True

    def dispose_session(self, session_id: str) -> int:
        """Dispose every owner-traced request belonging to one application session."""
        disposed = 0
        with self._lock:
            for job in tuple(self._jobs.values()):
                if job.session_id != session_id:
                    continue
                if job.owner_trace is not None:
                    job.owner_trace.trace_record = None
                    job.owner_trace.permission_context = None
                    job.owner_trace.evaluation_verifier = None
                    job.owner_trace.private_context_released = True
                    job.owner_trace.retention_state = "disposed"
                disposed += 1
        return disposed

    def submit(
        self,
        session_id: str,
        request_id: str,
        target: Worker,
        *args: Any,
    ) -> bool:
        if not session_id or not request_id:
            raise ValueError("session_id and request_id are required")
        with self._lock:
            current = self._jobs.get(session_id)
            if current is not None and current.state == "running":
                self._collect(current)
                if current.state == "running":
                    return False
            receiver, sender = self._context.Pipe(duplex=False)
            question_request = next(
                (arg for arg in args if isinstance(arg, QuestionRequest)),
                None,
            )
            process = self._context.Process(
                target=_worker_entry,
                args=(sender, target, args),
                daemon=True,
            )
            process.start()
            sender.close()
            accepted_ns = time.monotonic_ns()
            self._jobs[session_id] = _OwnedJob(
                session_id=session_id,
                request_id=request_id,
                process=process,
                connection=receiver,
                started_at=time.monotonic(),
                owner_trace=OwnedTraceRecord(
                    start_stamp=accepted_ns,
                    last_user_activity_monotonic_ns=accepted_ns,
                    retention_deadline_monotonic_ns=accepted_ns + 1_800 * 1_000_000_000,
                ),
                request=question_request,
            )
            return True

    def poll(self, session_id: str, request_id: str) -> JobSnapshot | None:
        with self._lock:
            job = self._jobs.get(session_id)
            if job is None or job.request_id != request_id:
                return None
            self._collect(job)
            return JobSnapshot(job.session_id, job.request_id, job.state, job.outcome)

    def cancel(self, session_id: str, request_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(session_id)
            if job is None or job.request_id != request_id or job.state != "running":
                return False
            process = job.process
            if process is not None and process.is_alive():
                process.terminate()
                process.join(timeout=5)
            job.outcome = AnswerOutcome(status="failed", error_code="worker_timeout")
            job.state = "failed"
            self._close(job)
            self._minimal_failure_record(job, "worker_timeout")
            self._dispatch_owner_trace(job)
            self._finalize_owner(job)
            return True

    @staticmethod
    def _finalize_owner(job: _OwnedJob) -> None:
        owner = job.owner_trace
        if owner is None:
            return
        owner.outcome = job.outcome
        if job.outcome is not None and job.outcome.trace_record is not None:
            owner.trace_record = job.outcome.trace_record
        owner.private_context_released = True
        now_ns = time.monotonic_ns()
        if (
            owner.retention_deadline_monotonic_ns is not None
            and now_ns >= owner.retention_deadline_monotonic_ns
        ):
            owner.retention_state = "expired"
            owner.trace_record = None
        else:
            owner.retention_state = "terminal_retained"

    @staticmethod
    def _merge_trace_envelope(job: _OwnedJob, envelope: TraceEnvelope) -> bool:
        owner = job.owner_trace
        if (
            owner is None
            or envelope.request_id != job.request_id
            or envelope.version != 1
        ):
            return False
        last_sequence = owner.last_trace_sequence
        if envelope.kind == "trace_update":
            if envelope.sequence != last_sequence + 1:
                return False
            owner.last_trace_sequence = envelope.sequence
        elif envelope.kind == "trace_loss":
            if envelope.sequence != 0:
                return False
            owner.last_trace_sequence = envelope.sequence
        elif envelope.kind == "terminal":
            if envelope.sequence < 1 or owner.terminal_seen:
                return False
            owner.terminal_seen = True
        if envelope.kind == "trace_update":
            from app.observability import TraceStep

            if not isinstance(envelope.observation, TraceStep):
                return False
            record = owner.trace_record
            if record is None:
                record = TraceRecord(
                    operation_id=job.request_id,
                    name="question",
                    status="success",
                    duration_ms=0,
                    model_id=None,
                    steps=(envelope.observation,),
                    trace_id=envelope.trace_id,
                    root_observation_id=envelope.root_observation_id,
                )
            else:
                record = replace(
                    record,
                    steps=(*record.steps, envelope.observation),
                )
            owner.trace_record = record
            return True
        if envelope.kind == "trace_loss":
            record = owner.trace_record
            if record is not None:
                owner.trace_record = replace(record, detail_state="incomplete")
            return True
        return True

    def _minimal_failure_record(self, job: _OwnedJob, error_code: str) -> None:
        if job.outcome is None:
            job.outcome = AnswerOutcome(status="failed", error_code=error_code)
        if job.owner_trace is not None:
            now_ns = time.monotonic_ns()
            from app.observability import TraceRecord

            job.owner_trace.trace_record = TraceRecord(
                operation_id=job.request_id,
                name="question",
                status="failed",
                duration_ms=max(0, int((time.monotonic() - job.started_at) * 1000)),
                model_id=None,
                steps=(),
                trace_id=job.request_id,
                root_observation_id="1" * 16,
                outcome="failed",
                detail_state="incomplete",
                timing={
                    "start_monotonic_ns": int(job.started_at * 1_000_000_000),
                    "end_monotonic_ns": now_ns,
                    "elapsed_ns": max(0, now_ns - int(job.started_at * 1_000_000_000)),
                    "duration_ms": max(
                        0, int((time.monotonic() - job.started_at) * 1000)
                    ),
                    "clock_resolution": "monotonic_ns",
                    "basis": "measured",
                    "end_basis": "owner_termination_bound",
                    "limitations": "lost_observations_and_usage_unavailable",
                },
            )
            job.outcome = replace(
                job.outcome,
                trace_record=job.owner_trace.trace_record,
            )

    def _dispatch_owner_trace(self, job: _OwnedJob) -> None:
        """Owner-only one-time terminal question trace export."""
        if job.owner_trace is None or job.owner_trace.dispatch_attempted:
            return
        job.owner_trace.dispatch_attempted = True
        request = job.request
        if request is None:
            return
        outcome = job.outcome
        record = outcome.trace_record if outcome is not None else None
        if record is None:
            return
        config = request.config
        if config.trace_host is None:
            return
        try:
            from app.observability import (
                LangfuseTraceSink,
                TraceDiagnosticChannel,
                TracePermissionManager,
            )

            database = config.knowledge_dir / "knowledge.sqlite3"
            permissions = TracePermissionManager(database, config.trace_host)
            diagnostics = TraceDiagnosticChannel()
            sink = LangfuseTraceSink(
                permissions,
                diagnostics,
                public_key=config.trace_public_key,
                secret_key=config.trace_secret_key,
            )
            result = sink.export(record)
            record = replace(record, export_status=result)
            if job.owner_trace is not None:
                job.owner_trace.trace_record = record
        except (OSError, sqlite3.Error, ValueError):
            if job.owner_trace is not None:
                job.owner_trace.trace_record = replace(
                    record,
                    export_status="failed",
                )

    def _collect(self, job: _OwnedJob) -> None:
        process, connection = job.process, job.connection
        if process is None or connection is None or job.state != "running":
            return
        if time.monotonic() - job.started_at >= self._worker_timeout:
            if process.is_alive():
                process.terminate()
                process.join(timeout=5)
            job.outcome = AnswerOutcome(status="failed", error_code="worker_timeout")
            job.state = "failed"
            self._close(job)
            self._minimal_failure_record(job, "worker_timeout")
            self._dispatch_owner_trace(job)
            self._finalize_owner(job)
            return
        if connection.poll():
            try:
                outcome = connection.recv()
            except (EOFError, OSError):
                outcome = AnswerOutcome(status="failed", error_code="workflow_failed")
            if isinstance(outcome, TraceEnvelope):
                self._merge_trace_envelope(job, outcome)
                if outcome.kind == "trace_update":
                    process.join(timeout=1)
                    return
                if outcome.kind == "trace_loss" and job.owner_trace is not None:
                    job.owner_trace.trace_record = replace(
                        job.owner_trace.trace_record
                        or TraceRecord(
                            operation_id=job.request_id,
                            name="question",
                            status="failed",
                            duration_ms=max(
                                0, int((time.monotonic() - job.started_at) * 1000)
                            ),
                            model_id=None,
                            steps=(),
                            trace_id=job.request_id,
                            root_observation_id="1" * 16,
                            outcome="failed",
                            detail_state="incomplete",
                        ),
                        detail_state="incomplete",
                    )
                    if connection.poll():
                        try:
                            terminal = connection.recv()
                        except (EOFError, OSError):
                            terminal = None
                        outcome = (
                            terminal if isinstance(terminal, TraceEnvelope) else None
                        )
                if isinstance(outcome, TraceEnvelope) and outcome.kind == "terminal":
                    outcome = outcome.outcome
            if isinstance(outcome, AnswerOutcome):
                job.outcome = outcome
                job.state = outcome.status
                if outcome.trace_record is not None and job.owner_trace is not None:
                    job.owner_trace.trace_record = outcome.trace_record
            else:
                job.outcome = AnswerOutcome(
                    status="failed", error_code="workflow_failed"
                )
                job.state = "failed"
            process.join(timeout=1)
            if process.is_alive():
                process.terminate()
                process.join(timeout=5)
            self._close(job)
            self._dispatch_owner_trace(job)
            self._finalize_owner(job)
            return
        if not process.is_alive():
            job.outcome = AnswerOutcome(status="failed", error_code="workflow_failed")
            job.state = "failed"
            self._close(job)
            self._minimal_failure_record(job, "workflow_failed")
            self._dispatch_owner_trace(job)
            self._finalize_owner(job)

    @staticmethod
    def _close(job: _OwnedJob) -> None:
        if job.connection is not None:
            job.connection.close()
            job.connection = None
        if job.process is not None:
            job.process.close()
            job.process = None


_shared_registry: QuestionJobRegistry | None = None
_shared_registry_lock = threading.Lock()


def get_question_job_registry() -> QuestionJobRegistry:
    """Return the process-wide registry shared by Streamlit reruns."""
    global _shared_registry
    with _shared_registry_lock:
        if _shared_registry is None:
            _shared_registry = QuestionJobRegistry()
        return _shared_registry

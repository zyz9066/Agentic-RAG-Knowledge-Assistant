"""Privacy-first workflow tracing and destination permission enforcement."""

from __future__ import annotations

import ipaddress
import re
import socket
import sqlite3
import threading
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import closing, contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Literal, Protocol
from urllib.parse import urlsplit

import httpx
from langfuse import Langfuse  # noqa: F401 - retained for test/compat import boundary
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
    ExportTraceServiceRequest,
)
from opentelemetry.proto.common.v1.common_pb2 import (
    AnyValue,
    InstrumentationScope,
    KeyValue,
)
from opentelemetry.proto.resource.v1.resource_pb2 import Resource
from opentelemetry.proto.trace.v1.trace_pb2 import (
    ResourceSpans,
    ScopeSpans,
    Span,
    Status,
)

OperationName = Literal["indexing", "retrieval", "question"]
OperationStatus = Literal["success", "failed", "rejected"]
StepStatus = Literal["success", "failed", "rejected"]
TraceExportStatus = Literal[
    "disabled", "unavailable", "failed", "unconfirmed", "confirmed"
]

_STEPS = {
    "indexing": {
        "validation",
        "reservation",
        "parsing",
        "chunking",
        "embedding",
        "storage",
    },
    "retrieval": {
        "input-validation",
        "query-embedding",
        "evidence-lookup-ranking",
    },
    "question": {
        "retrieval",
        "drafting",
        "verification",
        "freshness-check",
        "outcome",
        "model-call",
    },
}
_MODEL_ID = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._-]*(?::[A-Za-z0-9][A-Za-z0-9._-]*)?"
    r"(?:/[A-Za-z0-9][A-Za-z0-9._-]*(?::[A-Za-z0-9][A-Za-z0-9._-]*)?)?"
    r"(?:@[A-Za-z0-9][A-Za-z0-9._-]*(?::[a-f0-9]{64})?)?$"
)
_DIAGNOSTIC_MESSAGES = {
    "trace_export_failed": "Trace export failed; the application result is unaffected.",
    "trace_disabled": "Trace export is disabled by the current permission settings.",
    "trace_unavailable": "Trace export is unavailable; the application result is unaffected.",
    "trace_unconfirmed": "Trace delivery could not be confirmed; the application result is unaffected.",
}


@dataclass(frozen=True, slots=True)
class TraceStep:
    operation_id: str
    parent_id: str
    name: str
    status: StepStatus
    duration_ms: int
    model_id: str | None = None
    usage_details: Mapping[str, int] = field(default_factory=dict)
    observation_id: str | None = None
    observation_type: str | None = None
    agent_role: str | None = None
    task_role: str | None = None
    failure_category: str | None = None
    timing: Mapping[str, int | str | None] = field(default_factory=dict)
    generation: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class TraceRecord:
    operation_id: str
    name: OperationName
    status: OperationStatus
    duration_ms: int
    model_id: str | None
    steps: tuple[TraceStep, ...]
    evaluation_payload: EvaluationTracePayload | None = None
    export_status: TraceExportStatus = "unconfirmed"
    trace_id: str | None = None
    root_observation_id: str | None = None
    outcome: str | None = None
    failure_category: str | None = None
    timing: Mapping[str, int | str | None] = field(default_factory=dict)
    sources: tuple[Mapping[str, Any], ...] = ()
    detail_state: str = "complete"


@dataclass(frozen=True, slots=True)
class EvaluationTracePayload:
    case_id: str
    question: str
    source_ids: tuple[tuple[str, str], ...]
    fields_confirmed: bool


@dataclass(frozen=True, slots=True)
class Timing:
    start_utc_ns: int | None = None
    end_utc_ns: int | None = None
    start_monotonic_ns: int | None = None
    end_monotonic_ns: int | None = None
    elapsed_ns: int | None = None
    duration_ms: int | None = None
    clock_resolution: str | None = None
    basis: str | None = None
    end_basis: str | None = None
    limitations: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class UsageValue:
    count: int | None = None
    origin: Literal["provider", "estimate", "unavailable"] = "unavailable"
    method: str | None = None


@dataclass(frozen=True, slots=True)
class UsageDetails:
    input_tokens: UsageValue | None = None
    output_tokens: UsageValue | None = None
    total_tokens: UsageValue | None = None


@dataclass(frozen=True, slots=True)
class GenerationMetadata:
    model_id: str | None = None
    call_ordinal: int | None = None
    purpose: str | None = None
    message_count: int | None = None
    input_size: int | None = None
    output_size: int | None = None
    size_unit: str | None = None
    structured_output_requested: bool | None = None
    structured_output_status: str | None = None
    claim_count: int | None = None
    usage: UsageDetails | None = None


@dataclass(frozen=True, slots=True)
class SourceReference:
    source_ref: str
    rank: int
    similarity_score: float | None = None
    cited_claim_ordinals: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class SourceMapping:
    source_ref: str
    retrieval_stamp: Mapping[str, str]


@dataclass(frozen=True, slots=True)
class EvaluationSourceIdentity:
    source_ref: str
    filename: str
    chunk_id: str


@dataclass(frozen=True, slots=True)
class DisclosureAuthorization:
    destination: str
    disclosure_version: str
    route_epoch: int
    process_token: object | None = None
    local_confirmation: bool = False
    request_id: str | None = None
    evaluation_fields_version: str | None = None
    fields_confirmed: bool = False


@dataclass(frozen=True, slots=True)
class TraceDiagnostic:
    operation_id: str
    code: str
    message: str


class TraceSink(Protocol):
    def export(self, record: TraceRecord) -> TraceExportStatus: ...


class TraceDiagnosticChannel:
    """Provide safe, operation-correlated trace warnings."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._items: dict[str, list[TraceDiagnostic]] = {}

    def record(self, operation_id: str, code: str) -> None:
        message = _DIAGNOSTIC_MESSAGES[code]
        with self._lock:
            self._items.setdefault(operation_id, []).append(
                TraceDiagnostic(operation_id, code, message)
            )

    def get(self, operation_id: str) -> tuple[TraceDiagnostic, ...]:
        with self._lock:
            return tuple(self._items.get(operation_id, ()))


class RecordingTraceSink:
    """Deterministic offline trace sink for tests."""

    def __init__(self) -> None:
        self.records: list[TraceRecord] = []

    def export(self, record: TraceRecord) -> TraceExportStatus:
        self.records.append(record)
        return "unconfirmed"


def _safe_model_id(value: str | None) -> str | None:
    if value is None:
        return None
    return value if _MODEL_ID.fullmatch(value) else None


def _safe_usage(values: Mapping[str, int]) -> dict[str, int]:
    allowed = {"input_tokens", "output_tokens", "total_tokens"}
    return {
        key: value
        for key, value in values.items()
        if key in allowed
        and isinstance(value, int)
        and not isinstance(value, bool)
        and value >= 0
    }


def _sanitize_record(record: TraceRecord) -> TraceRecord:
    if (
        re.fullmatch(r"[a-f0-9]{32}", record.operation_id) is None
        or record.name not in _STEPS
        or record.status not in {"success", "failed", "rejected"}
        or not isinstance(record.duration_ms, int)
        or record.duration_ms < 0
    ):
        raise ValueError("Invalid trace record.")
    steps: list[TraceStep] = []
    for step in record.steps:
        if (
            step.operation_id != record.operation_id
            or re.fullmatch(r"[a-f0-9]{32}", step.parent_id) is None
            and re.fullmatch(r"[a-f0-9]{16}", step.parent_id) is None
            or (
                step.name not in _STEPS[record.name]
                and not (
                    record.name == "question" and step.name.startswith("model-call-")
                )
            )
            or step.status not in {"success", "failed", "rejected"}
            or not isinstance(step.duration_ms, int)
            or step.duration_ms < 0
        ):
            raise ValueError("Invalid trace step.")
        steps.append(
            TraceStep(
                operation_id=record.operation_id,
                parent_id=step.parent_id,
                name=step.name,
                status=step.status,
                duration_ms=step.duration_ms,
                model_id=_safe_model_id(step.model_id),
                usage_details=_safe_usage(step.usage_details),
                observation_id=step.observation_id,
                observation_type=step.observation_type,
                agent_role=step.agent_role,
                task_role=step.task_role,
                failure_category=step.failure_category,
                timing=dict(step.timing),
                generation=dict(step.generation),
            )
        )
    payload = record.evaluation_payload
    if payload is not None:
        if (
            re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", payload.case_id) is None
            or not payload.fields_confirmed
            or not isinstance(payload.question, str)
            or not payload.question.strip()
            or any(
                not filename or not chunk_id
                for filename, chunk_id in payload.source_ids
            )
        ):
            raise ValueError("Invalid evaluation trace payload.")
        payload = EvaluationTracePayload(
            case_id=payload.case_id,
            question=payload.question,
            source_ids=tuple(payload.source_ids),
            fields_confirmed=True,
        )
    return TraceRecord(
        operation_id=record.operation_id,
        name=record.name,
        status=record.status,
        duration_ms=record.duration_ms,
        model_id=_safe_model_id(record.model_id),
        steps=tuple(steps),
        evaluation_payload=payload,
        export_status=record.export_status,
        trace_id=record.operation_id,
        root_observation_id="1" * 16,
        outcome=record.outcome or record.status,
        sources=tuple(record.sources),
        detail_state=record.detail_state,
        timing=dict(record.timing),
    )


class TraceOperation:
    def __init__(self, operation_id: str, name: OperationName) -> None:
        self.operation_id = operation_id
        self.name = name
        self.status: OperationStatus = "success"
        self.steps: list[TraceStep] = []
        self.model_id: str | None = None
        self.evaluation_payload: EvaluationTracePayload | None = None
        self.sources: tuple[Mapping[str, Any], ...] = ()
        self.outcome: str | None = None
        self._task_observation_ids: dict[str, str] = {}
        self._observation_counter = 2

    def _new_observation_id(self) -> str:
        observation_id = f"{self._observation_counter:016x}"
        self._observation_counter += 1
        return observation_id

    def set_model(self, model_id: str | None) -> None:
        self.model_id = _safe_model_id(model_id)

    def set_status(self, status: OperationStatus) -> None:
        self.status = status

    def set_outcome(self, outcome: str) -> None:
        if outcome not in {
            "complete",
            "partial",
            "abstained",
            "no_knowledge",
            "failed",
        }:
            raise ValueError("Invalid answer outcome.")
        self.outcome = outcome

    def set_evaluation_payload(self, payload: EvaluationTracePayload | None) -> None:
        self.evaluation_payload = payload

    def set_sources(
        self,
        sources: Sequence[Mapping[str, Any]],
    ) -> None:
        sanitized: list[Mapping[str, Any]] = []
        for rank, source in enumerate(sources, start=1):
            source_ref = str(
                source.get("source_ref") or f"{self.operation_id}{rank:02x}"
            )
            if re.fullmatch(r"[A-Za-z0-9_-]{8,64}", source_ref) is None:
                continue
            similarity_score = source.get("similarity_score")
            if (
                isinstance(similarity_score, float)
                and similarity_score >= 0
                and similarity_score <= 1
            ):
                safe_score: float | None = similarity_score
            else:
                safe_score = None
            sanitized.append(
                {
                    "source_ref": source_ref,
                    "rank": rank,
                    "similarity_score": safe_score,
                    "cited_claim_ordinals": tuple(
                        ordinal
                        for ordinal in source.get("cited_claim_ordinals", ())
                        if isinstance(ordinal, int)
                        and not isinstance(ordinal, bool)
                        and ordinal >= 1
                    ),
                }
            )
        self.sources = tuple(sanitized)

    @contextmanager
    def generation(
        self,
        *,
        parent_id: str,
        model_id: str | None = None,
        call_ordinal: int = 1,
        purpose: str | None = None,
    ) -> Iterator[None]:
        name = f"model-call-{call_ordinal}"
        with self.step(
            name,
            model_id=model_id,
            parent_id=parent_id,
        ):
            yield

    @contextmanager
    def step(
        self,
        name: str,
        *,
        model_id: str | None = None,
        usage_details: Mapping[str, int] | None = None,
        parent_id: str | None = None,
    ) -> Iterator[None]:
        if name not in _STEPS[self.name] and not (
            self.name == "question" and name.startswith("model-call-")
        ):
            raise ValueError("Unknown trace step.")
        started = time.monotonic_ns()
        started_utc_ns = time.time_ns()
        status: StepStatus = "success"
        if name in {
            "drafting",
            "verification",
            "retrieval",
            "freshness-check",
            "outcome",
        }:
            observation_id = self._task_observation_ids.get(name)
            if observation_id is None:
                observation_id = self._new_observation_id()
                self._task_observation_ids[name] = observation_id
        elif name.startswith("model-call-"):
            task_name = "drafting" if name.endswith("1") else "verification"
            observation_id = self._new_observation_id()
            parent_id = self._task_observation_ids.get(
                task_name, parent_id or self.operation_id
            )
        else:
            observation_id = self._new_observation_id()
        try:
            yield
        except Exception:
            status = "failed"
            self.status = "failed"
            raise
        finally:
            ended_monotonic_ns = time.monotonic_ns()
            duration = max(0, (ended_monotonic_ns - started) // 1_000_000)
            timing = {
                "start_utc_ns": started_utc_ns,
                "end_utc_ns": time.time_ns(),
                "start_monotonic_ns": started,
                "end_monotonic_ns": ended_monotonic_ns,
                "elapsed_ns": ended_monotonic_ns - started,
                "duration_ms": duration,
                "clock_resolution": "monotonic_ns",
                "basis": "measured",
                "end_basis": "measured",
            }
            self.steps.append(
                TraceStep(
                    operation_id=self.operation_id,
                    parent_id=parent_id or self.operation_id,
                    name=name,
                    status=status,
                    duration_ms=duration,
                    model_id=_safe_model_id(model_id),
                    usage_details=_safe_usage(usage_details or {}),
                    timing=timing,
                    observation_id=observation_id,
                    agent_role=(
                        "evidence-grounded-drafter"
                        if name == "drafting"
                        else "direct-evidence-verifier"
                        if name == "verification"
                        else None
                    ),
                    task_role=name if name in {"drafting", "verification"} else None,
                )
            )


class WorkflowTracer:
    """Build allowlisted trace data and isolate exporter errors from core work."""

    def __init__(
        self, sink: TraceSink | None, diagnostics: TraceDiagnosticChannel
    ) -> None:
        self._sink = sink
        self._diagnostics = diagnostics
        self._record_lock = threading.Lock()
        self._records: dict[str, TraceRecord] = {}

    @property
    def diagnostics(self) -> TraceDiagnosticChannel:
        return self._diagnostics

    def set_sink(self, sink: TraceSink | None) -> None:
        self._sink = sink

    def get_record(self, operation_id: str) -> TraceRecord | None:
        with self._record_lock:
            return self._records.get(operation_id)

    @contextmanager
    def operation(
        self,
        operation_id: str,
        name: OperationName,
        *,
        model_id: str | None = None,
    ) -> Iterator[TraceOperation]:
        operation = TraceOperation(operation_id, name)
        operation.set_model(model_id)
        started = time.monotonic_ns()
        started_utc_ns = time.time_ns()
        try:
            yield operation
        except Exception:
            operation.set_status("failed")
            raise
        finally:
            valid_id = re.fullmatch(r"[a-f0-9]{32}", operation_id) is not None
            if self._sink is None and valid_id:
                self._diagnostics.record(operation_id, "trace_unavailable")
            if valid_id:
                record = TraceRecord(
                    operation_id=operation_id,
                    name=name,
                    status=operation.status,
                    duration_ms=max(0, (time.monotonic_ns() - started) // 1_000_000),
                    model_id=operation.model_id,
                    steps=tuple(operation.steps),
                    evaluation_payload=operation.evaluation_payload,
                    trace_id=operation_id,
                    root_observation_id="1" * 16,
                    outcome=operation.outcome or operation.status,
                    sources=operation.sources,
                    timing={
                        "start_utc_ns": started_utc_ns,
                        "end_utc_ns": time.time_ns(),
                        "start_monotonic_ns": started,
                        "end_monotonic_ns": time.monotonic_ns(),
                        "elapsed_ns": time.monotonic_ns() - started,
                        "duration_ms": max(
                            0, (time.monotonic_ns() - started) // 1_000_000
                        ),
                        "clock_resolution": "ns",
                        "basis": "measured",
                        "end_basis": "measured",
                    },
                )
                export_status: TraceExportStatus = "unavailable"
                if self._sink is not None:
                    export_status = "unconfirmed"
                    try:
                        result = self._sink.export(record)
                        if result in {
                            "disabled",
                            "unavailable",
                            "failed",
                            "unconfirmed",
                            "confirmed",
                        }:
                            export_status = result
                        if result == "unconfirmed" and not self._diagnostics.get(
                            operation_id
                        ):
                            self._diagnostics.record(operation_id, "trace_unconfirmed")
                    except Exception:  # noqa: BLE001 - export errors never alter core work.
                        export_status = "failed"
                        if not self._diagnostics.get(operation_id):
                            self._diagnostics.record(
                                operation_id, "trace_export_failed"
                            )
                with self._record_lock:
                    self._records[operation_id] = replace(
                        record, export_status=export_status
                    )


class TracePermissionManager:
    """Persist external opt-in and serialize permission changes with dispatch."""

    def __init__(self, database: Path, destination: str) -> None:
        parsed = urlsplit(destination.strip())
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError(
                "Trace destination must be an HTTP(S) URL without credentials."
            )
        self.database = database
        self.destination = destination.strip().rstrip("/")
        self._parsed = urlsplit(self.destination)
        self._process_id = object()
        self._local_confirmation: tuple[object, int] | None = None
        database.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection, connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS trace_permissions "
                "(destination TEXT PRIMARY KEY)"
            )
            connection.execute(
                "CREATE TABLE IF NOT EXISTS trace_route_epochs "
                "(destination TEXT PRIMARY KEY, epoch INTEGER NOT NULL)"
            )
            connection.execute(
                "CREATE TABLE IF NOT EXISTS trace_disclosure_approvals "
                "(destination TEXT PRIMARY KEY, disclosure_version TEXT NOT NULL)"
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.database, timeout=30)

    @property
    def _local_ip(self) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
        try:
            address = ipaddress.ip_address(self._parsed.hostname or "")
        except ValueError:
            return None
        return address if address.is_loopback else None

    @property
    def state(self) -> str:
        if self._local_ip is not None:
            return (
                "local_confirmed" if self._local_is_confirmed() else "local_unconfirmed"
            )
        with closing(self._connect()) as connection:
            granted = connection.execute(
                "SELECT 1 FROM trace_permissions WHERE destination = ?",
                (self.destination,),
            ).fetchone()
        return "external_enabled" if granted else "external_disabled"

    def _route_epoch(self, connection: sqlite3.Connection) -> int:
        row = connection.execute(
            "SELECT epoch FROM trace_route_epochs WHERE destination = ?",
            (self.destination,),
        ).fetchone()
        return int(row[0]) if row else 0

    def _local_is_confirmed(self) -> bool:
        if self._local_confirmation is None:
            return False
        with closing(self._connect()) as connection:
            epoch = self._route_epoch(connection)
        process, confirmed_epoch = self._local_confirmation
        return process is self._process_id and confirmed_epoch == epoch

    def _check_loopback_peer(self) -> bool:
        address = self._local_ip
        if address is None:
            return False
        port = self._parsed.port or (443 if self._parsed.scheme == "https" else 80)
        try:
            with socket.create_connection(
                (str(address), port), timeout=1
            ) as connection:
                peer = ipaddress.ip_address(connection.getpeername()[0])
                return peer.is_loopback and peer == address
        except (OSError, ValueError):
            return False

    def confirm_local(self, *, attested: bool) -> bool:
        """Record process-lifetime confirmation only after direct peer validation."""
        if not attested or self._local_ip is None or not self._check_loopback_peer():
            return False
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            epoch = self._route_epoch(connection)
            connection.commit()
        self._local_confirmation = (self._process_id, epoch)
        return True

    def grant_external(self) -> None:
        if self._local_ip is not None:
            raise ValueError(
                "Loopback destinations use process-lifetime local confirmation."
            )
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "INSERT OR IGNORE INTO trace_permissions VALUES (?)",
                (self.destination,),
            )
            connection.commit()

    def grant_external_expanded(self) -> None:
        """Renew expanded question metadata for this exact external destination."""
        if self._local_ip is not None:
            raise ValueError(
                "Loopback destinations use process-lifetime local confirmation."
            )
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "INSERT OR IGNORE INTO trace_permissions VALUES (?)",
                (self.destination,),
            )
            connection.execute(
                """
                INSERT INTO trace_disclosure_approvals VALUES (?, ?)
                ON CONFLICT(destination) DO UPDATE SET
                    disclosure_version = excluded.disclosure_version
                """,
                (self.destination, "question-metadata-v2"),
            )
            connection.commit()

    def confirm_local_expanded(self, *, attested: bool) -> bool:
        """Renew expanded local metadata approval within this process only."""
        if not self.confirm_local(attested=attested):
            return False
        if self._local_confirmation is None:
            return False
        self._local_expanded_confirmation = (
            self._process_id,
            self._local_confirmation[1],
        )
        return True

    @property
    def expanded_approved(self) -> bool:
        if self._local_ip is not None:
            return (
                getattr(self, "_local_expanded_confirmation", None) is not None
                and self._local_is_confirmed()
            )
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT disclosure_version FROM trace_disclosure_approvals "
                "WHERE destination = ?",
                (self.destination,),
            ).fetchone()
        return bool(row and row[0] == "question-metadata-v2")

    def revoke(self) -> None:
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "DELETE FROM trace_permissions WHERE destination = ?",
                (self.destination,),
            )
            connection.execute(
                "DELETE FROM trace_disclosure_approvals WHERE destination = ?",
                (self.destination,),
            )
            connection.execute(
                """
                INSERT INTO trace_route_epochs VALUES (?, 1)
                ON CONFLICT(destination) DO UPDATE SET epoch = epoch + 1
                """,
                (self.destination,),
            )
            connection.commit()
        self._local_confirmation = None
        if hasattr(self, "_local_expanded_confirmation"):
            delattr(self, "_local_expanded_confirmation")

    def invalidate_route(self) -> None:
        """Invalidate local confirmations across processes sharing this database."""
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                """
                INSERT INTO trace_route_epochs VALUES (?, 1)
                ON CONFLICT(destination) DO UPDATE SET epoch = epoch + 1
                """,
                (self.destination,),
            )
            connection.commit()
        self._local_confirmation = None
        if hasattr(self, "_local_expanded_confirmation"):
            delattr(self, "_local_expanded_confirmation")

    def create_httpx_client(self) -> httpx.Client:
        return httpx.Client(timeout=5, trust_env=False, follow_redirects=False)

    def dispatch(
        self,
        record: TraceRecord,
        sender: Callable[[TraceRecord, str], None],
        *,
        evaluation_eligibility: (Callable[[EvaluationTracePayload], Any] | None) = None,
    ) -> bool:
        """Authorize and synchronously flush a trace while revocation is excluded."""
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            if self._local_ip is not None:
                allowed = self._local_is_confirmed() and self._check_loopback_peer()
            else:
                allowed = (
                    connection.execute(
                        "SELECT 1 FROM trace_permissions WHERE destination = ?",
                        (self.destination,),
                    ).fetchone()
                    is not None
                )
            try:
                payload = record.evaluation_payload
                if payload is None:
                    if not allowed:
                        connection.commit()
                        return False
                    sender(record, self.destination)
                else:
                    if (
                        not allowed
                        or not payload.fields_confirmed
                        or evaluation_eligibility is None
                    ):
                        connection.commit()
                        return False
                    with evaluation_eligibility(payload) as eligible:
                        if not eligible:
                            connection.commit()
                            return False
                        sender(record, self.destination)
            except Exception:
                connection.rollback()
                raise
            connection.commit()
            return True


class LangfuseTraceSink:
    """Create and flush only allowlisted records after permission is verified."""

    def __init__(
        self,
        permissions: TracePermissionManager,
        diagnostics: TraceDiagnosticChannel,
        *,
        public_key: str | None,
        secret_key: str | None,
        evaluation_eligibility: (Callable[[EvaluationTracePayload], Any] | None) = None,
    ) -> None:
        self._permissions = permissions
        self._diagnostics = diagnostics
        self._public_key = public_key
        self._secret_key = secret_key
        self._evaluation_eligibility = evaluation_eligibility

    def set_evaluation_eligibility(
        self, eligibility: Callable[[EvaluationTracePayload], Any] | None
    ) -> None:
        self._evaluation_eligibility = eligibility

    def export(self, record: TraceRecord) -> TraceExportStatus:
        if not self._public_key or not self._secret_key:
            self._diagnostics.record(record.operation_id, "trace_unavailable")
            return "unavailable"
        try:
            sanitized = _sanitize_record(record)
            if sanitized.name == "question" and not self._permissions.expanded_approved:
                self._diagnostics.record(record.operation_id, "trace_disabled")
                return "disabled"
            if sanitized.evaluation_payload is None:
                sent = self._permissions.dispatch(sanitized, self._send)
            else:
                sent = self._permissions.dispatch(
                    sanitized,
                    self._send,
                    evaluation_eligibility=self._evaluation_eligibility,
                )
        except Exception:  # noqa: BLE001 - export failures are surfaced separately.
            self._diagnostics.record(record.operation_id, "trace_export_failed")
            return "failed"
        else:
            if not sent:
                self._diagnostics.record(record.operation_id, "trace_disabled")
                return "disabled"
            self._diagnostics.record(record.operation_id, "trace_unconfirmed")
            return "unconfirmed"

    def _send(self, record: TraceRecord, destination: str) -> None:
        transport = self._permissions.create_httpx_client()
        try:

            def kv(key: str, value: Any) -> KeyValue:
                if isinstance(value, bool):
                    return KeyValue(key=key, value=AnyValue(bool_value=value))
                if isinstance(value, int):
                    return KeyValue(key=key, value=AnyValue(int_value=value))
                if isinstance(value, float):
                    return KeyValue(key=key, value=AnyValue(double_value=value))
                return KeyValue(key=key, value=AnyValue(string_value=str(value)))

            trace_id = bytes.fromhex(record.trace_id or record.operation_id)
            root_span_id = bytes.fromhex(record.root_observation_id or ("1" * 16))
            end_ns = record.timing.get("end_utc_ns")
            start_ns = record.timing.get("start_utc_ns")
            if not isinstance(end_ns, int):
                end_ns = time.time_ns()
            if not isinstance(start_ns, int):
                start_ns = max(0, end_ns - record.duration_ms * 1_000_000)
            root_attributes = [
                kv("langfuse.observation.type", "chain"),
                kv("langfuse.trace.metadata.operation_id", record.operation_id),
                kv("langfuse.observation.metadata.status", record.status),
                kv("langfuse.observation.metadata.duration_ms", record.duration_ms),
            ]
            if record.outcome is not None:
                root_attributes.append(
                    kv("langfuse.trace.output.outcome", record.outcome)
                )
            if record.sources:
                root_attributes.append(
                    kv(
                        "langfuse.observation.metadata.sources",
                        [
                            {
                                "source_ref": source["source_ref"],
                                "rank": source["rank"],
                                **(
                                    {"similarity_score": source["similarity_score"]}
                                    if source["similarity_score"] is not None
                                    else {}
                                ),
                                "cited_claim_ordinals": list(
                                    source["cited_claim_ordinals"]
                                ),
                            }
                            for source in record.sources
                        ],
                    )
                )
            if record.evaluation_payload is not None:
                root_attributes.append(
                    kv(
                        "langfuse.trace.metadata.evaluation",
                        {
                            "question": record.evaluation_payload.question,
                            "source_ids": [
                                {"filename": filename, "chunk_id": chunk_id}
                                for filename, chunk_id in record.evaluation_payload.source_ids
                            ],
                        },
                    )
                )
            root = Span(
                trace_id=trace_id,
                span_id=root_span_id,
                name="question" if record.name == "question" else record.name,
                start_time_unix_nano=start_ns,
                end_time_unix_nano=end_ns,
                attributes=root_attributes,
                status=Status(
                    code=(
                        Status.STATUS_CODE_ERROR
                        if record.status == "failed"
                        else Status.STATUS_CODE_OK
                    )
                ),
            )
            child_spans: list[Span] = []
            for index, step in enumerate(record.steps, start=1):
                step_start = step.timing.get("start_utc_ns")
                step_end = step.timing.get("end_utc_ns")
                if not isinstance(step_start, int):
                    step_start = max(0, end_ns - step.duration_ms * 1_000_000)
                if not isinstance(step_end, int):
                    step_end = max(step_start, end_ns)
                observation_id = step.observation_id or f"{index + 1:016x}"
                if re.fullmatch(r"[0-9a-f]{16}", observation_id) is None:
                    observation_id = f"{index + 1:016x}"
                attrs = [
                    kv(
                        "langfuse.observation.type",
                        "generation"
                        if step.name.startswith("model-call-")
                        else "agent"
                        if step.name in {"drafting", "verification"}
                        else "retriever"
                        if step.name == "retrieval"
                        else "span",
                    ),
                    kv("langfuse.observation.metadata.status", step.status),
                    kv("langfuse.observation.metadata.duration_ms", step.duration_ms),
                ]
                if step.model_id:
                    attrs.append(kv("langfuse.observation.model.name", step.model_id))
                if step.usage_details:
                    attrs.append(
                        kv(
                            "langfuse.observation.usage_details",
                            dict(step.usage_details),
                        )
                    )
                child_spans.append(
                    Span(
                        trace_id=trace_id,
                        span_id=bytes.fromhex(observation_id),
                        parent_span_id=(
                            bytes.fromhex(step.parent_id)
                            if re.fullmatch(r"[0-9a-f]{16}", step.parent_id)
                            else root_span_id
                        ),
                        name=step.name,
                        start_time_unix_nano=step_start,
                        end_time_unix_nano=step_end,
                        attributes=attrs,
                        status=Status(
                            code=(
                                Status.STATUS_CODE_ERROR
                                if step.status == "failed"
                                else Status.STATUS_CODE_OK
                            )
                        ),
                    )
                )
            scope = ScopeSpans(
                scope=InstrumentationScope(name="agentic-rag-knowledge-assistant"),
                spans=[root, *child_spans],
            )
            resource_spans = ResourceSpans(
                resource=Resource(
                    attributes=[
                        kv(
                            "service.name",
                            "agentic-rag-knowledge-assistant",
                        )
                    ]
                ),
                scope_spans=[scope],
            )
            request = ExportTraceServiceRequest(resource_spans=[resource_spans])
            endpoint = destination.rstrip("/") + "/api/public/otel/v1/traces"
            response = transport.post(
                endpoint,
                content=request.SerializeToString(),
                headers={
                    "Content-Type": "application/x-protobuf",
                    "x-langfuse-ingestion-version": "4",
                },
                auth=(self._public_key or "", self._secret_key or ""),
                timeout=5,
            )
            if response.status_code < 200 or response.status_code >= 300:
                raise RuntimeError("OTLP endpoint rejected the trace export.")
            if response.headers.get("content-type", "").startswith("application/json"):
                try:
                    result = response.json()
                except ValueError:
                    result = {}
                if isinstance(result, dict):
                    partial = result.get("partialSuccess") or result.get(
                        "partial_success"
                    )
                    if (
                        isinstance(partial, dict)
                        and int(
                            partial.get("rejectedSpans", 0)
                            or partial.get("rejected_spans", 0)
                            or 0
                        )
                        > 0
                    ):
                        raise RuntimeError("OTLP endpoint rejected part of the trace.")
        finally:
            transport.close()

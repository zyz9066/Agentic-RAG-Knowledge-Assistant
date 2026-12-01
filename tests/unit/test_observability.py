import time

import httpx
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
    ExportTraceServiceRequest,
)

from app.observability import (
    LangfuseTraceSink,
    RecordingTraceSink,
    TraceDiagnosticChannel,
    TraceExportStatus,
    TracePermissionManager,
    TraceRecord,
    TraceStep,
    WorkflowTracer,
)


def test_operation_records_hierarchy_outcomes_duration_and_allowlisted_metadata() -> (
    None
):
    sink = RecordingTraceSink()
    diagnostics = TraceDiagnosticChannel()
    tracer = WorkflowTracer(sink, diagnostics)
    operation_id = "a" * 32

    with tracer.operation(
        operation_id, "indexing", model_id="test-model@revision-1"
    ) as operation:
        with operation.step("validation"):
            time.sleep(0.001)
        with operation.step("embedding", usage_details={"input_tokens": 5}):
            pass

    assert len(sink.records) == 1
    record = sink.records[0]
    assert record.operation_id == operation_id
    assert record.name == "indexing"
    assert record.status == "success"
    assert record.duration_ms >= 0
    assert [step.name for step in record.steps] == ["validation", "embedding"]
    assert all(step.parent_id == operation_id for step in record.steps)
    assert all(step.duration_ms >= 0 for step in record.steps)
    assert record.steps[1].usage_details == {"input_tokens": 5}
    assert record.model_id == "test-model@revision-1"
    assert [item.code for item in diagnostics.get(operation_id)] == [
        "trace_unconfirmed"
    ]


def test_failed_operation_does_not_capture_exception_text() -> None:
    sink = RecordingTraceSink()
    tracer = WorkflowTracer(sink, TraceDiagnosticChannel())
    operation_id = "b" * 32

    try:
        with (
            tracer.operation(operation_id, "retrieval") as operation,
            operation.step("query-embedding"),
        ):
            raise RuntimeError("PRIVATE_DOCUMENT_SENTINEL")
    except RuntimeError:
        pass

    record = sink.records[0]
    assert record.status == "failed"
    assert record.steps[0].status == "failed"
    assert "PRIVATE_DOCUMENT_SENTINEL" not in repr(record)


def test_export_failure_becomes_safe_diagnostic_not_core_failure() -> None:
    class BrokenSink:
        def export(self, record: TraceRecord) -> TraceExportStatus:
            raise RuntimeError("PRIVATE_DOCUMENT_SENTINEL")

    diagnostics = TraceDiagnosticChannel()
    tracer = WorkflowTracer(BrokenSink(), diagnostics)
    operation_id = "c" * 32
    with tracer.operation(operation_id, "retrieval"):
        pass
    warnings = diagnostics.get(operation_id)
    assert len(warnings) == 1
    assert warnings[0].code == "trace_export_failed"
    assert "PRIVATE_DOCUMENT_SENTINEL" not in warnings[0].message


def test_core_exception_survives_simultaneous_trace_export_failure() -> None:
    class BrokenSink:
        def export(self, record: TraceRecord) -> TraceExportStatus:
            raise RuntimeError("trace transport detail")

    diagnostics = TraceDiagnosticChannel()
    tracer = WorkflowTracer(BrokenSink(), diagnostics)
    operation_id = "1" * 32
    try:
        with tracer.operation(operation_id, "retrieval"):
            raise ValueError("core failure")
    except ValueError as error:
        assert str(error) == "core failure"
    else:
        raise AssertionError("core failure must be propagated")
    assert diagnostics.get(operation_id)[0].code == "trace_export_failed"


def test_missing_trace_sink_produces_an_explicit_warning() -> None:
    diagnostics = TraceDiagnosticChannel()
    tracer = WorkflowTracer(None, diagnostics)
    operation_id = "2" * 32
    with tracer.operation(operation_id, "retrieval"):
        pass
    assert diagnostics.get(operation_id)[0].code == "trace_unavailable"


def test_invalid_operation_ids_are_not_exported() -> None:
    sink = RecordingTraceSink()
    tracer = WorkflowTracer(sink, TraceDiagnosticChannel())
    with tracer.operation("not-opaque", "retrieval"):
        pass
    assert sink.records == []


def test_question_otlp_export_uses_native_recorded_span_boundary(
    tmp_path, monkeypatch
) -> None:
    manager = TracePermissionManager(
        tmp_path / "permissions.sqlite3", "https://trace.example"
    )
    manager.grant_external_expanded()
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json={})

    monkeypatch.setattr(
        manager,
        "create_httpx_client",
        lambda: httpx.Client(
            transport=httpx.MockTransport(handler),
            trust_env=False,
            follow_redirects=False,
        ),
    )
    sink = LangfuseTraceSink(
        manager,
        TraceDiagnosticChannel(),
        public_key="public",
        secret_key="secret",
    )
    operation_id = "e" * 32
    assert (
        sink.export(
            TraceRecord(
                operation_id=operation_id,
                name="question",
                status="success",
                duration_ms=7,
                model_id="test-model",
                steps=(
                    TraceStep(
                        operation_id=operation_id,
                        parent_id=operation_id,
                        name="drafting",
                        status="success",
                        duration_ms=4,
                        observation_id="2" * 16,
                        timing={
                            "start_utc_ns": 1_700_000_000_000_000_000,
                            "end_utc_ns": 1_700_000_000_000_004_000,
                            "elapsed_ns": 4,
                            "duration_ms": 4,
                        },
                    ),
                    TraceStep(
                        operation_id=operation_id,
                        parent_id="2" * 16,
                        name="model-call-1",
                        status="success",
                        duration_ms=3,
                        model_id="test-model",
                        observation_id="3" * 16,
                        timing={
                            "start_utc_ns": 1_700_000_000_000_004_000,
                            "end_utc_ns": 1_700_000_000_000_007_000,
                            "elapsed_ns": 3,
                            "duration_ms": 3,
                        },
                    ),
                ),
                trace_id=operation_id,
                root_observation_id="1" * 16,
                timing={
                    "start_utc_ns": 1_700_000_000_000_000_000,
                    "end_utc_ns": 1_700_000_000_000_007_000,
                    "start_monotonic_ns": 100,
                    "end_monotonic_ns": 107,
                    "elapsed_ns": 7,
                    "duration_ms": 7,
                    "clock_resolution": "monotonic_ns",
                    "basis": "measured",
                    "end_basis": "measured",
                },
            )
        )
        == "unconfirmed"
    )
    assert len(captured) == 1
    assert captured[0].url.path == "/api/public/otel/v1/traces"
    assert captured[0].headers["content-type"] == "application/x-protobuf"
    assert captured[0].headers["x-langfuse-ingestion-version"] == "4"
    exported = ExportTraceServiceRequest()
    exported.ParseFromString(captured[0].content)
    spans = [
        span
        for resource_span in exported.resource_spans
        for scope_span in resource_span.scope_spans
        for span in scope_span.spans
    ]
    assert len(spans) == 3
    generation = next(span for span in spans if span.name == "model-call-1")
    assert generation.parent_span_id.hex() == "2" * 16
    assert generation.trace_id.hex() == operation_id
    assert generation.start_time_unix_nano == 1_700_000_000_000_004_000
    assert generation.end_time_unix_nano == 1_700_000_000_000_007_000
    assert generation.status.code == 1
    assert all(span.name != "model-call-3" for span in spans)


def test_langfuse_sink_does_not_construct_client_without_permission(
    tmp_path, monkeypatch
) -> None:
    manager = TracePermissionManager(
        tmp_path / "permissions.sqlite3", "https://trace.example"
    )
    diagnostics = TraceDiagnosticChannel()

    def forbidden_client(**_kwargs: object) -> None:
        raise AssertionError("Langfuse must not be constructed before authorization")

    monkeypatch.setattr("app.observability.Langfuse", forbidden_client)
    sink = LangfuseTraceSink(
        manager,
        diagnostics,
        public_key="public",
        secret_key="secret",
    )
    sink.export(
        TraceRecord(
            operation_id="e" * 32,
            name="retrieval",
            status="success",
            duration_ms=1,
            model_id=None,
            steps=(),
        )
    )
    assert diagnostics.get("e" * 32)[0].code == "trace_disabled"


def test_langfuse_sink_sanitizes_manually_constructed_records(
    tmp_path, monkeypatch
) -> None:
    manager = TracePermissionManager(
        tmp_path / "permissions.sqlite3", "https://trace.example"
    )
    records: list[TraceRecord] = []

    def dispatch(record: TraceRecord, sender: object) -> bool:
        records.append(record)
        return True

    monkeypatch.setattr(manager, "dispatch", dispatch)
    sink = LangfuseTraceSink(
        manager,
        TraceDiagnosticChannel(),
        public_key="public",
        secret_key="secret",
    )
    sink.export(
        TraceRecord(
            operation_id="f" * 32,
            name="retrieval",
            status="success",
            duration_ms=1,
            model_id="C:/PRIVATE_PATH",
            steps=(
                TraceStep(
                    operation_id="f" * 32,
                    parent_id="f" * 32,
                    name="query-embedding",
                    status="success",
                    duration_ms=0,
                    model_id="test-model",
                    usage_details={"input_tokens": 2},
                ),
            ),
        )
    )
    assert records[0].model_id is None
    assert records[0].steps[0].model_id == "test-model"

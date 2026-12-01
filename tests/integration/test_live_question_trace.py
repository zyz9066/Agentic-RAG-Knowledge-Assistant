import ipaddress
import json
import os
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest

from app.evaluation import EvaluationSourceVerifier, load_evaluation_cases
from app.ingestion import UploadEntry, chunk_pages, extract_pages
from app.observability import (
    EvaluationTracePayload,
    LangfuseTraceSink,
    TraceDiagnosticChannel,
    TracePermissionManager,
    TraceRecord,
    TraceStep,
)
from app.retrieval import new_operation_id
from app.storage import Chunk, SQLiteKnowledgeStore

pytestmark = [
    pytest.mark.credentialed,
    pytest.mark.skipif(
        os.environ.get("RUN_LANGFUSE_QUESTION_TESTS") != "1",
        reason="requires explicit opt-in and an authorized Langfuse destination",
    ),
]
_CASE_FILE = Path(__file__).parents[2] / "evaluation" / "feature_002" / "cases.jsonl"


class _TextEmbeddings:
    model_id = "evaluation-model"
    dimension = 2
    max_tokens = 512
    sends_text_externally = False
    provider_id = "deterministic-test"
    data_description = "Bundled evaluation text remains local."

    def token_count(self, text: str) -> int:
        return len(text)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0] for _ in texts]


def _find_evaluation_inputs(value: object) -> list[dict[str, object]]:
    if isinstance(value, dict):
        found: list[dict[str, object]] = []
        current_input = value.get("input")
        if isinstance(current_input, dict) and "evaluation" in current_input:
            found.append(current_input)
        for child in value.values():
            found.extend(_find_evaluation_inputs(child))
        return found
    if isinstance(value, list):
        return [item for child in value for item in _find_evaluation_inputs(child)]
    return []


def test_live_langfuse_exports_only_allowlisted_synthetic_fields(
    tmp_path: Path,
) -> None:
    host = os.environ["LANGFUSE_HOST"]
    public_key = os.environ["LANGFUSE_PUBLIC_KEY"]
    secret_key = os.environ["LANGFUSE_SECRET_KEY"]
    permissions = TracePermissionManager(tmp_path / "permissions.sqlite3", host)
    parsed_host = urlsplit(host).hostname
    try:
        is_loopback = ipaddress.ip_address(parsed_host or "").is_loopback
    except ValueError:
        is_loopback = False
    if is_loopback:
        pytest.skip("local destinations require process-lifetime confirmation")
    permissions.grant_external()
    permissions.grant_external_expanded()
    sink = LangfuseTraceSink(
        permissions,
        TraceDiagnosticChannel(),
        public_key=public_key,
        secret_key=secret_key,
    )
    operation_id = new_operation_id()
    record = TraceRecord(
        operation_id=operation_id,
        name="question",
        status="success",
        duration_ms=1,
        model_id=None,
        steps=(
            TraceStep(
                operation_id=operation_id,
                parent_id=operation_id,
                name="retrieval",
                status="success",
                duration_ms=1,
            ),
        ),
    )

    assert sink.export(record) == "unconfirmed"


@pytest.mark.skipif(
    os.environ.get("CONFIRM_LANGFUSE_EVALUATION_FIELDS") != "1"
    or os.environ.get("AUTHORIZE_LANGFUSE_EVALUATION_EXPORT") != "1",
    reason="requires separate per-run field confirmation and destination authorization",
)
def test_live_langfuse_exports_only_confirmed_eligible_evaluation_fields(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    host = os.environ["LANGFUSE_HOST"]
    public_key = os.environ["LANGFUSE_PUBLIC_KEY"]
    secret_key = os.environ["LANGFUSE_SECRET_KEY"]
    permissions = TracePermissionManager(tmp_path / "permissions.sqlite3", host)
    parsed_host = urlsplit(host).hostname
    try:
        is_loopback = ipaddress.ip_address(parsed_host or "").is_loopback
    except ValueError:
        is_loopback = False
    if is_loopback:
        pytest.skip("local destinations require process-lifetime confirmation")
    permissions.grant_external()
    permissions.grant_external_expanded()

    source_dir = _CASE_FILE.parent / "sources"
    provider = _TextEmbeddings()
    store = SQLiteKnowledgeStore(tmp_path / "knowledge.sqlite3")
    source = (source_dir / "orchard.txt").read_bytes()
    pieces = chunk_pages(
        extract_pages(UploadEntry("orchard.txt", source)),
        provider.token_count,
        provider.max_tokens,
    )
    store.replace(
        "orchard.txt",
        provider.model_id,
        [
            Chunk(str(index), piece.text, (1.0, 0.0), piece.page)
            for index, piece in enumerate(pieces)
        ],
    )
    cases = load_evaluation_cases(_CASE_FILE)
    case = next(case for case in cases if case.id == "orchard-hives")
    payload = EvaluationTracePayload(
        case_id=case.id,
        question=case.question,
        source_ids=tuple(("orchard.txt", str(index)) for index in range(len(pieces))),
        fields_confirmed=True,
    )
    verifier = EvaluationSourceVerifier(store, provider, cases, source_dir)
    operation_id = new_operation_id()
    record = TraceRecord(
        operation_id=operation_id,
        name="question",
        status="success",
        duration_ms=1,
        model_id=None,
        steps=(
            TraceStep(
                operation_id=operation_id,
                parent_id=operation_id,
                name="retrieval",
                status="success",
                duration_ms=1,
            ),
        ),
        evaluation_payload=payload,
    )
    request_bodies: list[object] = []
    transport = permissions.create_httpx_client()

    def capture_request(request: Any) -> None:
        body = request.read()
        if body:
            request_bodies.append(json.loads(body))

    transport.event_hooks["request"].append(capture_request)
    monkeypatch.setattr(permissions, "create_httpx_client", lambda: transport)
    sink = LangfuseTraceSink(
        permissions,
        TraceDiagnosticChannel(),
        public_key=public_key,
        secret_key=secret_key,
        evaluation_eligibility=verifier.dispatch_eligibility,
    )

    assert sink.export(record) == "unconfirmed"

    evaluation_inputs = [
        item for body in request_bodies for item in _find_evaluation_inputs(body)
    ]
    assert evaluation_inputs
    assert all(
        set(item) == {"operation_id", "evaluation"}
        and item["operation_id"] == operation_id
        and item["evaluation"]
        == {
            "question": case.question,
            "source_ids": [
                {"filename": filename, "chunk_id": chunk_id}
                for filename, chunk_id in payload.source_ids
            ],
        }
        for item in evaluation_inputs
    )
    serialized = json.dumps(request_bodies, ensure_ascii=False)
    assert source.decode("utf-8") not in serialized
    assert "digest" not in serialized

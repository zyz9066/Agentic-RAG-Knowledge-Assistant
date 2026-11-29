"""Validate and publish an explicitly requested evaluation report."""

import argparse
import hashlib
import json
import os
import stat
import sys
import tempfile
from pathlib import Path
from typing import Literal, TypeVar

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

METRICS: dict[str, tuple[str, ...]] = {
    "Retrieval": (
        "Recall@k",
        "Precision@k",
        "Hit Rate@k",
        "MRR",
        "nDCG",
        "context relevance",
        "chunk coverage",
    ),
    "Generation/RAG quality": (
        "faithfulness/groundedness",
        "answer relevance",
        "context utilization",
        "citation correctness",
        "citation completeness",
        "unsupported-claim rate",
    ),
    "Task outcome": (
        "correctness against expected answer points",
        "abstention quality",
        "human preference or rubric score",
    ),
    "Agent workflow": (
        "task success rate",
        "tool/retrieval failure rate",
        "number of retries",
        "trace completeness",
        "step latency",
        "end-to-end latency",
        "cost/token usage",
    ),
    "Operations": (
        "upload success rate",
        "indexing latency",
        "query throughput",
        "error rate",
        "resource usage",
    ),
    "Safety/privacy": (
        "prompt-injection detection rate",
        "data leakage checks",
        "secret exposure",
        "PII handling",
    ),
}
TARGET = Path("reports") / "rag-evaluation-report.md"


class ReportError(ValueError):
    """A report cannot be safely assessed or published."""


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Readiness(InputModel):
    implementation: Literal["verified", "unknown", "not_done"]
    testing: Literal["verified", "unknown", "not_done"]
    revision_match: bool
    confirmed: bool
    test_outcome: Literal["passed", "failed", "unknown"]

    @model_validator(mode="after")
    def valid_test_outcome(self) -> "Readiness":
        if self.testing == "unknown" and self.test_outcome != "unknown":
            raise ValueError("An unverified test run has no confirmed outcome.")
        return self


class Source(InputModel):
    reference: str = Field(min_length=1)
    evidence_type: str = Field(min_length=1)
    scope: str = Field(min_length=1)
    disclosure_permitted: bool

    @field_validator("reference", "evidence_type", "scope")
    @classmethod
    def nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Source fields cannot be blank.")
        return value


class RetrievalCase(InputModel):
    ranking: list[float | None] | None = None
    ranking_complete: bool = False
    cutoff: int | None = Field(default=None, gt=0)
    relevant_total: int | None = Field(default=None, ge=0)
    ideal_grades: list[float] | None = None
    context_grades: list[float | None] | None = None

    @model_validator(mode="after")
    def nonnegative_grades(self) -> "RetrievalCase":
        grades = (
            (self.ranking or [])
            + (self.ideal_grades or [])
            + (self.context_grades or [])
        )
        if any(grade is not None and grade < 0 for grade in grades):
            raise ValueError("Relevance grades cannot be negative.")
        return self


class RetrievalEvidence(InputModel):
    granularity: Literal["source", "chunk"]
    pool_scope: str = Field(min_length=1)
    cases: list[RetrievalCase]


class Metric(InputModel):
    metric: str
    status: Literal["Measured", "Unavailable", "Not applicable"]
    result: str | None = None
    sample_size: int | None = Field(default=None, gt=0)
    denominator: str | None = None
    cutoff: str | None = None
    units: str | None = None
    method: str | None = None
    limitations: str | None = None
    guidance: str | None = None
    sources: list[Source] = Field(default_factory=list)
    retrieval: RetrievalEvidence | None = None
    pending_review: bool = False
    unresolved_conflict: bool = False


class Sections(InputModel):
    scope: str = Field(min_length=1)
    evidence: str = Field(min_length=1)
    data_quality: str = Field(min_length=1)
    privacy: str = Field(min_length=1)
    experiments: str = Field(min_length=1)

    @field_validator("scope", "evidence", "data_quality", "privacy", "experiments")
    @classmethod
    def nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Report sections cannot be blank.")
        return value


class TraceDelivery(InputModel):
    confirmed: bool
    destination_evidence: bool


class ReportInput(InputModel):
    readiness: Readiness
    sections: Sections
    metrics: list[Metric]
    read_failures: list[str] = Field(default_factory=list)
    trace_delivery: TraceDelivery | None = None

    @field_validator("read_failures")
    @classmethod
    def nonblank_failures(cls, values: list[str]) -> list[str]:
        if any(not value.strip() for value in values):
            raise ValueError("Evidence failures cannot be blank.")
        return values


class Snapshot(InputModel):
    exists: bool
    digest: str | None

    @model_validator(mode="after")
    def valid_digest(self) -> "Snapshot":
        if self.exists != (self.digest is not None):
            raise ValueError("Snapshot requires a digest exactly when a target exists.")
        if self.digest is not None and (
            len(self.digest) != 64
            or any(character not in "0123456789abcdef" for character in self.digest)
        ):
            raise ValueError("Snapshot digest is invalid.")
        return self


class Publication(InputModel):
    report: ReportInput
    snapshot: Snapshot
    approved: bool


T = TypeVar("T", bound=BaseModel)


def _validate(model: type[T], value: object) -> T:
    try:
        return model.model_validate(value)
    except ValidationError as exc:
        raise ReportError(
            "Invalid structured input; check the documented fields."
        ) from exc


def check_readiness(value: object) -> dict[str, str]:
    readiness = _validate(Readiness, value)
    if "not_done" in (readiness.implementation, readiness.testing):
        decision = "blocked"
    elif (
        readiness.implementation == "verified"
        and readiness.testing == "verified"
        and readiness.revision_match
    ) or readiness.confirmed:
        decision = "ready"
    else:
        decision = "confirmation_required"
    return {"decision": decision, "test_outcome": readiness.test_outcome}


def _undefined_denominator(metric: str, case: RetrievalCase) -> bool:
    return (metric in {"Recall@k", "chunk coverage"} and case.relevant_total == 0) or (
        metric == "nDCG"
        and bool(case.ideal_grades)
        and not any(case.ideal_grades or [])
    )


def _retrieval_gap(metric: str, evidence: RetrievalEvidence | None) -> tuple[str, int]:
    if evidence is None or not evidence.cases or not evidence.pool_scope.strip():
        return "Collect ranked results, judgments, granularity and pool scope.", 0
    valid = 0
    excluded = sum(
        _undefined_denominator(metric, case)
        and not any(grade is not None and grade > 0 for grade in case.ranking or [])
        for case in evidence.cases
    )
    for case in evidence.cases:
        if _undefined_denominator(metric, case):
            if any(grade is not None and grade > 0 for grade in case.ranking or []):
                return (
                    "Resolve conflicting denominator and relevance judgments.",
                    excluded,
                )
            continue
        ranking = case.ranking
        if ranking is None:
            return "Collect the recorded retrieval results.", excluded
        if metric in {"Recall@k", "Precision@k", "Hit Rate@k", "nDCG"}:
            if case.cutoff is None:
                return "Collect the ranking cutoff.", excluded
            if len(ranking) < case.cutoff and not case.ranking_complete:
                return "Collect the complete evaluated top-k ranking.", excluded
            ranked = ranking[: case.cutoff]
        else:
            ranked = ranking
        if metric in {"Recall@k", "chunk coverage"}:
            if case.relevant_total is None:
                return (
                    "Collect the relevant set or expected items for the denominator.",
                    excluded,
                )
            if (
                sum(grade is not None and grade > 0 for grade in ranking)
                > case.relevant_total
            ):
                return "Resolve conflicting relevant-set and ranking counts.", excluded
        if metric == "nDCG":
            if not case.ideal_grades:
                return "Collect an independently defined ideal ranking.", excluded
            if sorted(case.ideal_grades, reverse=True) != case.ideal_grades:
                return "Collect a valid independently defined ideal ranking.", excluded
            observed = sorted(
                (grade for grade in ranking if grade is not None), reverse=True
            )
            if any(
                grade > ideal_grade
                for grade, ideal_grade in zip(observed, case.ideal_grades)
            ):
                return (
                    "Resolve conflicts between observed and ideal rankings.",
                    excluded,
                )
            if len(observed[: case.cutoff]) > len(case.ideal_grades):
                return "Collect an ideal ranking for the evaluated cutoff.", excluded
        if metric == "context relevance":
            if not case.context_grades or any(
                grade is None for grade in case.context_grades
            ):
                return "Collect judgments for the evaluated context.", excluded
        elif metric == "Hit Rate@k":
            if not any(grade is not None and grade > 0 for grade in ranked) and any(
                grade is None for grade in ranked
            ):
                return "Collect sufficient top-k relevance judgments.", excluded
        elif metric == "MRR":
            found = False
            for grade in ranked:
                if grade is None:
                    return (
                        "Collect judgments through the first relevant result.",
                        excluded,
                    )
                if grade > 0:
                    found = True
                    break
            if not found and not case.ranking_complete:
                return (
                    "Collect judgments through the complete evaluated ranking.",
                    excluded,
                )
        elif any(grade is None for grade in ranked):
            return "Collect sufficient relevance judgments for the ranking.", excluded
        if metric == "chunk coverage" and not case.ranking_complete:
            return "Collect the complete evaluated retrieval results.", excluded
        valid += 1
    if not valid:
        return (
            "Collect cases with defined denominators and sufficient judgments.",
            excluded,
        )
    return "", excluded


def _cell(value: str | None) -> str:
    return (value or "").replace("|", r"\|").replace("\r", " ").replace("\n", " ")


def render_report(value: object) -> str:
    payload = _validate(ReportInput, value)
    readiness = check_readiness(payload.readiness.model_dump())
    if readiness["decision"] != "ready":
        raise ReportError("Report readiness is not established.")
    if payload.trace_delivery and (
        payload.trace_delivery.confirmed
        and not payload.trace_delivery.destination_evidence
    ):
        raise ReportError("Trace delivery requires matching destination evidence.")
    inventory = {metric for group in METRICS.values() for metric in group}
    names = [entry.metric for entry in payload.metrics]
    if len(names) != len(inventory) or set(names) != inventory:
        raise ReportError("The metric inventory is incomplete or contains duplicates.")
    entries = {entry.metric: entry for entry in payload.metrics}
    lines = [
        "# RAG Evaluation Report",
        "",
        "## Scope",
        payload.sections.scope,
        "",
        "## Evidence",
        payload.sections.evidence,
        f"Recorded test outcome: {readiness['test_outcome']}.",
    ]
    if (
        not payload.readiness.revision_match
        or payload.readiness.implementation != "verified"
        or payload.readiness.testing != "verified"
    ):
        lines.append(
            "Readiness relied on evaluator confirmation; revision-matched evidence is unavailable."
        )
    if payload.trace_delivery:
        lines.append(
            "Trace delivery: confirmed by destination evidence."
            if payload.trace_delivery.confirmed
            else "Trace delivery: unconfirmed."
        )
    if payload.read_failures:
        lines.extend(["", "Optional evidence read failures:"])
        lines.extend(f"- {failure}" for failure in payload.read_failures)
    lines.extend(["", "## Metrics"])
    for category, metrics in METRICS.items():
        lines.extend(
            [
                "",
                f"### {category}",
                "| Metric | Status | Result | Method and sources | Limitations or guidance |",
                "| --- | --- | --- | --- | --- |",
            ]
        )
        for name in metrics:
            entry = entries[name]
            if any(not source.disclosure_permitted for source in entry.sources):
                raise ReportError("A source lacks disclosure permission.")
            status = entry.status
            result = entry.result
            method = entry.method
            details = entry.limitations
            if status == "Measured":
                if entry.pending_review or entry.unresolved_conflict:
                    raise ReportError(
                        "A measured metric has a pending review or unresolved conflict."
                    )
                if not entry.sources:
                    raise ReportError("A measured metric requires a source.")
                if not all(
                    item and item.strip() for item in (result, method, details)
                ) or (entry.sample_size is None):
                    raise ReportError(
                        "A measured metric requires result, sample size, method and limitations."
                    )
                if category == "Retrieval":
                    gap, excluded = _retrieval_gap(name, entry.retrieval)
                    if gap:
                        status, result, method, details = "Unavailable", None, None, gap
                    if excluded:
                        details = f"{details or ''} excluded undefined denominators: {excluded}."
                    if status == "Measured" and entry.retrieval is not None:
                        evidence = entry.retrieval
                        if entry.sample_size != len(evidence.cases) - excluded:
                            raise ReportError(
                                "Retrieval sample size conflicts with eligible cases."
                            )
                        cutoffs = sorted(
                            {
                                case.cutoff
                                for case in evidence.cases
                                if case.cutoff is not None
                                and not _undefined_denominator(name, case)
                            }
                        )
                        details = (
                            f"{details}; evaluated cases: {len(evidence.cases) - excluded}; "
                            f"granularity: {evidence.granularity}; pool: {evidence.pool_scope}; "
                            f"cutoffs: {', '.join(map(str, cutoffs)) or 'not applicable'}."
                        )
                if status == "Measured":
                    metadata = [f"sample size: {entry.sample_size}"]
                    metadata.extend(
                        f"{label}: {value}"
                        for label, value in (
                            ("denominator", entry.denominator),
                            ("cutoff", entry.cutoff),
                            ("units", entry.units),
                        )
                        if value is not None and value.strip()
                    )
                    details = f"{details}; {'; '.join(metadata)}."
                    references = "; ".join(
                        f"{source.reference} ({source.evidence_type}; {source.scope})"
                        for source in entry.sources
                    )
                    method = f"{method}; {references}"
            else:
                if not entry.guidance or not entry.guidance.strip():
                    raise ReportError(
                        "An unavailable or not-applicable metric requires guidance."
                    )
                result, method, details = None, None, entry.guidance
            lines.append(
                f"| {_cell(name)} | {status} | {_cell(result)} | {_cell(method)} | {_cell(details)} |"
            )
    lines.extend(
        [
            "",
            "## Data quality and limitations",
            payload.sections.data_quality,
            "",
            "## Privacy considerations",
            payload.sections.privacy,
            "",
            "## Recommended next experiments",
            payload.sections.experiments,
            "",
        ]
    )
    return "\n".join(lines)


def snapshot(target: Path) -> dict[str, bool | str | None]:
    try:
        info = target.lstat()
        if not stat.S_ISREG(info.st_mode):
            raise ReportError("The report target is not a regular file.")
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        return {"exists": True, "digest": digest}
    except FileNotFoundError:
        return {"exists": False, "digest": None}
    except OSError as exc:
        raise ReportError("Unable to inspect the report target.") from exc


def publish(target: Path, value: object, observed: object, *, approved: bool) -> None:
    expected = _validate(Snapshot, observed)
    content = render_report(value)
    if expected.exists and not approved:
        raise ReportError("Explicit overwrite approval is required.")
    if snapshot(target) != expected.model_dump():
        raise ReportError("The report target changed; obtain fresh approval.")
    staged: Path | None = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        descriptor, name = tempfile.mkstemp(prefix=".rag-report-", dir=target.parent)
        staged = Path(name)
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        if snapshot(target) != expected.model_dump():
            raise ReportError("The report target changed; obtain fresh approval.")
        if expected.exists:
            os.replace(staged, target)
        else:
            try:
                os.link(staged, target)
            except FileExistsError as exc:
                raise ReportError(
                    "The report target changed; obtain fresh approval."
                ) from exc
    except OSError as exc:
        raise ReportError("Report publication failed; outcome is unconfirmed.") from exc
    finally:
        if staged is not None:
            try:
                staged.unlink(missing_ok=True)
            except OSError as exc:
                raise ReportError(
                    "Could not remove the staged report; outcome is unconfirmed."
                ) from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=("schema", "readiness", "snapshot", "render", "publish")
    )
    args = parser.parse_args(argv)
    try:
        if args.action == "schema":
            result: object = {
                "readiness": Readiness.model_json_schema(),
                "report": ReportInput.model_json_schema(),
                "publication": Publication.model_json_schema(),
                "metrics": METRICS,
            }
        elif args.action == "snapshot":
            result = snapshot(TARGET)
        else:
            data: object = json.load(sys.stdin)
            if args.action == "readiness":
                result = check_readiness(data)
            elif args.action == "render":
                sys.stdout.write(render_report(data))
                return 0
            else:
                request = _validate(Publication, data)
                publish(
                    TARGET,
                    request.report.model_dump(),
                    request.snapshot.model_dump(),
                    approved=request.approved,
                )
                result = {"status": "written"}
        print(json.dumps(result))
        return 0
    except (ReportError, json.JSONDecodeError, OSError) as exc:
        if isinstance(exc, ReportError):
            message = str(exc)
        elif isinstance(exc, json.JSONDecodeError):
            message = "Invalid JSON input."
        else:
            message = "Input or output operation failed."
        print(f"Report error: {message}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

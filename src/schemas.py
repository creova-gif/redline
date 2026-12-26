"""Core domain schemas for redline.

Stdlib-only, frozen dataclasses. Every record is JSON-serializable via
``to_dict``/``from_dict`` so customer data stays portable per
docs/THREAT_MODEL.md. Evaluation artifacts carry a ``ResultTag`` per
docs/evaluation/EVALUATION_METHODOLOGY.md.
"""
from dataclasses import dataclass, fields, is_dataclass
from enum import Enum
from typing import Any, ClassVar, cast, get_args


class SchemaError(ValueError):
    """Raised when a record fails contract validation."""


class ResultTag(str, Enum):
    """Evidence grade for every measured result (EVALUATION_METHODOLOGY.md)."""

    SYNTHETIC = "synthetic"
    LABORATORY = "laboratory"
    PILOT = "pilot"
    PRODUCTION = "production"


class Domain(str, Enum):
    """Specialist verticals for the flaw library (PROJECT_SPEC.md §3)."""

    FREIGHT = "freight"
    FINANCE = "finance"
    COMPLIANCE = "compliance"
    OPS = "ops"
    HEALTHCARE_OPS = "healthcare_ops"
    GENERIC = "generic"


class FlawKind(str, Enum):
    """Categories of serious planted flaws."""

    FACTUAL_ERROR = "factual_error"
    LOGIC_GAP = "logic_gap"
    COMPLIANCE_VIOLATION = "compliance_violation"
    UNIT_ERROR = "unit_error"
    STALE_DATA = "stale_data"
    UNSAFE_ASSUMPTION = "unsafe_assumption"


class Severity(str, Enum):
    CRITICAL = "critical"
    MAJOR = "major"


class AssessmentStatus(str, Enum):
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    SCORED = "scored"
    EXPIRED = "expired"


class EditKind(str, Enum):
    INSERT = "insert"
    DELETE = "delete"
    REPLACE = "replace"
    COMMENT = "comment"
    FORMAT = "format"


class TelemetryKind(str, Enum):
    """AI-collaboration signals. Payloads are hashed, never raw prompt text."""

    AI_PROMPT = "ai_prompt"
    AI_PASTE = "ai_paste"
    EDITOR_FOCUS = "editor_focus"
    EXTERNAL_SEARCH = "external_search"


class RubricDimension(str, Enum):
    """What the engine scores: question, fix, and AI direction."""

    QUESTIONED = "questioned"
    FIXED = "fixed"
    DIRECTED_AI = "directed_ai"


SCHEMA_VERSION = "1.0.0"


def _require(value: Any, name: str) -> None:
    if value is None or (isinstance(value, str) and not value.strip()):
        raise SchemaError(f"{name} must be a non-empty value")


def _check_enum(value: Any, enum_type: type[Enum], name: str) -> None:
    if not isinstance(value, enum_type):
        raise SchemaError(f"{name} must be a {enum_type.__name__}, got {value!r}")


@dataclass(frozen=True)
class Span:
    """Half-open character range anchoring a flaw, edit, or comment."""

    start: int
    end: int

    def __post_init__(self) -> None:
        if self.start < 0 or self.end <= self.start:
            raise SchemaError(f"invalid span ({self.start}, {self.end})")


@dataclass(frozen=True)
class Tenant:
    id: str
    slug: str
    display_name: str
    created_at: str

    def __post_init__(self) -> None:
        _require(self.id, "id")
        _require(self.slug, "slug")
        _require(self.created_at, "created_at")


@dataclass(frozen=True)
class Role:
    """A hiring role; ``public_slug`` backs the proof-of-work page (#35)."""

    id: str
    tenant_id: str
    title: str
    domain: Domain
    public_slug: str

    def __post_init__(self) -> None:
        _require(self.id, "id")
        _require(self.tenant_id, "tenant_id")
        _require(self.title, "title")
        _require(self.public_slug, "public_slug")
        _check_enum(self.domain, Domain, "domain")


@dataclass(frozen=True)
class Candidate:
    """Minimal candidate record. PII stays in ``external_ref``/ATS."""

    id: str
    tenant_id: str
    external_ref: str
    display_name: str

    def __post_init__(self) -> None:
        _require(self.id, "id")
        _require(self.tenant_id, "tenant_id")
        _require(self.external_ref, "external_ref")


@dataclass(frozen=True)
class PlantedFlaw:
    """One serious flaw planted in a proposal, with the verified fix."""

    id: str
    kind: FlawKind
    severity: Severity
    anchor: Span
    description: str
    ground_truth_fix: str

    def __post_init__(self) -> None:
        _require(self.id, "id")
        _check_enum(self.kind, FlawKind, "kind")
        _check_enum(self.severity, Severity, "severity")
        _require(self.description, "description")
        _require(self.ground_truth_fix, "ground_truth_fix")


@dataclass(frozen=True)
class FlawedProposal:
    """A polished domain proposal carrying one or two planted flaws (#36).

    Platform asset (flaw library / proprietary-resources moat) — not
    tenant-owned, so it is referenced by key rather than exported.
    """

    id: str
    library_key: str
    version: int
    domain: Domain
    title: str
    body: str
    flaws: tuple[PlantedFlaw, ...]
    result_tag: ResultTag = ResultTag.SYNTHETIC

    MIN_FLAWS: ClassVar[int] = 1
    MAX_FLAWS: ClassVar[int] = 2

    def __post_init__(self) -> None:
        _require(self.id, "id")
        _require(self.library_key, "library_key")
        _require(self.title, "title")
        _require(self.body, "body")
        _check_enum(self.domain, Domain, "domain")
        _check_enum(self.result_tag, ResultTag, "result_tag")
        if self.version < 1:
            raise SchemaError("version must be >= 1")
        if not (self.MIN_FLAWS <= len(self.flaws) <= self.MAX_FLAWS):
            raise SchemaError(
                f"proposal must plant {self.MIN_FLAWS}-{self.MAX_FLAWS} flaws, "
                f"got {len(self.flaws)}"
            )
        ids = [f.id for f in self.flaws]
        if len(set(ids)) != len(ids):
            raise SchemaError("flaw ids must be unique within a proposal")
        n = len(self.body)
        for f in self.flaws:
            if f.anchor.end > n:
                raise SchemaError(
                    f"flaw {f.id} anchor {f.anchor} exceeds body length {n}"
                )


@dataclass(frozen=True)
class Assessment:
    """One flawed proposal assigned to one candidate for one role."""

    id: str
    tenant_id: str
    candidate_id: str
    role_id: str
    proposal_id: str
    status: AssessmentStatus
    assigned_at: str
    due_at: str

    def __post_init__(self) -> None:
        _require(self.id, "id")
        _require(self.tenant_id, "tenant_id")
        _require(self.candidate_id, "candidate_id")
        _require(self.role_id, "role_id")
        _require(self.proposal_id, "proposal_id")
        _check_enum(self.status, AssessmentStatus, "status")
        _require(self.assigned_at, "assigned_at")
        _require(self.due_at, "due_at")


@dataclass(frozen=True)
class Edit:
    """A single candidate edit operation against the proposal body."""

    kind: EditKind
    anchor: Span
    before: str
    after: str
    at: str

    def __post_init__(self) -> None:
        _check_enum(self.kind, EditKind, "kind")
        _require(self.at, "at")


@dataclass(frozen=True)
class Comment:
    """A candidate annotation — what they questioned (#36)."""

    anchor: Span
    text: str
    at: str

    def __post_init__(self) -> None:
        _require(self.text, "text")
        _require(self.at, "at")


@dataclass(frozen=True)
class TelemetryEvent:
    """AI-collaboration signal. ``payload_hash`` never stores raw prompt text."""

    kind: TelemetryKind
    at: str
    payload_hash: str

    def __post_init__(self) -> None:
        _check_enum(self.kind, TelemetryKind, "kind")
        _require(self.at, "at")
        _require(self.payload_hash, "payload_hash")


@dataclass(frozen=True)
class Submission:
    """A candidate's edited proposal plus its analytics trail."""

    id: str
    tenant_id: str
    assessment_id: str
    submitted_at: str
    edits: tuple[Edit, ...] = ()
    comments: tuple[Comment, ...] = ()
    telemetry: tuple[TelemetryEvent, ...] = ()

    def __post_init__(self) -> None:
        _require(self.id, "id")
        _require(self.tenant_id, "tenant_id")
        _require(self.assessment_id, "assessment_id")
        _require(self.submitted_at, "submitted_at")


@dataclass(frozen=True)
class RubricScore:
    dimension: RubricDimension
    score: float
    max_score: float = 1.0
    evidence: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _check_enum(self.dimension, RubricDimension, "dimension")
        if not (0.0 <= self.score <= self.max_score):
            raise SchemaError(
                f"score {self.score} outside [0, {self.max_score}]"
            )


@dataclass(frozen=True)
class ScoreReport:
    """Deterministic rubric outcome for one assessment."""

    id: str
    tenant_id: str
    assessment_id: str
    rubric_version: str
    scores: tuple[RubricScore, ...]
    result_tag: ResultTag
    created_at: str

    def __post_init__(self) -> None:
        _require(self.id, "id")
        _require(self.tenant_id, "tenant_id")
        _require(self.assessment_id, "assessment_id")
        _require(self.rubric_version, "rubric_version")
        _check_enum(self.result_tag, ResultTag, "result_tag")
        _require(self.created_at, "created_at")
        dims = [s.dimension for s in self.scores]
        if len(set(dims)) != len(dims):
            raise SchemaError("duplicate rubric dimensions in report")


Record = (
    Tenant
    | Role
    | Candidate
    | FlawedProposal
    | Assessment
    | Submission
    | ScoreReport
)

TenantScopedRecord = Role | Candidate | Assessment | Submission | ScoreReport
TENANT_SCOPED: tuple[type, ...] = get_args(TenantScopedRecord)


def _coerce(tp: Any, value: Any) -> Any:
    """Rebuild a hinted type from plain JSON values, recursively."""
    if tp is None or value is None:
        return value
    if isinstance(tp, type):
        if issubclass(tp, Enum):
            return tp(value)
        if is_dataclass(tp) and isinstance(value, dict):
            hints = _SUB_TYPES.get(tp.__name__, {})
            kwargs: dict[str, Any] = {}
            for f in fields(tp):
                if f.name.startswith("_") or f.name.isupper():
                    continue
                if f.name not in value:
                    raise SchemaError(
                        f"{tp.__name__} missing field {f.name!r}"
                    )
                hint = hints.get(f.name)
                raw = value[f.name]
                if isinstance(raw, (list, tuple)):
                    kwargs[f.name] = (
                        tuple(_coerce(hint, i) for i in raw)
                        if hint is not None
                        else tuple(raw)
                    )
                else:
                    kwargs[f.name] = _coerce(hint, raw)
            return tp(**kwargs)
    return value


def to_dict(record: Record) -> dict[str, Any]:
    """Serialize a record to a JSON-safe dict with a ``type`` tag."""
    out: dict[str, Any] = {"type": type(record).__name__}
    for f in fields(record):
        if f.name.startswith("_") or f.name.isupper():
            continue
        v = getattr(record, f.name)
        if isinstance(v, Enum):
            v = v.value
        elif is_dataclass(v):
            v = to_dict(v)  # type: ignore[arg-type]
            v.pop("type", None)
        elif isinstance(v, tuple):
            v = [_enum_or_dict(i) for i in v]
        out[f.name] = v
    return out


def _enum_or_dict(item: Any) -> Any:
    if isinstance(item, Enum):
        return item.value
    if is_dataclass(item):
        d = to_dict(item)  # type: ignore[arg-type]
        d.pop("type", None)
        return d
    return item


_TYPE_MAP: dict[str, type] = {
    t.__name__: t for t in get_args(Record)
}
_SUB_TYPES: dict[str, dict[str, type]] = {
    "PlantedFlaw": {"anchor": Span, "kind": FlawKind, "severity": Severity},
    "Edit": {"anchor": Span, "kind": EditKind},
    "Comment": {"anchor": Span},
    "FlawedProposal": {"flaws": PlantedFlaw, "domain": Domain, "result_tag": ResultTag},
    "Role": {"domain": Domain},
    "Assessment": {"status": AssessmentStatus},
    "Submission": {"edits": Edit, "comments": Comment, "telemetry": TelemetryEvent},
    "TelemetryEvent": {"kind": TelemetryKind},
    "RubricScore": {"dimension": RubricDimension},
    "ScoreReport": {"scores": RubricScore, "result_tag": ResultTag},
}


def from_dict(data: dict[str, Any]) -> Record:
    """Deserialize a dict produced by ``to_dict`` back into a record."""
    type_name = data.get("type")
    tp = _TYPE_MAP.get(str(type_name))
    if tp is None:
        raise SchemaError(f"unknown record type {type_name!r}")
    return cast(Record, _coerce(tp, data))


def field_names(tp: type) -> tuple[str, ...]:
    """Serializable field names for a record type (used by exporters/tests)."""
    return tuple(
        f.name for f in fields(tp) if not f.name.startswith("_") and not f.name.isupper()
    )

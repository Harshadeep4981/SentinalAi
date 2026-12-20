"""Proposed v1 contracts. Validation is executable; storage/engines are PLANNED."""
from datetime import time
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

Identifier = Annotated[str, Field(min_length=1, max_length=96, pattern=r"^[A-Za-z0-9._-]+$")]
NonNegative = Annotated[float, Field(ge=0)]
Confidence = Annotated[float, Field(ge=0, le=1)]
Mode = Literal["simulation", "video_replay"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, validate_default=True)


class Scoped(Contract):
    session_id: Identifier


class MonitoringSession(Scoped):
    source_mode: Mode
    property_timezone: str
    created_at: AwareDatetime
    state: Literal["created", "running", "paused", "completed", "interrupted", "failed"] = "created"
    schema_version: Literal["1"] = "1"

    @field_validator("property_timezone")
    @classmethod
    def timezone_exists(cls, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("Unknown IANA time zone") from exc
        return value


class SourceFrame(Scoped):
    frame_id: Identifier
    source_mode: Mode
    source_offset_seconds: NonNegative
    event_time: AwareDatetime
    ingested_at: AwareDatetime
    analysis_status: Literal["pending", "analysed", "sampled_out", "failed"] = "pending"
    timestamp_basis: Literal["virtual", "presentation", "fps_approximation"]
    description: str | None = Field(default=None, max_length=4096)
    evidence_path: str | None = Field(default=None, max_length=512)
    late: bool = False

    @model_validator(mode="after")
    def clock_mode(self):
        if (self.source_mode == "simulation") != (self.timestamp_basis == "virtual"):
            raise ValueError("Virtual timestamps are required only for simulation")
        return self


class TelemetrySample(Scoped):
    telemetry_id: Identifier
    event_time: AwareDatetime
    ingested_at: AwareDatetime
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    altitude_agl_m: float | None = Field(default=None, ge=0, le=10000)
    simulated: bool
    freshness: Literal["fresh", "stale", "unknown"] = "unknown"

    @model_validator(mode="after")
    def complete_position(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Latitude and longitude must both be known or both unknown")
        return self


class BoundingBox(Contract):
    x1: Confidence
    y1: Confidence
    x2: Confidence
    y2: Confidence

    @model_validator(mode="after")
    def ordered(self):
        if self.x1 >= self.x2 or self.y1 >= self.y2:
            raise ValueError("Normalized bounding box must have positive area")
        return self


class ObjectObservation(Scoped):
    observation_id: Identifier
    frame_id: Identifier
    track_id: Identifier | None = None
    object_class: Literal["person", "car", "vehicle", "truck", "unknown"]
    confidence: Confidence | None = None
    bbox: BoundingBox | None = None
    description: str | None = Field(default=None, max_length=4096)
    zone_id: Identifier | None = None
    zone_relation: Literal["inside", "outside", "boundary", "unknown"] = "unknown"
    provenance: Literal["simulation", "detector", "human_annotation"]
    knowledge: Literal["observed", "inferred"] = "observed"
    model_id: str | None = Field(default=None, max_length=128)
    colour: str | None = Field(default=None, max_length=40)
    activity: str | None = Field(default=None, max_length=128)
    source_attributes: dict[Annotated[str, Field(max_length=40)], Annotated[str, Field(max_length=128)]] = Field(default_factory=dict, max_length=16)
    track_provenance: Literal["source_hint"] | None = None
    extraction_method: Literal["source_annotation", "text_grammar_v1"] = "source_annotation"

    @model_validator(mode="after")
    def provenance_semantics(self):
        if self.confidence is not None and (self.provenance != "detector" or not self.model_id):
            raise ValueError("Model confidence requires detector provenance and model identifier")
        if self.provenance == "detector" and not self.model_id:
            raise ValueError("Detector output requires model identifier")
        if self.zone_id is None and self.zone_relation != "unknown":
            raise ValueError("Known zone relation requires a zone identifier")
        return self


class ObjectTrack(Scoped):
    track_id: Identifier
    object_class: Literal["person", "vehicle", "truck", "unknown"]
    first_seen: AwareDatetime
    last_seen: AwareDatetime
    identity_kind: Literal["temporary_track"] = "temporary_track"
    state: Literal["active", "exited", "stale", "uncertain"]
    observation_ids: list[Identifier] = Field(min_length=1, max_length=10000)

    @model_validator(mode="after")
    def ordered(self):
        if self.last_seen < self.first_seen:
            raise ValueError("last_seen precedes first_seen")
        return self


class EvidenceReference(Scoped):
    kind: Literal["frame", "telemetry", "event", "policy"]
    record_id: Identifier
    event_time: AwareDatetime | None = None
    source_offset_seconds: NonNegative | None = None
    policy_version: int | None = Field(default=None, ge=1)


class TemporalEvent(Scoped):
    event_id: Identifier
    track_id: Identifier
    event_type: Literal["visit", "zone_entry", "loitering", "possible_safety_event"]
    zone_id: Identifier | None = None
    started_at: AwareDatetime
    last_supported_at: AwareDatetime
    ended_at: AwareDatetime | None = None
    supported_duration_seconds: NonNegative
    state: Literal["active", "resolved", "stale", "uncertain"]
    evidence: list[EvidenceReference] = Field(min_length=1, max_length=10000)
    uncertainties: list[str] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def supported_interval(self):
        elapsed = (self.last_supported_at - self.started_at).total_seconds()
        if elapsed < 0 or self.supported_duration_seconds > elapsed:
            raise ValueError("Supported duration cannot exceed observed interval")
        if self.ended_at and self.ended_at < self.last_supported_at:
            raise ValueError("End precedes last supported observation")
        if (self.state == "resolved") != (self.ended_at is not None):
            raise ValueError("Only a resolved event has an evidenced end time")
        if any(ref.session_id != self.session_id for ref in self.evidence):
            raise ValueError("Evidence must belong to the event session")
        return self


class SecurityPolicy(Scoped):
    policy_id: Identifier
    version: int = Field(ge=1)
    zone_id: Identifier
    kind: Literal["loitering", "restricted_entry"]
    threshold_seconds: NonNegative = 300
    restricted_start: time = time(22)
    restricted_end: time = time(6)
    property_timezone: str
    severity: Literal["info", "warning", "critical"] = "warning"

    @model_validator(mode="after")
    def valid_window(self):
        MonitoringSession.timezone_exists(self.property_timezone)
        if self.restricted_start == self.restricted_end:
            raise ValueError("Restricted window endpoints must differ")
        if self.restricted_start.tzinfo or self.restricted_end.tzinfo:
            raise ValueError("Use property-local wall time without offsets")
        return self


class Alert(Scoped):
    alert_id: Identifier
    event_id: Identifier
    policy_id: Identifier
    policy_version: int = Field(ge=1)
    triggered_at: AwareDatetime
    updated_at: AwareDatetime
    severity: Literal["info", "warning", "critical"]
    state: Literal["active", "resolved", "uncertain", "stale"]
    reason: str = Field(min_length=1, max_length=4096)
    supported_duration_seconds: NonNegative = 0
    resolution_reason: str | None = Field(default=None, max_length=256)

    @model_validator(mode="after")
    def ordered(self):
        if self.updated_at < self.triggered_at:
            raise ValueError("Alert update precedes trigger")
        if (self.state == "resolved") != (self.resolution_reason is not None):
            raise ValueError("Resolved alerts require an explicit resolution reason")
        return self


class AgentToolTrace(Scoped):
    investigation_id: Identifier
    call_index: int = Field(ge=1, le=6)
    tool_name: Literal["search_events", "get_event", "get_frames", "get_telemetry", "get_policy"]
    redacted_arguments: dict[str, str | int | float | bool | None]
    status: Literal["success", "error", "timeout", "rejected"]
    latency_ms: NonNegative


class InvestigationResult(Scoped):
    investigation_id: Identifier
    event_id: Identifier | None = None
    status: Literal["validated", "fallback", "abstained", "failed", "stale"]
    origin: Literal["llm", "deterministic_fallback"]
    facts: list[str] = Field(max_length=100)
    interpretation: str | None = Field(default=None, max_length=4096)
    policy_result: str | None = Field(default=None, max_length=4096)
    uncertainties: list[str] = Field(max_length=100)
    evidence: list[EvidenceReference] = Field(max_length=100)
    recommendation: str = Field(max_length=4096)
    as_of: AwareDatetime

    @model_validator(mode="after")
    def grounding_shape(self):
        if self.facts and not self.evidence:
            raise ValueError("Facts require evidence references; database verification remains mandatory")
        if any(ref.session_id != self.session_id for ref in self.evidence):
            raise ValueError("Evidence belongs to another session")
        if self.status == "fallback" and self.origin != "deterministic_fallback":
            raise ValueError("Fallback must not be labelled LLM output")
        return self


class EvaluationResult(Contract):
    run_id: Identifier
    build_id: Identifier
    dataset_version: Identifier
    fixture_hash: str = Field(min_length=1, max_length=128)
    variant: Literal["A", "B", "C"]
    source_mode: Mode
    status: Literal["NOT RUN", "PASS", "FAIL", "BLOCKED", "DEFERRED"]
    sample_count: int = Field(ge=0)
    metrics: dict[str, float | None]
    config_reference: str
    hardware_reference: str
    raw_artifact_reference: str | None = None
    measured_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def measured_evidence(self):
        if self.status in {"PASS", "FAIL"} and (self.measured_at is None or not self.raw_artifact_reference):
            raise ValueError("Executed evaluation requires dated raw evidence")
        if self.status == "NOT RUN" and (any(v is not None for v in self.metrics.values()) or self.sample_count):
            raise ValueError("Unrun evaluation cannot contain measured results")
        return self


class HealthResponse(Contract):
    status: Literal["ok"] = "ok"
    application: Literal["Sentinel AI"] = "Sentinel AI"
    version: str
    build_id: str
    scope: Literal["process_and_config"] = "process_and_config"
    checks: dict[str, str] = Field(default_factory=lambda: {"http_handler": "ok", "configuration": "validated"})
    unimplemented: list[str] = Field(default_factory=lambda: ["real_video_perception", "live_model_inference"])


class SessionCreate(Contract):
    scenario_id: Identifier
    replay_speed: float = Field(default=60, ge=1, le=1000)
    execution_mode: Literal["realtime", "accelerated", "deterministic"] = "deterministic"


class QuestionRequest(Contract):
    question: str = Field(min_length=1,max_length=4000)

    @field_validator('question')
    @classmethod
    def nonblank_question(cls,value):
        if not value.strip(): raise ValueError('Question must contain non-whitespace text')
        return value.strip()


class IngestionRecord(Contract):
    frame: SourceFrame
    telemetry: list[TelemetrySample] = Field(default_factory=list, max_length=1000)
    observations: list[ObjectObservation] | None = Field(default=None, max_length=64)


class IngestionBatch(Contract):
    records: list[IngestionRecord] = Field(max_length=1000)


class GapInput(Contract):
    start: AwareDatetime
    end: AwareDatetime
    reason: str = Field(default="missing_frame", min_length=1, max_length=128)

    @model_validator(mode="after")
    def ordered_gap(self):
        if self.end < self.start:
            raise ValueError("Gap end precedes start")
        return self

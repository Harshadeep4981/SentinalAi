"""Typed model/tool contracts. Session scope is deliberately supplied by the server."""
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class StrictInput(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)


class SearchEvents(StrictInput):
    object_class: Literal['person','car','truck','vehicle','unknown']|None=None
    zone: str|None=Field(default=None,max_length=96,pattern=r'^[A-Za-z0-9._-]{1,96}$')
    event_type: Literal['visit','zone_entry','loitering','possible_safety_event']|None=None
    start: AwareDatetime|None=None
    end: AwareDatetime|None=None
    limit: int=Field(default=10,ge=1,le=10)


class GetEvent(StrictInput):
    event_id: str=Field(min_length=1,max_length=96,pattern=r'^[A-Za-z0-9._-]+$')


class GetFrames(StrictInput):
    frame_ids: list[str]=Field(min_length=1,max_length=10)


class GetTelemetry(StrictInput):
    frame_ids: list[str]=Field(min_length=1,max_length=10)


class GetPolicy(StrictInput):
    policy_id: str|None=Field(default=None,max_length=96)
    version: int|None=Field(default=None,ge=1)


class GetObjectHistory(StrictInput):
    track_id: str|None=Field(default=None,min_length=1,max_length=96,pattern=r'^[A-Za-z0-9._-]+$')
    object_class: Literal['person','car','truck','vehicle','unknown']|None=None

    @model_validator(mode='after')
    def one_target(self):
        if (self.track_id is None)==(self.object_class is None):
            raise ValueError('Provide exactly one session track ID or observed object class')
        return self


class GetAlert(StrictInput):
    alert_id: str=Field(min_length=1,max_length=96,pattern=r'^[A-Za-z0-9._-]+$')


class GetEventStatistics(StrictInput):
    object_class: Literal['person','car','truck','vehicle','unknown']|None=None
    zone: str|None=Field(default=None,max_length=96,pattern=r'^[A-Za-z0-9._-]{1,96}$')


class FactClaim(StrictInput):
    fact_type: Literal['object_class','zone','started_at','last_supported_at','supported_duration_seconds',
        'policy_id','policy_version','alert_state','visit_count','telemetry_freshness']
    value: str|int|float|bool
    evidence_ids: list[str]=Field(min_length=1,max_length=10)


class InvestigationDraft(StrictInput):
    facts: list[FactClaim]=Field(default_factory=list,max_length=20)
    recommendation: Literal['human_review','no_additional_review','clarification_required']
    answer_type: Literal['alert_explanation','event_summary','visit_count','last_observation',
        'supported_duration','departure_status','evidence_list','session_summary','no_matching_evidence',
        'clarification']|None=None
    target_id: str|None=Field(default=None,max_length=96)
    uncertainty_codes: list[str]=Field(default_factory=list,max_length=20)


class ToolCall(BaseModel):
    model_config=ConfigDict(extra='forbid')
    call_id: str=Field(min_length=1,max_length=128)
    name: str=Field(min_length=1,max_length=64)
    arguments_json: str=Field(max_length=8192)


class ProviderTurn(BaseModel):
    model_config=ConfigDict(extra='forbid')
    tool_calls: list[ToolCall]=Field(default_factory=list,max_length=6)
    final_json: str|None=Field(default=None,max_length=16384)
    input_tokens: int|None=Field(default=None,ge=0)
    output_tokens: int|None=Field(default=None,ge=0)

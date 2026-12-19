"""Validated configuration; policy defaults are contracts, not running engines."""
from datetime import time
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SENTINEL_", env_file=ROOT / ".env", extra="forbid",
        validate_default=True, allow_inf_nan=False, hide_input_in_errors=True,
    )
    environment: Literal["local", "test", "production"] = "local"
    build_id: str = Field(default="phase1-local-20261219", pattern=r"^[A-Za-z0-9._-]{1,80}$")
    database_path: Path = ROOT / 'data' / 'sentinel.sqlite3'
    sqlite_busy_timeout_ms: int = Field(default=2000, ge=1, le=10000)
    max_active_replays: int = Field(default=1, ge=1, le=1)
    max_sessions: int = Field(default=1000, ge=1, le=10000)
    property_timezone: str = "Asia/Kolkata"
    loitering_seconds: int = Field(default=300, ge=1, le=86400)
    restricted_zone_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9._-]{1,96}$")
    extended_presence_seconds: int | None = Field(default=None, ge=1, le=86400)
    restricted_start: time = time(22)
    restricted_end: time = time(6)
    max_observation_gap_seconds: float = Field(default=2, gt=0, le=60)
    telemetry_tolerance_seconds: float = Field(default=2, ge=0, le=60)
    late_frame_buffer_seconds: float = Field(default=2, ge=0, le=60)
    confidence_cutoff: float = Field(default=0.5, ge=0, le=1)
    max_input_bytes: int = Field(default=1_048_576, ge=1024, le=10_485_760)
    max_frames_per_batch: int = Field(default=1000, ge=1, le=10000)
    ingestion_queue_size: int = Field(default=256, ge=1, le=10000)
    agent_queue_size: int = Field(default=16, ge=1, le=256)
    agent_max_tool_calls: int = Field(default=6, ge=1, le=6)
    agent_budget_seconds: float = Field(default=30, gt=0, le=30)
    provider_timeout_seconds: float = Field(default=10, gt=0, le=30)
    provider_max_retries: int = Field(default=1, ge=0, le=2)
    retry_backoff_seconds: float = Field(default=1, ge=0, le=5)

    @field_validator("property_timezone")
    @classmethod
    def valid_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("Use an installed IANA property time zone") from exc
        return value

    @model_validator(mode="after")
    def coherent_budgets(self):
        if self.restricted_start.tzinfo or self.restricted_end.tzinfo:
            raise ValueError("Restricted hours use property-local wall times without offsets")
        if self.restricted_start == self.restricted_end:
            raise ValueError("Equal restricted window endpoints are ambiguous")
        if self.provider_timeout_seconds > self.agent_budget_seconds:
            raise ValueError("Provider timeout exceeds total agent budget")
        return self

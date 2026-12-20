"""Validated configuration; policy defaults are contracts, not running engines."""
from datetime import time
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SENTINEL_", env_file=ROOT / ".env", extra="forbid",
        validate_default=True, allow_inf_nan=False, hide_input_in_errors=True,
    )
    environment: Literal["local", "test", "production"] = "local"
    build_id: str = Field(default="phase3-local-20261220", pattern=r"^[A-Za-z0-9._-]{1,80}$")
    public_demo_mode: bool = False
    agent_enabled: bool = True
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
    api_requests_per_minute: int = Field(default=120, ge=10, le=10000)
    agent_requests_per_minute: int = Field(default=6, ge=1, le=1000)
    rate_limit_max_clients: int = Field(default=4096, ge=16, le=100000)
    ingestion_queue_size: int = Field(default=256, ge=1, le=10000)
    agent_queue_size: int = Field(default=16, ge=1, le=256)
    agent_max_tool_calls: int = Field(default=6, ge=1, le=6)
    agent_budget_seconds: float = Field(default=30, gt=0, le=30)
    provider_timeout_seconds: float = Field(default=10, gt=0, le=30)
    provider_max_retries: int = Field(default=1, ge=0, le=2)
    retry_backoff_seconds: float = Field(default=1, ge=0, le=5)
    agent_provider: Literal['openai_compatible'] | None = None
    agent_model_id: str | None = Field(default=None, min_length=1, max_length=128)
    agent_base_url: str | None = Field(default=None, min_length=8, max_length=512)
    agent_api_key: SecretStr | None = Field(default=None, repr=False)
    agent_max_model_requests: int = Field(default=8, ge=1, le=8)
    agent_max_context_chars: int = Field(default=12000, ge=1000, le=24000)
    agent_max_output_tokens: int = Field(default=1200, ge=64, le=4000)
    agent_max_result_bytes: int = Field(default=32768, ge=1024, le=65536)
    max_active_investigations: int = Field(default=1, ge=1, le=1)
    max_pending_investigations: int = Field(default=16, ge=1, le=64)
    max_conversations_per_session: int = Field(default=32, ge=1, le=100)
    max_conversation_messages: int = Field(default=20, ge=4, le=40)
    max_question_chars: int = Field(default=2000, ge=64, le=4000)
    max_manual_retries_per_hour: int = Field(default=3, ge=1, le=10)

    @field_validator("property_timezone")
    @classmethod
    def valid_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("Use an installed IANA property time zone") from exc
        return value

    @field_validator('agent_base_url')
    @classmethod
    def valid_provider_url(cls,value):
        if value is None:return value
        parts=urlsplit(value)
        loopback=parts.scheme=='http' and parts.hostname in {'127.0.0.1','localhost'}
        if (parts.scheme!='https' and not loopback) or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
            raise ValueError('Provider URL must use HTTPS (or loopback HTTP) and contain no credentials, query, or fragment')
        return value.rstrip('/')

    @model_validator(mode="after")
    def coherent_budgets(self):
        if self.restricted_start.tzinfo or self.restricted_end.tzinfo:
            raise ValueError("Restricted hours use property-local wall times without offsets")
        if self.restricted_start == self.restricted_end:
            raise ValueError("Equal restricted window endpoints are ambiguous")
        if self.provider_timeout_seconds > self.agent_budget_seconds:
            raise ValueError("Provider timeout exceeds total agent budget")
        return self

    @property
    def agent_provider_configured(self) -> bool:
        return bool(self.agent_enabled and self.agent_provider and self.agent_model_id and self.agent_base_url and self.agent_api_key)

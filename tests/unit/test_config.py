from datetime import time

import pytest
from pydantic import ValidationError

from backend.app.config import Settings


def test_defaults_and_example_are_equivalent():
    defaults = Settings(_env_file=None)
    example = Settings(_env_file='.env.example')
    assert defaults == example
    assert defaults.loitering_seconds == 300
    assert defaults.restricted_start == time(22)
    assert defaults.restricted_end == time(6)
    assert defaults.agent_max_tool_calls == 6
    assert defaults.agent_budget_seconds == 30


@pytest.mark.parametrize('values', [
    {'property_timezone':'not/a-zone'}, {'loitering_seconds':0},
    {'max_observation_gap_seconds':0}, {'telemetry_tolerance_seconds':-0.1},
    {'confidence_cutoff':1.001}, {'confidence_cutoff':float('nan')},
    {'max_input_bytes':0}, {'max_frames_per_batch':10001},
    {'max_active_replays':2},
    {'ingestion_queue_size':0}, {'agent_queue_size':0},
    {'agent_max_tool_calls':7}, {'agent_budget_seconds':31},
    {'provider_max_retries':3}, {'provider_timeout_seconds':31},
    {'provider_timeout_seconds':10,'agent_budget_seconds':9},
    {'restricted_start':'06:00:00'}, {'restricted_start':'22:00:00+05:30'},
    {'build_id':'unsafe\nlog'}, {'unknown_setting':True},
])
def test_invalid_configuration_fails(values):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **values)


def test_environment_override_and_invalid_environment(monkeypatch):
    monkeypatch.setenv('SENTINEL_LOITERING_SECONDS','600')
    assert Settings(_env_file=None).loitering_seconds == 600
    monkeypatch.setenv('SENTINEL_LOITERING_SECONDS','zero')
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_unknown_dotenv_field_is_not_silently_ignored(tmp_path):
    env = tmp_path/'bad.env'
    env.write_text('SENTINEL_LOITERNG_SECONDS=5\n',encoding='utf-8')
    with pytest.raises(ValidationError):
        Settings(_env_file=env)

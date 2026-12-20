"""One bounded live-provider availability probe; prints no prompts, answers or secrets."""
import tempfile
import time
from pathlib import Path
import sys

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.config import Settings
from backend.app.main import create_app


def main() -> int:
    with tempfile.TemporaryDirectory(prefix='sentinel-phase5-') as temp:
        settings = Settings(database_path=Path(temp) / 'probe.sqlite3')
        print(f'configured={settings.agent_provider_configured}')
        print(f'provider={settings.agent_provider or "missing"}')
        print(f'model_present={bool(settings.agent_model_id)}')
        print(f'base_url_present={bool(settings.agent_base_url)}')
        print(f'api_key_present={bool(settings.agent_api_key)}')
        if not settings.agent_provider_configured:
            print('outcome=blocked_missing_configuration')
            return 2

        started = time.perf_counter()
        with TestClient(create_app(settings)) as client:
            session = client.post('/sessions', json={
                'scenario_id': 'normal_daytime', 'replay_speed': 1000,
                'execution_mode': 'deterministic',
            }).json()['session_id']
            client.post(f'/sessions/{session}/replay')
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                if client.get(f'/sessions/{session}/progress').json()['state'] == 'completed':
                    break
                time.sleep(.02)
            manager=client.app.state.agents
            manager.shutdown()
            conversation = client.post(f'/sessions/{session}/conversations').json()['conversation_id']
            response = client.post(
                f'/sessions/{session}/conversations/{conversation}/messages',
                json={'question': 'Where was the person last seen? Cite the supporting observation.'},
            )
            print(f'http_status={response.status_code}')
            if response.status_code!=202:return 1
            from backend.app.agent.runner import InvestigationRunner
            job=client.app.state.store.investigation_job(session,response.json()['job_id'])
            outcome=InvestigationRunner(client.app.state.store,settings,manager.provider).run(job)
            print(f'answer_state={outcome.state}')
            print(f'answer_origin={outcome.origin}')
            print(f'provider_error_code={(outcome.result or {}).get("error_code")}')
            print(f'model_request_count={(outcome.usage or {}).get("model_requests",0)}')
            print(f'tool_call_count={(outcome.usage or {}).get("tool_calls",0)}')
            print(f'elapsed_seconds={time.perf_counter() - started:.3f}')
            recorded=client.app.state.store.investigation_job(session,job['job_id'])['trace']
            print(f'recorded_model_requests={sum(item.get("kind")=="model_request" for item in recorded)}')
            print(f'recorded_tool_calls={sum(item.get("kind")=="tool_execution" for item in recorded)}')
            print('trace_codes='+','.join(str(item.get('error_code') or item.get('status')) for item in recorded))
            print('trace_steps='+','.join(f'{item.get("kind")}:{item.get("name")}:{item.get("status")}' for item in recorded))
            if outcome.origin=='llm':
                print('outcome=live_model_verified')
                return 0
            print('outcome=live_model_not_verified')
            return 3


if __name__ == '__main__':
    raise SystemExit(main())

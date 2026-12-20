import json
import logging

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app


def test_health_reports_only_implemented_checks_and_logs_startup(caplog):
    caplog.set_level(logging.INFO,logger='uvicorn.error')
    with TestClient(create_app(Settings(_env_file=None,environment='test'))) as client:
        response=client.get('/health')
        assert response.status_code==200
        body=response.json()
        assert body['version']=='0.1.0'
        assert body['scope']=='process_and_config'
        assert body['checks']=={'http_handler':'ok','configuration':'validated'}
        ready=client.get('/ready')
        assert ready.status_code==200 and ready.json()['checks']=={'database':'ok'}
        assert {'real_video_perception','live_model_inference'}==set(body['unimplemented'])
        assert 'persistence' not in body['unimplemented']
        assert '/ask' not in client.get('/openapi.json').json()['paths']
        assert '/sessions' in client.get('/openapi.json').json()['paths']
    startup=[json.loads(r.message) for r in caplog.records if r.message.startswith('{')]
    assert startup[0]['event']=='startup'
    assert startup[-1]['event']=='shutdown'


def test_error_envelopes_and_unimplemented_endpoint():
    with TestClient(create_app(Settings(_env_file=None))) as client:
        response=client.get('/ask')
        assert response.status_code==404
        assert response.json()['error']['code']=='http_404'
        assert client.get('/sessions').json()['total']==0
        assert client.post('/health').status_code==405


def test_http_rate_limits_return_bounded_retry_after_and_health_remains_available(tmp_path):
    settings=Settings(_env_file=None,database_path=tmp_path/'rate-limit.sqlite3',api_requests_per_minute=10)
    with TestClient(create_app(settings)) as client:
        for _ in range(10): assert client.get('/scenarios').status_code==200
        limited=client.get('/scenarios')
        assert limited.status_code==429
        assert limited.json()['error']['code']=='rate_limit_exceeded'
        assert int(limited.headers['retry-after'])>=1
        assert client.get('/health').status_code==200
        assert client.get('/ready').status_code==200


def test_agent_queue_has_a_separate_tighter_http_rate_limit(tmp_path):
    settings=Settings(_env_file=None,database_path=tmp_path/'agent-rate-limit.sqlite3',
        api_requests_per_minute=20,agent_requests_per_minute=1)
    with TestClient(create_app(settings)) as client:
        path='/sessions/not-a-session/conversations/not-a-conversation/messages'
        assert client.post(path,json={'question':'safe test'}).status_code==404
        limited=client.post(path,json={'question':'safe test'})
        assert limited.status_code==429
        assert limited.json()['error']['code']=='rate_limit_exceeded'


def test_public_demo_owner_cookie_isolation_and_production_ground_truth_route(tmp_path):
    settings=Settings(_env_file=None,environment='production',public_demo_mode=True,agent_enabled=False,
        database_path=tmp_path/'public-demo.sqlite3',max_sessions=8)
    app=create_app(settings)
    with TestClient(app,base_url='https://testserver') as owner:
        ready=owner.get('/api/ready')
        assert ready.status_code==200
        cookie=ready.headers['set-cookie']
        created=owner.post('/api/sessions',json={'scenario_id':'normal_daytime','execution_mode':'deterministic'})
        assert created.status_code==201
        sid=created.json()['session_id']
        assert 'HttpOnly' in cookie and 'Secure' in cookie and 'SameSite=Strict' in cookie
        assert owner.get('/api/sessions').json()['total']==1
        assert owner.get(f'/api/sessions/{sid}').status_code==200
    with TestClient(app,base_url='https://testserver') as stranger:
        assert stranger.get('/api/sessions').json()['total']==0
        assert stranger.get(f'/api/sessions/{sid}').status_code==404
        assert stranger.get('/api/evaluation/scenarios').status_code==404


def test_demo_configuration_disables_live_provider_even_if_credentials_are_set():
    settings=Settings(_env_file=None,agent_enabled=False,agent_provider='openai_compatible',
        agent_model_id='configured-but-disabled',agent_base_url='https://provider.example/v1',agent_api_key='private-test')
    assert settings.agent_provider_configured is False


def test_validation_does_not_echo_input():
    app=create_app(Settings(_env_file=None))
    @app.get('/test-validation')
    def probe(count:int):
        return {'count':count}
    with TestClient(app) as client:
        response=client.get('/test-validation?count=private-input-marker')
        assert response.status_code==422
        assert 'private-input-marker' not in response.text
        assert response.json()['error']['fields'][0]['location']==['query','count']


def test_unexpected_failure_is_explicit_without_raw_exception(caplog):
    app=create_app(Settings(_env_file=None))
    @app.get('/test-failure')
    def probe():
        raise RuntimeError('private-input-marker')
    with TestClient(app,raise_server_exceptions=False) as client:
        response=client.get('/test-failure')
    assert response.status_code==500
    assert response.json()['error']['code']=='internal_error'
    assert 'private-input-marker' not in response.text+caplog.text
    assert 'RuntimeError' in caplog.text

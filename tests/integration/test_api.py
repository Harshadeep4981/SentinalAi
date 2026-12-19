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
        assert {'llm','real_video_perception','temporal_reasoning'}.issubset(body['unimplemented'])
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

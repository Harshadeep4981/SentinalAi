from datetime import datetime, timedelta
import time
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.ingestion.scenarios import load_scenario
from backend.app.main import create_app
from backend.app.schemas import IngestionRecord, ObjectObservation, SourceFrame


def test_temporal_retrieval_api_is_session_scoped_and_returns_evidence(tmp_path):
    settings=Settings(_env_file=None,database_path=tmp_path/'api.sqlite3',loitering_seconds=1)
    with TestClient(create_app(settings)) as client:
        first=client.post('/sessions',json={'scenario_id':'normal_daytime'}).json()['session_id']
        second=client.post('/sessions',json={'scenario_id':'normal_daytime'}).json()['session_id']
        at=datetime(2026,12,18,22,tzinfo=ZoneInfo('Asia/Kolkata'))
        frame=SourceFrame(session_id=first,frame_id='api-frame',source_mode='simulation',source_offset_seconds=0,
            event_time=at,ingested_at=at,timestamp_basis='virtual',description='Simulated person at gate.')
        obs=ObjectObservation(session_id=first,observation_id='api-obs',frame_id='api-frame',track_id='api-person',
            track_provenance='source_hint',object_class='person',zone_id='main_gate',zone_relation='inside',provenance='simulation')
        assert client.post(f'/sessions/{first}/frames',json=IngestionRecord(frame=frame,observations=[obs]).model_dump(mode='json')).status_code==200
        client.post(f'/sessions/{first}/flush')
        track_page=client.get(f'/sessions/{first}/tracks').json()
        event_page=client.get(f'/sessions/{first}/events?object_class=person&zone=main_gate').json()
        assert track_page['total']==1 and track_page['items'][0]['association_provenance']=='source_hint'
        assert client.get(f"/sessions/{first}/tracks/{track_page['items'][0]['track_id']}/evidence").json()['total']==1
        assert event_page['total']==1
        event_id=event_page['items'][0]['event_id']
        assert client.get(f'/sessions/{first}/events/{event_id}/evidence').json()['total']==1
        assert client.get(f'/sessions/{second}/events/{event_id}').status_code==404
        assert client.get(f'/sessions/{first}/policies').json()['items'][0]['policy_id']=='gate_loitering'
        at2=at+timedelta(seconds=1)
        frame2=frame.model_copy(update={'frame_id':'api-frame-2','source_offset_seconds':1,'event_time':at2,'ingested_at':at2})
        obs2=obs.model_copy(update={'observation_id':'api-obs-2','frame_id':'api-frame-2'})
        client.post(f'/sessions/{first}/frames',json=IngestionRecord(frame=frame2,observations=[obs2]).model_dump(mode='json'))
        client.post(f'/sessions/{first}/flush')
        alert_page=client.get(f'/sessions/{first}/alerts?state=active').json()
        assert alert_page['total']==1
        alert=alert_page['items'][0]
        evidence=client.get(f"/sessions/{first}/alerts/{alert['alert_id']}/evidence").json()
        assert evidence['total']==2
        assert {e['frame_id'] for e in evidence['items']}=={'api-frame','api-frame-2'}


def test_midnight_replay_alert_survives_backend_restart(tmp_path):
    settings=Settings(_env_file=None,database_path=tmp_path/'midnight.sqlite3')
    with TestClient(create_app(settings)) as client:
        sid=client.post('/sessions',json={'scenario_id':'midnight_gate','execution_mode':'deterministic'}).json()['session_id']
        assert client.post(f'/sessions/{sid}/replay').status_code==200
        deadline=time.monotonic()+15
        progress={}
        while time.monotonic()<deadline:
            progress=client.get(f'/sessions/{sid}/progress').json()
            if progress['state']=='completed': break
            assert progress['state'] not in {'failed','interrupted'}
            time.sleep(.05)
        assert progress['state']=='completed'
        page=client.get(f'/sessions/{sid}/alerts?state=active').json()
        assert page['total']==1
        alert=page['items'][0]
        assert alert['policy_id']=='gate_loitering'
        assert alert['triggered_at'].startswith('2026-12-18T18:33:00')
        assert alert['supported_duration_seconds']==360
        assert client.get(f"/sessions/{sid}/alerts/{alert['alert_id']}/evidence?limit=200").json()['total']==181
    with TestClient(create_app(settings)) as reopened:
        assert reopened.get(f'/sessions/{sid}/alerts').json()['total']==1
        assert reopened.get(f'/sessions/{sid}/events').json()['total']==1


def test_normal_daytime_replay_creates_no_policy_alert(tmp_path):
    settings=Settings(_env_file=None,database_path=tmp_path/'daytime.sqlite3')
    with TestClient(create_app(settings)) as client:
        sid=client.post('/sessions',json={'scenario_id':'normal_daytime','execution_mode':'deterministic'}).json()['session_id']
        client.post(f'/sessions/{sid}/replay')
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            progress=client.get(f'/sessions/{sid}/progress').json()
            if progress['state']=='completed': break
            assert progress['state'] not in {'failed','interrupted'}
            time.sleep(.05)
        assert progress['state']=='completed'
        assert client.get(f'/sessions/{sid}/alerts').json()['total']==0

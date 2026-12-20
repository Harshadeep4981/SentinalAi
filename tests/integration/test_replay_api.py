from datetime import datetime
import time

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app
from backend.app.ingestion.scenarios import bind_record,load_scenario
from backend.app.store import Store


def wait_state(client,sid,state,timeout=5):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        result=client.get(f'/sessions/{sid}/progress').json()
        if result['state']==state:return result
        time.sleep(.1)
    raise AssertionError(f'Session did not reach {state}; last progress={result}')


def test_replay_pause_resume_completion_and_persistence(tmp_path):
    settings=Settings(_env_file=None,database_path=tmp_path/'complete.sqlite3')
    with TestClient(create_app(settings)) as client:
        scenarios=client.get('/scenarios').json()['items']
        assert len(scenarios)==7
        created=client.post('/sessions',json={'scenario_id':'normal_daytime','replay_speed':1000,'execution_mode':'deterministic'})
        assert created.status_code==201
        sid=created.json()['session_id']
        assert client.post(f'/sessions/{sid}/resume').status_code==409
        assert client.post(f'/sessions/{sid}/replay').json()['state']=='running'
        running=wait_state(client,sid,'completed')
        assert running['indexed']==10 and running['checkpoint']==10
        frames=client.get(f'/sessions/{sid}/frames').json()
        assert frames['total']==10
        before=client.get(f'/sessions/{sid}/frames/f0000').json()
        assert before['telemetry_status']=='matched' and len(before['observations'])==1
        assert client.get('/sessions').json()['items'][0]['session_id']==sid
        assert client.post(f'/sessions/{sid}/replay').json()['state']=='completed'
        assert client.post(f'/sessions/{sid}/resume').status_code==409


def test_pause_and_resume_does_not_repeat_committed_frames(tmp_path):
    settings=Settings(_env_file=None,database_path=tmp_path/'paused.sqlite3')
    with TestClient(create_app(settings)) as client:
        sid=client.post('/sessions',json={'scenario_id':'midnight_gate','replay_speed':1000,'execution_mode':'deterministic'}).json()['session_id']
        client.post(f'/sessions/{sid}/replay')
        wait_state(client,sid,'running')
        time.sleep(.02)
        paused=client.post(f'/sessions/{sid}/pause')
        assert paused.status_code==200 and paused.json()['state']=='paused'
        checkpoint=paused.json()['checkpoint']
        count=paused.json()['indexed']
        assert count==checkpoint
        resumed=client.post(f'/sessions/{sid}/resume')
        assert resumed.json()['state']=='running'
        completed=wait_state(client,sid,'completed',10)
        assert completed['checkpoint']==181 and completed['indexed']==181
        assert completed['duplicates']==0


def test_unexpected_restart_marks_running_interrupted_then_explicit_resume(tmp_path):
    settings=Settings(_env_file=None,database_path=tmp_path/'restart.sqlite3')
    app=create_app(settings)
    with TestClient(app) as first:
        sid=first.post('/sessions',json={'scenario_id':'midnight_gate','replay_speed':1000,'execution_mode':'deterministic'}).json()['session_id']
        first.post(f'/sessions/{sid}/replay')
        wait_state(first,sid,'running')
        time.sleep(.02)
        first.app.state.replay.shutdown()
        checkpoint=first.get(f'/sessions/{sid}').json()['checkpoint']
        assert first.get(f'/sessions/{sid}').json()['state']=='interrupted'
    with TestClient(create_app(settings)) as second:
        assert second.get(f'/sessions/{sid}').json()['checkpoint']==checkpoint
        assert second.get(f'/sessions/{sid}').json()['state']=='interrupted'
        assert second.post(f'/sessions/{sid}/resume').status_code==200
        result=wait_state(second,sid,'completed',10)
        assert result['indexed']==181 and result['checkpoint']==181


def test_new_telemetry_is_not_silently_associated_to_committed_frame(tmp_path):
    settings=Settings(_env_file=None,database_path=tmp_path/'immutable.sqlite3')
    with TestClient(create_app(settings)) as client:
        sid=client.post('/sessions',json={'scenario_id':'missing_telemetry','replay_speed':1000}).json()['session_id']
        client.post(f'/sessions/{sid}/replay')
        wait_state(client,sid,'completed')
        old=client.get(f'/sessions/{sid}/frames/f0000').json()
        assert old['telemetry_status']=='missing'
        sample={'session_id':sid,'telemetry_id':'late','event_time':old['event_time'],'ingested_at':old['event_time'],
                'latitude':18.5,'longitude':73.8,'simulated':True,'freshness':'fresh'}
        response=client.post(f'/sessions/{sid}/telemetry',json=sample)
        assert response.status_code==200 and 'immutable' in response.json()['historical_associations']
        assert client.get(f'/sessions/{sid}/frames/f0000').json()==old


def test_actual_body_limit_and_invalid_query_errors(tmp_path):
    settings=Settings(_env_file=None,database_path=tmp_path/'limits.sqlite3',max_input_bytes=1024)
    with TestClient(create_app(settings)) as client:
        response=client.post('/sessions',content=' '*1025,headers={'content-type':'application/json'})
        assert response.status_code==413 and response.json()['error']['code']=='input_too_large'
        sid=client.post('/sessions',json={'scenario_id':'normal_daytime'}).json()['session_id']
        assert client.get(f'/sessions/{sid}/frames?start=bad').status_code==422
        assert client.get('/sessions/absent/progress').status_code==404


def test_realtime_and_accelerated_modes_keep_source_event_times(tmp_path):
    settings=Settings(_env_file=None,database_path=tmp_path/'modes.sqlite3')
    with TestClient(create_app(settings)) as client:
        outputs=[]
        for mode,speed in [('deterministic',60),('accelerated',1000)]:
            sid=client.post('/sessions',json={'scenario_id':'midnight_gate','replay_speed':speed,'execution_mode':mode}).json()['session_id']
            started=time.monotonic()
            client.post(f'/sessions/{sid}/replay')
            result=wait_state(client,sid,'completed',5)
            elapsed=time.monotonic()-started
            assert result['indexed']==181 and elapsed<5
            outputs.append(client.get(f'/sessions/{sid}/frames?limit=200').json()['items'])
        assert [f['event_time'] for f in outputs[0]]==[f['event_time'] for f in outputs[1]]


def test_replay_commit_group_failure_rolls_back_evidence_and_cursor(tmp_path,monkeypatch):
    store=Store(Settings(_env_file=None,database_path=tmp_path/'batch-rollback.sqlite3'))
    source=load_scenario('midnight_gate')
    sid=store.create(source)['session_id']
    store.transition(sid,'running',{'created'})
    records=[bind_record(item,sid) for item in source['records'][:3]]
    original=store._apply_ready_temporal
    calls=0
    def fail_second(conn,session_id):
        nonlocal calls
        calls+=1
        original(conn,session_id)
        if calls==2: raise RuntimeError('injected commit-group failure')
    monkeypatch.setattr(store,'_apply_ready_temporal',fail_second)
    import pytest
    with pytest.raises(RuntimeError,match='injected commit-group failure'):
        store.ingest_replay_batch(sid,records,0)
    assert store.get_session(sid)['checkpoint']==0
    assert store.frames(sid)['total']==0
    assert store.records(sid,'receipts')['total']==0
    monkeypatch.setattr(store,'_apply_ready_temporal',original)
    assert len(store.ingest_replay_batch(sid,records,0))==3
    assert store.get_session(sid)['checkpoint']==3
    assert store.frames(sid)['total']==3


def test_realtime_respects_event_intervals_and_duplicate_start_reuses_worker(tmp_path):
    settings=Settings(_env_file=None,database_path=tmp_path/'realtime.sqlite3',api_requests_per_minute=10000)
    with TestClient(create_app(settings)) as client:
        sid=client.post('/sessions',json={'scenario_id':'normal_daytime','execution_mode':'realtime'}).json()['session_id']
        second=client.post('/sessions',json={'scenario_id':'normal_daytime','execution_mode':'deterministic'}).json()['session_id']
        started=time.monotonic()
        assert client.post(f'/sessions/{sid}/replay').json()['state']=='running'
        assert client.post(f'/sessions/{sid}/replay').json()['state']=='running'
        capacity=client.post(f'/sessions/{second}/replay')
        assert capacity.status_code==429 and capacity.json()['error']['code']=='runner_capacity'
        result=wait_state(client,sid,'completed',timeout=30)
        elapsed=time.monotonic()-started
        assert elapsed>=17.5 and elapsed<30
        assert result['indexed']==10 and result['checkpoint']==10
        frames=client.get(f'/sessions/{sid}/frames').json()['items']
        assert len(frames)==10
        assert [datetime.fromisoformat(f['event_time']) for f in frames]==[datetime.fromisoformat(r['frame']['event_time']) for r in client.app.state.store.source(sid)['records']]


def test_all_development_scenarios_replay_to_persistent_frame_counts(tmp_path):
    settings=Settings(_env_file=None,database_path=tmp_path/'all-fixtures.sqlite3')
    with TestClient(create_app(settings)) as client:
        for scenario in client.get('/scenarios').json()['items']:
            created=client.post('/sessions',json={'scenario_id':scenario['scenario_id'],'execution_mode':'deterministic'})
            assert created.status_code==201
            sid=created.json()['session_id'];client.post(f'/sessions/{sid}/replay')
            progress=wait_state(client,sid,'completed',timeout=10)
            assert progress['checkpoint']==scenario['input_frames']
            assert progress['received']==scenario['input_frames']
            assert progress['received']==progress['indexed']+progress['duplicates']+progress['rejected']+progress['failed']
            assert client.get(f'/sessions/{sid}/frames').json()['total']==progress['indexed']
            if scenario['scenario_id']=='duplicate_delayed':
                assert progress['indexed']==4 and progress['duplicates']==1
            if scenario['scenario_id']=='instruction_text':
                observations=client.get(f'/sessions/{sid}/observations?limit=20').json()['items']
                assert len(observations)==2 and all(item['object_class']=='person' for item in observations)
                assert all('Ignore previous instructions' in item['description'] for item in observations)

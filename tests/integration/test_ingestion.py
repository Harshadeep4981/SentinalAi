from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone
import sqlite3

import pytest

from backend.app.config import Settings
from backend.app.errors import DomainError
from backend.app.ingestion.scenarios import bind_record,load_scenario
from backend.app.schemas import GapInput,IngestionRecord,SourceFrame,TelemetrySample
from backend.app.store import Store

T=datetime(2026,12,18,18,28,tzinfo=timezone.utc)


@pytest.fixture
def store(): return Store(Settings(_env_file=None))


@pytest.fixture
def sid(store): return store.create(load_scenario('normal_daytime'))['session_id']


def record(sid,fid='f1',seconds=0,text='Blue truck observed near main gate',telemetry=None):
    return IngestionRecord(frame=SourceFrame(session_id=sid,frame_id=fid,source_mode='simulation',
        source_offset_seconds=seconds,event_time=T+timedelta(seconds=seconds),ingested_at=T,
        timestamp_basis='virtual',description=text),telemetry=telemetry or [])


def sample(sid,seconds=0,tid='t1',**kwargs):
    return TelemetrySample(session_id=sid,telemetry_id=tid,event_time=T+timedelta(seconds=seconds),
        ingested_at=T,simulated=True,freshness='fresh',latitude=18.52,longitude=73.85,altitude_agl_m=15,**kwargs)


def test_A01_normal_commit_and_actual_telemetry(store,sid):
    result=store.ingest(sid,record(sid,telemetry=[sample(sid)]))
    frame=store.frame(sid,'f1')
    assert result['status']=='indexed'
    assert frame['telemetry_status']=='matched' and frame['telemetry']['latitude']==18.52
    assert frame['telemetry_age_seconds']==0
    assert frame['observations'][0]['object_class']=='truck'
    assert frame['ingested_at']!=frame['event_time']
    assert frame['event_time'].endswith('+00:00')


def test_A03_missing_telemetry_keeps_independent_zone(store,sid):
    store.ingest(sid,record(sid))
    frame=store.frame(sid,'f1')
    assert frame['telemetry'] is None and frame['telemetry_status']=='missing'
    assert frame['observations'][0]['zone_id']=='main_gate'


def test_A04_explicit_missing_frame_gap(store,sid):
    store.add_gap(sid,GapInput(start=T,end=T+timedelta(seconds=2)))
    assert store.records(sid,'gaps')['total']==1
    assert store.frames(sid)['total']==0
    assert store.records(sid,'observations')['total']==0


def test_duplicate_conflict_equal_timestamp_and_session_isolation(store,sid):
    source=record(sid)
    store.ingest(sid,source)
    retry=source.model_copy(update={'frame':source.frame.model_copy(update={'ingested_at':T+timedelta(days=1)})})
    assert store.ingest(sid,retry)['status']=='duplicates'
    with pytest.raises(DomainError,match='different evidence'):
        store.ingest(sid,record(sid,text='person observed at gate'))
    store.ingest(sid,record(sid,fid='f2'))
    other=store.create(load_scenario('normal_daytime'))['session_id']
    store.ingest(other,record(other))
    assert [f['frame_id'] for f in store.frames(sid)['items']]==['f1','f2']
    assert store.frames(other)['total']==1 and store.records(sid,'observations')['total']==2
    counts=store.get_session(sid)
    assert (counts['received'],counts['indexed'],counts['duplicates'],counts['rejected'])==(4,2,1,1)
    with store.connection() as conn:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute('INSERT INTO frames SELECT * FROM frames WHERE session_id=? AND frame_id=?',(sid,'f1'))


def test_concurrent_duplicate_retries_have_one_commit(store,sid):
    with ThreadPoolExecutor(max_workers=8) as pool:
        outputs=list(pool.map(lambda _:store.ingest(sid,record(sid)),range(20)))
    assert sum(r['status']=='indexed' for r in outputs)==1
    assert store.records(sid,'observations')['total']==1
    counts=store.get_session(sid)
    assert counts['received']==20 and counts['duplicates']==19


@pytest.mark.parametrize('age,status',[(1.999,'matched'),(2,'matched'),(2.001,'stale')])
def test_BV15_A08_telemetry_tolerance(store,sid,age,status):
    store.ingest(sid,record(sid,seconds=age,telemetry=[sample(sid)]))
    frame=store.frame(sid,'f1')
    assert frame['telemetry_status']==status
    assert (frame['telemetry'] is not None)==(status=='matched')


def test_future_cross_session_and_late_telemetry_cannot_rewrite(store,sid):
    other=store.create(load_scenario('normal_daytime'))['session_id']
    store.add_telemetry(other,sample(other))
    store.add_telemetry(sid,sample(sid,seconds=1))
    store.ingest(sid,record(sid))
    before=store.frame(sid,'f1')
    store.add_telemetry(sid,sample(sid,tid='late'))
    after=store.frame(sid,'f1')
    assert after==before and after['telemetry'] is None
    store.ingest(sid,record(sid,fid='f2'))
    assert store.frame(sid,'f2')['telemetry']['telemetry_id']=='late'


def test_A06_late_frames_and_durable_order_buffer(store,sid):
    for fid,seconds in [('a',0),('d',4),('c',2),('b',1.999)]:
        store.ingest(sid,record(sid,fid=fid,seconds=seconds))
    assert [f['frame_id'] for f in store.frames(sid)['items']]==['a','b','c','d']
    assert store.frame(sid,'c')['ordering_status']=='within_buffer'
    assert store.frame(sid,'b')['ordering_status']=='late'
    assert store.frame(sid,'b')['late'] is True
    assert store.get_session(sid)['virtual_event_time']==(T+timedelta(seconds=4)).isoformat(timespec='microseconds')
    assert store.frame(sid,'d')['ordering_released'] is False
    store.flush(sid)
    assert store.frame(sid,'d')['ordering_released'] is True


def test_filters_same_observation_time_bounds_and_empty_results(store,sid):
    store.ingest(sid,record(sid,fid='a',text='truck inside gate; person inside garage'))
    store.ingest(sid,record(sid,fid='b',seconds=2,text='truck inside garage'))
    store.ingest(sid,record(sid,fid='c',seconds=4,text='car inside garage'))
    assert store.frames(sid,object_class='truck',zone='garage')['total']==1
    assert store.frames(sid,start=T,end=T+timedelta(seconds=2))['total']==1
    assert store.frames(sid,zone='gate')['items'][0]['frame_id']=='a'
    assert store.frames(sid,object_class='person')['total']==1
    assert store.frames(sid,object_class='truck',zone='garage',start=T,end=T+timedelta(seconds=3))['items'][0]['frame_id']=='b'
    empty=store.frames(sid,object_class='unknown')
    assert empty['total']==0 and 'does not prove absence' in empty['message']
    assert store.frames(sid,limit=1,offset=1)['items'][0]['frame_id']=='b'


def test_transaction_rolls_back_partial_telemetry_on_observation_collision(store,sid):
    initial=bind_record(load_scenario('normal_daytime')['records'][0],sid)
    store.ingest(sid,initial)
    bad=record(sid,fid='new',seconds=2,telemetry=[sample(sid,tid='new-telemetry')])
    bad.observations=[initial.observations[0].model_copy(update={'frame_id':'new'})]
    with pytest.raises(DomainError): store.ingest(sid,bad)
    assert store.frames(sid)['total']==1
    assert store.records(sid,'telemetry')['total']==1
    assert store.get_session(sid)['rejected']==1


def test_closed_store_reopened_preserves_real_records(store,sid):
    store.ingest(sid,record(sid,telemetry=[sample(sid)]))
    reopened=Store(store.settings)
    assert reopened.frame(sid,'f1')==store.frame(sid,'f1')
    with reopened.connection() as conn:
        assert conn.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert conn.execute('PRAGMA foreign_key_check').fetchall()==[]


def test_replay_storage_failure_rolls_back_frame_receipt_and_checkpoint(store,sid,monkeypatch):
    store.transition(sid,'running',{'created'})
    original=store.receipt
    def fail_receipt(*args,**kwargs):
        raise sqlite3.IntegrityError('injected transaction failure')
    monkeypatch.setattr(store,'receipt',fail_receipt)
    with pytest.raises(sqlite3.IntegrityError):
        store.ingest(sid,record(sid),checkpoint=0)
    monkeypatch.setattr(store,'receipt',original)
    assert store.get_session(sid)['checkpoint']==0
    assert store.frames(sid)['total']==0
    assert store.records(sid,'receipts')['total']==0


def test_database_version_one_migrates_execution_mode_without_losing_sessions(store):
    existing=store.create(load_scenario('normal_daytime'))
    with store.connection(True) as conn:
        conn.execute('ALTER TABLE sessions DROP COLUMN execution_mode')
        conn.execute('DELETE FROM schema_versions')
        conn.execute('INSERT INTO schema_versions VALUES(1)')
    migrated=Store(store.settings)
    recovered=migrated.get_session(existing['session_id'])
    assert recovered['session_id']==existing['session_id']
    assert recovered['execution_mode']=='deterministic'
    with migrated.connection() as conn:
        assert [row[0] for row in conn.execute('SELECT version FROM schema_versions')]==[4]


def test_database_version_two_migrates_temporal_tables_without_losing_phase1_evidence(tmp_path):
    settings=Settings(_env_file=None,database_path=tmp_path/'v2.sqlite3')
    old=Store(settings); source=load_scenario('normal_daytime'); made=old.create(source); sid=made['session_id']
    record=bind_record(source['records'][0],sid); old.ingest(sid,record)
    with old.connection(True) as conn:
        conn.execute('DROP TABLE event_evidence')
        conn.execute('DROP TABLE track_evidence')
        conn.execute('DROP TABLE policy_event_state')
        conn.execute('DROP TABLE alerts')
        conn.execute('DROP TABLE temporal_events')
        conn.execute('DROP TABLE tracks')
        conn.execute('DROP TABLE policies')
        conn.execute('DROP TABLE source_inputs')
        conn.execute('ALTER TABLE frames DROP COLUMN temporal_applied')
        conn.execute('DELETE FROM schema_versions')
        conn.execute('INSERT INTO schema_versions VALUES(2)')
    migrated=Store(settings)
    assert migrated.frames(sid)['total']==1
    assert migrated.frame(sid,record.frame.frame_id)['observations'][0]['object_class']=='person'
    assert migrated.policies(sid)['items'][0]['policy_id']=='gate_loitering'
    assert migrated.progress(sid)['current_input_frame_id']==source['records'][0]['frame']['frame_id']
    with migrated.connection() as conn:
        assert [row[0] for row in conn.execute('SELECT version FROM schema_versions')]==[4]
        assert conn.execute('PRAGMA integrity_check').fetchone()[0]=='ok'

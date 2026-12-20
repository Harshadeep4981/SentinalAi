"""Measure persisted simulation, deterministic alerts and durable agent enqueue on isolated databases."""
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import platform
import statistics
import sys
import tempfile
from time import perf_counter, process_time
import tracemalloc
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.app.config import Settings
from backend.app.ingestion.scenarios import bind_record,load_scenario
from backend.app.schemas import IngestionRecord,ObjectObservation,SourceFrame
from backend.app.store import Store


def _measure(name,records,track_count=1):
    with tempfile.TemporaryDirectory(prefix='sentinel-phase2-bench-') as folder:
        db=Path(folder)/'phase3.sqlite3'
        settings=Settings(_env_file=None,database_path=db)
        store=Store(settings)
        session=store.create(load_scenario('normal_daytime'))
        sid=session['session_id']; samples=[]; alert_latency=None; alert_calls=[]
        before_cpu=process_time(); tracemalloc.start(); started=perf_counter()
        for index,raw in enumerate(records(sid)):
            before=perf_counter()
            store.ingest(sid,raw)
            call_ms=(perf_counter()-before)*1000
            samples.append(call_ms)
            ready_index=151 if name=='midnight_181' else 302 if name=='synthetic_1000_five_tracks' else -1
            if ready_index>=0 and index>=ready_index:
                alert_calls.append(call_ms)
                if alert_latency is None: alert_latency=call_ms
        store.flush(sid)
        elapsed=perf_counter()-started; cpu=process_time()-before_cpu
        _,peak=tracemalloc.get_traced_memory(); tracemalloc.stop()
        frames=store.frames(sid,limit=1)['total']; events=store.events(sid,limit=100)['items']; alerts=store.alerts(sid,limit=100)['items']
        track_rows=store.tracks(sid,limit=100)['items']
        with store.connection() as conn:
            foreign_key_errors=len(conn.execute('PRAGMA foreign_key_check').fetchall())
        with store.connection() as conn:
            investigations=conn.execute('SELECT COUNT(*) FROM investigation_jobs').fetchone()[0]
            fallback_results=conn.execute("SELECT COUNT(*) FROM agent_results WHERE origin='deterministic_fallback'").fetchone()[0]
            tool_calls=conn.execute("SELECT COUNT(*) FROM agent_traces WHERE kind='tool_execution'").fetchone()[0]
        db_bytes=sum(p.stat().st_size for p in Path(folder).glob('phase3.sqlite3*'))
        item={'workload':name,'input_frames':len(samples),'persisted_frames':frames,'persisted_tracks':len(track_rows),
            'persisted_visits':sum(e['event_type']=='visit' for e in events),'persisted_alerts':len(alerts),
            'duplicate_alert_keys':len(alerts)-len({(a['event_id'],a['policy_id'],a['policy_version']) for a in alerts}),
            'elapsed_wall_seconds':round(elapsed,6),'frames_per_second':round(len(samples)/elapsed,2),
            'frame_transaction_ms_p50':round(statistics.median(samples),4),
            'frame_transaction_ms_p95':round(statistics.quantiles(samples,n=100,method='inclusive')[94],4) if len(samples)>1 else round(samples[0],4),
            'alert_commit_call_ms':round(alert_latency,4) if alert_latency is not None else None,
            'alert_rule_call_samples':len(alert_calls),
            'alert_rule_call_ms_p50':round(statistics.median(alert_calls),4) if alert_calls else None,
            'alert_rule_call_ms_p95':round(statistics.quantiles(alert_calls,n=100,method='inclusive')[94],4) if len(alert_calls)>1 else (round(alert_calls[0],4) if alert_calls else None),
            'process_cpu_seconds':round(cpu,6),'single_process_cpu_percent_one_core':round(100*cpu/elapsed,2),
            'python_heap_peak_bytes_tracemalloc':peak,
            'sqlite_bytes_including_wal':db_bytes,'foreign_key_violations':foreign_key_errors,
            'source_track_hints_expected_distinct':track_count}
        return {**item,'durable_investigation_jobs':investigations,'fallback_results':fallback_results,
            'model_requests':0,'tool_calls':tool_calls}


def _fixture(name):
    source=load_scenario(name)
    return lambda sid:(bind_record(item,sid) for item in source['records'])


def _synthetic(size,tracks=5):
    base=load_scenario('normal_daytime')['records'][0]['frame']
    start=datetime.fromisoformat(base['event_time']).replace(hour=22,minute=0,second=0)
    def generate(sid):
        for i in range(size):
            fid=f'p2-bench-{i:04d}'
            at=start+timedelta(seconds=i)
            frame=SourceFrame(session_id=sid,frame_id=fid,source_mode='simulation',source_offset_seconds=i,
                event_time=at,ingested_at=at,timestamp_basis='virtual',description='Simulated tracked object at the gate.')
            observations=[ObjectObservation(session_id=sid,observation_id=f'p2-obs-{i:04d}-{j}',frame_id=fid,track_id=f'track-{j}',
                track_provenance='source_hint',object_class='person',zone_id='gate',zone_relation='inside',provenance='simulation') for j in range(tracks)]
            yield IngestionRecord(frame=frame,observations=observations)
    return generate


def main():
    results=[]
    # Repeated small and full midnight runs expose variability without repeatedly stressing the 1k path.
    for name,source in [('normal_10',_fixture('normal_daytime')),('midnight_181',_fixture('midnight_gate'))]:
        for repetition in range(1,4):
            item=_measure(name,source)
            item['repetition']=repetition; results.append(item)
    results.append(_measure('synthetic_1000_five_tracks',_synthetic(1000,5),5))
    report={'build_id':'phase3-local-20261220','measured_at':datetime.now(ZoneInfo('UTC')).isoformat(),
        'platform':platform.platform(),'python':platform.python_version(),'logical_processors':os.cpu_count(),
        'conditions':'One local Windows process; fresh temporary SQLite DB per repetition; WAL and synchronous FULL; direct validated frame ingestion; temporal writes in the same SQLite transaction; two-second event-time reorder buffer flushed at end; simulation only. tracemalloc peak measures Python allocations, not native SQLite or whole-process RSS.',
        'results':results}
    target=ROOT/'docs'/'evidence'/'phase3-benchmark.json'
    target.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__': main()

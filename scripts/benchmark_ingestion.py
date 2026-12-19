"""Reproducible local SQLite ingestion benchmark; reports measured values only."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import platform
import statistics
import sys
import tempfile
from pathlib import Path
from time import perf_counter

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from backend.app.config import Settings
from backend.app.ingestion.scenarios import bind_record, load_scenario
from backend.app.store import Store


def workload(size: int) -> dict:
    base=load_scenario('normal_daytime')
    exemplar=base['records'][0]['frame']
    start=datetime.fromisoformat(exemplar['event_time'])
    records=[]
    for i in range(size):
        frame=dict(exemplar,frame_id=f'bench-{i:04d}',source_offset_seconds=i,
                   event_time=(start+timedelta(seconds=i)).isoformat(),description='Blue truck observed near main gate')
        records.append({'frame':frame,'telemetry':[],'observations':None})
    return {'scenario_id':'normal_daytime','name':'Benchmark input','source_mode':'simulation',
            'property_timezone':base['property_timezone'],'source_hash':hashlib.sha256(f'bench-{size}'.encode()).hexdigest(),
            'records':records}


def run(size: int) -> dict:
    with tempfile.TemporaryDirectory(prefix='sentinel-bench-') as folder:
        settings=Settings(_env_file=None,database_path=Path(folder)/'bench.sqlite3')
        store=Store(settings); session=store.create(workload(size)); sid=session['session_id']
        samples=[]; started=perf_counter()
        for raw in store.source(sid)['records']:
            before=perf_counter(); store.ingest(sid,bind_record(raw,sid)); samples.append((perf_counter()-before)*1000)
        elapsed=perf_counter()-started
        retrieval=[]
        for _ in range(10):
            before=perf_counter(); page=store.frames(sid,limit=200); retrieval.append((perf_counter()-before)*1000)
        frames=page['total']
        observations=store.records(sid,'observations',limit=1)['total']
        assert frames==size and observations==size
        return {'inputs':size,'persisted_frames':size,'persisted_observations':observations,
                'elapsed_seconds':round(elapsed,6),'throughput_frames_per_second':round(size/elapsed,2),
                'processing_ms_p50':round(statistics.median(samples),4),
                'processing_ms_p95':round(statistics.quantiles(samples,n=100,method='inclusive')[94],4),
                'retrieval_page_size':min(size,200),
                'retrieval_ms_p50':round(statistics.median(retrieval),4),
                'retrieval_ms_p95':round(statistics.quantiles(retrieval,n=100,method='inclusive')[94],4)}


def main():
    report={'date':datetime.now(timezone.utc).date().isoformat(),'platform':platform.platform(),
            'python':platform.python_version(),'logical_processors':__import__('os').cpu_count(),
            'conditions':'Local Windows workstation; temporary SQLite database; WAL; synchronous FULL; per-frame transaction; one process; deterministic frame grammar extraction; telemetry absent.',
            'results':[run(10),run(1000)]}
    rendered=json.dumps(report,indent=2)+'\n'
    evidence=ROOT/'docs'/'evidence'/'phase1-benchmark.json'
    evidence.parent.mkdir(parents=True,exist_ok=True)
    evidence.write_text(rendered,encoding='utf-8')
    print(rendered,end='')


if __name__=='__main__': main()

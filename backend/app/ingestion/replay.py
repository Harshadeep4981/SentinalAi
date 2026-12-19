"""Bounded thread runners with durable SQLite cursor and explicit restart resume."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import logging
import os
from threading import Event, Lock

from ..errors import DomainError
from ..store import Store
from .scenarios import bind_record

logger=logging.getLogger('uvicorn.error')


class DatabaseLease:
    """Fail fast if two backend processes try to reconcile/run the same database."""
    def __init__(self,path):
        self.path=path
        self.file=None

    def acquire(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        self.file=open(str(self.path)+'.lock','a+b')
        self.file.seek(0,2)
        if self.file.tell()==0: self.file.write(b'0'); self.file.flush()
        self.file.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(self.file.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(self.file,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            self.file.close(); self.file=None
            raise RuntimeError('Database already owned by another backend; use one worker') from None

    def release(self):
        if self.file:
            self.file.close(); self.file=None


class ReplayManager:
    def __init__(self,store:Store):
        self.store=store
        self.executor=ThreadPoolExecutor(max_workers=store.settings.max_active_replays,thread_name_prefix='sentinel-replay')
        self.lock=Lock(); self.jobs={}; self.stopping=False; self.worker_errors={}

    def start(self,sid,resume=False):
        with self.lock:
            if self.stopping: raise DomainError(503,'shutdown','Backend is shutting down')
            old=self.jobs.get(sid)
            state=self.store.get_session(sid)
            if old and not old[0].done():
                if state['state']=='running': return state
                raise DomainError(409,'worker_stopping','Worker is stopping; retry after pause completes')
            if state['state']=='completed':
                if resume: raise DomainError(409,'invalid_transition','Completed evidence cannot resume; create a fresh session')
                return state
            if sum(not job[0].done() for job in self.jobs.values())>=self.store.settings.max_active_replays:
                raise DomainError(429,'runner_capacity','Replay capacity reached; retry after a runner finishes')
            allowed={'paused','interrupted','failed'} if resume else {'created'}
            self.store.transition(sid,'running',allowed)
            event=Event()
            try:
                future=self.executor.submit(self.run,sid,event)
            except Exception:
                self.store.fail(sid,'worker_submit_failed'); raise
            self.jobs[sid]=(future,event)
            return self.store.get_session(sid)

    def pause(self,sid):
        with self.lock:
            result=self.store.transition(sid,'paused',{'running'})
            job=self.jobs.get(sid)
            if job:
                job[1].set()
                # Worker never takes this lock. Pause acknowledges only after it has stopped.
                job[0].result(timeout=10)
            return self.store.get_session(sid)

    def run(self,sid,stop):
        try:
            source=self.store.source(sid)
            session=self.store.get_session(sid)
            index=session['checkpoint']
            watermark=session['watermark']
            monotonic_deadline=None
            while not stop.is_set() and index<len(source['records']):
                batch=[]
                pacing_watermark=watermark
                while len(batch)<8 and index+len(batch)<len(source['records']) and not stop.is_set():
                    record=bind_record(source['records'][index+len(batch)],sid)
                    previous=datetime.fromisoformat(pacing_watermark) if pacing_watermark else record.frame.event_time
                    delta=max(0,(record.frame.event_time-previous).total_seconds())
                    if session['execution_mode']!='deterministic' and delta:
                        from time import monotonic
                        if monotonic_deadline is None:
                            monotonic_deadline=monotonic()
                        speed=1 if session['execution_mode']=='realtime' else session['replay_speed']
                        monotonic_deadline += delta/speed
                        if stop.wait(max(0,monotonic_deadline-monotonic())): break
                    batch.append(record)
                    event_utc=record.frame.event_time.astimezone(timezone.utc)
                    pacing_watermark=max(event_utc,datetime.fromisoformat(pacing_watermark)).isoformat(timespec='microseconds') if pacing_watermark else event_utc.isoformat(timespec='microseconds')
                if not batch:
                    return
                try:
                    self.store.ingest_replay_batch(sid,batch,index)
                except DomainError as exc:
                    if exc.code=='replay_interrupted': return
                    raise
                for record in batch:
                    event_utc=record.frame.event_time.astimezone(timezone.utc)
                    watermark=max(event_utc,datetime.fromisoformat(watermark)).isoformat(timespec='microseconds') if watermark else event_utc.isoformat(timespec='microseconds')
                index+=len(batch)
            if not stop.is_set(): self.store.finish(sid)
        except Exception as exc:
            self.worker_errors[sid]=type(exc).__name__
            logger.error('{"event":"replay_failed","exception_type":"%s"}',type(exc).__name__)
            try: self.store.fail(sid,'Replay failed; committed checkpoint retained; explicit resume required')
            except Exception as persistence_error:
                # Expose volatile worker error through progress; never pretend this was persisted.
                logger.error('{"event":"failure_status_not_persisted","exception_type":"%s"}',type(persistence_error).__name__)

    def shutdown(self):
        with self.lock:
            self.stopping=True
            for future,event in self.jobs.values(): event.set()
        self.executor.shutdown(wait=True,cancel_futures=True)
        self.store.reconcile()

    def progress(self,sid):
        result=self.store.progress(sid)
        with self.lock:
            job=self.jobs.get(sid)
            result['worker_active']=bool(job and not job[0].done())
        result['volatile_worker_error']=self.worker_errors.get(sid)
        return result

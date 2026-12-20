"""SQLite unit-of-work: immutable evidence and atomic replay checkpoints."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import json
import sqlite3
from time import perf_counter
from uuid import uuid4

from .config import Settings
from .errors import DomainError
from .perception.simulation import extract
from .schemas import IngestionRecord, ObjectObservation, SourceFrame, TelemetrySample


def utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec='microseconds')


def now() -> str:
    return utc(datetime.now(timezone.utc))


def canonical(value) -> str:
    if hasattr(value,'model_dump'):
        value=value.model_dump(mode='python')
    def convert(item):
        if isinstance(item,datetime): return utc(item)
        if isinstance(item,dict): return {k:convert(v) for k,v in item.items()}
        if isinstance(item,list): return [convert(v) for v in item]
        return item
    return json.dumps(convert(value),sort_keys=True,separators=(',',':'),allow_nan=False)


SCHEMA = '''
CREATE TABLE IF NOT EXISTS schema_versions(version INTEGER PRIMARY KEY);
CREATE TABLE IF NOT EXISTS source_inputs(
 session_id TEXT NOT NULL,input_index INTEGER NOT NULL,frame_id TEXT NOT NULL,description TEXT,
 PRIMARY KEY(session_id,input_index),FOREIGN KEY(session_id) REFERENCES sessions(session_id));
CREATE TABLE IF NOT EXISTS sessions(
 session_id TEXT PRIMARY KEY, scenario_id TEXT NOT NULL, source_mode TEXT NOT NULL CHECK(source_mode='simulation'),
 property_timezone TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('created','running','paused','completed','interrupted','failed')),
 replay_speed REAL NOT NULL CHECK(replay_speed>=1 AND replay_speed<=1000),
 execution_mode TEXT NOT NULL DEFAULT 'deterministic' CHECK(execution_mode IN ('realtime','accelerated','deterministic')),
 source_hash TEXT NOT NULL, source_json TEXT NOT NULL, settings_json TEXT NOT NULL,
 total_inputs INTEGER NOT NULL CHECK(total_inputs>=0), checkpoint INTEGER NOT NULL DEFAULT 0 CHECK(checkpoint>=0),
 watermark TEXT, received INTEGER NOT NULL DEFAULT 0, indexed INTEGER NOT NULL DEFAULT 0,
 duplicates INTEGER NOT NULL DEFAULT 0, rejected INTEGER NOT NULL DEFAULT 0, failed INTEGER NOT NULL DEFAULT 0,
 processing_ms REAL NOT NULL DEFAULT 0, last_error TEXT,
 CHECK(received=indexed+duplicates+rejected+failed), CHECK(checkpoint<=total_inputs));
CREATE TABLE IF NOT EXISTS telemetry(
 session_id TEXT NOT NULL, telemetry_id TEXT NOT NULL, event_time TEXT NOT NULL, ingested_at TEXT NOT NULL,
 payload_json TEXT NOT NULL, fingerprint TEXT NOT NULL,
 PRIMARY KEY(session_id,telemetry_id), FOREIGN KEY(session_id) REFERENCES sessions(session_id));
CREATE INDEX IF NOT EXISTS telemetry_time ON telemetry(session_id,event_time,telemetry_id);
CREATE TABLE IF NOT EXISTS frames(
 session_id TEXT NOT NULL, frame_id TEXT NOT NULL, event_time TEXT NOT NULL, ingested_at TEXT NOT NULL,
 payload_json TEXT NOT NULL, fingerprint TEXT NOT NULL, analysis_status TEXT NOT NULL,
 telemetry_id TEXT, telemetry_status TEXT NOT NULL, telemetry_age_seconds REAL,
 ordering_status TEXT NOT NULL, released INTEGER NOT NULL DEFAULT 0 CHECK(released IN (0,1)),
 temporal_applied INTEGER NOT NULL DEFAULT 0 CHECK(temporal_applied IN (0,1)),
 PRIMARY KEY(session_id,frame_id), FOREIGN KEY(session_id) REFERENCES sessions(session_id),
 FOREIGN KEY(session_id,telemetry_id) REFERENCES telemetry(session_id,telemetry_id));
CREATE INDEX IF NOT EXISTS frame_time ON frames(session_id,event_time,frame_id);
CREATE TABLE IF NOT EXISTS observations(
 session_id TEXT NOT NULL, observation_id TEXT NOT NULL, frame_id TEXT NOT NULL,
 object_class TEXT NOT NULL, zone_id TEXT, payload_json TEXT NOT NULL,
 PRIMARY KEY(session_id,observation_id),
 FOREIGN KEY(session_id,frame_id) REFERENCES frames(session_id,frame_id));
CREATE INDEX IF NOT EXISTS observation_filter ON observations(session_id,object_class,zone_id,frame_id);
CREATE TABLE IF NOT EXISTS receipts(
 receipt_id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL, frame_id TEXT,
 received_at TEXT NOT NULL, outcome TEXT NOT NULL CHECK(outcome IN ('indexed','duplicates','rejected','failed')),
 code TEXT NOT NULL, FOREIGN KEY(session_id) REFERENCES sessions(session_id));
CREATE TABLE IF NOT EXISTS gaps(
 gap_id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL,
 reason TEXT NOT NULL, recorded_at TEXT NOT NULL, FOREIGN KEY(session_id) REFERENCES sessions(session_id),
 UNIQUE(session_id,start,end,reason));
CREATE TABLE IF NOT EXISTS tracks(
 session_id TEXT NOT NULL, track_id TEXT NOT NULL, object_class TEXT NOT NULL, association_provenance TEXT NOT NULL,
 first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, latest_zone TEXT, state TEXT NOT NULL, attributes_json TEXT NOT NULL,
 PRIMARY KEY(session_id,track_id), FOREIGN KEY(session_id) REFERENCES sessions(session_id));
CREATE INDEX IF NOT EXISTS track_recent ON tracks(session_id,last_seen DESC,track_id);
CREATE TABLE IF NOT EXISTS track_evidence(
 session_id TEXT NOT NULL,track_id TEXT NOT NULL,frame_id TEXT NOT NULL,observation_id TEXT NOT NULL,role TEXT NOT NULL,
 PRIMARY KEY(session_id,track_id,observation_id),FOREIGN KEY(session_id,track_id) REFERENCES tracks(session_id,track_id),
 FOREIGN KEY(session_id,frame_id) REFERENCES frames(session_id,frame_id),
 FOREIGN KEY(session_id,observation_id) REFERENCES observations(session_id,observation_id));
CREATE INDEX IF NOT EXISTS track_evidence_timeline ON track_evidence(session_id,track_id,frame_id,observation_id);
CREATE TABLE IF NOT EXISTS temporal_events(
 session_id TEXT NOT NULL,event_id TEXT NOT NULL,track_id TEXT NOT NULL,event_type TEXT NOT NULL,zone_id TEXT,
 started_at TEXT NOT NULL,last_supported_at TEXT NOT NULL,ended_at TEXT,supported_duration_seconds REAL NOT NULL DEFAULT 0,
 state TEXT NOT NULL,uncertainties_json TEXT NOT NULL DEFAULT '[]',PRIMARY KEY(session_id,event_id),
 FOREIGN KEY(session_id,track_id) REFERENCES tracks(session_id,track_id));
CREATE INDEX IF NOT EXISTS event_timeline ON temporal_events(session_id,started_at,event_id);
CREATE INDEX IF NOT EXISTS event_track_zone ON temporal_events(session_id,track_id,zone_id,state,last_supported_at);
CREATE TABLE IF NOT EXISTS event_evidence(
 session_id TEXT NOT NULL,event_id TEXT NOT NULL,frame_id TEXT NOT NULL,observation_id TEXT NOT NULL,role TEXT NOT NULL,
 PRIMARY KEY(session_id,event_id,observation_id,role),FOREIGN KEY(session_id,event_id) REFERENCES temporal_events(session_id,event_id),
 FOREIGN KEY(session_id,frame_id) REFERENCES frames(session_id,frame_id),
 FOREIGN KEY(session_id,observation_id) REFERENCES observations(session_id,observation_id));
CREATE TABLE IF NOT EXISTS policies(
 session_id TEXT NOT NULL,policy_id TEXT NOT NULL,version INTEGER NOT NULL,enabled INTEGER NOT NULL CHECK(enabled IN(0,1)),
 definition_json TEXT NOT NULL,PRIMARY KEY(session_id,policy_id,version),FOREIGN KEY(session_id) REFERENCES sessions(session_id));
CREATE TABLE IF NOT EXISTS policy_event_state(
 session_id TEXT NOT NULL,event_id TEXT NOT NULL,policy_id TEXT NOT NULL,policy_version INTEGER NOT NULL,supported_seconds REAL NOT NULL DEFAULT 0,
 PRIMARY KEY(session_id,event_id,policy_id,policy_version),FOREIGN KEY(session_id,event_id) REFERENCES temporal_events(session_id,event_id),
 FOREIGN KEY(session_id,policy_id,policy_version) REFERENCES policies(session_id,policy_id,version));
CREATE TABLE IF NOT EXISTS alerts(
 session_id TEXT NOT NULL,alert_id TEXT NOT NULL,event_id TEXT NOT NULL,policy_id TEXT NOT NULL,policy_version INTEGER NOT NULL,
 triggered_at TEXT NOT NULL,updated_at TEXT NOT NULL,severity TEXT NOT NULL,state TEXT NOT NULL,reason TEXT NOT NULL,
 supported_duration_seconds REAL NOT NULL,resolution_reason TEXT,PRIMARY KEY(session_id,alert_id),
 UNIQUE(session_id,event_id,policy_id,policy_version),FOREIGN KEY(session_id,event_id) REFERENCES temporal_events(session_id,event_id),
 FOREIGN KEY(session_id,policy_id,policy_version) REFERENCES policies(session_id,policy_id,version));
CREATE INDEX IF NOT EXISTS alert_timeline ON alerts(session_id,triggered_at DESC,alert_id);
CREATE TABLE IF NOT EXISTS conversations(
 session_id TEXT NOT NULL,conversation_id TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,
 context_json TEXT NOT NULL DEFAULT '{}',PRIMARY KEY(session_id,conversation_id),
 FOREIGN KEY(session_id) REFERENCES sessions(session_id));
CREATE TABLE IF NOT EXISTS investigation_jobs(
 job_id TEXT PRIMARY KEY,session_id TEXT NOT NULL,kind TEXT NOT NULL CHECK(kind IN ('alert','manual','question','summary')),
 alert_id TEXT,event_id TEXT,conversation_id TEXT,evidence_revision TEXT NOT NULL,idempotency_key TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('queued','running','completed','degraded','failed','stale')),
 input_json TEXT NOT NULL,attempt_count INTEGER NOT NULL DEFAULT 0,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,
 started_at TEXT,completed_at TEXT,last_error TEXT,
 UNIQUE(session_id,job_id),UNIQUE(session_id,idempotency_key),
 FOREIGN KEY(session_id) REFERENCES sessions(session_id),
 FOREIGN KEY(session_id,alert_id) REFERENCES alerts(session_id,alert_id),
 FOREIGN KEY(session_id,event_id) REFERENCES temporal_events(session_id,event_id),
 FOREIGN KEY(session_id,conversation_id) REFERENCES conversations(session_id,conversation_id));
CREATE INDEX IF NOT EXISTS investigation_queue ON investigation_jobs(state,created_at,job_id);
CREATE INDEX IF NOT EXISTS investigation_alert ON investigation_jobs(session_id,alert_id,created_at DESC);
CREATE TABLE IF NOT EXISTS agent_results(
 result_id TEXT PRIMARY KEY,session_id TEXT NOT NULL,job_id TEXT NOT NULL,kind TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('current','stale')),origin TEXT NOT NULL CHECK(origin IN ('llm','deterministic_fallback')),
 provider_id TEXT,model_id TEXT,evidence_revision TEXT NOT NULL,result_json TEXT NOT NULL,usage_json TEXT NOT NULL,
 created_at TEXT NOT NULL,stale_at TEXT,
 UNIQUE(session_id,job_id),UNIQUE(session_id,result_id),
 FOREIGN KEY(session_id,job_id) REFERENCES investigation_jobs(session_id,job_id));
CREATE INDEX IF NOT EXISTS agent_result_session ON agent_results(session_id,kind,created_at DESC);
CREATE TABLE IF NOT EXISTS agent_traces(
 session_id TEXT NOT NULL,job_id TEXT NOT NULL,sequence INTEGER NOT NULL,kind TEXT NOT NULL
 CHECK(kind IN ('model_request','tool_execution','validation','provider_status')),
 name TEXT NOT NULL,arguments_json TEXT NOT NULL DEFAULT '{}',result_summary TEXT NOT NULL DEFAULT '',
 status TEXT NOT NULL,latency_ms REAL NOT NULL CHECK(latency_ms>=0),usage_json TEXT NOT NULL DEFAULT '{}',
 error_code TEXT,created_at TEXT NOT NULL,PRIMARY KEY(session_id,job_id,sequence),
 FOREIGN KEY(session_id,job_id) REFERENCES investigation_jobs(session_id,job_id));
CREATE TABLE IF NOT EXISTS conversation_messages(
 session_id TEXT NOT NULL,conversation_id TEXT NOT NULL,message_id TEXT NOT NULL,sequence INTEGER NOT NULL,
 role TEXT NOT NULL CHECK(role IN ('user','assistant')),content TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('pending','completed','degraded','failed','stale')),job_id TEXT,
 created_at TEXT NOT NULL,
 PRIMARY KEY(session_id,conversation_id,message_id),UNIQUE(session_id,conversation_id,sequence),
 FOREIGN KEY(session_id,conversation_id) REFERENCES conversations(session_id,conversation_id),
 FOREIGN KEY(session_id,job_id) REFERENCES investigation_jobs(session_id,job_id));
CREATE INDEX IF NOT EXISTS conversation_history ON conversation_messages(session_id,conversation_id,sequence DESC);
'''


class Store:
    def __init__(self, settings: Settings):
        self.settings=settings
        self.path=settings.database_path.resolve()
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connection() as conn:
            conn.execute('PRAGMA journal_mode=WAL')
            existing=conn.execute("SELECT name FROM sqlite_master WHERE name='schema_versions'").fetchone()
            if existing:
                versions=[row[0] for row in conn.execute('SELECT version FROM schema_versions')]
                if versions not in ([1],[2],[3],[4]): raise RuntimeError('Unsupported database schema version')
            conn.executescript(SCHEMA)
            columns={row['name'] for row in conn.execute('PRAGMA table_info(sessions)')}
            if 'execution_mode' not in columns:
                conn.execute("ALTER TABLE sessions ADD COLUMN execution_mode TEXT NOT NULL DEFAULT 'deterministic' CHECK(execution_mode IN ('realtime','accelerated','deterministic'))")
            frame_columns={row['name'] for row in conn.execute('PRAGMA table_info(frames)')}
            if 'temporal_applied' not in frame_columns:
                conn.execute('ALTER TABLE frames ADD COLUMN temporal_applied INTEGER NOT NULL DEFAULT 0 CHECK(temporal_applied IN (0,1))')
            conn.execute('INSERT OR IGNORE INTO schema_versions VALUES(4)')
            conn.execute('DELETE FROM schema_versions WHERE version IN (1,2,3)')
            for stored in conn.execute('SELECT session_id,source_json FROM sessions WHERE NOT EXISTS (SELECT 1 FROM source_inputs WHERE source_inputs.session_id=sessions.session_id)'):
                source=json.loads(stored['source_json'])
                conn.executemany('INSERT INTO source_inputs VALUES(?,?,?,?)',[(stored['session_id'],i,item['frame']['frame_id'],item['frame'].get('description')) for i,item in enumerate(source['records'])])
            for stored in conn.execute('''SELECT s.session_id,s.property_timezone,s.settings_json FROM sessions s
                WHERE NOT EXISTS (SELECT 1 FROM policies p WHERE p.session_id=s.session_id)'''):
                config=json.loads(stored['settings_json'])
                policy={'policy_id':'gate_loitering','version':1,'enabled':True,'kind':'loitering','zone_ids':['main_gate','gate'],
                    'object_classes':['person'],'threshold_seconds':config['loitering_seconds'],
                    'restricted_start':config['restricted_start'],'restricted_end':config['restricted_end'],
                    'property_timezone':stored['property_timezone'],'severity':'warning'}
                conn.execute('INSERT INTO policies VALUES(?,?,?,?,?)',(stored['session_id'],policy['policy_id'],1,1,canonical(policy)))
                if config.get('extended_presence_seconds'):
                    policy={'policy_id':'extended_presence','version':1,'enabled':True,'kind':'extended_presence',
                        'zone_ids':['main_gate','gate'],'object_classes':['person','car','vehicle','truck'],
                        'threshold_seconds':config['extended_presence_seconds'],'restricted_start':config['restricted_start'],
                        'restricted_end':config['restricted_end'],'property_timezone':stored['property_timezone'],'severity':'warning'}
                    conn.execute('INSERT INTO policies VALUES(?,?,?,?,?)',(stored['session_id'],policy['policy_id'],1,1,canonical(policy)))
                if config.get('restricted_zone_id'):
                    policy={'policy_id':'restricted_zone_presence','version':1,'enabled':True,'kind':'restricted_presence',
                        'zone_ids':[config['restricted_zone_id']],'object_classes':['person','car','vehicle','truck'],'threshold_seconds':0,
                        'restricted_start':config['restricted_start'],'restricted_end':config['restricted_end'],
                        'property_timezone':stored['property_timezone'],'severity':'critical'}
                    conn.execute('INSERT INTO policies VALUES(?,?,?,?,?)',(stored['session_id'],policy['policy_id'],1,1,canonical(policy)))

    @contextmanager
    def connection(self, write=False):
        conn=sqlite3.connect(self.path,timeout=self.settings.sqlite_busy_timeout_ms/1000,isolation_level=None)
        conn.row_factory=sqlite3.Row
        try:
            conn.execute('PRAGMA foreign_keys=ON')
            conn.execute('PRAGMA synchronous=FULL')
            conn.execute(f'PRAGMA busy_timeout={self.settings.sqlite_busy_timeout_ms}')
            conn.execute('BEGIN IMMEDIATE' if write else 'BEGIN') if write else None
            yield conn
            if conn.in_transaction: conn.commit()
        except BaseException:
            if conn.in_transaction: conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def require(conn, sid):
        row=conn.execute('SELECT * FROM sessions WHERE session_id=?',(sid,)).fetchone()
        if row is None: raise DomainError(404,'unknown_session','Unknown monitoring session')
        return row

    @staticmethod
    def require_exists(conn,sid):
        if conn.execute('SELECT 1 FROM sessions WHERE session_id=?',(sid,)).fetchone() is None:
            raise DomainError(404,'unknown_session','Unknown monitoring session')

    @staticmethod
    def session_view(row):
        result=dict(row)
        result.pop('source_json',None); result.pop('settings_json',None)
        result['virtual_event_time']=result['watermark']
        result['progress']=result['checkpoint']/result['total_inputs'] if result['total_inputs'] else (1 if result['state']=='completed' else 0)
        return result

    def create(self, source: dict, speed=60, execution_mode='deterministic'):
        if execution_mode not in {'realtime','accelerated','deterministic'}:
            raise DomainError(422,'invalid_execution_mode','Unsupported replay execution mode')
        sid=uuid4().hex
        stamp=now()
        with self.connection(True) as conn:
            if conn.execute('SELECT COUNT(*) FROM sessions').fetchone()[0]>=self.settings.max_sessions:
                raise DomainError(429,'session_capacity','Session capacity reached; existing evidence is preserved')
            conn.execute('''INSERT INTO sessions(session_id,scenario_id,source_mode,property_timezone,created_at,updated_at,state,
                replay_speed,execution_mode,source_hash,source_json,settings_json,total_inputs) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                (sid,source['scenario_id'],'simulation',source['property_timezone'],stamp,stamp,'created',speed,
                 execution_mode,source['source_hash'],canonical(source),self.settings.model_dump_json(),len(source['records'])))
            conn.executemany('INSERT INTO source_inputs VALUES(?,?,?,?)',[(sid,i,item['frame']['frame_id'],item['frame'].get('description')) for i,item in enumerate(source['records'])])
            definitions=[{'policy_id':'gate_loitering','version':1,'enabled':True,'kind':'loitering','zone_ids':['main_gate','gate'],
                'object_classes':['person'],'threshold_seconds':self.settings.loitering_seconds,
                'restricted_start':self.settings.restricted_start.isoformat(),'restricted_end':self.settings.restricted_end.isoformat(),
                'property_timezone':source['property_timezone'],'severity':'warning'}]
            if self.settings.restricted_zone_id:
                definitions.append({'policy_id':'restricted_zone_presence','version':1,'enabled':True,'kind':'restricted_presence',
                    'zone_ids':[self.settings.restricted_zone_id],'object_classes':['person','car','vehicle','truck'],
                    'threshold_seconds':0,'restricted_start':self.settings.restricted_start.isoformat(),
                    'restricted_end':self.settings.restricted_end.isoformat(),'property_timezone':source['property_timezone'],'severity':'critical'})
            if self.settings.extended_presence_seconds:
                definitions.append({'policy_id':'extended_presence','version':1,'enabled':True,'kind':'extended_presence',
                    'zone_ids':['main_gate','gate'],'object_classes':['person','car','vehicle','truck'],
                    'threshold_seconds':self.settings.extended_presence_seconds,
                    'restricted_start':self.settings.restricted_start.isoformat(),'restricted_end':self.settings.restricted_end.isoformat(),
                    'property_timezone':source['property_timezone'],'severity':'warning'})
            for policy in definitions:
                conn.execute('INSERT INTO policies VALUES(?,?,?,?,?)',(sid,policy['policy_id'],policy['version'],1,canonical(policy)))
            return self.session_view(self.require(conn,sid))

    def get_session(self,sid):
        with self.connection() as conn: return self.session_view(self.require(conn,sid))

    def progress(self,sid):
        with self.connection() as conn:
            row=conn.execute('''SELECT session_id,scenario_id,source_mode,property_timezone,created_at,updated_at,state,replay_speed,
                execution_mode,source_hash,total_inputs,checkpoint,watermark,received,indexed,duplicates,rejected,failed,processing_ms,last_error
                FROM sessions WHERE session_id=?''',(sid,)).fetchone()
            if row is None: raise DomainError(404,'unknown_session','Unknown monitoring session')
            result=self.session_view(row)
            record=conn.execute('SELECT frame_id,description FROM source_inputs WHERE session_id=? AND input_index=?',(sid,row['checkpoint'])).fetchone() if row['checkpoint']<row['total_inputs'] else None
            result['current_input_frame_id']=record['frame_id'] if record else None
            result['current_description']=record['description'] if record else None
            result['virtual_event_time']=row['watermark']
            result['replay_speed']=row['replay_speed']
            result['execution_mode']=row['execution_mode']
            result['processing_wall_ms']=row['processing_ms']
            counts=conn.execute('''SELECT (SELECT COUNT(*) FROM telemetry WHERE session_id=?) AS telemetry_count,
                (SELECT COUNT(*) FROM observations WHERE session_id=?) AS observation_count''',(sid,sid)).fetchone()
            result['telemetry_count']=counts['telemetry_count']
            result['observation_count']=counts['observation_count']
            return result

    def sessions(self,limit=100,offset=0):
        with self.connection() as conn:
            conn.execute('BEGIN')
            total=conn.execute('SELECT COUNT(*) FROM sessions').fetchone()[0]
            rows=conn.execute('SELECT * FROM sessions ORDER BY created_at DESC,session_id LIMIT ? OFFSET ?',(limit,offset)).fetchall()
            return {'items':[self.session_view(row) for row in rows],'total':total,'limit':limit,'offset':offset,'as_of':now()}

    def source(self,sid):
        with self.connection() as conn: return json.loads(self.require(conn,sid)['source_json'])

    def reconcile(self):
        with self.connection(True) as conn:
            return conn.execute("UPDATE sessions SET state='interrupted',updated_at=?,last_error='Worker interrupted; explicit resume required' WHERE state='running'",(now(),)).rowcount

    def transition(self,sid,state,allowed):
        with self.connection(True) as conn:
            row=self.require(conn,sid)
            if row['state']==state: return self.session_view(row)
            if row['state'] not in allowed: raise DomainError(409,'invalid_transition',f"Cannot change {row['state']} session to {state}")
            conn.execute('UPDATE sessions SET state=?,updated_at=?,last_error=NULL WHERE session_id=?',(state,now(),sid))
            return self.session_view(self.require(conn,sid))

    def fail(self,sid,code):
        with self.connection(True) as conn:
            self.require(conn,sid)
            conn.execute("UPDATE sessions SET state='failed',last_error=?,updated_at=? WHERE session_id=?",(code,now(),sid))

    def finish(self,sid):
        with self.connection(True) as conn:
            row=self.require(conn,sid)
            if row['state']=='running' and row['checkpoint']==row['total_inputs']:
                conn.execute('UPDATE frames SET released=1 WHERE session_id=?',(sid,))
                self._apply_ready_temporal(conn,sid)
                conn.execute("UPDATE sessions SET state='completed',updated_at=? WHERE session_id=?",(now(),sid))

    @staticmethod
    def _apply_ready_temporal(conn,sid):
        from .temporal import apply_observations
        session=conn.execute('SELECT session_id,settings_json FROM sessions WHERE session_id=?',(sid,)).fetchone()
        settings=json.loads(session['settings_json'])
        rows=conn.execute('''SELECT * FROM frames WHERE session_id=? AND released=1 AND temporal_applied=0
            ORDER BY event_time,frame_id''',(sid,)).fetchall()
        for row in rows:
            if row['ordering_status']!='late':
                frame=SourceFrame.model_validate(json.loads(row['payload_json']))
                observations=[ObjectObservation.model_validate(json.loads(item[0])) for item in conn.execute(
                    'SELECT payload_json FROM observations WHERE session_id=? AND frame_id=? ORDER BY observation_id',(sid,row['frame_id']))]
                apply_observations(conn,session,frame,observations,settings['max_observation_gap_seconds'],settings['confidence_cutoff'])
            conn.execute('UPDATE frames SET temporal_applied=1 WHERE session_id=? AND frame_id=?',(sid,row['frame_id']))

    @staticmethod
    def receipt(conn,sid,frame_id,outcome,code):
        assert outcome in {'indexed','duplicates','rejected','failed'}
        stamp=now()
        conn.execute('INSERT INTO receipts(session_id,frame_id,received_at,outcome,code) VALUES(?,?,?,?,?)',(sid,frame_id,stamp,outcome,code))
        conn.execute(f'UPDATE sessions SET received=received+1,{outcome}={outcome}+1,updated_at=? WHERE session_id=?',(stamp,sid))

    def reject(self,sid,code,outcome='rejected'):
        with self.connection(True) as conn:
            self.require_exists(conn,sid); self.receipt(conn,sid,None,outcome,code)

    def telemetry_write(self,conn,sid,sample):
        if sample.session_id!=sid or not sample.simulated:
            raise DomainError(422,'invalid_telemetry_scope','Simulation telemetry must match session and provenance')
        payload=sample.model_dump(mode='python',exclude={'ingested_at'})
        fingerprint=hashlib.sha256(canonical(payload).encode()).hexdigest()
        existing=conn.execute('SELECT fingerprint FROM telemetry WHERE session_id=? AND telemetry_id=?',(sid,sample.telemetry_id)).fetchone()
        if existing:
            if existing['fingerprint']!=fingerprint: raise DomainError(409,'telemetry_conflict','Telemetry ID already has different evidence')
            return 'duplicate'
        stored=sample.model_copy(update={'ingested_at':datetime.now(timezone.utc)})
        conn.execute('INSERT INTO telemetry VALUES(?,?,?,?,?,?)',(sid,sample.telemetry_id,utc(sample.event_time),utc(stored.ingested_at),canonical(stored),fingerprint))
        return 'indexed'

    def add_telemetry(self,sid,sample: TelemetrySample):
        with self.connection(True) as conn:
            self.require_exists(conn,sid)
            result=self.telemetry_write(conn,sid,sample)
            return {'status':result,'historical_associations':'immutable; unresolved frames require explicit future versioned reconciliation'}

    @staticmethod
    def associate(conn,sid,event_time,tolerance):
        sample=conn.execute('SELECT * FROM telemetry WHERE session_id=? AND event_time<=? ORDER BY event_time DESC,telemetry_id ASC LIMIT 1',(sid,event_time)).fetchone()
        if sample is None: return None,'missing',None
        age=(datetime.fromisoformat(event_time)-datetime.fromisoformat(sample['event_time'])).total_seconds()
        freshness=json.loads(sample['payload_json'])['freshness']
        if age>tolerance or freshness=='stale': return None,'stale',age
        if freshness!='fresh': return None,'unknown',age
        return sample['telemetry_id'],'matched',age

    def ingest(self,sid,record: IngestionRecord,checkpoint=None,processing_ms=0):
        with self.connection(True) as conn:
            result=self._ingest_in_transaction(conn,sid,record,checkpoint,processing_ms)
        failure=result.pop('_failure',None)
        if failure: raise failure
        return result

    def ingest_replay_batch(self,sid,records,start_checkpoint):
        """Commit a bounded group of replay inputs and its final cursor atomically."""
        results=[]
        with self.connection(True) as conn:
            for offset,record in enumerate(records):
                result=self._ingest_in_transaction(conn,sid,record,start_checkpoint+offset,0)
                if result['status']=='not_running':
                    # The transaction's earlier inputs must not commit after an external pause.
                    raise DomainError(409,'replay_interrupted','Replay state changed during a commit group')
                results.append(result)
        return results

    def _ingest_in_transaction(self,conn,sid,record,checkpoint=None,processing_ms=0):
        started=perf_counter()
        frame=record.frame
        outcome='indexed'
        failure=None
        session=conn.execute('SELECT session_id,state,checkpoint,watermark,settings_json FROM sessions WHERE session_id=?',(sid,)).fetchone()
        if session is None: raise DomainError(404,'unknown_session','Unknown monitoring session')
        if checkpoint is not None and (session['state']!='running' or session['checkpoint']!=checkpoint):
            return {'status':'not_running','frame_id':frame.frame_id}
        # One savepoint ensures no partial telemetry/observations survive a rejected frame.
        conn.execute('SAVEPOINT input_unit')
        try:
            if frame.session_id!=sid or frame.source_mode!='simulation':
                raise DomainError(422,'invalid_frame_scope','Frame must match simulation session')
            observations=extract(frame,record.observations)
            definition={'frame':frame.model_dump(mode='python',exclude={'ingested_at','late'}),
                        'observations':[o.model_dump(mode='python') for o in observations]}
            fingerprint=hashlib.sha256(canonical(definition).encode()).hexdigest()
            existing=conn.execute('SELECT fingerprint FROM frames WHERE session_id=? AND frame_id=?',(sid,frame.frame_id)).fetchone()
            if existing:
                if existing['fingerprint']!=fingerprint: raise DomainError(409,'frame_conflict','Frame ID already has different evidence')
                # Duplicate frames cannot smuggle in new telemetry or rewrite their prior association.
                outcome='duplicates'
            else:
                settings=json.loads(session['settings_json'])
                stamp=utc(frame.event_time)
                watermark=max(stamp,session['watermark'] or stamp)
                delta=(datetime.fromisoformat(watermark)-frame.event_time).total_seconds()
                ordering='late' if delta>settings['late_frame_buffer_seconds'] else 'within_buffer' if delta>0 else 'on_time'
                cutoff=utc(datetime.fromtimestamp(datetime.fromisoformat(watermark).timestamp()-settings['late_frame_buffer_seconds'],timezone.utc))
                conn.execute('UPDATE frames SET released=1 WHERE session_id=? AND event_time<=?',(sid,cutoff))
                pending=conn.execute('SELECT COUNT(*) FROM frames WHERE session_id=? AND released=0',(sid,)).fetchone()[0]
                if stamp>cutoff and pending>=settings['ingestion_queue_size']:
                    raise DomainError(429,'ingestion_capacity','Durable ordering buffer full; flush or retry later')
                for sample in record.telemetry: self.telemetry_write(conn,sid,sample)
                tid,sync,age=self.associate(conn,sid,stamp,settings['telemetry_tolerance_seconds'])
                stored=frame.model_copy(update={'ingested_at':datetime.now(timezone.utc),'late':ordering=='late',
                    'analysis_status':'analysed' if frame.analysis_status=='pending' else frame.analysis_status})
                conn.execute('''INSERT INTO frames(session_id,frame_id,event_time,ingested_at,payload_json,fingerprint,analysis_status,
                    telemetry_id,telemetry_status,telemetry_age_seconds,ordering_status,released,temporal_applied)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                    (sid,frame.frame_id,stamp,utc(stored.ingested_at),canonical(stored),fingerprint,stored.analysis_status,tid,sync,age,ordering,int(stamp<=cutoff),0))
                stale_at=now()
                conn.execute("UPDATE agent_results SET state='stale',stale_at=? WHERE session_id=? AND kind='summary' AND state='current'",(stale_at,sid))
                conn.execute("UPDATE investigation_jobs SET state='stale',updated_at=? WHERE session_id=? AND kind='summary' AND state IN ('completed','degraded') AND job_id IN (SELECT job_id FROM agent_results WHERE session_id=? AND kind='summary' AND state='stale')",
                    (stale_at,sid,sid))
                for obs in observations:
                    conn.execute('INSERT INTO observations VALUES(?,?,?,?,?,?)',(sid,obs.observation_id,frame.frame_id,obs.object_class,obs.zone_id,canonical(obs)))
                conn.execute('UPDATE sessions SET watermark=? WHERE session_id=?',(watermark,sid))
                if ordering=='late': conn.execute('UPDATE frames SET temporal_applied=1 WHERE session_id=? AND frame_id=?',(sid,frame.frame_id))
                self._apply_ready_temporal(conn,sid)
            conn.execute('RELEASE input_unit')
        except sqlite3.IntegrityError:
                # Source replay records are prevalidated. A storage constraint failure must
                # abort the unit of work so its durable checkpoint cannot advance.
            if checkpoint is not None:
                raise
            conn.execute('ROLLBACK TO input_unit'); conn.execute('RELEASE input_unit')
            failure=DomainError(422,'invalid_observation','Observation input violates the shared contract')
            outcome='rejected'
        except (DomainError,ValueError) as exc:
            if checkpoint is not None:
                raise
            conn.execute('ROLLBACK TO input_unit'); conn.execute('RELEASE input_unit')
            failure=exc if isinstance(exc,DomainError) else DomainError(422,'invalid_observation','Observation input violates the shared contract')
            outcome='rejected'
        self.receipt(conn,sid,frame.frame_id,outcome,failure.code if failure else outcome)
        if checkpoint is not None:
            conn.execute('UPDATE sessions SET checkpoint=? WHERE session_id=?',(checkpoint+1,sid))
        conn.execute('UPDATE sessions SET processing_ms=processing_ms+? WHERE session_id=?',((perf_counter()-started)*1000,sid))
        return {'status':outcome,'frame_id':frame.frame_id,'error':failure.code if failure else None,
                '_failure':failure if failure and checkpoint is None else None}

    def add_gap(self,sid,gap):
        with self.connection(True) as conn:
            self.require_exists(conn,sid)
            conn.execute('INSERT OR IGNORE INTO gaps(session_id,start,end,reason,recorded_at) VALUES(?,?,?,?,?)',
                         (sid,utc(gap.start),utc(gap.end),gap.reason,now()))
            affected=conn.execute('''SELECT event_id,track_id FROM temporal_events WHERE session_id=? AND ended_at IS NULL
                AND state='active' AND started_at<=? AND last_supported_at<=?''',(sid,utc(gap.end),utc(gap.end))).fetchall()
            for event in affected:
                conn.execute("UPDATE temporal_events SET state='uncertain' WHERE session_id=? AND event_id=?",(sid,event['event_id']))
                conn.execute("UPDATE tracks SET state='uncertain' WHERE session_id=? AND track_id=?",(sid,event['track_id']))
                from .temporal import _uncertain, _alerts_state
                _uncertain(conn,sid,event['event_id'],'explicit_frame_gap')
                _alerts_state(conn,sid,event['event_id'],'uncertain',gap.end,'explicit_frame_gap')
            return {'status':'recorded','observations_invented':False}

    def flush(self,sid):
        with self.connection(True) as conn:
            self.require_exists(conn,sid)
            conn.execute('UPDATE frames SET released=1 WHERE session_id=?',(sid,))
            self._apply_ready_temporal(conn,sid)
            return {'status':'flushed'}

    @staticmethod
    def frame_view(conn,row,observations=None,telemetry_payload=None):
        result=json.loads(row['payload_json'])
        result.update(ordering_status=row['ordering_status'],ordering_released=bool(row['released']),
                      telemetry_status=row['telemetry_status'],telemetry_age_seconds=row['telemetry_age_seconds'],
                      association_policy='nearest_prior_at_commit; immutable',telemetry=None)
        if observations is None:
            observations=[json.loads(o[0]) for o in conn.execute('SELECT payload_json FROM observations WHERE session_id=? AND frame_id=? ORDER BY observation_id',(row['session_id'],row['frame_id']))]
        result['observations']=observations
        if row['telemetry_id']:
            if telemetry_payload is None:
                sample=conn.execute('SELECT payload_json FROM telemetry WHERE session_id=? AND telemetry_id=?',(row['session_id'],row['telemetry_id'])).fetchone()
                telemetry_payload=json.loads(sample[0]) if sample else None
            result['telemetry']=telemetry_payload
        return result

    def frame(self,sid,fid):
        with self.connection() as conn:
            conn.execute('BEGIN'); self.require_exists(conn,sid)
            row=conn.execute('SELECT * FROM frames WHERE session_id=? AND frame_id=?',(sid,fid)).fetchone()
            if row is None: raise DomainError(404,'unknown_frame','Unknown frame in this session')
            return self.frame_view(conn,row)

    def frames(self,sid,*,start=None,end=None,object_class=None,zone=None,limit=50,offset=0):
        terms=['f.session_id=?']; args=[sid]
        if start: terms.append('f.event_time>=?'); args.append(utc(start))
        if end: terms.append('f.event_time<?'); args.append(utc(end))
        observation_terms=['o.session_id=f.session_id','o.frame_id=f.frame_id']
        if object_class: observation_terms.append('o.object_class=?'); args.append(object_class)
        if zone: observation_terms.append('o.zone_id=?'); args.append(zone)
        if object_class or zone:
            terms.append("f.analysis_status='analysed' AND EXISTS(SELECT 1 FROM observations o WHERE "+' AND '.join(observation_terms)+')')
        where=' AND '.join(terms)
        with self.connection() as conn:
            conn.execute('BEGIN'); self.require_exists(conn,sid)
            total=conn.execute('SELECT COUNT(*) FROM frames f WHERE '+where,args).fetchone()[0]
            rows=conn.execute('SELECT f.* FROM frames f WHERE '+where+' ORDER BY f.event_time,f.frame_id LIMIT ? OFFSET ?',args+[limit,offset]).fetchall()
            frame_ids=[row['frame_id'] for row in rows]
            observations_by_frame={frame_id:[] for frame_id in frame_ids}
            telemetry_ids=[]
            for row in rows:
                if row['telemetry_id'] and row['telemetry_id'] not in telemetry_ids:
                    telemetry_ids.append(row['telemetry_id'])
            if frame_ids:
                marks=','.join('?' for _ in frame_ids)
                for item in conn.execute(f'SELECT frame_id,payload_json FROM observations WHERE session_id=? AND frame_id IN ({marks}) ORDER BY frame_id,observation_id',[sid,*frame_ids]):
                    observations_by_frame[item['frame_id']].append(json.loads(item['payload_json']))
            telemetry_by_id={}
            if telemetry_ids:
                marks=','.join('?' for _ in telemetry_ids)
                telemetry_by_id={item['telemetry_id']:json.loads(item['payload_json']) for item in conn.execute(
                    f'SELECT telemetry_id,payload_json FROM telemetry WHERE session_id=? AND telemetry_id IN ({marks})',[sid,*telemetry_ids])}
            items=[self.frame_view(conn,row,observations_by_frame[row['frame_id']],telemetry_by_id.get(row['telemetry_id'])) for row in rows]
            return {'items':items,'total':total,'limit':limit,'offset':offset,
                    'as_of':now(),'time_range':'start inclusive, end exclusive; UTC',
                    'message':'Matching indexed evidence' if total else 'No matching evidence in this session and filter; this does not prove absence.'}

    def records(self,sid,kind,limit=100,offset=0):
        assert kind in {'telemetry','observations','gaps','receipts'}
        order={'telemetry':'event_time,telemetry_id','observations':'frame_id,observation_id','gaps':'start,gap_id','receipts':'receipt_id'}[kind]
        with self.connection() as conn:
            conn.execute('BEGIN'); self.require_exists(conn,sid)
            total=conn.execute(f'SELECT COUNT(*) FROM {kind} WHERE session_id=?',(sid,)).fetchone()[0]
            rows=conn.execute(f'SELECT * FROM {kind} WHERE session_id=? ORDER BY {order} LIMIT ? OFFSET ?',(sid,limit,offset)).fetchall()
            return {'items':[json.loads(row['payload_json']) if 'payload_json' in row.keys() else dict(row) for row in rows],
                    'total':total,'limit':limit,'offset':offset,'as_of':now()}

    @staticmethod
    def _event_view(row):
        value=dict(row); value['uncertainties']=json.loads(value.pop('uncertainties_json')); return value

    def tracks(self,sid,limit=100,offset=0,object_class=None,zone=None):
        terms=['session_id=?']; args=[sid]
        if object_class: terms.append('object_class=?'); args.append(object_class)
        if zone: terms.append('latest_zone=?'); args.append(zone)
        where=' AND '.join(terms)
        with self.connection() as conn:
            conn.execute('BEGIN'); self.require_exists(conn,sid)
            total=conn.execute('SELECT COUNT(*) FROM tracks WHERE '+where,args).fetchone()[0]
            rows=conn.execute('SELECT * FROM tracks WHERE '+where+' ORDER BY first_seen,track_id LIMIT ? OFFSET ?',args+[limit,offset]).fetchall()
            return {'items':[{**dict(r),'attributes':json.loads(r['attributes_json'])} for r in rows],
                    'total':total,'limit':limit,'offset':offset,'as_of':now()}

    def track(self,sid,track_id):
        with self.connection() as conn:
            conn.execute('BEGIN'); self.require_exists(conn,sid)
            row=conn.execute('SELECT * FROM tracks WHERE session_id=? AND track_id=?',(sid,track_id)).fetchone()
            if not row: raise DomainError(404,'unknown_track','Unknown track in this session')
            events=conn.execute('SELECT * FROM temporal_events WHERE session_id=? AND track_id=? ORDER BY started_at,event_id',(sid,track_id)).fetchall()
            value=dict(row); value['attributes']=json.loads(value.pop('attributes_json'))
            value['events']=[self._event_view(e) for e in events]
            value['evidence_total']=conn.execute('SELECT COUNT(*) FROM track_evidence WHERE session_id=? AND track_id=?',(sid,track_id)).fetchone()[0]
            return value

    def track_evidence(self,sid,track_id,limit=100,offset=0):
        with self.connection() as conn:
            conn.execute('BEGIN'); self.require_exists(conn,sid)
            if not conn.execute('SELECT 1 FROM tracks WHERE session_id=? AND track_id=?',(sid,track_id)).fetchone():
                raise DomainError(404,'unknown_track','Unknown track in this session')
            total=conn.execute('SELECT COUNT(*) FROM track_evidence WHERE session_id=? AND track_id=?',(sid,track_id)).fetchone()[0]
            rows=conn.execute('''SELECT f.frame_id,f.event_time,f.payload_json,te.observation_id,te.role,o.payload_json AS observation_json
                FROM track_evidence te JOIN frames f USING(session_id,frame_id) JOIN observations o USING(session_id,observation_id)
                WHERE te.session_id=? AND te.track_id=? ORDER BY f.event_time,te.observation_id LIMIT ? OFFSET ?''',
                (sid,track_id,limit,offset)).fetchall()
            items=[]
            for row in rows:
                frame=json.loads(row['payload_json'])
                items.append({'frame_id':row['frame_id'],'event_time':row['event_time'],'source_offset_seconds':frame['source_offset_seconds'],
                    'description':frame.get('description'),'observation_id':row['observation_id'],'observation':json.loads(row['observation_json']),'role':row['role']})
            return {'items':items,'total':total,'limit':limit,'offset':offset,'as_of':now()}

    def events_for_track(self,sid,track_id,limit=10):
        with self.connection() as conn:
            self.require_exists(conn,sid)
            if not conn.execute('SELECT 1 FROM tracks WHERE session_id=? AND track_id=?',(sid,track_id)).fetchone():
                raise DomainError(404,'unknown_track','Unknown track in this session')
            rows=conn.execute('''SELECT e.*,t.object_class,t.association_provenance FROM temporal_events e JOIN tracks t USING(session_id,track_id)
                WHERE e.session_id=? AND e.track_id=? ORDER BY e.started_at DESC,e.event_id LIMIT ?''',(sid,track_id,limit)).fetchall()
            return {'items':[self._event_view(r) for r in rows],'as_of':now()}

    def latest_track_observation(self,sid,track_id):
        with self.connection() as conn:
            self.require_exists(conn,sid)
            row=conn.execute('''SELECT f.frame_id,f.event_time,te.observation_id,te.role,o.payload_json
                FROM track_evidence te JOIN frames f USING(session_id,frame_id) JOIN observations o USING(session_id,observation_id)
                WHERE te.session_id=? AND te.track_id=? ORDER BY f.event_time DESC,f.frame_id DESC,te.observation_id DESC LIMIT 1''',
                (sid,track_id)).fetchone()
            if not row: raise DomainError(404,'unknown_track','Track has no linked source observation')
            return {'frame_id':row['frame_id'],'event_time':row['event_time'],'observation_id':row['observation_id'],
                'role':row['role'],'observation':json.loads(row['payload_json'])}

    def tracks_for_class(self,sid,object_class,limit=10):
        with self.connection() as conn:
            self.require_exists(conn,sid)
            rows=conn.execute('''SELECT track_id,object_class,first_seen,last_seen,latest_zone,state,association_provenance
                FROM tracks WHERE session_id=? AND object_class=? ORDER BY last_seen DESC,track_id LIMIT ?''',(sid,object_class,limit)).fetchall()
            return {'items':[dict(r) for r in rows],'as_of':now()}

    def session_summary_counts(self,sid):
        with self.connection() as conn:
            self.require_exists(conn,sid)
            session=conn.execute('SELECT state,property_timezone,source_mode,created_at,updated_at FROM sessions WHERE session_id=?',(sid,)).fetchone()
            frames=conn.execute('SELECT COUNT(*) FROM frames WHERE session_id=?',(sid,)).fetchone()[0]
            events=conn.execute("SELECT COUNT(*) FROM temporal_events WHERE session_id=? AND event_type='visit'",(sid,)).fetchone()[0]
            alerts=conn.execute('SELECT COUNT(*) FROM alerts WHERE session_id=?',(sid,)).fetchone()[0]
            return {'session_id':sid,'state':session['state'],'source_mode':session['source_mode'],'property_timezone':session['property_timezone'],
                'created_at':session['created_at'],'updated_at':session['updated_at'],'frame_count':frames,'visit_count':events,'alert_count':alerts,'as_of':now()}

    def events(self,sid,limit=100,offset=0,start=None,end=None,object_class=None,zone=None,event_type=None):
        terms=['e.session_id=?']; args=[sid]
        if start: terms.append('e.started_at>=?'); args.append(utc(start))
        if end: terms.append('e.started_at<?'); args.append(utc(end))
        if zone: terms.append('e.zone_id=?'); args.append(zone)
        if event_type: terms.append('e.event_type=?'); args.append(event_type)
        if object_class: terms.append('t.object_class=?'); args.append(object_class)
        where=' AND '.join(terms)
        with self.connection() as conn:
            conn.execute('BEGIN'); self.require_exists(conn,sid)
            total=conn.execute('SELECT COUNT(*) FROM temporal_events e JOIN tracks t USING(session_id,track_id) WHERE '+where,args).fetchone()[0]
            rows=conn.execute('''SELECT e.*,t.object_class,t.association_provenance FROM temporal_events e JOIN tracks t USING(session_id,track_id)
                WHERE '''+where+' ORDER BY e.started_at,e.event_id LIMIT ? OFFSET ?',args+[limit,offset]).fetchall()
            return {'items':[self._event_view(r) for r in rows],'total':total,'limit':limit,'offset':offset,'as_of':now()}

    def event(self,sid,event_id):
        with self.connection() as conn:
            conn.execute('BEGIN'); self.require_exists(conn,sid)
            row=conn.execute('''SELECT e.*,t.object_class,t.association_provenance FROM temporal_events e JOIN tracks t USING(session_id,track_id)
                WHERE e.session_id=? AND e.event_id=?''',(sid,event_id)).fetchone()
            if not row: raise DomainError(404,'unknown_event','Unknown event in this session')
            result=self._event_view(row)
            result['evidence_total']=conn.execute('SELECT COUNT(*) FROM event_evidence WHERE session_id=? AND event_id=?',(sid,event_id)).fetchone()[0]
            return result

    def event_evidence(self,sid,event_id,limit=100,offset=0):
        with self.connection() as conn:
            conn.execute('BEGIN'); self.require_exists(conn,sid)
            exists=conn.execute('SELECT 1 FROM temporal_events WHERE session_id=? AND event_id=?',(sid,event_id)).fetchone()
            if not exists: raise DomainError(404,'unknown_event','Unknown event in this session')
            return self._evidence_page(conn,sid,event_id,limit,offset)

    def policies(self,sid):
        with self.connection() as conn:
            conn.execute('BEGIN'); self.require_exists(conn,sid)
            return {'items':[json.loads(r[0]) for r in conn.execute('SELECT definition_json FROM policies WHERE session_id=? ORDER BY policy_id,version',(sid,))],
                    'as_of':now()}

    def alerts(self,sid,limit=100,offset=0,state=None,severity=None,start=None,end=None,alert_id=None):
        terms=['a.session_id=?']; args=[sid]
        if state: terms.append('a.state=?'); args.append(state)
        if severity: terms.append('a.severity=?'); args.append(severity)
        if start: terms.append('a.triggered_at>=?'); args.append(utc(start))
        if end: terms.append('a.triggered_at<?'); args.append(utc(end))
        if alert_id: terms.append('a.alert_id=?'); args.append(alert_id)
        where=' AND '.join(terms)
        with self.connection() as conn:
            conn.execute('BEGIN'); self.require_exists(conn,sid)
            total=conn.execute('SELECT COUNT(*) FROM alerts a WHERE '+where,args).fetchone()[0]
            rows=conn.execute('''SELECT a.*,p.definition_json,e.track_id,e.zone_id,e.started_at,e.last_supported_at,e.uncertainties_json,t.object_class
                FROM alerts a JOIN policies p ON p.session_id=a.session_id AND p.policy_id=a.policy_id AND p.version=a.policy_version
                JOIN temporal_events e USING(session_id,event_id) JOIN tracks t USING(session_id,track_id)
                WHERE '''+where+' ORDER BY a.triggered_at DESC,a.alert_id LIMIT ? OFFSET ?',args+[limit,offset]).fetchall()
            items=[]
            for r in rows:
                item=dict(r); item['policy']=json.loads(item.pop('definition_json')); item['uncertainties']=json.loads(item.pop('uncertainties_json')); items.append(item)
            return {'items':items,'total':total,'limit':limit,'offset':offset,'as_of':now()}

    def alert(self,sid,alert_id):
        result=self.alerts(sid,1,0,alert_id=alert_id)
        if not result['items']: raise DomainError(404,'unknown_alert','Unknown alert in this session')
        return result['items'][0]

    def alert_evidence(self,sid,alert_id,limit=100,offset=0):
        with self.connection() as conn:
            conn.execute('BEGIN'); self.require_exists(conn,sid)
            alert=conn.execute('SELECT event_id FROM alerts WHERE session_id=? AND alert_id=?',(sid,alert_id)).fetchone()
            if not alert: raise DomainError(404,'unknown_alert','Unknown alert in this session')
            return self._evidence_page(conn,sid,alert['event_id'],limit,offset)

    def event_statistics(self,sid,object_class=None,zone=None):
        clauses=['e.session_id=?','e.event_type=\'visit\'']; args=[sid]
        if object_class: clauses.append('t.object_class=?'); args.append(object_class)
        if zone: clauses.append('e.zone_id=?'); args.append(zone)
        where=' AND '.join(clauses)
        with self.connection() as conn:
            self.require_exists(conn,sid)
            row=conn.execute('''SELECT COUNT(*) AS visit_count,COALESCE(SUM(e.supported_duration_seconds),0) AS supported_seconds,
                COUNT(DISTINCT t.track_id) AS track_count FROM temporal_events e JOIN tracks t USING(session_id,track_id) WHERE '''+where,args).fetchone()
            return {'visit_count':row['visit_count'],'supported_duration_seconds':row['supported_seconds'],'track_count':row['track_count'],'as_of':now()}

    @staticmethod
    def _session_revision(conn,sid):
        row=conn.execute('''SELECT COUNT(*) AS frames,COALESCE(MAX(event_time),'') AS latest_frame FROM frames WHERE session_id=?''',(sid,)).fetchone()
        events=conn.execute('''SELECT COUNT(*) AS n,COALESCE(MAX(last_supported_at),'') AS latest FROM temporal_events WHERE session_id=?''',(sid,)).fetchone()
        alerts=conn.execute('SELECT COUNT(*) FROM alerts WHERE session_id=?',(sid,)).fetchone()[0]
        return hashlib.sha256(canonical([row['frames'],row['latest_frame'],events['n'],events['latest'],alerts]).encode()).hexdigest()

    def create_conversation(self,sid):
        cid=uuid4().hex; stamp=now()
        with self.connection(True) as conn:
            self.require_exists(conn,sid)
            count=conn.execute('SELECT COUNT(*) FROM conversations WHERE session_id=?',(sid,)).fetchone()[0]
            if count>=self.settings.max_conversations_per_session:
                raise DomainError(429,'conversation_capacity','Conversation capacity reached for this session')
            conn.execute('INSERT INTO conversations VALUES(?,?,?,?,?)',(sid,cid,stamp,stamp,'{}'))
            return {'conversation_id':cid,'session_id':sid,'created_at':stamp,'updated_at':stamp,'state':'ready'}

    def latest_conversation(self,sid):
        with self.connection() as conn:
            self.require_exists(conn,sid)
            row=conn.execute('SELECT * FROM conversations WHERE session_id=? ORDER BY updated_at DESC LIMIT 1',(sid,)).fetchone()
            if not row: return None
            value=dict(row); value['context']=json.loads(value.pop('context_json'))
            return value

    def conversation(self,sid,cid):
        with self.connection() as conn:
            self.require_exists(conn,sid)
            row=conn.execute('SELECT * FROM conversations WHERE session_id=? AND conversation_id=?',(sid,cid)).fetchone()
            if not row: raise DomainError(404,'unknown_conversation','Unknown conversation in this session')
            return {**dict(row),'context':json.loads(row['context_json'])}

    def conversation_history(self,sid,cid,limit=20):
        with self.connection() as conn:
            self.require_exists(conn,sid)
            if not conn.execute('SELECT 1 FROM conversations WHERE session_id=? AND conversation_id=?',(sid,cid)).fetchone():
                raise DomainError(404,'unknown_conversation','Unknown conversation in this session')
            rows=conn.execute('''SELECT m.message_id,m.sequence,m.role,m.content,m.state,m.job_id,m.created_at,r.result_json,r.origin,r.state AS result_state
                FROM conversation_messages m LEFT JOIN agent_results r ON r.session_id=m.session_id AND r.job_id=m.job_id
                WHERE m.session_id=? AND m.conversation_id=? ORDER BY m.sequence DESC LIMIT ?''',(sid,cid,limit)).fetchall()
            items=[]
            for row in reversed(rows):
                item=dict(row); raw=item.pop('result_json');item['result']=json.loads(raw) if raw else None
                item['result_origin']=item.pop('origin');item['result_state']=item.pop('result_state')
                items.append(item)
            return {'items':items,'as_of':now()}

    def _pending_job_count(self,conn):
        return conn.execute("SELECT COUNT(*) FROM investigation_jobs WHERE state IN ('queued','running')").fetchone()[0]

    def submit_question(self,sid,cid,question):
        jid=uuid4().hex; mid=uuid4().hex; stamp=now()
        with self.connection(True) as conn:
            self.require_exists(conn,sid)
            conversation=conn.execute('SELECT context_json FROM conversations WHERE session_id=? AND conversation_id=?',(sid,cid)).fetchone()
            if not conversation: raise DomainError(404,'unknown_conversation','Unknown conversation in this session')
            if conn.execute("SELECT 1 FROM investigation_jobs WHERE session_id=? AND conversation_id=? AND state IN ('queued','running')",(sid,cid)).fetchone():
                raise DomainError(409,'question_pending','Wait for the current question before submitting another')
            if self._pending_job_count(conn)>=self.settings.max_pending_investigations:
                raise DomainError(429,'investigation_capacity','Investigation queue is full; retry after a job completes')
            sequence=conn.execute('SELECT COALESCE(MAX(sequence),0)+1 FROM conversation_messages WHERE session_id=? AND conversation_id=?',(sid,cid)).fetchone()[0]
            revision=self._session_revision(conn,sid)
            conn.execute('''INSERT INTO investigation_jobs(job_id,session_id,kind,conversation_id,evidence_revision,idempotency_key,state,input_json,created_at,updated_at)
                VALUES(?,?, 'question',?,?,?,'queued',?,?,?)''',(jid,sid,cid,revision,'question:'+jid,canonical({'question':question}),stamp,stamp))
            conn.execute('INSERT INTO conversation_messages VALUES(?,?,?,?,?,?,?,?,?)',(sid,cid,mid,sequence,'user',question,'pending',jid,stamp))
            conn.execute('UPDATE conversations SET updated_at=? WHERE session_id=? AND conversation_id=?',(stamp,sid,cid))
            return {'job_id':jid,'conversation_id':cid,'message_id':mid,'state':'queued','created_at':stamp}

    def enqueue_summary(self,sid):
        jid=uuid4().hex; stamp=now()
        with self.connection(True) as conn:
            self.require_exists(conn,sid)
            revision=self._session_revision(conn,sid)
            latest=conn.execute('''SELECT j.job_id,j.state FROM investigation_jobs j LEFT JOIN agent_results r USING(session_id,job_id)
                WHERE j.session_id=? AND j.kind='summary' AND j.evidence_revision=? AND (j.state IN ('queued','running') OR r.state='current')
                ORDER BY j.created_at DESC LIMIT 1''',(sid,revision)).fetchone()
            if latest: return {'job_id':latest['job_id'],'state':latest['state'],'reused':True}
            if self._pending_job_count(conn)>=self.settings.max_pending_investigations:
                raise DomainError(429,'investigation_capacity','Investigation queue is full; retry after a job completes')
            conn.execute('''INSERT INTO investigation_jobs(job_id,session_id,kind,evidence_revision,idempotency_key,state,input_json,created_at,updated_at)
                VALUES(?,?,'summary',?,?,'queued','{}',?,?)''',(jid,sid,revision,'summary:'+revision,stamp,stamp))
            return {'job_id':jid,'state':'queued','reused':False}

    def enqueue_manual_retry(self,sid,alert_id):
        jid=uuid4().hex; stamp=now()
        with self.connection(True) as conn:
            alert=conn.execute('SELECT event_id FROM alerts WHERE session_id=? AND alert_id=?',(sid,alert_id)).fetchone()
            if not alert:
                self.require_exists(conn,sid)
                raise DomainError(404,'unknown_alert','Unknown alert in this session')
            revision=hashlib.sha256(canonical([alert_id,self._event_revision(conn,sid,alert['event_id'])]).encode()).hexdigest()
            existing=conn.execute('''SELECT job_id,state FROM investigation_jobs WHERE session_id=? AND alert_id=? AND evidence_revision=?
                AND kind IN ('alert','manual') AND state IN ('queued','running') ORDER BY created_at DESC LIMIT 1''',(sid,alert_id,revision)).fetchone()
            if existing: return {'job_id':existing['job_id'],'state':existing['state'],'reused':True}
            retries=conn.execute("SELECT COUNT(*) FROM investigation_jobs WHERE session_id=? AND alert_id=? AND kind='manual' AND created_at>=?",
                (sid,alert_id,utc(datetime.now(timezone.utc)-timedelta(hours=1)))).fetchone()[0]
            if retries>=self.settings.max_manual_retries_per_hour:
                raise DomainError(429,'retry_rate_limited','Manual investigation retry limit reached')
            if self._pending_job_count(conn)>=self.settings.max_pending_investigations:
                raise DomainError(429,'investigation_capacity','Investigation queue is full; retry after a job completes')
            conn.execute('''INSERT INTO investigation_jobs(job_id,session_id,kind,alert_id,event_id,evidence_revision,idempotency_key,state,input_json,created_at,updated_at)
                VALUES(?,?,'manual',?,?,?,?,'queued','{}',?,?)''',(jid,sid,alert_id,alert['event_id'],revision,'manual:'+jid,stamp,stamp))
            return {'job_id':jid,'state':'queued','reused':False}

    @staticmethod
    def _event_revision(conn,sid,eid):
        rows=conn.execute('SELECT frame_id,observation_id,role FROM event_evidence WHERE session_id=? AND event_id=? ORDER BY frame_id,observation_id,role',(sid,eid)).fetchall()
        return hashlib.sha256(canonical([tuple(r) for r in rows]).encode()).hexdigest()

    def claim_investigation(self):
        with self.connection(True) as conn:
            row=conn.execute("SELECT * FROM investigation_jobs WHERE state='queued' ORDER BY created_at,job_id LIMIT 1").fetchone()
            if not row: return None
            stamp=now()
            conn.execute("UPDATE investigation_jobs SET state='running',attempt_count=attempt_count+1,started_at=?,updated_at=?,last_error=NULL WHERE job_id=? AND state='queued'",
                (stamp,stamp,row['job_id']))
            claimed=conn.execute('SELECT * FROM investigation_jobs WHERE job_id=?',(row['job_id'],)).fetchone()
            return dict(claimed)

    def recover_investigations(self):
        with self.connection(True) as conn:
            return conn.execute("UPDATE investigation_jobs SET state='queued',last_error='worker_interrupted',updated_at=? WHERE state='running'",(now(),)).rowcount

    def retry_or_fail_investigation(self,jid):
        with self.connection(True) as conn:
            row=conn.execute('SELECT session_id,attempt_count,state FROM investigation_jobs WHERE job_id=?',(jid,)).fetchone()
            if not row: return 'missing'
            stamp=now()
            if row['attempt_count']<2:
                conn.execute("UPDATE investigation_jobs SET state='queued',last_error='worker_infrastructure_error',updated_at=? WHERE job_id=?",(stamp,jid))
                return 'queued'
            conn.execute("UPDATE investigation_jobs SET state='failed',last_error='worker_infrastructure_error',updated_at=?,completed_at=? WHERE job_id=?",(stamp,stamp,jid))
            return 'failed'

    def investigation_job(self,sid,jid):
        with self.connection() as conn:
            self.require_exists(conn,sid)
            row=conn.execute('SELECT * FROM investigation_jobs WHERE session_id=? AND job_id=?',(sid,jid)).fetchone()
            if not row: raise DomainError(404,'unknown_investigation','Unknown investigation in this session')
            result=conn.execute('SELECT * FROM agent_results WHERE session_id=? AND job_id=?',(sid,jid)).fetchone()
            traces=conn.execute('SELECT sequence,kind,name,arguments_json,result_summary,status,latency_ms,usage_json,error_code,created_at FROM agent_traces WHERE session_id=? AND job_id=? ORDER BY sequence LIMIT 64',(sid,jid)).fetchall()
            value=dict(row); value['input']=json.loads(value.pop('input_json'))
            value['result']=None
            if result:
                value['result']=dict(result);value['result']['result']=json.loads(value['result'].pop('result_json'));value['result']['usage']=json.loads(value['result'].pop('usage_json'))
            value['trace']=[{**dict(t),'arguments':json.loads(t['arguments_json']),'usage':json.loads(t['usage_json'])} for t in traces]
            value.pop('idempotency_key',None)
            return value

    def investigation_for_alert(self,sid,alert_id):
        with self.connection() as conn:
            self.require_exists(conn,sid)
            if not conn.execute('SELECT 1 FROM alerts WHERE session_id=? AND alert_id=?',(sid,alert_id)).fetchone():
                raise DomainError(404,'unknown_alert','Unknown alert in this session')
            row=conn.execute('SELECT job_id FROM investigation_jobs WHERE session_id=? AND alert_id=? ORDER BY created_at DESC LIMIT 1',(sid,alert_id)).fetchone()
        if not row: return {'state':'not_scheduled','alert_id':alert_id,'result':None,'trace':[]}
        return self.investigation_job(sid,row['job_id'])

    def alert_fallback(self,sid,alert_id,job_id,error_code):
        from .agent.fallback import alert_fallback_from_connection
        with self.connection() as conn:
            self.require_exists(conn,sid)
            return alert_fallback_from_connection(conn,sid,alert_id,job_id,error_code)

    def latest_summary(self,sid):
        with self.connection() as conn:
            self.require_exists(conn,sid)
            row=conn.execute('''SELECT job_id FROM investigation_jobs WHERE session_id=? AND kind='summary' ORDER BY created_at DESC LIMIT 1''',(sid,)).fetchone()
        return self.investigation_job(sid,row['job_id']) if row else {'state':'not_requested','result':None}

    def add_agent_trace(self,jid,kind,name,arguments=None,result_summary='',status='success',latency_ms=0,usage=None,error_code=None):
        with self.connection(True) as conn:
            job=conn.execute('SELECT session_id FROM investigation_jobs WHERE job_id=?',(jid,)).fetchone()
            if not job: raise DomainError(404,'unknown_investigation','Unknown investigation')
            sid=job['session_id']; seq=conn.execute('SELECT COALESCE(MAX(sequence),0)+1 FROM agent_traces WHERE session_id=? AND job_id=?',(sid,jid)).fetchone()[0]
            conn.execute('INSERT INTO agent_traces VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(sid,jid,seq,kind,name,canonical(arguments or {}),result_summary[:500],status,latency_ms,canonical(usage or {}),error_code,now()))

    def complete_investigation(self,jid,state,result,origin,provider_id=None,model_id=None,usage=None,assistant_text=None,context_update=None):
        result_id=uuid4().hex; stamp=now()
        with self.connection(True) as conn:
            job=conn.execute('SELECT * FROM investigation_jobs WHERE job_id=?',(jid,)).fetchone()
            if not job: raise DomainError(404,'unknown_investigation','Unknown investigation')
            sid=job['session_id']
            if origin=='llm':
                from .agent.persistence import validate_model_result
                validate_model_result(conn,sid,job,result)
            if job['kind'] in {'alert','manual'} and job['event_id']:
                current_revision=self._event_revision(conn,sid,job['event_id'])
                if job['kind']=='manual': current_revision=hashlib.sha256(canonical([job['alert_id'],current_revision]).encode()).hexdigest()
            else:
                current_revision=self._session_revision(conn,sid)
            final_state='stale' if current_revision!=job['evidence_revision'] else state
            stored_result=dict(result)
            if final_state=='stale': stored_result['status']='stale'; stored_result['stale_reason']='source_evidence_changed_during_investigation'
            conn.execute('INSERT INTO agent_results VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (result_id,sid,jid,job['kind'],'stale' if final_state=='stale' else 'current',origin,provider_id,model_id,job['evidence_revision'],canonical(stored_result),canonical(usage or {}),stamp,stamp if final_state=='stale' else None))
            conn.execute('UPDATE investigation_jobs SET state=?,updated_at=?,completed_at=?,last_error=? WHERE job_id=?',
                (final_state,stamp,stamp,stored_result.get('error_code') or ('source_evidence_changed' if final_state=='stale' else None),jid))
            if job['conversation_id']:
                cid=job['conversation_id']
                conn.execute("UPDATE conversation_messages SET state=? WHERE session_id=? AND conversation_id=? AND job_id=? AND role='user'",
                    (final_state,sid,cid,jid))
                sequence=conn.execute('SELECT COALESCE(MAX(sequence),0)+1 FROM conversation_messages WHERE session_id=? AND conversation_id=?',(sid,cid)).fetchone()[0]
                conn.execute('INSERT INTO conversation_messages VALUES(?,?,?,?,?,?,?,?,?)',
                    (sid,cid,uuid4().hex,sequence,'assistant',assistant_text or 'Investigation completed.',final_state,jid,stamp))
                if context_update is not None:
                    conn.execute('UPDATE conversations SET updated_at=?,context_json=? WHERE session_id=? AND conversation_id=?',
                        (stamp,canonical(context_update),sid,cid))
                else:
                    conn.execute('UPDATE conversations SET updated_at=? WHERE session_id=? AND conversation_id=?',(stamp,sid,cid))
            return {'result_id':result_id,'job_id':jid,'state':final_state,'created_at':stamp}

    def list_investigations(self,sid,limit=50,offset=0):
        with self.connection() as conn:
            self.require_exists(conn,sid)
            total=conn.execute('SELECT COUNT(*) FROM investigation_jobs WHERE session_id=?',(sid,)).fetchone()[0]
            rows=conn.execute('''SELECT job_id,kind,alert_id,event_id,conversation_id,evidence_revision,state,attempt_count,created_at,updated_at,started_at,completed_at,last_error
                FROM investigation_jobs WHERE session_id=? ORDER BY created_at DESC,job_id LIMIT ? OFFSET ?''',(sid,limit,offset)).fetchall()
            return {'items':[dict(r) for r in rows],'total':total,'limit':limit,'offset':offset,'as_of':now()}

    @staticmethod
    def _evidence_page(conn,sid,event_id,limit,offset):
        total=conn.execute('SELECT COUNT(*) FROM event_evidence WHERE session_id=? AND event_id=?',(sid,event_id)).fetchone()[0]
        rows=conn.execute('''SELECT f.frame_id,f.event_time,f.payload_json,ee.observation_id,ee.role,o.payload_json AS observation_json
            FROM event_evidence ee JOIN frames f USING(session_id,frame_id) JOIN observations o USING(session_id,observation_id)
            WHERE ee.session_id=? AND ee.event_id=? ORDER BY f.event_time,ee.observation_id LIMIT ? OFFSET ?''',
            (sid,event_id,limit,offset)).fetchall()
        items=[]
        for r in rows:
            frame=json.loads(r['payload_json'])
            items.append({'frame_id':r['frame_id'],'event_time':r['event_time'],'source_offset_seconds':frame['source_offset_seconds'],
                'description':frame.get('description'),'observation_id':r['observation_id'],
                'observation':json.loads(r['observation_json']),'role':r['role']})
        return {'items':items,'total':total,'limit':limit,'offset':offset,'as_of':now()}

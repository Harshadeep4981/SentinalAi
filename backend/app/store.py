"""SQLite unit-of-work: immutable evidence and atomic replay checkpoints."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import sqlite3
from time import perf_counter
from uuid import uuid4

from .config import Settings
from .errors import DomainError
from .perception.simulation import extract
from .schemas import IngestionRecord, TelemetrySample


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
                if versions not in ([1],[2]): raise RuntimeError('Unsupported database schema version')
            conn.executescript(SCHEMA)
            columns={row['name'] for row in conn.execute('PRAGMA table_info(sessions)')}
            if 'execution_mode' not in columns:
                conn.execute("ALTER TABLE sessions ADD COLUMN execution_mode TEXT NOT NULL DEFAULT 'deterministic' CHECK(execution_mode IN ('realtime','accelerated','deterministic'))")
            conn.execute('INSERT OR IGNORE INTO schema_versions VALUES(2)')
            conn.execute('DELETE FROM schema_versions WHERE version=1')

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
    def session_view(row):
        result=dict(row)
        result.pop('source_json'); result.pop('settings_json')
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
            return self.session_view(self.require(conn,sid))

    def get_session(self,sid):
        with self.connection() as conn: return self.session_view(self.require(conn,sid))

    def progress(self,sid):
        with self.connection() as conn:
            row=self.require(conn,sid)
            result=self.session_view(row)
            record=json.loads(row['source_json'])['records'][row['checkpoint']] if row['checkpoint']<row['total_inputs'] else None
            result['current_input_frame_id']=record['frame']['frame_id'] if record else None
            result['current_description']=record['frame'].get('description') if record else None
            result['virtual_event_time']=row['watermark']
            result['replay_speed']=row['replay_speed']
            result['execution_mode']=row['execution_mode']
            result['processing_wall_ms']=row['processing_ms']
            result['telemetry_count']=conn.execute('SELECT COUNT(*) FROM telemetry WHERE session_id=?',(sid,)).fetchone()[0]
            result['observation_count']=conn.execute('SELECT COUNT(*) FROM observations WHERE session_id=?',(sid,)).fetchone()[0]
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
                conn.execute("UPDATE sessions SET state='completed',updated_at=? WHERE session_id=?",(now(),sid))

    @staticmethod
    def receipt(conn,sid,frame_id,outcome,code):
        assert outcome in {'indexed','duplicates','rejected','failed'}
        stamp=now()
        conn.execute('INSERT INTO receipts(session_id,frame_id,received_at,outcome,code) VALUES(?,?,?,?,?)',(sid,frame_id,stamp,outcome,code))
        conn.execute(f'UPDATE sessions SET received=received+1,{outcome}={outcome}+1,updated_at=? WHERE session_id=?',(stamp,sid))

    def reject(self,sid,code,outcome='rejected'):
        with self.connection(True) as conn:
            self.require(conn,sid); self.receipt(conn,sid,None,outcome,code)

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
            self.require(conn,sid)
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
        started=perf_counter()
        frame=record.frame
        outcome='indexed'
        failure=None
        with self.connection(True) as conn:
            session=self.require(conn,sid)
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
                    conn.execute('INSERT INTO frames VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                        (sid,frame.frame_id,stamp,utc(stored.ingested_at),canonical(stored),fingerprint,stored.analysis_status,tid,sync,age,ordering,int(stamp<=cutoff)))
                    for obs in observations:
                        conn.execute('INSERT INTO observations VALUES(?,?,?,?,?,?)',(sid,obs.observation_id,frame.frame_id,obs.object_class,obs.zone_id,canonical(obs)))
                    conn.execute('UPDATE sessions SET watermark=? WHERE session_id=?',(watermark,sid))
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
                conn.execute('ROLLBACK TO input_unit'); conn.execute('RELEASE input_unit')
                failure=exc if isinstance(exc,DomainError) else DomainError(422,'invalid_observation','Observation input violates the shared contract')
                outcome='rejected'
            self.receipt(conn,sid,frame.frame_id,outcome,failure.code if failure else outcome)
            if checkpoint is not None:
                conn.execute('UPDATE sessions SET checkpoint=? WHERE session_id=?',(checkpoint+1,sid))
            conn.execute('UPDATE sessions SET processing_ms=processing_ms+? WHERE session_id=?',((perf_counter()-started)*1000,sid))
        if failure and checkpoint is None: raise failure
        return {'status':outcome,'frame_id':frame.frame_id,'error':failure.code if failure else None}

    def add_gap(self,sid,gap):
        with self.connection(True) as conn:
            self.require(conn,sid)
            conn.execute('INSERT OR IGNORE INTO gaps(session_id,start,end,reason,recorded_at) VALUES(?,?,?,?,?)',
                         (sid,utc(gap.start),utc(gap.end),gap.reason,now()))
            return {'status':'recorded','observations_invented':False}

    def flush(self,sid):
        with self.connection(True) as conn:
            self.require(conn,sid)
            conn.execute('UPDATE frames SET released=1 WHERE session_id=?',(sid,))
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
            conn.execute('BEGIN'); self.require(conn,sid)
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
            conn.execute('BEGIN'); self.require(conn,sid)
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
            conn.execute('BEGIN'); self.require(conn,sid)
            total=conn.execute(f'SELECT COUNT(*) FROM {kind} WHERE session_id=?',(sid,)).fetchone()[0]
            rows=conn.execute(f'SELECT * FROM {kind} WHERE session_id=? ORDER BY {order} LIMIT ? OFFSET ?',(sid,limit,offset)).fetchall()
            return {'items':[json.loads(row['payload_json']) if 'payload_json' in row.keys() else dict(row) for row in rows],
                    'total':total,'limit':limit,'offset':offset,'as_of':now()}

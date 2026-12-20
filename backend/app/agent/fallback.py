"""Deterministic result builders. They read only committed application records."""
import json

from ..store import canonical, now


def alert_fallback_from_connection(conn,sid,alert_id,job_id,error_code):
    row=conn.execute('''SELECT a.alert_id,a.event_id,a.policy_id,a.policy_version,a.triggered_at,a.state,a.reason,
        a.supported_duration_seconds,e.track_id,e.zone_id,e.started_at,e.last_supported_at,e.uncertainties_json,
        t.object_class,p.definition_json FROM alerts a JOIN temporal_events e USING(session_id,event_id)
        JOIN tracks t USING(session_id,track_id) JOIN policies p
          ON p.session_id=a.session_id AND p.policy_id=a.policy_id AND p.version=a.policy_version
        WHERE a.session_id=? AND a.alert_id=?''',(sid,alert_id)).fetchone()
    if not row: return {'investigation_id':job_id,'session_id':sid,'alert_id':alert_id,'status':'failed','origin':'deterministic_fallback',
        'facts':[],'uncertainties':['Alert record is unavailable in this session.'],'evidence':[],'recommendation':'Manual review required.',
        'error_code':error_code,'as_of':now()}
    evidence=conn.execute('''SELECT ee.frame_id,ee.observation_id,f.event_time FROM event_evidence ee
        JOIN frames f USING(session_id,frame_id) WHERE ee.session_id=? AND ee.event_id=?
        ORDER BY f.event_time,ee.frame_id LIMIT 10''',(sid,row['event_id'])).fetchall()
    facts=[f"Observed class: {row['object_class']}."]
    if row['zone_id']: facts.append(f"Observed zone: {row['zone_id']}.")
    facts.extend([f"Alert policy: {row['policy_id']} version {row['policy_version']}.",
        f"Supported duration: {row['supported_duration_seconds']:g} seconds."])
    uncertainties=json.loads(row['uncertainties_json'])
    return {'investigation_id':job_id,'session_id':sid,'event_id':row['event_id'],'alert_id':alert_id,
        'evidence_revision':None,'status':'fallback','origin':'deterministic_fallback','summary':row['reason'],
        'facts':facts,'interpretation':'The deterministic policy outcome is shown from committed records; no intent or identity is inferred.',
        'policy_result':row['reason'],'policy_id':row['policy_id'],'policy_version':row['policy_version'],
        'supported_duration_seconds':row['supported_duration_seconds'],'object_class':row['object_class'],'zone_id':row['zone_id'],
        'uncertainties':uncertainties,'missing_information':[],
        'evidence':[{'frame_id':e['frame_id'],'observation_id':e['observation_id'],'event_time':e['event_time'],'session_id':sid} for e in evidence],
        'recommendation':'Human review recommended; verify the source evidence and applicable site authorization.',
        'provider_id':None,'model_id':None,'error_code':error_code,'as_of':now()}


def enqueue_auto_alert(conn,sid,alert_id,event_id,settings_json):
    from uuid import uuid4
    settings=json.loads(settings_json)
    refs=conn.execute('SELECT frame_id,observation_id,role FROM event_evidence WHERE session_id=? AND event_id=? ORDER BY frame_id,observation_id,role',(sid,event_id)).fetchall()
    revision=__import__('hashlib').sha256(canonical([tuple(r) for r in refs]).encode()).hexdigest()
    idem=f'auto:{alert_id}:{revision}'
    existing=conn.execute('SELECT job_id FROM investigation_jobs WHERE session_id=? AND idempotency_key=?',(sid,idem)).fetchone()
    if existing: return existing['job_id']
    queued=conn.execute("SELECT COUNT(*) FROM investigation_jobs WHERE state IN ('queued','running')").fetchone()[0]
    jid=uuid4().hex; stamp=now(); state='queued'; error=None
    if queued>=settings['max_pending_investigations']:
        state='degraded';error='investigation_queue_full'
    conn.execute('''INSERT INTO investigation_jobs(job_id,session_id,kind,alert_id,event_id,evidence_revision,idempotency_key,state,input_json,created_at,updated_at,last_error)
        VALUES(?,?,'alert',?,?,?,?,?, ?,?,?,?)''',
        (jid,sid,alert_id,event_id,revision,idem,state,'{}',stamp,stamp,error))
    if state=='degraded':
        result=alert_fallback_from_connection(conn,sid,alert_id,jid,error)
        rid=uuid4().hex
        conn.execute('INSERT INTO agent_results VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
            (rid,sid,jid,'alert','current','deterministic_fallback',None,None,revision,canonical(result),'{}',stamp,None))
        conn.execute('UPDATE investigation_jobs SET completed_at=? WHERE job_id=?',(stamp,jid))
    return jid

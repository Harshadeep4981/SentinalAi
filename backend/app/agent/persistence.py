"""Shared durable investigation queue/revision operations."""
import hashlib
import json
from uuid import uuid4

from ..store import canonical, now


def stale_event_results(conn,sid,event_id):
    stamp=now()
    conn.execute("UPDATE agent_results SET state='stale',stale_at=? WHERE session_id=? AND state='current' AND job_id IN (SELECT job_id FROM investigation_jobs WHERE session_id=? AND event_id=?)",
        (stamp,sid,sid,event_id))
    conn.execute("UPDATE investigation_jobs SET state='stale',updated_at=? WHERE session_id=? AND event_id=? AND state IN ('completed','degraded')",
        (stamp,sid,event_id))


def validate_model_result(conn,sid,job,result):
    """Independent persistence guard for structured model claims, even if the runner validator regresses."""
    claims=result.get('validated_claims')
    if not isinstance(claims,list) or not claims or len(claims)>20 or len(claims)!=len(result.get('facts',[])):
        raise ValueError('model_result_claim_contract_invalid')
    event=conn.execute('SELECT * FROM temporal_events WHERE session_id=? AND event_id=?',(sid,job['event_id'])).fetchone() if job['event_id'] else None
    alert=conn.execute('SELECT * FROM alerts WHERE session_id=? AND alert_id=?',(sid,job['alert_id'])).fetchone() if job['alert_id'] else None
    for claim in claims:
        if not isinstance(claim,dict) or set(claim)!={'fact_type','value','evidence_ids'}: raise ValueError('model_result_claim_contract_invalid')
        refs=claim['evidence_ids']
        if not isinstance(refs,list) or not refs or len(refs)>10: raise ValueError('model_result_evidence_invalid')
        frames=[];observations=[]
        for ref in refs:
            frame=conn.execute('SELECT * FROM frames WHERE session_id=? AND frame_id=?',(sid,ref)).fetchone()
            obs=conn.execute('SELECT * FROM observations WHERE session_id=? AND observation_id=?',(sid,ref)).fetchone()
            if frame: frames.append(frame)
            if obs: observations.append(obs)
            if not frame and not obs and ref not in {job['event_id'],job['alert_id']}: raise ValueError('model_result_evidence_invalid')
        kind=claim['fact_type'];value=claim['value'];expected=None;valid=False
        if kind=='object_class':
            expected={row['object_class'] for row in observations};valid=value in expected
        elif kind=='zone':
            expected={row['zone_id'] for row in observations if row['zone_id'] is not None};valid=value in expected
        elif kind in {'started_at','last_supported_at','supported_duration_seconds'} and event:
            expected=event[{'started_at':'started_at','last_supported_at':'last_supported_at','supported_duration_seconds':'supported_duration_seconds'}[kind]]
            linked=conn.execute('''SELECT 1 FROM event_evidence ee WHERE ee.session_id=? AND ee.event_id=? AND
                (ee.observation_id IN (%s) OR ee.frame_id IN (%s)) LIMIT 1'''%(
                    ','.join('?' for _ in observations) or "''",','.join('?' for _ in frames) or "''"),
                (sid,event['event_id'],*[row['observation_id'] for row in observations],*[row['frame_id'] for row in frames])).fetchone()
            valid=bool(linked) and str(value)==str(expected)
        elif kind in {'policy_id','policy_version','alert_state'} and alert:
            expected=alert[{'policy_id':'policy_id','policy_version':'policy_version','alert_state':'state'}[kind]]
            valid=value==expected and alert['alert_id'] in refs
        elif kind=='telemetry_freshness':
            expected={row['telemetry_status'] for row in frames};valid=value in expected
        elif kind=='visit_count' and refs:
            expected=conn.execute('SELECT COUNT(*) FROM temporal_events WHERE session_id=?',(sid,)).fetchone()[0]
            valid=int(value)==expected and any(ref==job['event_id'] for ref in refs)
        if not valid: raise ValueError('model_result_claim_unsupported')
    for item in result.get('evidence',[]):
        if not isinstance(item,dict) or not item.get('frame_id'): raise ValueError('model_result_evidence_invalid')
        frame=conn.execute('SELECT 1 FROM frames WHERE session_id=? AND frame_id=?',(sid,item['frame_id'])).fetchone()
        if not frame: raise ValueError('model_result_evidence_invalid')
        if item.get('observation_id') and not conn.execute('SELECT 1 FROM observations WHERE session_id=? AND frame_id=? AND observation_id=?',(sid,item['frame_id'],item['observation_id'])).fetchone():
            raise ValueError('model_result_evidence_invalid')


def enqueue_auto_alert(conn,sid,alert_id,event_id,settings_json):
    from .fallback import alert_fallback_from_connection
    settings=json.loads(settings_json)
    refs=conn.execute('SELECT frame_id,observation_id,role FROM event_evidence WHERE session_id=? AND event_id=? ORDER BY frame_id,observation_id,role',(sid,event_id)).fetchall()
    revision=hashlib.sha256(canonical([tuple(r) for r in refs]).encode()).hexdigest()
    idem=f'auto:{alert_id}:{revision}'
    existing=conn.execute('SELECT job_id FROM investigation_jobs WHERE session_id=? AND idempotency_key=?',(sid,idem)).fetchone()
    if existing: return existing['job_id']
    queued=conn.execute("SELECT COUNT(*) FROM investigation_jobs WHERE state IN ('queued','running')").fetchone()[0]
    jid=uuid4().hex; stamp=now(); state='queued'; error=None
    if queued>=settings['max_pending_investigations']:
        state='degraded';error='investigation_queue_full'
    conn.execute('''INSERT INTO investigation_jobs(job_id,session_id,kind,alert_id,event_id,evidence_revision,idempotency_key,state,input_json,created_at,updated_at,last_error)
        VALUES(?,?,'alert',?,?,?,?,?,?,?,?,?)''',
        (jid,sid,alert_id,event_id,revision,idem,state,'{}',stamp,stamp,error))
    if state=='degraded':
        result=alert_fallback_from_connection(conn,sid,alert_id,jid,error)
        rid=uuid4().hex
        conn.execute('INSERT INTO agent_results VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
            (rid,sid,jid,'alert','current','deterministic_fallback',None,None,revision,canonical(result),'{}',stamp,None))
        conn.execute('UPDATE investigation_jobs SET completed_at=? WHERE job_id=?',(stamp,jid))
    return jid

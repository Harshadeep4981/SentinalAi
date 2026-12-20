"""Incremental temporal memory and deterministic policy evaluation."""
from datetime import datetime, time, timedelta, timezone
from hashlib import sha256
import json
from uuid import uuid4
from zoneinfo import ZoneInfo

from .store import canonical, utc


def _window_seconds(start, end, policy):
    if end <= start:
        return 0.0
    zone = ZoneInfo(policy['property_timezone'])
    first, last = start.astimezone(zone).date() - timedelta(days=1), end.astimezone(zone).date()
    wstart, wend = time.fromisoformat(policy['restricted_start']), time.fromisoformat(policy['restricted_end'])
    total, day = 0.0, first
    while day <= last:
        a = datetime.combine(day, wstart, zone)
        bday = day + timedelta(days=1) if wend <= wstart else day
        b = datetime.combine(bday, wend, zone)
        total += max(0.0,(min(end,b.astimezone(timezone.utc))-max(start,a.astimezone(timezone.utc))).total_seconds())
        day += timedelta(days=1)
    return total


def _evidence(conn,sid,eid,fid,oid,role='support'):
    conn.execute('INSERT OR IGNORE INTO event_evidence VALUES(?,?,?,?,?)',(sid,eid,fid,oid,role))
    from .agent.persistence import stale_event_results
    stale_event_results(conn,sid,eid)


def _track_evidence(conn,sid,tid,fid,oid,role='observation'):
    conn.execute('INSERT OR IGNORE INTO track_evidence VALUES(?,?,?,?,?)',(sid,tid,fid,oid,role))


def _uncertain(conn,sid,eid,reason):
    row=conn.execute('SELECT uncertainties_json FROM temporal_events WHERE session_id=? AND event_id=?',(sid,eid)).fetchone()
    values=json.loads(row[0])
    if reason not in values: values.append(reason)
    conn.execute('UPDATE temporal_events SET uncertainties_json=? WHERE session_id=? AND event_id=?',(canonical(values),sid,eid))


def _alerts_state(conn,sid,eid,state,at,reason):
    conn.execute('''UPDATE alerts SET state=?,updated_at=?,resolution_reason=CASE WHEN ?='resolved' THEN ? ELSE resolution_reason END
        WHERE session_id=? AND event_id=? AND state!='resolved' ''',(state,utc(at),state,reason,sid,eid))


def _mark_track_uncertain(conn,sid,tid,fid,obs,current,reason):
    conn.execute("UPDATE tracks SET state='uncertain' WHERE session_id=? AND track_id=?",(sid,tid))
    events=conn.execute('''SELECT event_id FROM temporal_events WHERE session_id=? AND track_id=? AND ended_at IS NULL AND state='active' ''',
                        (sid,tid)).fetchall()
    for event in events:
        conn.execute("UPDATE temporal_events SET state='uncertain' WHERE session_id=? AND event_id=?",(sid,event['event_id']))
        _uncertain(conn,sid,event['event_id'],reason)
        _evidence(conn,sid,event['event_id'],fid,obs.observation_id,'uncertain')
        _alerts_state(conn,sid,event['event_id'],'uncertain',current,reason)


def _policies(conn,sid,eid,obs,interval_start,current,duration):
    for row in conn.execute('SELECT policy_id,version,definition_json FROM policies WHERE session_id=? AND enabled=1',(sid,)).fetchall():
        policy=json.loads(row['definition_json'])
        if obs['object_class'] not in policy['object_classes'] or obs.get('zone_id') not in policy['zone_ids']:
            continue
        if policy['kind']=='loitering':
            increment=_window_seconds(interval_start,current,policy)
            state=conn.execute('SELECT supported_seconds FROM policy_event_state WHERE session_id=? AND event_id=? AND policy_id=? AND policy_version=?',
                               (sid,eid,row['policy_id'],row['version'])).fetchone()
            supported=(state[0] if state else 0.0)+increment
            conn.execute('''INSERT INTO policy_event_state VALUES(?,?,?,?,?) ON CONFLICT(session_id,event_id,policy_id,policy_version)
                DO UPDATE SET supported_seconds=excluded.supported_seconds''',(sid,eid,row['policy_id'],row['version'],supported))
            if supported+1e-9<policy['threshold_seconds']: continue
            reason=f"Supported presence in {obs['zone_id']} during {policy['restricted_start']}–{policy['restricted_end']} reached {policy['threshold_seconds']} seconds; no intent is inferred."
        elif policy['kind']=='extended_presence':
            increment=(current-interval_start).total_seconds()
            state=conn.execute('SELECT supported_seconds FROM policy_event_state WHERE session_id=? AND event_id=? AND policy_id=? AND policy_version=?',
                               (sid,eid,row['policy_id'],row['version'])).fetchone()
            supported=(state[0] if state else 0.0)+increment
            conn.execute('''INSERT INTO policy_event_state VALUES(?,?,?,?,?) ON CONFLICT(session_id,event_id,policy_id,policy_version)
                DO UPDATE SET supported_seconds=excluded.supported_seconds''',(sid,eid,row['policy_id'],row['version'],supported))
            if supported+1e-9<policy['threshold_seconds']: continue
            reason=f"Supported continuous presence in {obs['zone_id']} reached the configured {policy['threshold_seconds']}-second extended-presence threshold."
        elif policy['kind']=='restricted_presence':
            supported=duration
            reason=f"Observed {obs['object_class']} presence in configured restricted zone {obs['zone_id']}; entry time is not established."
        else: continue
        old=conn.execute('SELECT alert_id FROM alerts WHERE session_id=? AND event_id=? AND policy_id=? AND policy_version=?',
                         (sid,eid,row['policy_id'],row['version'])).fetchone()
        if old:
            conn.execute('UPDATE alerts SET updated_at=?,state=\'active\',reason=?,supported_duration_seconds=? WHERE session_id=? AND alert_id=?',
                         (utc(current),reason,supported,sid,old['alert_id']))
        else:
            alert_id=uuid4().hex
            conn.execute('INSERT INTO alerts VALUES(?,?,?,?,?,?,?,?,?,?,?,NULL)',
                (sid,alert_id,eid,row['policy_id'],row['version'],utc(current),utc(current),policy['severity'],'active',reason,supported))
            from .agent.persistence import enqueue_auto_alert
            session=conn.execute('SELECT settings_json FROM sessions WHERE session_id=?',(sid,)).fetchone()
            enqueue_auto_alert(conn,sid,alert_id,eid,session['settings_json'])


def apply_observations(conn,session,frame,observations,max_gap,confidence_cutoff):
    """Apply on-time observations as part of the caller's frame transaction."""
    sid,fid=frame.session_id,frame.frame_id
    current=frame.event_time.astimezone(timezone.utc)
    hinted_groups={}
    for item in observations:
        if item.track_id is not None and item.track_provenance=='source_hint':
            hinted_groups.setdefault(item.track_id,[]).append(item)
    ambiguous=set()
    for hinted,group in hinted_groups.items():
        signatures={(o.object_class,o.zone_id,o.zone_relation) for o in group}
        if len(signatures)>1:
            ambiguous.add(hinted)
            known=conn.execute('SELECT object_class FROM tracks WHERE session_id=? AND track_id=?',(sid,hinted)).fetchone()
            objclass=known['object_class'] if known else (group[0].object_class if len({o.object_class for o in group})==1 else 'unknown')
            conn.execute('''INSERT INTO tracks VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(session_id,track_id) DO UPDATE SET
                state='uncertain',last_seen=excluded.last_seen,latest_zone=NULL''',
                (sid,hinted,objclass,'conflicting_source_hint',utc(current),utc(current),None,'uncertain',canonical({})))
            for item in group:
                _track_evidence(conn,sid,hinted,fid,item.observation_id,'conflicting_same_frame_observations')
                _mark_track_uncertain(conn,sid,hinted,fid,item,'conflicting_same_frame_observations',current)
    for obs in observations:
        hinted=obs.track_id is not None and obs.track_provenance=='source_hint'
        if hinted and obs.track_id in ambiguous: continue
        if obs.object_class=='unknown' or (obs.confidence is not None and obs.confidence<confidence_cutoff):
            if hinted:
                if conn.execute('SELECT 1 FROM tracks WHERE session_id=? AND track_id=?',(sid,obs.track_id)).fetchone():
                    _track_evidence(conn,sid,obs.track_id,fid,obs.observation_id,'unqualified_observation')
                _mark_track_uncertain(conn,sid,obs.track_id,fid,obs,current,'observation_quality_below_policy_cutoff' if obs.object_class!='unknown' else 'object_class_unknown')
            continue
        tid=obs.track_id if hinted else 'obs_'+sha256(obs.observation_id.encode()).hexdigest()[:32]
        known=conn.execute('SELECT object_class,latest_zone FROM tracks WHERE session_id=? AND track_id=?',(sid,tid)).fetchone()
        provenance='source_hint' if hinted else 'observation_scoped_unassociated'
        if known and known['object_class']!=obs.object_class:
            tid='conflict_'+sha256((tid+obs.observation_id).encode()).hexdigest()[:32]
            known=None
            provenance='conflicting_source_hint'
        conn.execute('''INSERT INTO tracks VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(session_id,track_id) DO UPDATE SET
            last_seen=excluded.last_seen,latest_zone=COALESCE(excluded.latest_zone,tracks.latest_zone),state='active',attributes_json=excluded.attributes_json''',
            (sid,tid,obs.object_class,provenance,utc(current),utc(current),obs.zone_id,'active',
             canonical({'colour':obs.colour,'source_attributes':obs.source_attributes})))
        _track_evidence(conn,sid,tid,fid,obs.observation_id,'observation')
        if obs.zone_id is None or obs.zone_relation!='inside':
            if obs.zone_id and obs.zone_relation=='outside':
                events=conn.execute('''SELECT event_id,last_supported_at FROM temporal_events WHERE session_id=? AND track_id=? AND zone_id=?
                    AND event_type='visit' AND ended_at IS NULL AND state IN ('active','uncertain','stale')''',(sid,tid,obs.zone_id)).fetchall()
                for event in events:
                    if current>=datetime.fromisoformat(event['last_supported_at']):
                        conn.execute("UPDATE temporal_events SET ended_at=?,state='resolved' WHERE session_id=? AND event_id=?",(utc(current),sid,event['event_id']))
                        _evidence(conn,sid,event['event_id'],fid,obs.observation_id,'explicit_departure')
                        _alerts_state(conn,sid,event['event_id'],'resolved',current,'explicit_observed_departure')
                conn.execute("UPDATE tracks SET state='exited' WHERE session_id=? AND track_id=?",(sid,tid))
            else:
                _mark_track_uncertain(conn,sid,tid,fid,obs,current,'zone_relation_uncertain')
            continue
        if known and known['latest_zone'] and known['latest_zone']!=obs.zone_id:
            for event in conn.execute('''SELECT event_id FROM temporal_events WHERE session_id=? AND track_id=? AND zone_id=?
                AND event_type='visit' AND ended_at IS NULL AND state IN ('active','uncertain','stale')''',(sid,tid,known['latest_zone'])).fetchall():
                conn.execute("UPDATE temporal_events SET ended_at=?,state='resolved' WHERE session_id=? AND event_id=?",(utc(current),sid,event['event_id']))
                _evidence(conn,sid,event['event_id'],fid,obs.observation_id,'observed_zone_change')
                _alerts_state(conn,sid,event['event_id'],'resolved',current,'observed_zone_change')
        event=conn.execute('''SELECT event_id,started_at,last_supported_at,supported_duration_seconds FROM temporal_events
            WHERE session_id=? AND track_id=? AND zone_id=? AND event_type='visit' AND ended_at IS NULL
            AND state='active' ORDER BY started_at DESC LIMIT 1''',(sid,tid,obs.zone_id)).fetchone()
        if event:
            prior=datetime.fromisoformat(event['last_supported_at'])
            delta=(current-prior).total_seconds()
            if delta<0: continue
            if delta>max_gap:
                conn.execute("UPDATE temporal_events SET state='stale' WHERE session_id=? AND event_id=?",(sid,event['event_id']))
                conn.execute("UPDATE tracks SET state='stale' WHERE session_id=? AND track_id=?",(sid,tid))
                _uncertain(conn,sid,event['event_id'],'observation_gap_exceeded')
                _alerts_state(conn,sid,event['event_id'],'uncertain',current,'observation_gap_exceeded')
                event=None
        if event is None:
            eid=uuid4().hex
            conn.execute('''INSERT INTO temporal_events(session_id,event_id,track_id,event_type,zone_id,started_at,last_supported_at,
                supported_duration_seconds,state,uncertainties_json) VALUES(?,?,?,'visit',?,?,?,0,'active','[]')''',
                (sid,eid,tid,obs.zone_id,utc(current),utc(current)))
            duration,interval_start=0.0,current
        else:
            eid=event['event_id']; interval_start=datetime.fromisoformat(event['last_supported_at'])
            duration=event['supported_duration_seconds']+(current-interval_start).total_seconds()
            conn.execute("UPDATE temporal_events SET last_supported_at=?,supported_duration_seconds=?,state='active' WHERE session_id=? AND event_id=?",
                         (utc(current),duration,sid,eid))
        _evidence(conn,sid,eid,fid,obs.observation_id)
        _policies(conn,sid,eid,obs.model_dump(mode='python'),interval_start,current,duration)

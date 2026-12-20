"""Validate model-selected factual claims against session-bound tool results and committed rows."""
import math
from datetime import datetime


def _collect(tool_results):
    frames={}; observations={}; events={}; alerts={}; policies={}; statistics=[]
    def add_frame(item):
        if isinstance(item,dict) and isinstance(item.get('frame_id'),str): frames[item['frame_id']]=item
    def add_observation(item):
        if isinstance(item,dict) and isinstance(item.get('observation_id'),str): observations[item['observation_id']]=item
    for name,result in tool_results:
        if not isinstance(result,dict): continue
        if name=='get_event':
            event=result.get('event')
            if isinstance(event,dict): events[event.get('event_id')]=event
        elif name=='get_alert':
            alert=result.get('alert');event=result.get('event')
            if isinstance(alert,dict): alerts[alert.get('alert_id')]=alert
            if isinstance(event,dict): events[event.get('event_id')]=event
        elif name=='get_object_history':
            for event in result.get('events',[]):
                if isinstance(event,dict): events[event.get('event_id')]=event
        elif name=='search_events':
            for event in result.get('items',[]):
                if isinstance(event,dict): events[event.get('event_id')]=event
        elif name=='get_event_statistics': statistics.append(result)
        elif name=='get_policy':
            for policy in result.get('items',[]):
                if isinstance(policy,dict): policies[(policy.get('policy_id'),policy.get('version'))]=policy
        for item in result.get('evidence',[]) if isinstance(result.get('evidence'),list) else []:
            add_frame(item)
            if isinstance(item,dict):
                observation=item.get('observation')
                if isinstance(observation,dict):
                    observation.setdefault('frame_id',item.get('frame_id'))
                    add_observation(observation)
                    frame=frames.get(item.get('frame_id'))
                    if frame is not None:
                        frame.setdefault('observations',[]).append(observation)
        for item in result.get('items',[]) if isinstance(result.get('items'),list) else []:
            if isinstance(item,dict) and 'observations' in item:
                add_frame(item)
                for obs in item.get('observations') or []: add_observation(obs)
            elif isinstance(item,dict) and 'frame_id' in item:
                add_frame(item)
    return frames,observations,events,alerts,policies,statistics


def validate_draft(store,sid,job,draft,tool_results):
    frames,observations,events,alerts,policies,statistics=_collect(tool_results)
    for frame in frames.values():
        for obs in frame.get('observations') or []: observations[obs.get('observation_id')]=obs
    retrieved_ids=set(frames)|set(observations)|set(events)|set(alerts)|{key[0] for key in policies if key[0]}
    primary_event=None
    if job.get('event_id'):
        primary_event=store.event(sid,job['event_id'])
        events.setdefault(primary_event['event_id'],primary_event)
    if draft.target_id:
        if draft.target_id in events: primary_event=events[draft.target_id]
        elif draft.target_id not in retrieved_ids: raise ValueError('target_not_retrieved')
    if job.get('alert_id'):
        alert=store.alert(sid,job['alert_id']);alerts.setdefault(alert['alert_id'],alert)
    primary_alert=next(iter(alerts.values()),None)
    if primary_alert and not primary_event: primary_event=store.event(sid,primary_alert['event_id'])
    if not primary_event and events:
        cited_ids={ref for claim in draft.facts for ref in claim.evidence_ids}
        matched=[]
        for event_id,event in events.items():
            if event_id in cited_ids:
                matched.append(event);continue
            linked=store.event_evidence(sid,event_id,limit=200)['items']
            if any(ref in cited_ids for item in linked for ref in (item.get('frame_id'),item.get('observation_id'))):
                matched.append(event)
        if len(matched)==1: primary_event=matched[0]
    cited=set(); rendered=[];validated_claims=[]
    for claim in draft.facts:
        if not claim.evidence_ids or any(ref not in retrieved_ids for ref in claim.evidence_ids):
            raise ValueError('evidence_not_retrieved')
        accepted=False;expected=None
        event=primary_event
        kind=claim.fact_type
        if kind=='visit_count':
            if not statistics: raise ValueError('statistics_not_retrieved')
            expected=max((int(row['visit_count']) for row in statistics),default=0)
            accepted=any(ref in events for ref in claim.evidence_ids)
        elif kind in {'object_class','zone','started_at','last_supported_at','supported_duration_seconds'}:
            if event is None: raise ValueError('event_not_retrieved')
            key={'object_class':'object_class','zone':'zone_id','started_at':'started_at','last_supported_at':'last_supported_at',
                'supported_duration_seconds':'supported_duration_seconds'}[kind]
            expected=event.get(key)
            event_evidence=store.event_evidence(sid,event['event_id'],limit=200)['items']
            event_obs={e['observation_id']:e for e in event_evidence}
            allowed_frames={e['frame_id'] for e in event_evidence}
            accepted=any(ref in event_obs or ref in allowed_frames or ref==event['event_id'] for ref in claim.evidence_ids)
            if kind=='object_class' and not any(event_obs.get(ref,{}).get('observation',{}).get('object_class')==expected for ref in claim.evidence_ids):
                accepted=False
            if kind=='zone' and not any(event_obs.get(ref,{}).get('observation',{}).get('zone_id')==expected for ref in claim.evidence_ids):
                accepted=False
        elif kind in {'policy_id','policy_version','alert_state'}:
            if primary_alert is None: raise ValueError('alert_not_retrieved')
            key={'policy_id':'policy_id','policy_version':'policy_version','alert_state':'state'}[kind]
            expected=primary_alert[key]
            accepted=any(ref==primary_alert['alert_id'] or ref==primary_alert['event_id'] or ref in frames or ref in observations for ref in claim.evidence_ids)
        elif kind=='telemetry_freshness':
            matches=[item for name,result in tool_results if name=='get_telemetry' for item in result.get('items',[]) if item.get('frame_id') in claim.evidence_ids]
            if not matches: raise ValueError('telemetry_not_retrieved')
            expected=matches[0]['telemetry_status'];accepted=claim.value==expected
        if not accepted: raise ValueError('claim_not_supported_by_evidence')
        if isinstance(expected,(int,float)) and isinstance(claim.value,(int,float)):
            equal=math.isclose(float(expected),float(claim.value),rel_tol=0,abs_tol=1e-9)
        else:
            equal=str(claim.value)==str(expected)
        if not equal: raise ValueError('claim_value_mismatch')
        cited.update(claim.evidence_ids)
        validated_claims.append(claim.model_dump(mode='json'))
        if kind=='object_class': rendered.append(f"Observed class: {expected}.")
        elif kind=='zone': rendered.append(f"Observed zone: {expected}.")
        elif kind=='started_at': rendered.append(f"Event started at {expected}.")
        elif kind=='last_supported_at': rendered.append(f"Last supported observation: {expected}.")
        elif kind=='supported_duration_seconds': rendered.append(f"Supported duration: {float(expected):g} seconds.")
        elif kind=='policy_id': rendered.append(f"Policy: {expected}.")
        elif kind=='policy_version': rendered.append(f"Policy version: {expected}.")
        elif kind=='alert_state': rendered.append(f"Alert state: {expected}.")
        elif kind=='visit_count': rendered.append(f"Persisted visit count: {expected}.")
        elif kind=='telemetry_freshness': rendered.append(f"Telemetry status: {expected}.")
    if not draft.facts: raise ValueError('no_validated_facts')
    evidence=[]
    for ref in cited:
        if ref in frames:
            frame=frames[ref]
            evidence.append({'session_id':sid,'frame_id':ref,'event_time':frame.get('event_time')})
        elif ref in observations:
            obs=observations[ref]
            frame=next((f for f in frames.values() if any(x.get('observation_id')==ref for x in f.get('observations') or [])),None)
            evidence.append({'session_id':sid,'frame_id':obs.get('frame_id') or (frame or {}).get('frame_id'),'observation_id':ref,
                'event_time':(frame or {}).get('event_time')})
        elif ref in events or ref in alerts:
            event_id=ref if ref in events else alerts[ref].get('event_id')
            if event_id:
                page=store.event_evidence(sid,event_id,limit=1)
                if page['items']:
                    item=page['items'][0]
                    evidence.append({'session_id':sid,'frame_id':item['frame_id'],
                        'observation_id':item.get('observation_id'),'event_time':item.get('event_time')})
    if not evidence: raise ValueError('no_frame_evidence')
    for item in evidence:
        if not item.get('frame_id'): raise ValueError('invalid_evidence_reference')
        # Verify all rendered frame links remain in the job's authorized session.
        store.frame(sid,item['frame_id'])
    return {'facts':rendered,'validated_claims':validated_claims,'evidence':evidence,'event':primary_event,'alert':primary_alert}

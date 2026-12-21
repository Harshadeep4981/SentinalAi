"""Evidence-derived deterministic answers used for outage fallback and validated rendering."""
import re
from datetime import datetime,timedelta,time
from zoneinfo import ZoneInfo


OBJECTS=('person','truck','vehicle','car')


def _object_class(question):
    match=re.search(r'\b(person|people|truck|trucks|vehicle|vehicles|car|cars)\b',question.lower())
    if not match: return None
    return {'people':'person','trucks':'truck','vehicles':'vehicle','cars':'car'}.get(match.group(1),match.group(1))


def _evidence(store,sid,event_id,threshold_seconds=None):
    page=store.event_evidence(sid,event_id,limit=1)
    if not page['total']: return []
    count=page['total'];offsets=sorted({0,count//3,(2*count)//3,count-1})
    if threshold_seconds is not None:
        event=store.event(sid,event_id);duration=event['supported_duration_seconds']
        if duration>0: offsets=sorted(set(offsets)|{round((count-1)*min(1,max(0,threshold_seconds/duration)))})
    selected=[store.event_evidence(sid,event_id,limit=1,offset=offset)['items'][0] for offset in offsets]
    return [{'frame_id':r['frame_id'],'observation_id':r['observation_id'],'event_time':r['event_time'],
        'source_offset_seconds':r['source_offset_seconds'],'role':r['role']} for r in selected]


def _duration(seconds):
    seconds=float(seconds)
    if seconds>=60 and seconds%60==0:
        minutes=seconds/60
        return f"{minutes:g} minute{'s' if minutes!=1 else ''} ({seconds:g} seconds)"
    return f"{seconds:g} second{'s' if seconds!=1 else ''}"


def _track_context(store,sid,track):
    observation=store.latest_track_observation(sid,track['track_id'])
    return observation


def _zone_from_question(question):
    match=re.search(r'\b(?:in|at|near)\s+(?:the\s+)?([a-z][a-z0-9_-]*)(?:\s+zone)?\b',question.lower())
    return match.group(1) if match and match.group(1) not in {'this','that','a','the','your','my'} else None


def _observed_objects(store,sid,object_class=None,zone=None):
    tracks=store.tracks(sid,limit=100,object_class=object_class,zone=zone)
    frames=store.frames(sid,object_class=object_class,zone=zone,limit=500)
    counts={}
    for frame in frames['items']:
        for observation in frame.get('observations',[]):
            if (object_class is None or observation.get('object_class')==object_class) and (zone is None or observation.get('zone_id')==zone):
                key=observation.get('object_class','unknown');counts[key]=counts.get(key,0)+1
    classes=sorted({row['object_class'] for row in tracks['items']})
    evidence=[{'frame_id':frame['frame_id'],'event_time':frame['event_time'],
        'observation_ids':[item['observation_id'] for item in frame.get('observations',[])
            if (object_class is None or item.get('object_class')==object_class) and (zone is None or item.get('zone_id')==zone)]}
        for frame in frames['items'] if any((object_class is None or item.get('object_class')==object_class)
            and (zone is None or item.get('zone_id')==zone) for item in frame.get('observations',[]))]
    return tracks,frames,counts,classes,evidence


def session_summary(store,sid):
    totals=store.session_summary_counts(sid)
    total=store.events(sid,limit=1)
    page=store.events(sid,limit=1,offset=max(0,total['total']-1)) if total['total'] else total
    latest=page['items'][0] if page['items'] else None
    visits='visit' if totals['visit_count']==1 else 'visits';alerts='alert' if totals['alert_count']==1 else 'alerts'
    message=(f"Processed {totals['frame_count']} simulated source frames and persisted {totals['visit_count']} supported {visits} and "
        f"{totals['alert_count']} deterministic policy {alerts} as of {totals['as_of']}")
    if latest:
        message+=f"; latest visit is {latest['object_class']} at {latest['zone_id'] or 'an unknown zone'}, last supported at {latest['last_supported_at']}"
    if totals['state']!='completed': message+=f"; processing state is {totals['state']} and this summary may be incomplete"
    message+='.'
    evidence=_evidence(store,sid,latest['event_id']) if latest else []
    return {'answer_type':'session_summary','answer':message,'facts':[f"{totals['frame_count']} simulated frames indexed",
        f"{totals['visit_count']} persisted visits",f"{totals['alert_count']} deterministic alerts"],
        'evidence':evidence,'uncertainties':[] if totals['state']=='completed' else ['session_processing_incomplete'],
        'missing_information':[],'recommendation':'Human review remains required for security escalation.',
        'as_of':totals['as_of'],'source_mode':totals['source_mode'],'context_update':{'last_event_id':latest['event_id'] if latest else None,
        'last_track_id':latest['track_id'] if latest else None,'object_class':latest['object_class'] if latest else None}}


def daily_session_summary(store,sid):
    """Scope 'today' to the latest committed source-frame date in the session property timezone."""
    totals=store.session_summary_counts(sid);all_frames=store.frames(sid,limit=1)
    if not all_frames['total']:
        return {'answer_type':'session_summary','answer':'No source frames are indexed in this session, so no activity summary is available. This does not establish that no activity occurred.','facts':[],
            'evidence':[],'uncertainties':['session_has_no_indexed_frames'],'missing_information':['Indexed source frames.'],
            'recommendation':'None.','as_of':totals['as_of'],'scope':{'session_id':sid,'status':'empty'}}
    latest=store.frames(sid,limit=1,offset=all_frames['total']-1)['items'][0]
    zone=ZoneInfo(totals['property_timezone']);local_date=datetime.fromisoformat(latest['event_time']).astimezone(zone).date()
    start=datetime.combine(local_date,time.min,zone);end=datetime.combine(local_date+timedelta(days=1),time.min,zone)
    frames=store.frames(sid,start=start,end=end,limit=1)
    events=store.events(sid,limit=1,start=start,end=end)
    alerts=store.alerts(sid,limit=1,start=start,end=end)
    latest_event=store.events(sid,limit=1,offset=events['total']-1,start=start,end=end)['items'][0] if events['total'] else None
    date_label=local_date.isoformat()
    message=(f"For {date_label} ({totals['property_timezone']}), this session indexed {frames['total']} source frames, "
        f"recorded {events['total']} supported visits and {alerts['total']} deterministic alerts")
    evidence=[]
    if latest_event:
        message+=f"; the latest visit was {latest_event['object_class']} at {latest_event['zone_id'] or 'an unknown zone'}, last supported at {latest_event['last_supported_at']}"
        evidence=_evidence(store,sid,latest_event['event_id'])
    message+='.'
    return {'answer_type':'session_summary','answer':message,'facts':[f"{frames['total']} source frames on {date_label}",
        f"{events['total']} supported visits",f"{alerts['total']} deterministic alerts"],
        'evidence':evidence,'uncertainties':[] if totals['state']=='completed' else ['session_processing_incomplete'],
        'missing_information':[],'recommendation':'Human review remains required for security escalation.',
        'as_of':totals['as_of'],'scope':{'session_id':sid,'property_local_date':date_label,'property_timezone':totals['property_timezone'],
            'date_basis':'latest_committed_source_frame'},'source_mode':totals['source_mode']}


def answer_question(store,sid,question,context=None,selection=None):
    context=context or {}; lower=question.lower().strip(); object_class=_object_class(lower)
    if any(word in lower for word in ('summar','what happened','overview','recap')):
        return daily_session_summary(store,sid) if 'today' in lower else session_summary(store,sid)
    if any(word in lower for word in ('unauthorized','trespass','entry established')) or (re.search(r'\bdid\b.*\benter\b',lower) is not None):
        return {'answer_type':'departure_status','answer':'Current records support observed presence only. They do not establish a boundary crossing, authorization status, or unauthorized entry.',
            'facts':['No observed restricted-boundary crossing is recorded by this application.'],'evidence':[],
            'uncertainties':['restricted_zone_crossing_not_implemented'],'missing_information':['A configured boundary and supported crossing observations.'],
            'recommendation':'Review source frames and site authorization records before drawing an entry conclusion.',
            'as_of':store.session_summary_counts(sid)['as_of'],'context_update':context}
    if any(phrase in lower for phrase in ('which zone','what zone','where was it','where was the person','where was the object')) and context.get('last_event_id'):
        event=store.event(sid,context['last_event_id']);zone=event.get('zone_id')
        evidence=_evidence(store,sid,event['event_id'])
        return {'answer_type':'last_observation','answer':f"The referenced {event['object_class']} visit was in {zone or 'an unknown zone'}; it was last supported at {event['last_supported_at']} UTC.",
            'facts':[f"zone={zone or 'unknown'}",f"last_supported_at={event['last_supported_at']}"],
            'evidence':evidence,'uncertainties':event['uncertainties'],'missing_information':[] if zone else ['Observed zone is unknown.'],
            'recommendation':'This is a session-scoped observation, not a boundary-crossing or authorization finding.',
            'as_of':store.session_summary_counts(sid)['as_of'],'context_update':context}
    if any(phrase in lower for phrase in ('what evidence supports','which evidence supports','show supporting evidence')):
        event_id=context.get('last_event_id');alert_id=context.get('last_alert_id')
        if alert_id:
            alert=store.alert(sid,alert_id);event_id=alert['event_id']
        if event_id:
            event=store.event(sid,event_id);evidence=_evidence(store,sid,event_id)
            return {'answer_type':'evidence_list','answer':f"The referenced record is supported by {len(evidence)} stored frame-observation references for a {event['object_class']} visit in {event['zone_id'] or 'an unknown zone'}. These references support recorded observations; they do not prove property entry or identity.",
                'facts':[f"event_id={event_id}",f"supported_duration_seconds={event['supported_duration_seconds']:g}"],
                'evidence':evidence,'uncertainties':event['uncertainties'],'missing_information':[],
                'recommendation':'Review the linked frames and the temporal record together.','as_of':store.session_summary_counts(sid)['as_of'],'context_update':context}
        return {'answer_type':'clarification','answer':'No prior event or alert is selected in this conversation. Ask about a specific recorded observation or alert.',
            'facts':[],'evidence':[],'uncertainties':['no_contextual_event'],'missing_information':['A referenced session event or alert.'],
            'recommendation':'Clarify the event to inspect.','as_of':store.session_summary_counts(sid)['as_of'],'context_update':context}
    if any(phrase in lower for phrase in ('same track','same temporary track','observed more than once','repeated observation')):
        tracks=store.tracks(sid,limit=100,object_class=object_class)['items']
        if not tracks:
            return {'answer_type':'no_matching_evidence','answer':'No session-scoped track is recorded for that object class. This does not prove an object was absent.',
                'facts':[],'evidence':[],'uncertainties':[],'missing_information':[],'recommendation':'None.',
                'as_of':store.session_summary_counts(sid)['as_of'],'context_update':context}
        if len(tracks)>1 and not context.get('last_track_id'):
            return {'answer_type':'track_history','answer':f"The session contains {len(tracks)} distinct session-scoped tracks. Their associations are based on source track identifiers; I cannot claim they represent the same physical person.",
                'facts':[f"distinct_tracks={len(tracks)}"],
                'evidence':[{'track_id':row['track_id'],'first_seen':row['first_seen'],'last_seen':row['last_seen'],'evidence_total':row['evidence_total']} for row in tracks],
                'uncertainties':['tracks_are_session_scoped'],'missing_information':[],
                'recommendation':'Treat track IDs as temporary session identifiers.','as_of':store.session_summary_counts(sid)['as_of'],'context_update':context}
        selected=next((row for row in tracks if row['track_id']==context.get('last_track_id')),tracks[0])
        track=store.track(sid,selected['track_id']);count=track['evidence_total']
        evidence=store.track_evidence(sid,selected['track_id'],limit=20)['items']
        return {'answer_type':'track_history','answer':f"Session-scoped track {selected['track_id']} has {count} linked observation records across {len(track['events'])} temporal visits. This association does not establish physical identity.",
            'facts':[f"track_id={selected['track_id']}",f"observation_records={count}",f"temporal_visits={len(track['events'])}"],
            'evidence':[{'frame_id':row['frame_id'],'observation_id':row['observation_id'],'event_time':row['event_time']} for row in evidence],
            'uncertainties':['track_is_session_scoped'],'missing_information':[],
            'recommendation':'Do not infer physical identity from the temporary track identifier.','as_of':store.session_summary_counts(sid)['as_of'],
            'context_update':{'last_track_id':selected['track_id'],'object_class':selected['object_class']}}
    zone=_zone_from_question(lower)
    wants_events=any(word in lower for word in ('event','visit','history'))
    wants_observations=any(word in lower for word in ('observation','observed','detected','class','object'))
    if wants_events and (object_class or zone):
        found=store.events(sid,limit=100,object_class=object_class,zone=zone)
        if not found['items']:
            return {'answer_type':'no_matching_evidence','answer':'No matching temporal events are recorded for this session and filter.',
                'facts':[],'evidence':[],'uncertainties':[],'missing_information':[], 'recommendation':'None.',
                'as_of':found['as_of'],'context_update':context}
        items=found['items'];summary='; '.join(f"{item['object_class']} in {item['zone_id'] or 'an unknown zone'}: {_duration(item['supported_duration_seconds'])} supported, {item['started_at']} to {item['last_supported_at']} UTC" for item in items[:10])
        return {'answer_type':'event_list','answer':f"Found {found['total']} temporal events in this session: {summary}.",
            'facts':[f"temporal_events={found['total']}"],'evidence':[ref for item in items[:10] for ref in _evidence(store,sid,item['event_id'])[:3]],
            'uncertainties':[uncertainty for item in items[:10] for uncertainty in item['uncertainties']],
            'missing_information':[],'recommendation':'Event records describe supported observations and do not establish intent or authorization.',
            'as_of':found['as_of'],'context_update':{'last_event_id':items[-1]['event_id'],'last_track_id':items[-1]['track_id'],'object_class':items[-1]['object_class']}}
    if wants_observations and (object_class or zone or 'object' in lower or 'class' in lower) and not any(phrase in lower for phrase in ('first observed','first seen','when was the first')):
        tracks,frames,counts,classes,evidence=_observed_objects(store,sid,object_class,zone)
        if not tracks['total'] and not frames['total']:
            target=f" for {object_class}" if object_class else ''
            if zone: target+=f" in zone {zone}"
            return {'answer_type':'no_matching_evidence','answer':f"No matching object tracks or analyzed frame observations are recorded{target}. This does not prove the object was absent.",
                'facts':[],'evidence':[],'uncertainties':[],'missing_information':[],'recommendation':'None.',
                'as_of':frames['as_of'],'context_update':context}
        class_counts=', '.join(f"{name}: {count} observation records" for name,count in sorted(counts.items())) or 'observation counts unavailable'
        class_text=', '.join(classes) if classes else 'unknown class'
        target=f" in zone {zone}" if zone else ''
        return {'answer_type':'object_observations','answer':f"This session contains {tracks['total']} distinct session-scoped object tracks and {frames['total']} indexed frames with matching observations{target}. Observed classes: {class_text}. {class_counts}.",
            'facts':[f"distinct_tracks={tracks['total']}",f"frames_with_matching_observations={frames['total']}",*[f"{name}_observation_records={count}" for name,count in sorted(counts.items())],
                *([f"track_id={row['track_id']}" for row in tracks['items'][:10]])],
            'evidence':evidence[:20],'uncertainties':['track_ids_are_session_scoped'],'missing_information':[],
            'recommendation':'Object tracks are temporary session associations, not confirmed physical identities.',
            'as_of':frames['as_of'],'context_update':{'last_track_id':tracks['items'][-1]['track_id'] if len(tracks['items'])==1 else None,
                'object_class':object_class or (classes[0] if len(classes)==1 else None)}}
    stats_words=('how many','count','number of','visits')
    if object_class and any(word in lower for word in stats_words):
        stats=store.event_statistics(sid,object_class)
        if not stats['visit_count']:
            return {'answer_type':'no_matching_evidence','answer':f"No {object_class} visits are recorded in this session. This does not establish universal absence.",
                'facts':[],'evidence':[],'uncertainties':[],'missing_information':[],'recommendation':'None.',
                'as_of':stats['as_of'],'context_update':{'object_class':object_class}}
        return {'answer_type':'visit_count','answer':f"{stats['visit_count']} distinct {object_class} visits are recorded, based on temporal event records rather than frame counts.",
            'facts':[f"{stats['visit_count']} visits",f"{stats['supported_duration_seconds']:g} seconds of supported visit duration"],
            'evidence':[],'uncertainties':[],'missing_information':[],'recommendation':'Human review is required for security interpretation.',
            'as_of':stats['as_of'],'context_update':{'object_class':object_class}}
    if any(word in lower for word in ('why','policy','alert','incident')):
        alerts=store.alerts(sid,limit=1)
        if not alerts['items']:
            return {'answer_type':'no_matching_evidence','answer':'No deterministic policy alert is recorded in this session.',
                'facts':[],'evidence':[],'uncertainties':[],'missing_information':[],'recommendation':'None.',
                'as_of':alerts['as_of'],'context_update':context}
        alert=alerts['items'][0];event=store.event(sid,alert['event_id']);evidence=_evidence(store,sid,event['event_id'],alert['policy'].get('threshold_seconds'))
        return {'answer_type':'alert_explanation','answer':f"{alert['reason']} Policy {alert['policy_id']} version {alert['policy_version']} evaluated {alert['object_class']} presence in {alert['zone_id'] or 'an unknown zone'} for {_duration(alert['supported_duration_seconds'])} of supported presence. This does not infer intent.",
            'facts':[alert['reason'],f"Policy {alert['policy_id']} v{alert['policy_version']}",f"supported_duration_seconds={alert['supported_duration_seconds']:g}"],
            'evidence':evidence,'uncertainties':event['uncertainties'],'missing_information':[],'recommendation':'Human review recommended.',
            'as_of':alert['updated_at'],'context_update':{'last_alert_id':alert['alert_id'],'last_event_id':event['event_id'],
                'last_track_id':event['track_id'],'object_class':event['object_class']}}
    if any(word in lower for word in ('leave','left','exit','depart')):
        track_id=(selection or {}).get('target_id') or context.get('last_track_id')
        if not track_id and object_class:
            tracks=store.tracks_for_class(sid,object_class,limit=10)['items']
            if len(tracks)==1: track_id=tracks[0]['track_id']
            elif len(tracks)>1:
                latest=max(item['last_seen'] for item in tracks)
                candidates=[item for item in tracks if item['last_seen']==latest]
                if len(candidates)==1: track_id=candidates[0]['track_id']
        if not track_id:
            return {'answer_type':'clarification','answer':'Which observed track or visit do you mean? I cannot identify a single matching track from this conversation.',
                'facts':[],'evidence':[],'uncertainties':['ambiguous_track_reference'],'missing_information':['A specific track or visit reference.'],
                'recommendation':'Ask the user to clarify.', 'as_of':store.session_summary_counts(sid)['as_of'],'context_update':context}
        events=store.events_for_track(sid,track_id,limit=10)['items']
        if not events:
            return {'answer_type':'no_matching_evidence','answer':'No visit record is available for that session-scoped track.',
                'facts':[],'evidence':[],'uncertainties':[],'missing_information':[],'recommendation':'None.',
                'as_of':store.session_summary_counts(sid)['as_of'],'context_update':context}
        event=events[0];evidence=_evidence(store,sid,event['event_id'])
        if event['ended_at']:
            answer=f"An observed departure was recorded at {event['ended_at']}. This is the observation time, not an inferred boundary-crossing time."
        else:
            answer=f"No exit is established. The last supported observation was at {event['last_supported_at']}; the visit remains {event['state']}."
        return {'answer_type':'departure_status','answer':answer,'facts':[f"last_supported_at={event['last_supported_at']}"]+
            ([f"observed_end_at={event['ended_at']}"] if event['ended_at'] else []),'evidence':evidence,
            'uncertainties':event['uncertainties'],'missing_information':[] if event['ended_at'] else ['An explicit supported departure observation.'],
            'recommendation':'Do not infer an exit from missing frames.','as_of':store.session_summary_counts(sid)['as_of'],
            'context_update':{'last_event_id':event['event_id'],'last_track_id':track_id,'object_class':event['object_class']}}
    if object_class and any(word in lower for word in ('where','last seen','location')):
        tracks=store.tracks_for_class(sid,object_class,limit=10)['items']
        if not tracks:
            return {'answer_type':'no_matching_evidence','answer':f"No {object_class} track is recorded in this session; this does not prove the object never appeared.",
                'facts':[],'evidence':[],'uncertainties':[],'missing_information':[],'recommendation':'None.',
                'as_of':store.session_summary_counts(sid)['as_of'],'context_update':{'object_class':object_class}}
        latest=max(x['last_seen'] for x in tracks); matches=[x for x in tracks if x['last_seen']==latest]
        if len(matches)!=1:
            return {'answer_type':'clarification','answer':f"There are {len(matches)} {object_class} tracks with the same latest observation time. Which track do you mean?",
                'facts':[],'evidence':[],'uncertainties':['ambiguous_track_reference'],'missing_information':['A specific track reference.'],
                'recommendation':'Ask the user to clarify.','as_of':store.session_summary_counts(sid)['as_of'],'context_update':context}
        track=matches[0];last=_track_context(store,sid,track)
        zone=last['observation'].get('zone_id')
        where=zone or 'an unknown zone'
        answer=f"The latest {object_class} observation in this session is track {track['track_id']} at {where}, at {last['event_time']}."
        return {'answer_type':'last_observation','answer':answer,'facts':[f"object_class={object_class}",f"event_time={last['event_time']}",f"zone={where}"],
            'evidence':[{'frame_id':last['frame_id'],'observation_id':last['observation_id'],'event_time':last['event_time']}],
            'uncertainties':[] if zone else ['zone_unknown'],'missing_information':[] if zone else ['Observed zone is unknown.'],
            'recommendation':'This is a session-scoped simulated observation, not physical identity or GPS position.',
            'as_of':store.session_summary_counts(sid)['as_of'],'context_update':{'last_track_id':track['track_id'],
                'last_event_id':(store.events_for_track(sid,track['track_id'],limit=1)['items'] or [{}])[0].get('event_id'),'object_class':object_class}}
    if object_class and any(phrase in lower for phrase in ('first observed','first seen','when was the first')):
        tracks=store.tracks_for_class(sid,object_class,limit=20)['items']
        target=(selection or {}).get('target_id') or context.get('last_track_id')
        if target: tracks=[item for item in tracks if item['track_id']==target]
        if len(tracks)!=1:
            return {'answer_type':'clarification' if tracks else 'no_matching_evidence',
                'answer':f"{'There are multiple' if tracks else 'No'} session-scoped {object_class} tracks to identify a unique first observation.",
                'facts':[],'evidence':[],'uncertainties':['ambiguous_track_reference'] if tracks else [],
                'missing_information':['A specific track reference.'] if tracks else [],'recommendation':'Clarify which track.' if tracks else 'None.',
                'as_of':store.session_summary_counts(sid)['as_of'],'context_update':context}
        track=tracks[0];first=store.track_evidence(sid,track['track_id'],limit=1)['items']
        if not first:
            return {'answer_type':'no_matching_evidence','answer':'No linked frame evidence is recorded for that track.','facts':[],
                'evidence':[],'uncertainties':[],'missing_information':['A linked source observation.'],'recommendation':'None.',
                'as_of':store.session_summary_counts(sid)['as_of'],'context_update':context}
        item=first[0]
        return {'answer_type':'first_observation','answer':f"The first linked {object_class} observation for session-scoped track {track['track_id']} was at {item['event_time']} UTC in frame {item['frame_id']}.",
            'facts':[f"first_seen={item['event_time']}",f"track_id={track['track_id']}"],
            'evidence':[{'frame_id':item['frame_id'],'observation_id':item['observation_id'],'event_time':item['event_time']}],
            'uncertainties':['track_is_session_scoped'],'missing_information':[],
            'recommendation':'This temporary track does not establish a physical identity.','as_of':store.session_summary_counts(sid)['as_of'],
            'context_update':{'last_track_id':track['track_id'],'object_class':object_class,'last_event_id':context.get('last_event_id')}}
    if object_class and any(word in lower for word in ('how long','duration','long was')):
        page=store.events(sid,limit=200,object_class=object_class)
        zone_match=re.search(r'\b(?:at|near|in)\s+(?:the\s+)?([a-z][a-z0-9_-]*)',lower)
        events=[e for e in page['items'] if not zone_match or e['zone_id']==zone_match.group(1)]
        if len(events)==1:
            event=events[0];policy=next((item for item in store.policies(sid)['items']
                if event['zone_id'] in (item.get('zone_ids') or [item.get('zone_id')]) and object_class in item.get('object_classes',[])),None)
            evidence=_evidence(store,sid,event['event_id'],policy.get('threshold_seconds') if policy else None)
            return {'answer_type':'supported_duration','answer':f"The event has {_duration(event['supported_duration_seconds'])} of supported presence through {event['last_supported_at']} UTC; unsupported gaps are not counted.",
                'facts':[f"supported_duration_seconds={event['supported_duration_seconds']:g}",f"last_supported_at={event['last_supported_at']}"],
                'evidence':evidence,'uncertainties':event['uncertainties'],'missing_information':[],
                'recommendation':'Duration reflects only committed supported intervals.','as_of':store.session_summary_counts(sid)['as_of'],
                'context_update':{'last_event_id':event['event_id'],'last_track_id':event['track_id'],'object_class':object_class}}
        if len(events)>1:
            return {'answer_type':'clarification','answer':f"There are {len(events)} matching {object_class} visits. Which visit should I inspect?",
                'facts':[],'evidence':[],'uncertainties':['ambiguous_visit_reference'],'missing_information':['A specific visit reference.'],
                'recommendation':'Ask the user to clarify.','as_of':store.session_summary_counts(sid)['as_of'],'context_update':context}
    stats=store.session_summary_counts(sid)
    return {'answer_type':'clarification','answer':'I could not map that question to a supported read-only query. Please specify an object class, event, alert, zone, or time range.',
        'facts':[],'evidence':[],'uncertainties':['unsupported_or_ambiguous_query'],'missing_information':[],
        'recommendation':'Clarify the requested evidence.','as_of':stats['as_of'],'context_update':context}

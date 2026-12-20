"""Evidence-derived deterministic answers used for outage fallback and validated rendering."""
import re
from datetime import datetime,timedelta,time
from zoneinfo import ZoneInfo


OBJECTS=('person','truck','vehicle','car')


def _object_class(question):
    match=re.search(r'\b(person|people|truck|trucks|vehicle|vehicles|car|cars)\b',question.lower())
    if not match: return None
    return {'people':'person','trucks':'truck','vehicles':'vehicle','cars':'car'}.get(match.group(1),match.group(1))


def _evidence(store,sid,event_id):
    page=store.event_evidence(sid,event_id,limit=10)
    return [{'frame_id':r['frame_id'],'observation_id':r['observation_id'],'event_time':r['event_time'],'source_offset_seconds':r['source_offset_seconds']}
        for r in page['items']]


def _track_context(store,sid,track):
    observation=store.latest_track_observation(sid,track['track_id'])
    return observation


def session_summary(store,sid):
    totals=store.session_summary_counts(sid)
    total=store.events(sid,limit=1)
    page=store.events(sid,limit=1,offset=max(0,total['total']-1)) if total['total'] else total
    latest=page['items'][0] if page['items'] else None
    message=(f"Processed {totals['frame_count']} simulated source frames and persisted {totals['visit_count']} supported visits and "
        f"{totals['alert_count']} deterministic policy alerts as of {totals['as_of']}")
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
        alert=alerts['items'][0];event=store.event(sid,alert['event_id']);evidence=_evidence(store,sid,event['event_id'])
        return {'answer_type':'alert_explanation','answer':f"{alert['reason']} Policy {alert['policy_id']} version {alert['policy_version']} evaluated {alert['object_class']} presence in {alert['zone_id'] or 'an unknown zone'} for {alert['supported_duration_seconds']:g} supported seconds. This does not infer intent.",
            'facts':[alert['reason'],f"Policy {alert['policy_id']} v{alert['policy_version']}",f"{alert['supported_duration_seconds']:g} supported seconds"],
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
    if object_class and any(word in lower for word in ('how long','duration','long was')):
        page=store.events(sid,limit=200,object_class=object_class)
        zone_match=re.search(r'\b(?:at|near|in)\s+(?:the\s+)?([a-z][a-z0-9_-]*)',lower)
        events=[e for e in page['items'] if not zone_match or e['zone_id']==zone_match.group(1)]
        if len(events)==1:
            event=events[0];evidence=_evidence(store,sid,event['event_id'])
            return {'answer_type':'supported_duration','answer':f"The event has {event['supported_duration_seconds']:g} seconds of supported presence through {event['last_supported_at']}; unsupported gaps are not counted.",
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

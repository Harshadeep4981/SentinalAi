"""Session-scoped local simulation and retrieval routes."""
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request
from pydantic import AwareDatetime

from .errors import DomainError
from .ingestion.scenarios import list_scenarios, load_scenario
from backend.local_lab import scenario_lab_catalog
from .schemas import GapInput, IngestionBatch, IngestionRecord, QuestionRequest, SessionCreate, TelemetrySample

router=APIRouter()
Limit=Annotated[int,Query(ge=1,le=200)]
Offset=Annotated[int,Query(ge=0,le=1000000)]


@router.get('/scenarios')
def scenarios(): return {'items':list_scenarios()}


@router.get('/evaluation/scenarios')
def evaluation_scenarios(request:Request):
    return scenario_lab_catalog(request.app.state.settings.environment)


@router.get('/sessions/{session_id}/current-frame')
def current_frame(session_id:str,request:Request):
    progress=request.app.state.replay.progress(session_id)
    if not progress['current_input_frame_id']:
        return {'frame':None,'state':progress['state']}
    source=request.app.state.store.source(session_id)
    index=progress['checkpoint']
    raw=source['records'][index]
    from .ingestion.scenarios import bind_record
    frame=bind_record(raw,session_id).frame
    return {'frame':frame.model_dump(mode='json'),'observations':raw.get('observations') or [],
            'virtual_event_time':progress['virtual_event_time'],'state':progress['state']}


@router.post('/sessions',status_code=201)
def create(body:SessionCreate,request:Request):
    created=request.app.state.store.create(load_scenario(body.scenario_id),body.replay_speed,body.execution_mode)
    if request.app.state.settings.environment=='production' and request.app.state.settings.public_demo_mode:
        request.app.state.session_owners.bind(created['session_id'],request.state.session_owner)
    return created


@router.get('/sessions')
def sessions(request:Request,limit:Limit=100,offset:Offset=0):
    if request.app.state.settings.environment=='production' and request.app.state.settings.public_demo_mode:
        owner=request.state.session_owner
        records=request.app.state.store.sessions(limit=request.app.state.settings.max_sessions,offset=0)
        visible=[row for row in records['items'] if row['session_id'] in request.app.state.session_owners.session_ids(owner)]
        return {'items':visible[offset:offset+limit],'total':len(visible),'limit':limit,'offset':offset,'as_of':records['as_of']}
    return request.app.state.store.sessions(limit,offset)


@router.get('/sessions/{session_id}')
def session(session_id:str,request:Request): return request.app.state.store.get_session(session_id)


@router.get('/sessions/{session_id}/progress')
def progress(session_id:str,request:Request): return request.app.state.replay.progress(session_id)


@router.post('/sessions/{session_id}/replay')
def replay(session_id:str,request:Request): return request.app.state.replay.start(session_id)


@router.post('/sessions/{session_id}/pause')
def pause(session_id:str,request:Request): return request.app.state.replay.pause(session_id)


@router.post('/sessions/{session_id}/resume')
def resume(session_id:str,request:Request): return request.app.state.replay.start(session_id,resume=True)


@router.get('/sessions/{session_id}/frames')
def frames(session_id:str,request:Request,limit:Limit=50,offset:Offset=0,
           start:AwareDatetime|None=None,end:AwareDatetime|None=None,
           object_class:Literal['person','car','truck','vehicle','unknown']|None=None,
           zone:Annotated[str|None,Query(pattern=r'^[A-Za-z0-9._-]{1,96}$')]=None):
    if start and end and start>=end: raise DomainError(422,'invalid_range','Start must precede exclusive end')
    return request.app.state.store.frames(session_id,start=start,end=end,object_class=object_class,zone=zone,limit=limit,offset=offset)


@router.get('/sessions/{session_id}/frames/{frame_id}')
def frame(session_id:str,frame_id:str,request:Request): return request.app.state.store.frame(session_id,frame_id)


@router.post('/sessions/{session_id}/frames')
def ingest(session_id:str,body:IngestionRecord,request:Request):
    return request.app.state.store.ingest(session_id,body)


@router.post('/sessions/{session_id}/ingest')
def batch(session_id:str,body:IngestionBatch,request:Request):
    if len(body.records)>request.app.state.settings.max_frames_per_batch:
        raise DomainError(413,'batch_too_large','Frame batch exceeds configured limit')
    items=[]
    for record in body.records:
        try: items.append(request.app.state.store.ingest(session_id,record))
        except DomainError as exc:
            if exc.status==404: raise
            items.append({'status':'rejected','frame_id':record.frame.frame_id,'error':exc.code})
    return {'items':items,'atomicity':'per record; each receipt states the committed outcome'}


@router.post('/sessions/{session_id}/telemetry')
def ingest_telemetry(session_id:str,body:TelemetrySample,request:Request):
    return request.app.state.store.add_telemetry(session_id,body)


@router.post('/sessions/{session_id}/gaps')
def gap(session_id:str,body:GapInput,request:Request): return request.app.state.store.add_gap(session_id,body)


@router.post('/sessions/{session_id}/flush')
def flush(session_id:str,request:Request): return request.app.state.store.flush(session_id)


@router.get('/sessions/{session_id}/telemetry')
def telemetry(session_id:str,request:Request,limit:Limit=100,offset:Offset=0):
    return request.app.state.store.records(session_id,'telemetry',limit,offset)


@router.get('/sessions/{session_id}/observations')
def observations(session_id:str,request:Request,limit:Limit=100,offset:Offset=0):
    return request.app.state.store.records(session_id,'observations',limit,offset)


@router.get('/sessions/{session_id}/gaps')
def gaps(session_id:str,request:Request,limit:Limit=100,offset:Offset=0):
    return request.app.state.store.records(session_id,'gaps',limit,offset)


@router.get('/sessions/{session_id}/receipts')
def receipts(session_id:str,request:Request,limit:Limit=100,offset:Offset=0):
    return request.app.state.store.records(session_id,'receipts',limit,offset)


@router.get('/sessions/{session_id}/tracks')
def tracks(session_id:str,request:Request,limit:Limit=100,offset:Offset=0,
           object_class:Literal['person','car','truck','vehicle','unknown']|None=None,
           zone:Annotated[str|None,Query(pattern=r'^[A-Za-z0-9._-]{1,96}$')]=None):
    return request.app.state.store.tracks(session_id,limit,offset,object_class,zone)


@router.get('/sessions/{session_id}/tracks/{track_id}')
def track(session_id:str,track_id:str,request:Request): return request.app.state.store.track(session_id,track_id)


@router.get('/sessions/{session_id}/tracks/{track_id}/evidence')
def track_evidence(session_id:str,track_id:str,request:Request,limit:Limit=100,offset:Offset=0):
    return request.app.state.store.track_evidence(session_id,track_id,limit,offset)


@router.get('/sessions/{session_id}/events')
def events(session_id:str,request:Request,limit:Limit=100,offset:Offset=0,start:AwareDatetime|None=None,end:AwareDatetime|None=None,
           object_class:Literal['person','car','truck','vehicle','unknown']|None=None,
           zone:Annotated[str|None,Query(pattern=r'^[A-Za-z0-9._-]{1,96}$')]=None,
           event_type:Literal['visit','zone_entry','loitering','possible_safety_event']|None=None):
    if start and end and start>=end: raise DomainError(422,'invalid_range','Start must precede exclusive end')
    return request.app.state.store.events(session_id,limit,offset,start,end,object_class,zone,event_type)


@router.get('/sessions/{session_id}/events/{event_id}')
def event(session_id:str,event_id:str,request:Request): return request.app.state.store.event(session_id,event_id)


@router.get('/sessions/{session_id}/events/{event_id}/evidence')
def event_evidence(session_id:str,event_id:str,request:Request,limit:Limit=100,offset:Offset=0):
    return request.app.state.store.event_evidence(session_id,event_id,limit,offset)


@router.get('/sessions/{session_id}/policies')
def policies(session_id:str,request:Request): return request.app.state.store.policies(session_id)


@router.get('/sessions/{session_id}/alerts')
def alerts(session_id:str,request:Request,limit:Limit=100,offset:Offset=0,
           state:Literal['active','uncertain','stale','resolved']|None=None,
           severity:Literal['info','warning','critical']|None=None,start:AwareDatetime|None=None,end:AwareDatetime|None=None):
    if start and end and start>=end: raise DomainError(422,'invalid_range','Start must precede exclusive end')
    return request.app.state.store.alerts(session_id,limit,offset,state,severity,start,end)


@router.get('/sessions/{session_id}/alerts/{alert_id}')
def alert(session_id:str,alert_id:str,request:Request): return request.app.state.store.alert(session_id,alert_id)


@router.get('/sessions/{session_id}/alerts/{alert_id}/evidence')
def alert_evidence(session_id:str,alert_id:str,request:Request,limit:Limit=100,offset:Offset=0):
    return request.app.state.store.alert_evidence(session_id,alert_id,limit,offset)


@router.get('/agent/status')
def agent_status(request:Request): return request.app.state.agents.status()


@router.get('/sessions/{session_id}/investigations')
def investigations(session_id:str,request:Request,limit:Limit=50,offset:Offset=0):
    return request.app.state.store.list_investigations(session_id,limit,offset)


@router.get('/sessions/{session_id}/alerts/{alert_id}/investigation')
def alert_investigation(session_id:str,alert_id:str,request:Request):
    return request.app.state.store.investigation_for_alert(session_id,alert_id)


@router.post('/sessions/{session_id}/alerts/{alert_id}/investigation/retry',status_code=202)
def retry_investigation(session_id:str,alert_id:str,request:Request):
    return request.app.state.store.enqueue_manual_retry(session_id,alert_id)


@router.get('/sessions/{session_id}/investigations/{job_id}')
def investigation(session_id:str,job_id:str,request:Request):
    return request.app.state.store.investigation_job(session_id,job_id)


@router.get('/sessions/{session_id}/investigations/{job_id}/trace')
def investigation_trace(session_id:str,job_id:str,request:Request):
    value=request.app.state.store.investigation_job(session_id,job_id)
    return {'job_id':job_id,'state':value['state'],'trace':value['trace'],'as_of':value['updated_at']}


@router.post('/sessions/{session_id}/conversations',status_code=201)
def create_conversation(session_id:str,request:Request):
    return request.app.state.store.create_conversation(session_id)


@router.get('/sessions/{session_id}/conversations/latest')
def latest_conversation(session_id:str,request:Request):
    return {'conversation':request.app.state.store.latest_conversation(session_id)}


@router.get('/sessions/{session_id}/conversations/{conversation_id}')
def conversation_history(session_id:str,conversation_id:str,request:Request,limit:Limit=20):
    return {'conversation':request.app.state.store.conversation(session_id,conversation_id),
        **request.app.state.store.conversation_history(session_id,conversation_id,min(limit,request.app.state.settings.max_conversation_messages))}


@router.post('/sessions/{session_id}/conversations/{conversation_id}/messages',status_code=202)
def ask(session_id:str,conversation_id:str,body:QuestionRequest,request:Request):
    if len(body.question)>request.app.state.settings.max_question_chars:
        raise DomainError(413,'question_too_large','Question exceeds configured character limit')
    return request.app.state.store.submit_question(session_id,conversation_id,body.question)


@router.post('/sessions/{session_id}/summary',status_code=202)
def request_summary(session_id:str,request:Request):
    return request.app.state.store.enqueue_summary(session_id)


@router.get('/sessions/{session_id}/summary')
def get_summary(session_id:str,request:Request):
    return request.app.state.store.latest_summary(session_id)

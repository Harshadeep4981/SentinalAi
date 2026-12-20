"""Allowlisted read-only tools bound to a server-authorized monitoring session."""
import json
from dataclasses import dataclass
from typing import Callable

from pydantic import BaseModel,ValidationError

from ..errors import DomainError
from .contracts import GetAlert,GetEvent,GetEventStatistics,GetFrames,GetObjectHistory,GetPolicy,GetTelemetry,SearchEvents


@dataclass(frozen=True)
class Tool:
    name:str
    description:str
    arguments:type[BaseModel]
    execute:Callable


class ToolRegistry:
    def __init__(self,store,result_limit):
        self.store=store; self.result_limit=result_limit
        self.tools={
            'search_events':Tool('search_events','Search temporal events by class, zone, type and aware time bounds.',SearchEvents,self._search_events),
            'get_event':Tool('get_event','Retrieve one event and its first bounded page of linked source evidence.',GetEvent,self._get_event),
            'get_frames':Tool('get_frames','Retrieve selected frames and their validated observation records.',GetFrames,self._get_frames),
            'get_telemetry':Tool('get_telemetry','Retrieve telemetry associated with selected frames, including freshness.',GetTelemetry,self._get_telemetry),
            'get_policy':Tool('get_policy','Retrieve the actual applicable session policy and version.',GetPolicy,self._get_policy),
            'get_object_history':Tool('get_object_history','Retrieve a session-scoped anonymous track and its bounded event history.',GetObjectHistory,self._get_object_history),
            'get_alert':Tool('get_alert','Retrieve a committed alert, event and linked evidence.',GetAlert,self._get_alert),
            'get_event_statistics':Tool('get_event_statistics','Compute exact visit counts and supported duration from persisted visit rows.',GetEventStatistics,self._get_event_statistics),
        }

    def definitions(self):
        return [{'type':'function','function':{'name':tool.name,'description':tool.description,
            'parameters':tool.arguments.model_json_schema()}} for tool in self.tools.values()]

    def invoke(self,sid,name,arguments_json):
        if name not in self.tools: return {'error':'unsupported_tool','message':'Tool is not in the read-only allowlist.'},'rejected',{}
        tool=self.tools[name]
        try:
            args=tool.arguments.model_validate_json(arguments_json)
            values=args.model_dump(mode='python',exclude_none=True)
            result=tool.execute(sid,**values)
            encoded=json.dumps(result,separators=(',',':'),ensure_ascii=False,default=str)
            if len(encoded.encode('utf-8'))>self.result_limit:
                return {'error':'tool_result_too_large','message':'Result exceeded the configured size bound; narrow the query.'},'rejected',values
            return result,'success',values
        except DomainError as exc:
            return {'error':exc.code,'message':exc.message},'error',{}
        except (ValidationError,ValueError,TypeError,json.JSONDecodeError):
            return {'error':'invalid_tool_arguments','message':'Arguments did not match the typed tool contract.'},'rejected',{}
        except Exception as exc:
            # Tool failures are observable without echoing external or private data.
            return {'error':'tool_execution_failed','exception_type':type(exc).__name__},'error',{}

    def _search_events(self,sid,**args):
        page=self.store.events(sid,limit=args.get('limit',10),offset=0,start=args.get('start'),end=args.get('end'),
            object_class=args.get('object_class'),zone=args.get('zone'),event_type=args.get('event_type'))
        return {'items':page['items'],'total':page['total'],'as_of':page['as_of'],'message':page.get('message')}

    def _get_event(self,sid,event_id):
        event=self.store.event(sid,event_id)
        evidence=self.store.event_evidence(sid,event_id,limit=10)
        return {'event':event,'evidence':evidence['items'],'evidence_total':evidence['total'],'as_of':evidence['as_of']}

    def _get_frames(self,sid,frame_ids):
        items=[]
        for frame_id in dict.fromkeys(frame_ids):
            value=self.store.frame(sid,frame_id)
            items.append({k:value.get(k) for k in ('session_id','frame_id','event_time','source_offset_seconds','analysis_status','ordering_status','description','observations')})
        return {'items':items,'as_of':items[-1]['event_time'] if items else None}

    def _get_telemetry(self,sid,frame_ids):
        items=[]
        for frame_id in dict.fromkeys(frame_ids):
            frame=self.store.frame(sid,frame_id)
            items.append({'frame_id':frame_id,'event_time':frame['event_time'],'telemetry_status':frame['telemetry_status'],
                'telemetry_age_seconds':frame['telemetry_age_seconds'],'telemetry':frame['telemetry']})
        return {'items':items}

    def _get_policy(self,sid,policy_id=None,version=None):
        page=self.store.policies(sid)
        items=[p for p in page['items'] if (policy_id is None or p['policy_id']==policy_id) and (version is None or p['version']==version)]
        return {'items':items,'as_of':page['as_of']}

    def _get_object_history(self,sid,track_id=None,object_class=None):
        if object_class is not None:
            candidates=self.store.tracks_for_class(sid,object_class,limit=10)['items']
            if not candidates:
                return {'track':None,'events':[],'evidence':[],'message':'No matching session-scoped track was retrieved.'}
            latest=candidates[0]['last_seen']
            tied=[item for item in candidates if item['last_seen']==latest]
            if len(tied)!=1:
                return {'track':None,'events':[],'evidence':[],
                    'ambiguous_tracks':[{'track_id':item['track_id'],'object_class':item['object_class'],
                        'last_seen':item['last_seen'],'latest_zone':item['latest_zone']} for item in tied],
                    'message':'Multiple tracks share the latest observation time; clarify which one to inspect.'}
            track_id=tied[0]['track_id']
        raw=self.store.track(sid,track_id)
        track={key:raw.get(key) for key in
            ('track_id','object_class','association_provenance','first_seen','last_seen','latest_zone','state','evidence_total')}
        events=self.store.events_for_track(sid,track_id,limit=5)['items']
        evidence=[self.store.latest_track_observation(sid,track_id)]
        for event in events:
            page=self.store.event_evidence(sid,event['event_id'],limit=1)
            if page['items']: evidence.extend(page['items'])
        unique={(item.get('frame_id'),item.get('observation_id')):item for item in evidence}
        return {'track':track,'events':events,'evidence':list(unique.values())[:6]}

    def _get_alert(self,sid,alert_id):
        alert=self.store.alert(sid,alert_id)
        event=self.store.event(sid,alert['event_id'])
        evidence=self.store.alert_evidence(sid,alert_id,limit=10)
        return {'alert':alert,'event':event,'evidence':evidence['items'],'evidence_total':evidence['total']}

    def _get_event_statistics(self,sid,object_class=None,zone=None):
        return self.store.event_statistics(sid,object_class,zone)

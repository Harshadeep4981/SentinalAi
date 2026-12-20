"""Only allowlisted development INPUT files. Never reads evaluation labels."""
import hashlib
import json

from ..config import ROOT
from ..errors import DomainError
from ..schemas import IngestionRecord, MonitoringSession, ObjectObservation, SourceFrame, TelemetrySample

SCENARIOS = {
    'normal_daytime':'Normal daytime activity', 'midnight_gate':'Gate presence across midnight',
    'repeated_visits':'Repeated vehicle observations', 'duplicate_delayed':'Duplicate and delayed frames',
    'missing_telemetry':'Missing telemetry', 'ambiguous_observations':'Unsupported observations',
    'instruction_text':'Instruction-like scene text',
}


def load_scenario(name: str):
    if name not in SCENARIOS:
        raise DomainError(404,'unknown_scenario','Unknown development scenario')
    raw=(ROOT/'fixtures'/'development'/f'{name}.json').read_bytes()
    data=json.loads(raw)
    MonitoringSession.model_validate(data['session'])
    if len(data['frames'])>1000:
        raise ValueError('Development scenario exceeds 1000 inputs')
    frames=[SourceFrame.model_validate(f) for f in data['frames']]
    telemetry=[TelemetrySample.model_validate(t) for t in data['telemetry']]
    observations=[ObjectObservation.model_validate(o) for o in data['observations']]
    if any(x.session_id!=data['session']['session_id'] for x in frames+telemetry+observations):
        raise ValueError('Source fixture has cross-session data')
    # Preserve source arrival order; do not sort frames or read expected results.
    records=[]
    delivered=set()
    for frame in frames:
        samples=[]
        for sample in telemetry:
            if sample.telemetry_id not in delivered and sample.event_time<=frame.event_time:
                samples.append(sample.model_dump(mode='json')); delivered.add(sample.telemetry_id)
        selected={o.observation_id:o.model_dump(mode='json') for o in observations if o.frame_id==frame.frame_id}
        records.append({'frame':frame.model_dump(mode='json'),'telemetry':samples,'observations':list(selected.values())})
    return {'scenario_id':name,'name':SCENARIOS[name],'source_mode':'simulation',
            'property_timezone':data['session']['property_timezone'], 'source_hash':hashlib.sha256(raw).hexdigest(),
            'records':records}


def list_scenarios():
    items=[]
    for name,label in SCENARIOS.items():
        source=load_scenario(name)
        items.append({'scenario_id':name,'name':label,'source_mode':'simulation',
            'input_frames':len(source['records']),'source_hash':source['source_hash']})
    return items


def bind_record(raw: dict, session_id: str) -> IngestionRecord:
    data={'frame':dict(raw['frame'],session_id=session_id),
          'telemetry':[dict(t,session_id=session_id) for t in raw['telemetry']],
          'observations':[dict(o,session_id=session_id) for o in raw['observations']] if raw.get('observations') is not None else None}
    return IngestionRecord.model_validate(data)

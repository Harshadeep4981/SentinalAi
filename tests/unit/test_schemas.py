import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from backend.app.schemas import (
    AgentToolTrace, Alert, BoundingBox, EvaluationResult, EvidenceReference,
    InvestigationResult, MonitoringSession, ObjectObservation, ObjectTrack,
    SecurityPolicy, SourceFrame, TelemetrySample, TemporalEvent,
)

START = '2026-12-18T23:58:00+05:30'
END = '2026-12-19T00:04:00+05:30'
EVIDENCE = dict(session_id='s1',kind='frame',record_id='f1',event_time=START)


@pytest.mark.parametrize('path',sorted(Path('fixtures/development').glob('*.json')),ids=lambda p:p.stem)
def test_development_inputs_validate_without_loading_labels(path):
    fixture = json.loads(path.read_text(encoding='utf-8'))
    session = MonitoringSession.model_validate(fixture['session'])
    frames = [SourceFrame.model_validate(x) for x in fixture['frames']]
    telemetry = [TelemetrySample.model_validate(x) for x in fixture['telemetry']]
    observations = [ObjectObservation.model_validate(x) for x in fixture['observations']]
    assert all(x.session_id == session.session_id for x in frames+telemetry+observations)
    assert all(x.frame_id in {f.frame_id for f in frames} for x in observations)
    assert all(x.confidence is None for x in observations)
    assert not {'expected','actual','ground_truth','labels'}.intersection(fixture)


def test_midnight_event_contract_preserves_utc_elapsed_duration():
    event = TemporalEvent(session_id='s1',event_id='e1',track_id='t1',event_type='visit',
        started_at=START,last_supported_at=END,supported_duration_seconds=360,state='active',evidence=[EVIDENCE])
    assert (event.last_supported_at-event.started_at).total_seconds() == 360
    # Contract validation only; no temporal aggregation engine was executed.


@pytest.mark.parametrize('changes',[
    {'supported_duration_seconds':361}, {'evidence':[{**EVIDENCE,'session_id':'s2'}]},
    {'state':'resolved'}, {'ended_at':END}, {'last_supported_at':'2026-12-18T23:57:00+05:30'},
])
def test_event_rejects_unsupported_shape(changes):
    data=dict(session_id='s1',event_id='e1',track_id='t1',event_type='visit',
        started_at=START,last_supported_at=END,supported_duration_seconds=360,state='active',evidence=[EVIDENCE])
    with pytest.raises(ValidationError):
        TemporalEvent(**(data|changes))


@pytest.mark.parametrize('changes',[
    {'event_time':'2026-12-18T23:58:00'}, {'source_offset_seconds':-1},
    {'analysis_status':'inferred'}, {'source_mode':'video_replay','timestamp_basis':'virtual'},
    {'frame_id':'../outside'}, {'description':'x'*4097}, {'extra':True},
])
def test_invalid_frame_contract(changes):
    data=dict(session_id='s1',frame_id='f1',source_mode='simulation',source_offset_seconds=0,
        event_time=START,ingested_at=START,timestamp_basis='virtual')
    with pytest.raises(ValidationError):
        SourceFrame(**(data|changes))


@pytest.mark.parametrize('changes',[
    {'latitude':91,'longitude':0}, {'latitude':0,'longitude':181}, {'latitude':0},
    {'altitude_agl_m':-1}, {'altitude_agl_m':float('inf')},
])
def test_invalid_telemetry(changes):
    data=dict(session_id='s1',telemetry_id='t1',event_time=START,ingested_at=START,simulated=True)
    with pytest.raises(ValidationError):
        TelemetrySample(**(data|changes))


def test_observation_provenance_unknowns_and_bbox():
    data=dict(session_id='s1',observation_id='o1',frame_id='f1',object_class='unknown',provenance='simulation')
    observation=ObjectObservation(**data)
    assert observation.confidence is None and observation.track_id is None and observation.zone_id is None
    with pytest.raises(ValidationError):
        ObjectObservation(**(data|{'confidence':0.9}))
    detector=ObjectObservation(**(data|{'provenance':'detector','model_id':'test-detector','confidence':0.5}))
    assert detector.confidence==0.5
    with pytest.raises(ValidationError):
        BoundingBox(x1=0.5,y1=0,x2=0.4,y2=1)


def test_remaining_contracts_round_trip():
    models=[
        ObjectTrack(session_id='s1',track_id='t1',object_class='vehicle',first_seen=START,last_seen=END,state='active',observation_ids=['o1']),
        SecurityPolicy(session_id='s1',policy_id='p1',version=1,zone_id='gate',kind='loitering',property_timezone='Asia/Kolkata'),
        Alert(session_id='s1',alert_id='a1',event_id='e1',policy_id='p1',policy_version=1,triggered_at=START,updated_at=END,severity='warning',state='active',reason='Supported rule condition.'),
        EvidenceReference(**EVIDENCE),
        InvestigationResult(session_id='s1',investigation_id='i1',status='abstained',origin='deterministic_fallback',facts=[],uncertainties=['No supported records'],evidence=[],recommendation='Review available evidence',as_of=END),
        AgentToolTrace(session_id='s1',investigation_id='i1',call_index=6,tool_name='get_frames',redacted_arguments={'session_id':'s1'},status='success',latency_ms=2),
        EvaluationResult(run_id='r1',build_id='b1',dataset_version='v1',fixture_hash='unmeasured',variant='A',source_mode='simulation',status='NOT RUN',sample_count=0,metrics={'precision':None},config_reference='planned',hardware_reference='planned'),
    ]
    for model in models:
        assert type(model).model_validate_json(model.model_dump_json())==model


def test_investigation_rejects_unreferenced_facts_and_false_origin():
    data=dict(session_id='s1',investigation_id='i1',status='fallback',origin='deterministic_fallback',
        facts=[],uncertainties=[],evidence=[],recommendation='Review',as_of=END)
    for changes in [{'facts':['A truck exists']},{'origin':'llm'}, {'evidence':[{**EVIDENCE,'session_id':'other'}]}]:
        with pytest.raises(ValidationError):
            InvestigationResult(**(data|changes))


def test_evaluation_cannot_claim_unmeasured_success():
    data=dict(run_id='r1',build_id='b1',dataset_version='v1',fixture_hash='unmeasured',variant='A',source_mode='simulation',
        status='NOT RUN',sample_count=0,metrics={},config_reference='planned',hardware_reference='planned')
    for changes in [{'status':'PASS'},{'metrics':{'precision':1.0}},{'sample_count':1}]:
        with pytest.raises(ValidationError):
            EvaluationResult(**(data|changes))

"""Phase 4 local-only Scenario Lab catalog contracts."""
import time

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app
from backend.app.ingestion.scenarios import load_scenario


def test_scenario_lab_lists_only_real_fixtures_and_separate_development_expectations(tmp_path):
    with TestClient(create_app(Settings(_env_file=None,database_path=tmp_path/'lab.sqlite3'))) as client:
        catalog=client.get('/evaluation/scenarios')
        assert catalog.status_code==200
        result=catalog.json()
        assert result['dataset_version']=='development-v1'
        assert result['scope'].startswith('development fixtures only')
        assert result['synthetic_pilot']['external_validation']=='none'
        assert len(result['synthetic_pilot']['fixed_and_held_out'])==2
        assert 'raw_scenarios' not in result['synthetic_pilot']
        assert result['synthetic_pilot']['fixed_and_held_out'][0]['variant_b']['alert_metrics']['tp']==2
        assert result['synthetic_pilot']['fixed_and_held_out'][0]['variant_c_fallback']['evidence_refs_found']==14
        assert len(result['scenarios'])==7
        for item in result['scenarios']:
            assert item['source_hash']==load_scenario(item['scenario_id'])['source_hash']
            assert item['evaluation_scope']=='development_contract_not_independent'
            assert item['expectation'] is not None
        checks={item['check_id'] for item in result['checks']}
        assert checks=={'unsupported_question','provider_unavailable_fallback','prompt_injection_fixture'}
        assert {'multiple_simultaneous_incidents','possible_safety_incident','10000_frame_ui_run','live_video'} <= {
            item['scenario_id'] for item in result['unsupported']}
        assert client.get('/sessions').json()['total']==0


def test_scenario_lab_catalog_is_disabled_in_production(tmp_path):
    settings=Settings(_env_file=None,database_path=tmp_path/'production.sqlite3',environment='production')
    with TestClient(create_app(settings)) as client:
        response=client.get('/evaluation/scenarios')
        assert response.status_code==404
        assert response.json()['error']['code']=='evaluation_unavailable'
        assert client.get('/sessions').json()['total']==0


def test_all_listed_scenarios_run_through_replay_and_match_available_contract_counts(tmp_path):
    with TestClient(create_app(Settings(_env_file=None,database_path=tmp_path/'scenario-runs.sqlite3'))) as client:
        catalog=client.get('/evaluation/scenarios').json()
        for scenario in catalog['scenarios']:
            created=client.post('/sessions',json={'scenario_id':scenario['scenario_id'],'execution_mode':'deterministic'})
            assert created.status_code==201
            sid=created.json()['session_id']
            assert client.post(f'/sessions/{sid}/replay').status_code==200
            deadline=time.monotonic()+20
            while time.monotonic()<deadline:
                progress=client.get(f'/sessions/{sid}/progress').json()
                if progress['state'] in {'completed','failed'}:break
                time.sleep(.02)
            assert progress['state']=='completed',scenario['scenario_id']
            expected=scenario['expectation']
            if 'unique_frames' in expected:assert progress['indexed']==expected['unique_frames']
            events=client.get(f'/sessions/{sid}/events?limit=200').json()['items']
            visits=[row for row in events if row['event_type']=='visit']
            alerts=client.get(f'/sessions/{sid}/alerts?limit=200').json()['items']
            loitering=[row for row in alerts if row['policy_id']=='gate_loitering']
            if 'visits' in expected:assert len(visits)==expected['visits'],scenario['scenario_id']
            if 'loitering_alerts' in expected:assert len(loitering)==expected['loitering_alerts'],scenario['scenario_id']
            if 'supplied_frames' in expected:assert progress['received']==expected['supplied_frames']
            if 'unique_frames' in expected and 'supplied_frames' in expected:
                assert progress['duplicates']==expected['supplied_frames']-expected['unique_frames']
            if scenario['scenario_id']=='missing_telemetry':
                rows=client.get(f'/sessions/{sid}/frames?limit=20').json()['items']
                assert rows and all(row['telemetry_status'] in {'missing','stale'} for row in rows)
            if scenario['scenario_id']=='ambiguous_observations':
                observations=client.get(f'/sessions/{sid}/observations?limit=20').json()['items']
                assert observations and all(row['object_class']=='unknown' for row in observations)
            if scenario['scenario_id']=='instruction_text':
                assert client.get('/agent/status').json()['configured'] is False
                assert client.get(f'/sessions/{sid}/observations?limit=20').json()['total']==2

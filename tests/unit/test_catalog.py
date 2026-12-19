import ast
import json
from pathlib import Path
import subprocess

from scripts.render_acceptance import render


def test_manifest_complete_unique_and_honest():
    cases=json.loads(Path('evaluation/acceptance_manifest.json').read_text(encoding='utf-8'))['cases']
    ids=[c['test_id'] for c in cases]
    expected={f'{group}{n:02}' for group in 'ABCDEFGH' for n in range(1,9)}
    expected|={f'K{n:02}' for n in range(1,13)}|{f'M{n:02}' for n in range(1,7)}|{f'BV{n:02}' for n in range(1,21)}
    assert set(ids)==expected and len(ids)==len(expected)==102
    requirements=Path('docs/REQUIREMENTS.md').read_text(encoding='utf-8')
    required={'test_id','requirement_id','priority','description','input_fixture_reference','expected_behaviour','actual_result','execution_status','evidence_artifact_reference','build_or_commit_identifier'}
    for case in cases:
        assert required.issubset(case)
        assert case['priority'] in {'P0','P1','P2'}
        assert case['execution_status'] in {'NOT RUN','PASS','FAIL','BLOCKED','DEFERRED'}
        if case['execution_status']=='PASS':
            assert case['actual_result'] and case['evidence_artifact_reference'] and case['build_or_commit_identifier'] and case['executed_at'] and case['command']
            assert not Path(case['evidence_artifact_reference']).is_absolute()
        if case['execution_status']=='NOT RUN' and case['actual_result']:
            assert case['actual_result'].startswith('PARTIAL: ')
        assert case['description'] and case['expected_behaviour']
        assert all(req in requirements for req in case['requirement_ids'])
        if case['input_fixture_reference']:
            assert Path(case['input_fixture_reference']).is_file()
    assert Path('docs/ACCEPTANCE_TESTS.md').read_text(encoding='utf-8')==render()


def test_private_and_generated_paths_are_ignored():
    paths=['private-specs/Sentinel_AI_Master_Blueprint_v2_Final.pdf','private-specs/Sentinel_AI_Blueprint_v2_Codex_Reference (1).txt',
        '.env','.env.production','.venv/test','frontend/node_modules/test','frontend/dist/index.html','data/history.db','weights.pt','secret.key']
    for path in paths:
        result=subprocess.run(['git','check-ignore','--quiet',path])
        assert result.returncode==0,path
    assert subprocess.run(['git','check-ignore','--quiet','.env.example']).returncode==1


def test_backend_has_no_ground_truth_file_dependencies():
    # Structural guard on current code, not a runtime sandbox for future modules.
    for path in Path('backend/app').glob('*.py'):
        tree=ast.parse(path.read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if isinstance(node,ast.Constant) and isinstance(node.value,str):
                assert not any(part in node.value for part in ['development_expectations.json','fixtures/evaluation','fixtures/held_out','acceptance_manifest.json'])

"""Render documentation from the public acceptance manifest; no private files needed."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def render():
    manifest = json.loads((ROOT / 'evaluation/acceptance_manifest.json').read_text(encoding='utf-8'))
    text = ['# Acceptance tests', '', 'Baseline: frozen blueprint v2, pages 7?13, plus explicitly labelled project boundaries.',
        'A case is PASS only after its complete expected behaviour has been executed. Partial work remains NOT RUN and is described in its actual-result field.', '',
        'Each manifest record includes requirement IDs, priority, description, input fixture, expected behaviour, actual result, status, artifact, command, date and build. Null means unavailable, not passed. Independent acceptance fixtures remain separate from development examples.', '',
        'M01–M05 are isolated mutations expected to expose failures. M06 is a fault-injection recovery check expected to pass. Restore healthy code and rerun regression after mutations; never expose defect switches in production.', '',
        'Boundary IDs BV01–BV20 are project IDs: BV01–BV13 transcribe the blueprint boundary subjects with explicit project defaults; BV14–BV20 expand them. Values are configurable project decisions, not official assignment requirements.', '']
    groups = [('Input and telemetry','A'),('Object identification','B'),('Temporal memory','C'),
        ('Security intelligence','D'),('Indexing and retrieval','E'),('Reliability','F'),('AI intelligence','G'),
        ('Deployment and scale','H'),('Combined corner cases','K'),('Mutation and fault checks','M'),('Boundary values','BV')]
    for title, prefix in groups:
        text.extend([f'## {title}', '', '| ID | Priority | Input / description | Expected behaviour | Status |', '|---|---|---|---|---|'])
        for c in manifest['cases']:
            if c['test_id'].startswith(prefix) and (prefix!='B' or not c['test_id'].startswith('BV')):
                text.append('| '+' | '.join(c[k].replace('|','\\|') for k in ['test_id','priority','description','expected_behaviour','execution_status'])+' |')
        text.append('')
    return '\n'.join(text)


if __name__ == '__main__':
    (ROOT/'docs/ACCEPTANCE_TESTS.md').write_text(render(),encoding='utf-8')

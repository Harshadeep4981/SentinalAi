"""Local-only Scenario Lab catalog. Evaluation labels never enter ingestion/agent paths."""
import json

from .config import ROOT
from .errors import DomainError
from .ingestion.scenarios import list_scenarios


def scenario_lab_catalog(environment: str):
    if environment != 'local':
        raise DomainError(404, 'evaluation_unavailable', 'Scenario Lab is available only in local development')
    expectations = json.loads((ROOT/'evaluation'/'development_expectations.json').read_text(encoding='utf-8'))
    metadata = json.loads((ROOT/'evaluation'/'scenario_lab_catalog.json').read_text(encoding='utf-8'))
    available = []
    for scenario in list_scenarios():
        expected = expectations['expectations'].get(scenario['scenario_id'])
        available.append({**scenario, 'expectation': expected,
            'evaluation_scope': 'development_contract_not_independent'})
    checks = [{**item, 'source_hash':next((row['source_hash'] for row in available
        if row['scenario_id']==item.get('source_scenario_id')), None)} for item in metadata['checks']]
    return {'dataset_version':expectations['dataset_version'], 'provenance':expectations['provenance'],
        'scope':'development fixtures only; not independent or held-out evaluation',
        'scenarios':available, 'checks':checks, 'unsupported':metadata['unsupported']}

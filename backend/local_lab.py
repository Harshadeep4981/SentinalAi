"""Local-only Scenario Lab presentation adapter; never part of core processing."""
import json

from backend.app.config import ROOT
from backend.app.errors import DomainError
from backend.app.ingestion.scenarios import list_scenarios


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
        'scenarios':available, 'checks':checks, 'unsupported':metadata['unsupported'],
        'synthetic_pilot':synthetic_pilot_summary(environment)}


def synthetic_pilot_summary(environment: str):
    """Expose aggregate metrics only through the local Scenario Lab; never return labels/raw runs."""
    if environment != 'local':
        raise DomainError(404, 'evaluation_unavailable', 'Evaluation metrics are available only in local development')
    path=ROOT/'docs'/'evidence'/'phase5-synthetic-summary.json'
    if not path.exists():
        return None
    data=json.loads(path.read_text(encoding='utf-8'))
    return data

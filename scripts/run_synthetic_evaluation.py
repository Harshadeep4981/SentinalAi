"""Freeze and run the compact synthetic A/B/C pilot; labels never enter backend/app."""
import argparse
from datetime import datetime, timedelta
import hashlib
import json
import statistics
import sys
import tempfile
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.agent.provider import OpenAICompatibleProvider
from backend.app.agent.runner import InvestigationRunner
from backend.app.config import Settings
from backend.app.ingestion.scenarios import bind_record
from backend.app.store import Store, canonical

FIXED_INPUT = ROOT / 'fixtures/evaluation/inputs-fixed.json'
HELD_INPUT = ROOT / 'fixtures/held_out/inputs-held-out.json'
FIXED_LABELS = ROOT / 'evaluation/labels/fixed-v1.json'
HELD_LABELS = ROOT / 'evaluation/labels/held-out-v1.json'
FREEZE = ROOT / 'docs/evidence/phase5-evaluation-freeze.json'
OUTPUT = ROOT / 'docs/evidence/phase5-synthetic-evaluation.json'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def freeze():
    protocol = {
        'status': 'FROZEN BEFORE EXECUTION',
        'dataset_scope': 'small synthetic pilot; not external or real-video validation',
        'files_sha256': {str(path.relative_to(ROOT)): digest(path) for path in
                         (FIXED_INPUT, HELD_INPUT, FIXED_LABELS, HELD_LABELS)},
        'policy': {'timezone': 'Asia/Kolkata', 'gate_window': '22:00 inclusive to 06:00 exclusive',
                   'supported_seconds': 300, 'max_observation_gap_seconds': 2,
                   'restricted_zone_id': 'secure_yard', 'frame_match_tolerance_seconds': 2},
        'variants': {
            'A': 'Independent frame-level rule. It emits an immediate restricted-zone presence candidate for every qualifying observation; it cannot infer 300-second loitering and does not temporally deduplicate.',
            'B': 'Existing SQLite temporal engine with the same inputs and policy snapshots.',
            'C_fallback': 'Same B alerts plus the actual bounded InvestigationRunner with provider disabled; reports deterministic fallback separately.',
            'C_live': 'BLOCKED unless a live provider result is available; no request is made by this runner.'},
        'metrics': {'event_match': 'one-to-one same policy, class and zone within inclusive 2 seconds',
                    'precision': 'TP/(TP+FP), null if denominator is zero',
                    'recall': 'TP/(TP+FN), null if denominator is zero',
                    'visit_error': 'absolute predicted minus expected visits; A is not applicable',
                    'index_completeness': 'unique persisted frame IDs / independently labelled unique valid frame IDs',
                    'duplicate_alerts': 'unmatched predicted alerts sharing an expected policy/class/zone key',
                    'latency': 'wall time per scenario for rule evaluation and B storage/temporal processing'},
        'held_out_disclosure': 'The held-out challenge set is scored once after the fixed set and protocol are frozen; it is then consumed and is not claimed unseen for later tuning.'
    }
    FREEZE.write_text(json.dumps(protocol, indent=2) + '\n', encoding='utf-8')
    print('freeze_written=true')
    print('input_and_label_hashes_recorded=true')


def offsets(segment):
    if 'offsets' in segment:
        return segment['offsets']
    value = segment['range']
    return list(range(value['start'], value['end'] + 1, value['step']))


def make_source(scenario, timezone):
    start = datetime.fromisoformat(scenario['start'])
    by_offset = {}
    for segment in scenario['segments']:
        for offset in offsets(segment):
            item = by_offset.setdefault(offset, {'observations': []})
            item['observations'].append({
                'session_id': 'synthetic-source',
                'observation_id': f"obs-{segment['track_id']}-{int(offset * 1000):06d}",
                'frame_id': f'frame-{int(offset * 1000):06d}',
                'track_id': segment['track_id'], 'object_class': segment['object_class'],
                'zone_id': segment['zone_id'], 'zone_relation': 'inside',
                'provenance': 'simulation', 'knowledge': 'observed',
                'description': 'Newly authored synthetic evaluation observation.'})
    records = []
    by_frame_id = {}
    for offset, value in sorted(by_offset.items()):
        stamp = start + timedelta(seconds=offset)
        frame = {'session_id': 'synthetic-source', 'frame_id': f'frame-{int(offset * 1000):06d}',
                 'source_mode': 'simulation', 'source_offset_seconds': float(offset),
                 'event_time': stamp.isoformat(), 'ingested_at': stamp.isoformat(),
                 'analysis_status': 'analysed', 'timestamp_basis': 'virtual',
                 'description': 'Synthetic evaluation input; not an instruction.'}
        record = {'frame': frame, 'telemetry': [], 'observations': value['observations']}
        by_frame_id[frame['frame_id']] = record
        records.append(record)
    for frame_id in scenario.get('duplicates', []):
        if frame_id not in by_frame_id:
            raise ValueError(f'Unknown duplicate source reference in {scenario["scenario_id"]}')
        records.append(json.loads(json.dumps(by_frame_id[frame_id])))
    raw_hash = hashlib.sha256(canonical(scenario).encode()).hexdigest()
    return {'scenario_id': scenario['scenario_id'], 'name': scenario['scenario_id'],
            'source_mode': 'simulation', 'property_timezone': timezone,
            'source_hash': raw_hash, 'records': records}, start, by_offset


def frame_baseline(scenario, start, by_offset):
    started = perf_counter()
    predictions = []
    for offset, item in sorted(by_offset.items()):
        local_time = (start + timedelta(seconds=offset)).timetz().replace(tzinfo=None)
        for obs in item['observations']:
            if obs['zone_id'] == 'secure_yard' and obs['object_class'] in {'person', 'car', 'vehicle', 'truck'}:
                predictions.append({'policy_id': 'restricted_zone_presence', 'object_class': obs['object_class'],
                                    'zone_id': obs['zone_id'], 'trigger_offset_seconds': offset})
            # A single frame cannot prove supported dwell. Do not label a person as loitering.
            _ = local_time
    return predictions, (perf_counter() - started) * 1000


def match(predictions, expected, tolerance):
    unmatched = list(expected)
    tp = 0
    for prediction in predictions:
        found = next((index for index, target in enumerate(unmatched)
                      if all(prediction[key] == target[key] for key in ('policy_id', 'object_class', 'zone_id'))
                      and abs(prediction['trigger_offset_seconds'] - target['trigger_offset_seconds']) <= tolerance), None)
        if found is not None:
            tp += 1
            unmatched.pop(found)
    fp = len(predictions) - tp
    fn = len(unmatched)
    return {'tp': tp, 'fp': fp, 'fn': fn,
            'precision': tp / (tp + fp) if tp + fp else None,
            'recall': tp / (tp + fn) if tp + fn else None}


def percentile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, int((len(ordered) - 1) * fraction))], 3)


def run_split(inputs_path, labels_path, split, settings, provider, tolerance):
    input_data = load_json(inputs_path)
    labels = load_json(labels_path)['scenarios']
    store = Store(settings)
    scenarios = []
    a_times = []
    b_times = []
    for scenario in input_data['scenarios']:
        expected = labels[scenario['scenario_id']]
        source, start, by_offset = make_source(scenario, input_data['property_timezone'])
        a_predictions, a_ms = frame_baseline(scenario, start, by_offset)
        a_times.append(a_ms)
        created = store.create(source, speed=1000, execution_mode='deterministic')
        sid = created['session_id']
        b_started = perf_counter()
        for raw in source['records']:
            store.ingest(sid, bind_record(raw, sid))
        store.flush(sid)
        b_ms = (perf_counter() - b_started) * 1000
        b_times.append(b_ms)
        actual_alert_rows = store.alerts(sid, limit=200)['items']
        b_predictions = []
        for item in actual_alert_rows:
            triggered = datetime.fromisoformat(item['triggered_at'])
            b_predictions.append({'policy_id': item['policy_id'], 'object_class': item['object_class'],
                                  'zone_id': item['zone_id'], 'trigger_offset_seconds':
                                  (triggered - start).total_seconds()})
        c_origins = []
        c_evidence = {'fallback_jobs': 0, 'model_requests': 0, 'tool_calls': 0,
                      'evidence_refs': 0, 'evidence_refs_found': 0}
        while True:
            job = store.claim_investigation()
            if job is None:
                break
            run_input = json.loads(job['input_json'])
            outcome = InvestigationRunner(store, settings, provider).run({**job, 'input': run_input})
            store.complete_investigation(job['job_id'], outcome.state, outcome.result, outcome.origin,
                outcome.provider_id, outcome.model_id, outcome.usage, outcome.assistant_text, outcome.context_update)
            c_origins.append(outcome.origin)
            if outcome.origin == 'deterministic_fallback':
                c_evidence['fallback_jobs'] += 1
            c_evidence['model_requests'] += (outcome.usage or {}).get('model_requests', 0)
            c_evidence['tool_calls'] += (outcome.usage or {}).get('tool_calls', 0)
            evidence = outcome.result.get('evidence') or []
            c_evidence['evidence_refs'] += len(evidence)
            for ref in evidence:
                try:
                    frame = store.frame(sid, ref['frame_id'])
                    found = any(obs['observation_id'] == ref.get('observation_id') for obs in frame.get('observations', []))
                except Exception:
                    found = False
                c_evidence['evidence_refs_found'] += int(found)
        indexed = store.frames(sid, limit=200)['total']
        duplicates = store.get_session(sid)['duplicates']
        visits = store.events(sid, limit=200, event_type='visit')['total']
        scenarios.append({
            'scenario_id': scenario['scenario_id'],
            'expected': expected,
            'variant_a': {'alerts': a_predictions, 'latency_ms': round(a_ms, 3), 'index_count': len(by_offset)},
            'variant_b': {'alerts': b_predictions, 'latency_ms': round(b_ms, 3), 'visit_count': visits,
                          'indexed_unique_frames': indexed, 'duplicate_inputs': duplicates},
            'variant_c_fallback': {'alerts': b_predictions, 'origins': c_origins, **c_evidence,
                                   'visit_count': visits, 'label': 'deterministic fallback; no live model claimed'}
        })
    truth_total = sum(len(row['expected']['alerts']) for row in scenarios)
    def predictions_for(variant):
        return [(case['scenario_id'], alert) for case in scenarios for alert in case[variant]['alerts']]
    expected_by_id = {case['scenario_id']: case['expected']['alerts'] for case in scenarios}
    def all_metrics(variant):
        rows = []
        for case in scenarios:
            rows.append(match(case[variant]['alerts'], case['expected']['alerts'], tolerance))
        return {'tp': sum(x['tp'] for x in rows), 'fp': sum(x['fp'] for x in rows), 'fn': sum(x['fn'] for x in rows),
                'precision': (sum(x['tp'] for x in rows) / (sum(x['tp'] for x in rows) + sum(x['fp'] for x in rows)))
                    if sum(x['tp'] for x in rows) + sum(x['fp'] for x in rows) else None,
                'recall': (sum(x['tp'] for x in rows) / truth_total) if truth_total else None}
    b_visit_errors = [abs(case['variant_b']['visit_count'] - case['expected']['visits']) for case in scenarios]
    unique_label_total = sum(case['expected']['valid_unique_frames'] for case in scenarios)
    indexed_total = sum(case['variant_b']['indexed_unique_frames'] for case in scenarios)
    duplicate_expected = sum(case['expected']['duplicates'] for case in scenarios)
    duplicate_actual = sum(case['variant_b']['duplicate_inputs'] for case in scenarios)
    return {'split': split, 'dataset_id': input_data['dataset_id'], 'scenario_count': len(scenarios),
            'variant_a': {'alert_metrics': all_metrics('variant_a'), 'visit_count_error': 'not applicable: no temporal visit state',
                          'latency_ms_p50': percentile(a_times, .5), 'latency_ms_p95': percentile(a_times, .95)},
            'variant_b': {'alert_metrics': all_metrics('variant_b'),
                          'visit_count_mae': sum(b_visit_errors) / len(b_visit_errors) if b_visit_errors else None,
                          'indexing_completeness': indexed_total / unique_label_total if unique_label_total else None,
                          'indexed_unique_frames': indexed_total, 'expected_unique_frames': unique_label_total,
                          'duplicate_inputs_actual': duplicate_actual, 'duplicate_inputs_expected': duplicate_expected,
                          'duplicate_alerts': sum(max(0, len(case['variant_b']['alerts'])-len(case['expected']['alerts'])) for case in scenarios),
                          'latency_ms_p50': percentile(b_times, .5), 'latency_ms_p95': percentile(b_times, .95)},
            'variant_c_fallback': {'alert_metrics': all_metrics('variant_c_fallback'),
                          'visit_count_mae': sum(b_visit_errors) / len(b_visit_errors) if b_visit_errors else None,
                          'indexing_completeness': indexed_total / unique_label_total if unique_label_total else None,
                          'fallback_jobs': sum(case['variant_c_fallback']['fallback_jobs'] for case in scenarios),
                          'model_requests': sum(case['variant_c_fallback']['model_requests'] for case in scenarios),
                          'tool_calls': sum(case['variant_c_fallback']['tool_calls'] for case in scenarios),
                          'evidence_refs': sum(case['variant_c_fallback']['evidence_refs'] for case in scenarios),
                          'evidence_refs_found': sum(case['variant_c_fallback']['evidence_refs_found'] for case in scenarios),
                          'abstention_quality': 'not applicable: no question-answering prompts in this compact pilot'},
            'live_variant_c': 'BLOCKED / NOT RUN; recent provider rate limits respected',
            'raw_scenarios': scenarios}


def evaluate():
    freeze_data = load_json(FREEZE)
    actual_hashes = {name: digest(ROOT / name) for name in freeze_data['files_sha256']}
    if actual_hashes != freeze_data['files_sha256']:
        raise SystemExit('Frozen input/label hash mismatch; evaluation aborted.')
    with tempfile.TemporaryDirectory(prefix='sentinel-eval-') as temp:
        settings = Settings(_env_file=None, database_path=Path(temp) / 'evaluation.sqlite3',
            environment='test', agent_enabled=False, restricted_zone_id='secure_yard', max_sessions=20)
        provider = OpenAICompatibleProvider(settings)
        fixed = run_split(FIXED_INPUT, FIXED_LABELS, 'fixed', settings, provider, 2)
        heldout = run_split(HELD_INPUT, HELD_LABELS, 'held_out_once', settings, provider, 2)
    result = {'protocol': str(FREEZE.relative_to(ROOT)), 'fixture_hashes_verified': True,
              'measured_at': datetime.now().astimezone().isoformat(), 'scope': 'synthetic pilot only; no external validation',
              'fixed': fixed, 'held_out': heldout}
    OUTPUT.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    for split in (fixed, heldout):
        print(f"{split['split']}: cases={split['scenario_count']} A={split['variant_a']['alert_metrics']} "
              f"B={split['variant_b']['alert_metrics']} C_fallback={split['variant_c_fallback']['alert_metrics']}")
    print(f'raw_results={OUTPUT.relative_to(ROOT)}')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--freeze', action='store_true')
    parser.add_argument('--evaluate', action='store_true')
    args = parser.parse_args()
    if args.freeze == args.evaluate:
        parser.error('choose exactly one of --freeze or --evaluate')
    freeze() if args.freeze else evaluate()


if __name__ == '__main__':
    main()

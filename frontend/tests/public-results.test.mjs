import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const path = fileURLToPath(new URL('../public/evaluation-summary.json', import.meta.url));
const summary = JSON.parse(readFileSync(path, 'utf8'));

test('public results match frozen aggregate evidence and identify historical scope', () => {
  assert.equal(summary.schema_version, 1);
  assert.equal(summary.datasets.fixed_synthetic_scenarios, 4);
  assert.equal(summary.datasets.held_out_challenge_scenarios, 2);
  assert.equal(summary.variants[0].precision, 0.25);
  assert.equal(summary.variants[0].recall, 0.5);
  assert.equal(summary.variants[1].precision, 1);
  assert.equal(summary.variants[1].recall, 1);
  assert.equal(summary.variants[1].visit_mae, 0);
  assert.equal(summary.variants[1].indexed_unique_frames, 161);
  assert.equal(summary.variants[1].duplicate_alerts, 0);
  assert.equal(summary.variants[1].latency_p50_ms, 63.047);
  assert.equal(summary.variants[1].latency_p95_ms, 80.587);
  assert.equal(summary.variants[2].evidence_references_found, 14);
  assert.equal(summary.variants[2].evidence_references_total, 14);
  assert.equal(summary.variants[2].model_requests, 0);
  assert.equal(summary.variants[2].tool_calls, 0);
  assert.equal(summary.engineering_verification.acceptance_manifest.passed, 63);
  assert.equal(summary.engineering_verification.acceptance_manifest.not_run, 39);
  assert.equal(summary.engineering_verification.acceptance_manifest.p0_not_run, 19);
  assert.match(summary.scope, /historical local synthetic pilot/i);
});

test('public summary contains aggregates only and no Scenario Lab execution controls or labels', () => {
  const text = JSON.stringify(summary).toLowerCase();
  for (const forbidden of ['ground_truth', 'expected_behaviour', 'fixture_reference', 'scenario_id', 'fault_injection', 'mutation_control', 'api_key', 'private-specs']) {
    assert.equal(text.includes(forbidden), false, `public summary contains forbidden marker ${forbidden}`);
  }
});

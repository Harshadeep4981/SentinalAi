import assert from 'node:assert/strict';
import test from 'node:test';
import { parseHealth } from '../src/health.ts';

test('health parser rejects success-looking but incomplete or foreign payloads', () => {
  for (const value of [null, {}, { status: 'ok' }, '<html>not backend</html>', { status: 'failed' }]) {
    assert.throws(() => parseHealth(value));
  }
});

test('health parser preserves explicit implemented scope and unknown capabilities', () => {
  const value = { status: 'ok', application: 'Sentinel AI', version: '0.1.0', build_id: 'test',
    scope: 'process_and_config', checks: { http_handler: 'ok', configuration: 'validated' },
    unimplemented: ['llm', 'persistence'] };
  assert.deepEqual(parseHealth(value), value);
  assert.throws(() => parseHealth({ ...value, scope: 'all_systems' }));
});

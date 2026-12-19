export type Health = {
  status: 'ok'; application: 'Sentinel AI'; version: string; build_id: string;
  scope: 'process_and_config'; checks: Record<string, string>; unimplemented: string[];
};

export function parseHealth(value: unknown): Health {
  if (typeof value !== 'object' || value === null) throw new Error('Invalid health response');
  const data = value as Partial<Health>;
  if (data.status !== 'ok' || data.application !== 'Sentinel AI' ||
      data.scope !== 'process_and_config' || typeof data.version !== 'string' ||
      typeof data.build_id !== 'string' || !Array.isArray(data.unimplemented) ||
      !data.unimplemented.every(item => typeof item === 'string') ||
      typeof data.checks !== 'object' || data.checks === null ||
      data.checks.http_handler !== 'ok' || data.checks.configuration !== 'validated') {
    throw new Error('Unexpected health response');
  }
  return data as Health;
}

export async function fetchHealth(signal?: AbortSignal, url = '/api/health'): Promise<Health> {
  const response = await fetch(url, { signal, cache: 'no-store' });
  if (!response.ok) throw new Error(`Backend returned HTTP ${response.status}`);
  return parseHealth(await response.json());
}

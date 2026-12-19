import { StrictMode, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { fetchHealth, type Health } from './health';
import './styles.css';

const views = {
  Monitor: 'Replay controls, observations and telemetry will appear here when the ingestion pipeline is implemented.',
  Incidents: 'Policy alerts and their supporting evidence are planned. No monitoring or incident detection is running.',
  'Memory + Ask': 'Frame search, temporal memory and grounded questions are planned. No AI provider is connected.',
  Evaluation: 'Scenario execution and measured comparisons are planned. Acceptance cases have not been run.',
};
type View = keyof typeof views;

function App() {
  const [view, setView] = useState<View>('Monitor');
  const [health, setHealth] = useState<Health | null>(null);
  const [status, setStatus] = useState<'checking' | 'connected' | 'disconnected'>('checking');
  const [checkedAt, setCheckedAt] = useState<string | null>(null);
  useEffect(() => {
    let stopped = false;
    let next: ReturnType<typeof setTimeout>;
    let controller: AbortController;
    async function check() {
      controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 3000);
      try {
        const result = await fetchHealth(controller.signal);
        if (!stopped) { setHealth(result); setStatus('connected'); }
      } catch {
        if (!stopped) { setHealth(null); setStatus('disconnected'); }
      } finally {
        clearTimeout(timeout);
        if (!stopped) {
          setCheckedAt(new Date().toLocaleTimeString());
          next = setTimeout(check, 5000);
        }
      }
    }
    void check();
    return () => { stopped = true; clearTimeout(next); controller?.abort(); };
  }, []);

  return <div className="app">
    <aside><a className="brand" href="#main"><span className="mark" aria-hidden="true">S</span>Sentinel AI</a>
      <p className="subtitle">Security intelligence</p>
      <nav aria-label="Workspaces">{(Object.keys(views) as View[]).map(name =>
        <button key={name} aria-current={view === name ? 'page' : undefined} onClick={() => setView(name)}>{name}</button>)}</nav>
      <div className="sidebar-note">Local foundation<br/><span>Phase 0 · No active monitoring</span></div>
    </aside>
    <main id="main"><header><div><p className="eyebrow">Engineering preview</p><h1>{view}</h1></div><span className="tag">Not implemented</span></header>
      <section className="connection" aria-label="Backend connectivity">
        <div><h2>Backend connection</h2><p role="status" aria-live="polite" className={status}>
          {status === 'checking' ? 'Checking local backend…' : status === 'connected' ? 'Connected · HTTP health check passed' : 'Disconnected · No valid health response'}
        </p></div>
        <p className="check-time">{checkedAt ? `Last checked ${checkedAt}` : 'Waiting for first response'}<br/>Checks every 5 seconds</p>
        <p className="scope">This checks the API process and validated configuration only.</p>
        {health && <p className="version">Version {health.version} · Build {health.build_id}</p>}
        {status === 'disconnected' && <p className="help">Start the local backend using the README instructions. Connection checks resume automatically.</p>}
      </section>
      <section className="workspace" aria-labelledby="workspace-heading"><div className="placeholder-symbol" aria-hidden="true">□</div>
        <p className="eyebrow">Planned workspace</p><h2 id="workspace-heading">{view} is not available yet</h2><p>{views[view]}</p>
      </section>
      <footer>Evidence before conclusions. <span>Simulation, perception, memory and AI investigation are not running.</span></footer>
    </main>
  </div>;
}

createRoot(document.getElementById('root')!).render(<StrictMode><App/></StrictMode>);

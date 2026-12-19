import { StrictMode, useCallback, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { fetchHealth, type Health } from './health';
import './styles.css';

type Row = Record<string, any>;
type Scenario = {scenario_id:string;name:string;input_frames:number};
async function api<T=Row>(path:string,init?:RequestInit):Promise<T>{
  const response=await fetch(`/api${path}`,{...init,headers:{'content-type':'application/json',...init?.headers}});
  if(!response.ok){const body=await response.json().catch(()=>null);throw new Error(body?.error?.message??`HTTP ${response.status}`)}
  return response.json() as Promise<T>;
}

function App(){
  const[view,setView]=useState('Monitor');const[health,setHealth]=useState<Health|null>(null);const[connected,setConnected]=useState(false);
  const[scenarios,setScenarios]=useState<Scenario[]>([]);const[selected,setSelected]=useState('normal_daytime');
  const[executionMode,setExecutionMode]=useState<'deterministic'|'realtime'|'accelerated'>('deterministic');
  const[session,setSession]=useState<Row|null>(null);const[frames,setFrames]=useState<Row[]>([]);
  const[detail,setDetail]=useState<Row|null>(null);const[notice,setNotice]=useState('');const[busy,setBusy]=useState(false);
  const[objectFilter,setObjectFilter]=useState('');const[zoneFilter,setZoneFilter]=useState('');const[query,setQuery]=useState({object_class:'',zone:''});
  const load=useCallback(async()=>{
    const h=await fetchHealth(undefined,'/api/health');setHealth(h);setConnected(true);
    if(!scenarios.length){const s=await api<{items:Scenario[]}>('/scenarios');setScenarios(s.items)}
    if(!session?.session_id){const saved=await api<{items:Row[]}>('/sessions');if(saved.items[0]){setSession(saved.items[0]);return saved.items[0].state}}
    let currentState=session?.state;
    if(session?.session_id){const p=await api<Row>(`/sessions/${session.session_id}/progress`);setSession(p);
      currentState=p.state;
      const f=await api<{items:Row[]}>(`/sessions/${session.session_id}/frames?limit=50`);
      setFrames(f.items);}
    return currentState;
  },[session?.session_id,scenarios.length]);
  useEffect(()=>{let stopped=false;let timer:ReturnType<typeof setTimeout>;
    const poll=async()=>{
      let replayState:string|undefined;
      try{replayState=await load();if(!stopped)setNotice('')}catch(error){if(!stopped){setConnected(false);setHealth(null);setNotice(error instanceof Error?error.message:'Backend unavailable')}}
      finally{if(!stopped)timer=setTimeout(poll,replayState==='running'?1000:5000)}};
    void poll();return()=>{stopped=true;clearTimeout(timer)};},[load]);
  const command=async(fn:()=>Promise<void>)=>{setBusy(true);setNotice('');try{await fn();await load()}catch(e){setNotice(e instanceof Error?e.message:'Request failed')}finally{setBusy(false)}};
  const create=()=>command(async()=>{const made=await api<Row>('/sessions',{method:'POST',body:JSON.stringify({scenario_id:selected,replay_speed:60,execution_mode:executionMode})});setSession(made);setDetail(null);setFrames([])});
  const replay=(action:string)=>command(async()=>{if(!session)return;await api(`/sessions/${session.session_id}/${action}`,{method:'POST'})});
  const search=()=>command(async()=>{if(!session)return;setQuery({object_class:objectFilter,zone:zoneFilter});
    const params=new URLSearchParams();if(objectFilter)params.set('object_class',objectFilter);if(zoneFilter)params.set('zone',zoneFilter);
    const result=await api<{items:Row[]}>(`/sessions/${session.session_id}/frames?${params}`);setFrames(result.items)});
  const selectFrame=async(fid:string)=>{try{setDetail(await api<Row>(`/sessions/${session?.session_id}/frames/${fid}`))}catch(e){setNotice(String(e))}};
  return <div className="app"><aside><a className="brand" href="#main"><span className="mark">S</span>Sentinel AI</a><p className="subtitle">Security intelligence</p>
    <nav aria-label="Workspaces">{['Monitor','Incidents','Memory + Ask','Evaluation'].map(n=><button key={n} aria-current={view===n?'page':undefined} onClick={()=>setView(n)}>{n}</button>)}</nav>
    <div className="sidebar-note">Phase 1 · SIMULATED FRAME STREAM<br/><span>Local development</span></div></aside>
    <main id="main"><header><div><p className="eyebrow">{view==='Monitor'?'SIMULATED FRAME STREAM':'Engineering preview'}</p><h1>{view}</h1></div><span className={`tag ${connected?'connected':'disconnected'}`}>{connected?'Backend connected':'Backend disconnected'}</span></header>
    {notice&&<p role="alert" className="notice">{notice}</p>}
    {view==='Monitor'?<>
      <section className="connection"><div><h2>Replay control</h2><p>{session?`State: ${session.state} · ${session.indexed}/${session.total_inputs} indexed`:'Select a development scenario to begin.'}</p>
        {session&&<p>Virtual event time: {session.virtual_event_time??'Not started'} · Replay speed: {session.replay_speed}×</p>}
        {session&&<p>Received {session.received} · Duplicates {session.duplicates} · Rejected {session.rejected} · Failed {session.failed} · Telemetry {session.telemetry_count??0} · Observations {session.observation_count??0}</p>}</div>
        <div className="controls"><label>Development scenario<select value={selected} onChange={e=>setSelected(e.target.value)}>{scenarios.map(s=><option key={s.scenario_id} value={s.scenario_id}>{s.name} ({s.input_frames} input frames)</option>)}</select></label>
        <label>Execution mode<select value={session?.execution_mode??executionMode} disabled={!!session} onChange={e=>setExecutionMode(e.target.value as typeof executionMode)}><option value="deterministic">Deterministic · no event pacing</option><option value="accelerated">Accelerated · 60×</option><option value="realtime">Real-time · 1×</option></select></label>
          <button disabled={busy||!connected} onClick={create}>Create session</button>
          {session&&<><button disabled={busy||session.state!=='created'} onClick={()=>replay('replay')}>Start replay</button>
            <button disabled={busy||session.state!=='running'} onClick={()=>replay('pause')}>Pause</button>
            <button disabled={busy||!['paused','interrupted','failed'].includes(session.state)} onClick={()=>replay('resume')}>Resume</button></>}</div>
      </section>
      <div className="monitor-grid"><section className="workspace"><p className="eyebrow">Selected persisted frame</p>{detail?<><h2>{detail.frame_id}</h2><p>{detail.description||'No description supplied.'}</p><p>Event: {detail.event_time} · Ingested: {detail.ingested_at}</p>
        <h3>Parsed observations</h3>{detail.observations?.length?<ul>{detail.observations.map((o:Row)=><li key={o.observation_id}>{o.object_class}{o.colour?` · ${o.colour}`:''}{o.zone_id?` · ${o.zone_id}`:''} · {o.extraction_method}{o.track_id?` · source hint ${o.track_id}`:''}</li>)}</ul>:<p>No supported objects in this frame.</p>}
        <h3>Associated telemetry</h3>{detail.telemetry? <p>{detail.telemetry.latitude??'Unknown latitude'}, {detail.telemetry.longitude??'unknown longitude'} · {detail.telemetry.altitude_agl_m??'unknown'} m AGL · {detail.telemetry_status} ({detail.telemetry_age_seconds}s old)</p>:<p>Unknown · {detail?.telemetry_status??'No selected frame'}; location is not inferred.</p>}
        <p>Ordering: {detail.ordering_status} · {detail.analysis_status}</p></>:<p>{frames.length?'Select an indexed frame to inspect its evidence.':session?'Replay has not indexed a frame yet.':'Create a session to inspect persisted frames.'}</p>}</section>
      <section className="workspace"><p className="eyebrow">Persistent frame index · {frames.length} shown</p><div className="table-wrap"><table><thead><tr><th>Event time</th><th>Frame</th><th>Objects</th><th>Telemetry</th></tr></thead><tbody>{frames.map(f=><tr key={f.frame_id}><td>{f.event_time}</td><td><button className="text-button" onClick={()=>selectFrame(f.frame_id)}>{f.frame_id}</button></td><td>{f.observations?.map((o:Row)=>o.object_class).join(', ')||'None'}</td><td>{f.telemetry_status}</td></tr>)}</tbody></table>{!frames.length&&<p>No indexed frames yet.</p>}</div></section></div>
    </>:view==='Memory + Ask'?<><section className="connection"><h2>Frame search</h2><p>Search uses persisted observations. Ask AI is planned and does not produce answers.</p>
      <div className="controls"><label>Object type<select value={objectFilter} onChange={e=>setObjectFilter(e.target.value)}><option value="">Any</option>{['person','car','truck','vehicle','unknown'].map(x=><option key={x}>{x}</option>)}</select></label>
      <label>Observed zone<input value={zoneFilter} onChange={e=>setZoneFilter(e.target.value)} placeholder="main_gate"/></label><button disabled={!session||busy} onClick={search}>Search current session</button></div>
      {query.object_class||query.zone?<p>Filters: {query.object_class||'any object'} · {query.zone||'any zone'}</p>:null}
      <ul>{frames.map(f=><li key={f.frame_id}><button className="text-button" onClick={()=>selectFrame(f.frame_id)}>{f.frame_id} · {f.event_time}</button> · {f.observations?.map((o:Row)=>`${o.object_class}${o.zone_id?` @ ${o.zone_id}`:''}`).join(', ')||'No analysed observations'}</li>)}</ul>
      <p>Conversational Ask is not implemented.</p></section></>:<section className="workspace"><div className="placeholder-symbol">□</div><p className="eyebrow">Planned workspace</p><h2>{view} is not available yet</h2><p>{view==='Incidents'?'Policy alerts are a future phase.': 'Evaluation runs are a future phase.'}</p></section>}
    <footer>Stored observations describe simulated text input; they are not computer vision. <span>Temporal events, alerts and AI investigation are not running.</span></footer></main></div>;
}
createRoot(document.getElementById('root')!).render(<StrictMode><App/></StrictMode>);

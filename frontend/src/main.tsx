import { StrictMode, useCallback, useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { fetchHealth, type Health } from './health';
import { AgentWorkspace } from './AgentWorkspace';
import { EvaluationWorkspace } from './EvaluationWorkspace';
import './styles.css';

type Row = Record<string, any>;
type Scenario = {scenario_id:string;name:string;input_frames:number};
class ApiError extends Error{constructor(message:string,readonly status:number,readonly retryAfterSeconds:number|undefined){super(message)}}
async function api<T=Row>(path:string,init?:RequestInit):Promise<T>{
  const response=await fetch(`/api${path}`,{...init,headers:{'content-type':'application/json',...init?.headers}});
  if(!response.ok){const body=await response.json().catch(()=>null);const value=Number(response.headers.get('retry-after'));throw new ApiError(body?.error?.message??`HTTP ${response.status}`,response.status,Number.isFinite(value)&&value>0?value:undefined)}
  return response.json() as Promise<T>;
}

function App(){
  const[view,setView]=useState('Monitor');const[health,setHealth]=useState<Health|null>(null);const[connected,setConnected]=useState(false);
  const[scenarios,setScenarios]=useState<Scenario[]>([]);const[selected,setSelected]=useState('normal_daytime');
  const[executionMode,setExecutionMode]=useState<'deterministic'|'realtime'|'accelerated'>('deterministic');
  const[session,setSession]=useState<Row|null>(null);const[frames,setFrames]=useState<Row[]>([]);
  const activeSessionId=useRef<string|undefined>(undefined);
  const[detail,setDetail]=useState<Row|null>(null);const[notice,setNotice]=useState('');const[busy,setBusy]=useState(false);
  const[tracks,setTracks]=useState<Row[]>([]);const[events,setEvents]=useState<Row[]>([]);
  const[trackDetail,setTrackDetail]=useState<Row|null>(null);const[trackEvidence,setTrackEvidence]=useState<Row[]>([]);
  const[incidentRows,setIncidentRows]=useState<Row[]>([]);const[incidentCounts,setIncidentCounts]=useState<Record<string,number>>({});
  const[incidentDetail,setIncidentDetail]=useState<Row|null>(null);const[incidentEvidence,setIncidentEvidence]=useState<Row[]>([]);
  const[incidentLoaded,setIncidentLoaded]=useState(false);const[incidentStateFilter,setIncidentStateFilter]=useState('');const[incidentSeverityFilter,setIncidentSeverityFilter]=useState('');
  const[objectFilter,setObjectFilter]=useState('');const[zoneFilter,setZoneFilter]=useState('');const[query,setQuery]=useState({object_class:'',zone:''});
  const load=useCallback(async()=>{
    const h=await fetchHealth(undefined,'/api/health');setHealth(h);setConnected(true);
    if(!scenarios.length){const s=await api<{items:Scenario[]}>('/scenarios');setScenarios(s.items)}
    if(!session?.session_id){const saved=await api<{items:Row[]}>('/sessions');if(saved.items[0]&&!activeSessionId.current){activeSessionId.current=saved.items[0].session_id;setSession(saved.items[0]);return saved.items[0].state}return undefined}
    let currentState=session?.state;
    if(session?.session_id){const requestedSessionId=session.session_id;
      if(activeSessionId.current&&activeSessionId.current!==requestedSessionId)return undefined;
      const p=await api<Row>(`/sessions/${requestedSessionId}/progress`);
      if(activeSessionId.current&&activeSessionId.current!==requestedSessionId)return undefined;
      activeSessionId.current=requestedSessionId;setSession(p);
      currentState=p.state;
      // Progress is the only request needed while replay commits. Loading full
      // evidence, tracks and events every second needlessly consumes the shared
      // per-IP request budget during sustained replay.
      if(p.state==='running')return currentState;
      const f=await api<{items:Row[]}>(`/sessions/${requestedSessionId}/frames?limit=50`);
      if(activeSessionId.current!==requestedSessionId)return undefined;
      setFrames(f.items);
      if(view==='Monitor'){
        const[t,e]=await Promise.all([api<{items:Row[]}>(`/sessions/${requestedSessionId}/tracks?limit=100`),api<{items:Row[]}>(`/sessions/${requestedSessionId}/events?limit=100`)]);
        if(activeSessionId.current!==requestedSessionId)return undefined;
        setTracks(t.items);setEvents(e.items);
      }else if(view==='Incidents'){
        const states=['active','uncertain','stale','resolved'];
        const pages=await Promise.all(states.map(state=>api<{items:Row[];total:number}>(`/sessions/${requestedSessionId}/alerts?state=${state}&limit=100`)));
        if(activeSessionId.current!==requestedSessionId)return undefined;
        setIncidentCounts(Object.fromEntries(states.map((state,i)=>[state,pages[i].total])));
        setIncidentRows(pages.flatMap(page=>page.items).sort((a,b)=>b.triggered_at.localeCompare(a.triggered_at)));
        setIncidentLoaded(true);
      }else if(view==='Memory + Ask'){
        const e=await api<{items:Row[]}>(`/sessions/${requestedSessionId}/events?limit=100`);
        if(activeSessionId.current!==requestedSessionId)return undefined;
        setEvents(e.items);
      }}
    return currentState;
  },[session?.session_id,scenarios.length,view]);
  useEffect(()=>{let stopped=false;let timer:ReturnType<typeof setTimeout>;
    const poll=async()=>{
      let replayState:string|undefined;let retryDelay:number|undefined;
      try{replayState=await load();if(!stopped)setNotice('')}catch(error){if(!stopped){setConnected(false);setHealth(null);setNotice(error instanceof Error?error.message:'Backend unavailable')}
        if(error instanceof ApiError&&error.status===429)retryDelay=Math.max(15000,(error.retryAfterSeconds??15)*1000)}
      finally{if(!stopped)timer=setTimeout(poll,retryDelay??(replayState==='running'?3000:15000))}};
    void poll();return()=>{stopped=true;clearTimeout(timer)};},[load]);
  const command=async(fn:()=>Promise<void>)=>{setBusy(true);setNotice('');try{await fn();await load()}catch(e){setNotice(e instanceof Error?e.message:'Request failed')}finally{setBusy(false)}};
  const create=()=>command(async()=>{const made=await api<Row>('/sessions',{method:'POST',body:JSON.stringify({scenario_id:selected,replay_speed:60,execution_mode:executionMode})});activeSessionId.current=made.session_id;setSession(made);setDetail(null);setIncidentDetail(null);setIncidentEvidence([]);setIncidentLoaded(false);setFrames([])});
  const replay=(action:string)=>command(async()=>{if(!session)return;await api(`/sessions/${session.session_id}/${action}`,{method:'POST'})});
  const search=()=>command(async()=>{if(!session)return;setQuery({object_class:objectFilter,zone:zoneFilter});
    const params=new URLSearchParams();if(objectFilter)params.set('object_class',objectFilter);if(zoneFilter)params.set('zone',zoneFilter);
    const result=await api<{items:Row[]}>(`/sessions/${session.session_id}/frames?${params}`);setFrames(result.items)});
  const selectFrame=async(fid:string)=>{try{setDetail(await api<Row>(`/sessions/${session?.session_id}/frames/${fid}`))}catch(e){setNotice(String(e))}};
  const selectTrack=async(id:string)=>{try{const[t,e]=await Promise.all([api<Row>(`/sessions/${session?.session_id}/tracks/${id}`),api<{items:Row[]}>(`/sessions/${session?.session_id}/tracks/${id}/evidence?limit=100`)]);setTrackDetail(t);setTrackEvidence(e.items)}catch(e){setNotice(e instanceof Error?e.message:'Could not load track history')}};
  const selectIncident=async(id:string)=>{try{const[a,e]=await Promise.all([api<Row>(`/sessions/${session?.session_id}/alerts/${id}`),api<{items:Row[]}>(`/sessions/${session?.session_id}/alerts/${id}/evidence?limit=100`)]);setIncidentDetail(a);setIncidentEvidence(e.items)}catch(e){setNotice(e instanceof Error?e.message:'Could not load incident evidence')}};
  const searchEvents=()=>command(async()=>{if(!session)return;const params=new URLSearchParams();if(objectFilter)params.set('object_class',objectFilter);if(zoneFilter)params.set('zone',zoneFilter);const found=await api<{items:Row[]}>(`/sessions/${session.session_id}/events?${params}`);setEvents(found.items)});
  const visibleIncidents=incidentRows.filter(item=>(!incidentStateFilter||item.state===incidentStateFilter)&&(!incidentSeverityFilter||item.severity===incidentSeverityFilter));
  return <div className="app"><aside><a className="brand" href="#main"><span className="mark">S</span>Sentinel AI</a><p className="subtitle">Security intelligence</p>
    <nav aria-label="Workspaces">{['Monitor','Incidents','Memory + Ask','Evaluation'].map(n=><button key={n} aria-current={view===n?'page':undefined} onClick={()=>setView(n)}>{n}</button>)}</nav>
    <div className="sidebar-note">LOCAL REPLAY · SIMULATION<br/><span>Backend-derived evidence</span></div></aside>
    <main id="main"><header><div><p className="eyebrow">{view==='Monitor'?'Synthetic replay · persisted evidence':'Security intelligence workspace'}</p><h1>{view}</h1></div><span className={`tag ${connected?'connected':'disconnected'}`}>{connected?'Backend connected':'Backend disconnected'}</span></header>
    {notice&&<p role="alert" className="notice">{notice}</p>}
    {view==='Monitor'?<>
      <section className="workspace monitor-control"><div className="monitor-control-head"><div><p className="eyebrow">Replay session</p><h2>{session?'Session controls':'Choose a replay'}</h2><p>{session?`Session ${session.session_id}`:'Run a synthetic scenario through the persisted replay pipeline.'}</p></div><span className={`status-pill ${session?.state==='running'?'running':''}`}>{session?.state??(connected?'Ready':'Disconnected')}</span></div>
        <div className="monitor-controls"><label>Scenario<select value={session&&['created','running','paused','interrupted'].includes(session.state)?session.scenario_id:selected} disabled={busy||session?.state==='running'} onChange={e=>setSelected(e.target.value)}>{scenarios.map(s=><option key={s.scenario_id} value={s.scenario_id}>{s.name} · {s.input_frames} frames</option>)}</select></label>
        <label>Execution mode<select value={session&&['created','running','paused','interrupted'].includes(session.state)?session.execution_mode:executionMode} disabled={busy||session?.state==='running'||session?.state==='paused'} onChange={e=>setExecutionMode(e.target.value as typeof executionMode)}><option value="deterministic">Deterministic · virtual time</option><option value="accelerated">Accelerated · 60×</option><option value="realtime">Real-time · 1×</option></select></label>
          <div className="replay-actions"><button className="primary-action" disabled={busy||!connected||session?.state==='running'} onClick={create}>{busy&&!session?'Creating…':'Create session'}</button>
          {session&&<><button className="primary-action" disabled={busy||session.state!=='created'} onClick={()=>replay('replay')}>Start replay</button><button disabled={busy||session.state!=='running'} onClick={()=>replay('pause')}>Pause</button><button disabled={busy||!['paused','interrupted','failed'].includes(session.state)} onClick={()=>replay('resume')}>Resume</button></>}</div></div>
        {!session&&<p className="help-text">Create a session to enable replay controls and load persisted evidence.</p>}
        {session&&<div className="replay-progress"><div><strong>{session.state==='completed'?'Replay complete':session.state==='running'?'Replay in progress':session.state==='paused'?'Replay paused':session.state==='failed'?'Replay failed':session.state==='interrupted'?'Replay interrupted':'Replay ready'}</strong><span>{session.indexed??0} / {session.total_inputs??0} frames indexed</span></div><progress value={session.indexed??0} max={session.total_inputs||1}/><p>Virtual event time: {session.virtual_event_time??'Not started'} <span>·</span> replay speed {session.replay_speed}×</p></div>}
      </section>
      <section className="monitor-metrics" aria-label="Replay statistics">{[['Frames indexed',session?.indexed??0],['Observations',session?.observation_count??0],['Telemetry samples',session?.telemetry_count??0],['Duplicate inputs',session?.duplicates??0]].map(([label,value])=><article className="metric-card" key={String(label)}><span>{label}</span><strong>{value}</strong></article>)}</section>
      {session&&<p className="monitor-receipts">Ingest receipts · received {session.received??0} · rejected {session.rejected??0} · failed {session.failed??0}</p>}
      <div className="monitor-grid"><section className="workspace temporal-panel"><div className="panel-heading"><div><p className="eyebrow">Session context</p><h2>Temporal activity</h2></div><span className="status-pill">{tracks.filter(t=>t.state==='active').length} active tracks</span></div>
        {tracks.filter(t=>t.state==='active').length?<ul className="activity-list">{tracks.filter(t=>t.state==='active').slice(0,8).map(t=><li key={t.track_id}><button className="text-button" onClick={()=>void selectTrack(t.track_id)}>{t.object_class} · {t.track_id} · {t.latest_zone??'zone unknown'} · last observed {t.last_seen}</button></li>)}</ul>:<p className="empty-state">{session?.state==='running'?'Waiting for persisted track observations…':'No temporal tracks yet. Choose a scenario and start replay.'}</p>}
        {events.length?<ol className="activity-list">{events.slice(-8).reverse().map(e=><li key={e.event_id}>{e.object_class} at {e.zone_id??'unknown zone'} · {e.state} · {e.supported_duration_seconds}s supported</li>)}</ol>:null}
        {trackDetail&&<div className="evidence-panel"><h3>Track history · {trackDetail.track_id}</h3><p>Association: {trackDetail.association_provenance} · {trackDetail.state} · {trackDetail.first_seen} to {trackDetail.last_seen}</p><ol>{trackEvidence.map(item=><li key={item.observation_id}><button className="text-button" onClick={()=>void selectFrame(item.frame_id)}>{item.frame_id} · {item.event_time}</button> · {item.observation.object_class} · {item.observation.zone_id??'zone unknown'}</li>)}</ol></div>}</section>
      <section className="workspace"><div className="panel-heading"><div><p className="eyebrow">Selected persisted frame</p><h2>{detail?detail.frame_id:'Frame evidence'}</h2></div></div>{detail?<><p>{detail.description||'No description supplied.'}</p><p>Event: {detail.event_time} · Ingested: {detail.ingested_at}</p>
        <h3>Parsed observations</h3>{detail.observations?.length?<ul>{detail.observations.map((o:Row)=><li key={o.observation_id}>{o.object_class}{o.colour?` · ${o.colour}`:''}{o.zone_id?` · ${o.zone_id}`:''} · {o.extraction_method}{o.track_id?` · source hint ${o.track_id}`:''}</li>)}</ul>:<p>No supported objects in this frame.</p>}
        <h3>Associated telemetry</h3>{detail.telemetry? <p>{detail.telemetry.latitude??'Unknown latitude'}, {detail.telemetry.longitude??'unknown longitude'} · {detail.telemetry.altitude_agl_m??'unknown'} m AGL · {detail.telemetry_status} ({detail.telemetry_age_seconds}s old)</p>:<p>Unknown · {detail?.telemetry_status??'No selected frame'}; location is not inferred.</p>}
        <p>Ordering: {detail.ordering_status} · {detail.analysis_status}</p></>:<p className="empty-state">{frames.length?'Select an indexed frame to inspect its observations and telemetry.':session?.state==='running'?'Frames will appear as replay commits them.':'No frame selected. Start a replay to populate frame evidence.'}</p>}</section>
      <section className="workspace"><div className="panel-heading"><div><p className="eyebrow">Persisted frame index</p><h2>Frame evidence <span className="count-badge">{frames.length} shown</span></h2></div></div><div className="table-wrap"><table><thead><tr><th>Event time</th><th>Frame</th><th>Objects</th><th>Telemetry</th></tr></thead><tbody>{frames.map(f=><tr key={f.frame_id}><td>{f.event_time}</td><td><button className="text-button" onClick={()=>selectFrame(f.frame_id)}>{f.frame_id}</button></td><td>{f.observations?.map((o:Row)=>o.object_class).join(', ')||'None'}</td><td>{f.telemetry_status}</td></tr>)}</tbody></table>{!frames.length&&<p className="empty-state">{session?.state==='running'?'Waiting for indexed frames…':'No frame evidence yet.'}</p>}</div></section></div>
    </>:view==='Incidents'?<>
      <section className="connection incident-overview"><h2>Persisted incident overview</h2><p>Deterministic policy alerts remain independent of AI provider availability.</p>
        <div className="incident-counts">{['active','uncertain','stale','resolved'].map(s=><div key={s}><strong>{incidentLoaded?(incidentCounts[s]??0):'—'}</strong><span>{s}</span></div>)}</div>
        <div className="incident-grid"><section className="workspace"><h3>Incident timeline</h3><div className="controls"><label>Lifecycle<select value={incidentStateFilter} onChange={e=>setIncidentStateFilter(e.target.value)}><option value="">All states</option>{['active','uncertain','stale','resolved'].map(s=><option key={s}>{s}</option>)}</select></label><label>Severity<select value={incidentSeverityFilter} onChange={e=>setIncidentSeverityFilter(e.target.value)}><option value="">All severities</option>{['info','warning','critical'].map(s=><option key={s}>{s}</option>)}</select></label></div>{!session?<p>Create a replay session to view its persisted incidents.</p>:!connected?<p>Disconnected. Incident data will reload when the backend responds.</p>:!incidentLoaded?<p>Loading persisted incidents…</p>:visibleIncidents.length?<ol>{visibleIncidents.map(a=><li key={a.alert_id}><button className="text-button" onClick={()=>void selectIncident(a.alert_id)}>{a.policy.policy_id} v{a.policy_version} · {a.state} · {a.severity}</button><p>{a.triggered_at} · {a.object_class} · {a.zone_id??'zone unknown'} · {a.supported_duration_seconds}s supported</p></li>)}</ol>:<p>No policy alerts match this session and filter.</p>}</section>
        <section className="workspace"><h3>Selected incident</h3>{incidentDetail?<><p><strong>{incidentDetail.policy.policy_id} v{incidentDetail.policy_version}</strong> · {incidentDetail.severity} · {incidentDetail.state}</p><p>{incidentDetail.reason}</p><dl><dt>First active</dt><dd>{incidentDetail.triggered_at}</dd><dt>Last supported observation</dt><dd>{incidentDetail.last_supported_at}</dd><dt>Supported duration</dt><dd>{incidentDetail.supported_duration_seconds} seconds</dd><dt>Policy timezone</dt><dd>{incidentDetail.policy.property_timezone}</dd><dt>Zone / class</dt><dd>{incidentDetail.zone_id??'Unknown'} / {incidentDetail.object_class}</dd><dt>Uncertainty</dt><dd>{incidentDetail.uncertainties?.join(', ')||'No recorded temporal uncertainty'}</dd><dt>Resolution reason</dt><dd>{incidentDetail.resolution_reason??'Not resolved'}</dd></dl><h4>Supporting frame evidence</h4>{incidentEvidence.length?<ol className="incident-evidence-list">{incidentEvidence.map(e=><li key={e.observation_id}><button className="text-button" onClick={()=>void selectFrame(e.frame_id)}>{e.frame_id} · {e.event_time} · offset {e.source_offset_seconds}s</button><p>{e.description||'No frame description'}</p></li>)}</ol>:<p>No linked evidence records.</p>}{detail&&<div className="workspace"><h4>Inspected frame {detail.frame_id}</h4><p>{detail.event_time} · {detail.description}</p><p>{detail.observations?.map((o:Row)=>o.object_class).join(', ')}</p></div>}</>:<p>Select a persisted alert to inspect its policy, timeline, uncertainty and frame evidence.</p>}</section><AgentWorkspace key={session?.session_id??'no-session'} sessionId={session?.session_id} alertId={incidentDetail?.alert_id} frameDetail={detail} onInspect={id=>void selectFrame(id)}/></div>
      </section>
    </>:view==='Memory + Ask'?<><section className="connection memory-overview"><h2>Persistent memory search</h2><p>Search uses persisted observations and temporal visits.</p>
      <div className="controls"><label>Object type<select value={objectFilter} onChange={e=>setObjectFilter(e.target.value)}><option value="">Any</option>{['person','car','truck','vehicle','unknown'].map(x=><option key={x}>{x}</option>)}</select></label>
      <label>Observed zone ID<input value={zoneFilter} onChange={e=>setZoneFilter(e.target.value)} placeholder="gate"/></label><button className="primary-action" disabled={!session||busy} onClick={search}>{busy?'Searching…':'Search frames'}</button><button disabled={!session||busy} onClick={searchEvents}>Search events</button></div>
      {query.object_class||query.zone?<p>Filters: {query.object_class||'any object'} · {query.zone||'any zone'}</p>:null}
      <div className="memory-results-grid"><section><h3>Persisted temporal events</h3>{events.length?<ul className="memory-events">{events.map(e=><li key={e.event_id}><strong>{e.object_class} · {e.zone_id??'unknown zone'} · {e.state}</strong><span>{e.supported_duration_seconds}s supported · {e.started_at}</span></li>)}</ul>:<p className="empty-state">{busy?'Searching persisted event history…':query.zone||query.object_class?'No temporal events match these filters.':'No persisted temporal events for this session yet.'}</p>}</section>
      <section><h3>Timestamped frame results</h3>{frames.length?<ul className="memory-frame-list">{frames.map(f=><li key={f.frame_id}><button className="text-button" onClick={()=>selectFrame(f.frame_id)}>{f.frame_id} · {f.event_time}</button><span>{f.observations?.map((o:Row)=>`${o.object_class}${o.zone_id?` @ ${o.zone_id}`:''}`).join(', ')||'No analysed observations'}</span></li>)}</ul>:<p className="empty-state">{busy?'Searching persisted frames…':query.zone||query.object_class?'No frames match these filters.':'No frame results yet. Run a replay or search this session.'}</p>}</section></div>
      <AgentWorkspace key={session?.session_id??'no-session'} sessionId={session?.session_id} frameDetail={detail} onInspect={id=>void selectFrame(id)}/></section></>:<EvaluationWorkspace/>}
    <footer>Stored observations describe simulated text input; they are not computer vision. <span>Deterministic alerts stay operational if the AI provider is unavailable.</span></footer></main></div>;
}
createRoot(document.getElementById('root')!).render(<StrictMode><App/></StrictMode>);

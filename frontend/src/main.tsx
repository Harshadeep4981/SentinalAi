import { StrictMode, useCallback, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { fetchHealth, type Health } from './health';
import { AgentWorkspace } from './AgentWorkspace';
import { EvaluationWorkspace } from './EvaluationWorkspace';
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
  const[tracks,setTracks]=useState<Row[]>([]);const[events,setEvents]=useState<Row[]>([]);
  const[trackDetail,setTrackDetail]=useState<Row|null>(null);const[trackEvidence,setTrackEvidence]=useState<Row[]>([]);
  const[incidentRows,setIncidentRows]=useState<Row[]>([]);const[incidentCounts,setIncidentCounts]=useState<Record<string,number>>({});
  const[incidentDetail,setIncidentDetail]=useState<Row|null>(null);const[incidentEvidence,setIncidentEvidence]=useState<Row[]>([]);
  const[incidentLoaded,setIncidentLoaded]=useState(false);const[incidentStateFilter,setIncidentStateFilter]=useState('');const[incidentSeverityFilter,setIncidentSeverityFilter]=useState('');
  const[objectFilter,setObjectFilter]=useState('');const[zoneFilter,setZoneFilter]=useState('');const[query,setQuery]=useState({object_class:'',zone:''});
  const load=useCallback(async()=>{
    const h=await fetchHealth(undefined,'/api/health');setHealth(h);setConnected(true);
    if(!scenarios.length){const s=await api<{items:Scenario[]}>('/scenarios');setScenarios(s.items)}
    if(!session?.session_id){const saved=await api<{items:Row[]}>('/sessions');if(saved.items[0]){setSession(saved.items[0]);return saved.items[0].state}}
    let currentState=session?.state;
    if(session?.session_id){const p=await api<Row>(`/sessions/${session.session_id}/progress`);setSession(p);
      currentState=p.state;
      const f=await api<{items:Row[]}>(`/sessions/${session.session_id}/frames?limit=50`);
      setFrames(f.items);
      if(view==='Monitor'){
        const[t,e]=await Promise.all([api<{items:Row[]}>(`/sessions/${session.session_id}/tracks?limit=100`),api<{items:Row[]}>(`/sessions/${session.session_id}/events?limit=100`)]);
        setTracks(t.items);setEvents(e.items);
      }else if(view==='Incidents'){
        const states=['active','uncertain','stale','resolved'];
        const pages=await Promise.all(states.map(state=>api<{items:Row[];total:number}>(`/sessions/${session.session_id}/alerts?state=${state}&limit=100`)));
        setIncidentCounts(Object.fromEntries(states.map((state,i)=>[state,pages[i].total])));
        setIncidentRows(pages.flatMap(page=>page.items).sort((a,b)=>b.triggered_at.localeCompare(a.triggered_at)));
        setIncidentLoaded(true);
      }else if(view==='Memory + Ask'){
        const e=await api<{items:Row[]}>(`/sessions/${session.session_id}/events?limit=100`);setEvents(e.items);
      }}
    return currentState;
  },[session?.session_id,scenarios.length,view]);
  useEffect(()=>{let stopped=false;let timer:ReturnType<typeof setTimeout>;
    const poll=async()=>{
      let replayState:string|undefined;
      try{replayState=await load();if(!stopped)setNotice('')}catch(error){if(!stopped){setConnected(false);setHealth(null);setNotice(error instanceof Error?error.message:'Backend unavailable')}}
      finally{if(!stopped)timer=setTimeout(poll,replayState==='running'?1000:5000)}};
    void poll();return()=>{stopped=true;clearTimeout(timer)};},[load]);
  const command=async(fn:()=>Promise<void>)=>{setBusy(true);setNotice('');try{await fn();await load()}catch(e){setNotice(e instanceof Error?e.message:'Request failed')}finally{setBusy(false)}};
  const create=()=>command(async()=>{const made=await api<Row>('/sessions',{method:'POST',body:JSON.stringify({scenario_id:selected,replay_speed:60,execution_mode:executionMode})});setSession(made);setDetail(null);setIncidentDetail(null);setIncidentEvidence([]);setIncidentLoaded(false);setFrames([])});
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
      <section className="workspace"><h2>Live temporal context</h2><p>{tracks.filter(t=>t.state==='active').length} active session tracks · {events.length} persisted visits/events shown</p>
        <ul>{tracks.filter(t=>t.state==='active').slice(0,8).map(t=><li key={t.track_id}><button className="text-button" onClick={()=>void selectTrack(t.track_id)}>{t.object_class} · {t.track_id} · {t.latest_zone??'zone unknown'} · last observed {t.last_seen}</button></li>)}</ul>
        <ul>{events.slice(-8).reverse().map(e=><li key={e.event_id}>{e.object_class} at {e.zone_id??'unknown zone'} · {e.state} · {e.supported_duration_seconds}s supported</li>)}</ul>
        {trackDetail&&<div><h3>Track history · {trackDetail.track_id}</h3><p>Association: {trackDetail.association_provenance} · {trackDetail.state} · {trackDetail.first_seen} to {trackDetail.last_seen}</p><ol>{trackEvidence.map(item=><li key={item.observation_id}><button className="text-button" onClick={()=>void selectFrame(item.frame_id)}>{item.frame_id} · {item.event_time}</button> · {item.observation.object_class} · {item.observation.zone_id??'zone unknown'}</li>)}</ol></div>}
        {!tracks.length&&<p>No persisted tracks yet. Simulation only; no visual tracker is installed.</p>}</section>
      <div className="monitor-grid"><section className="workspace"><p className="eyebrow">Selected persisted frame</p>{detail?<><h2>{detail.frame_id}</h2><p>{detail.description||'No description supplied.'}</p><p>Event: {detail.event_time} · Ingested: {detail.ingested_at}</p>
        <h3>Parsed observations</h3>{detail.observations?.length?<ul>{detail.observations.map((o:Row)=><li key={o.observation_id}>{o.object_class}{o.colour?` · ${o.colour}`:''}{o.zone_id?` · ${o.zone_id}`:''} · {o.extraction_method}{o.track_id?` · source hint ${o.track_id}`:''}</li>)}</ul>:<p>No supported objects in this frame.</p>}
        <h3>Associated telemetry</h3>{detail.telemetry? <p>{detail.telemetry.latitude??'Unknown latitude'}, {detail.telemetry.longitude??'unknown longitude'} · {detail.telemetry.altitude_agl_m??'unknown'} m AGL · {detail.telemetry_status} ({detail.telemetry_age_seconds}s old)</p>:<p>Unknown · {detail?.telemetry_status??'No selected frame'}; location is not inferred.</p>}
        <p>Ordering: {detail.ordering_status} · {detail.analysis_status}</p></>:<p>{frames.length?'Select an indexed frame to inspect its evidence.':session?'Replay has not indexed a frame yet.':'Create a session to inspect persisted frames.'}</p>}</section>
      <section className="workspace"><p className="eyebrow">Persistent frame index · {frames.length} shown</p><div className="table-wrap"><table><thead><tr><th>Event time</th><th>Frame</th><th>Objects</th><th>Telemetry</th></tr></thead><tbody>{frames.map(f=><tr key={f.frame_id}><td>{f.event_time}</td><td><button className="text-button" onClick={()=>selectFrame(f.frame_id)}>{f.frame_id}</button></td><td>{f.observations?.map((o:Row)=>o.object_class).join(', ')||'None'}</td><td>{f.telemetry_status}</td></tr>)}</tbody></table>{!frames.length&&<p>No indexed frames yet.</p>}</div></section></div>
    </>:view==='Incidents'?<>
      <section className="connection incident-overview"><h2>Persisted incident overview</h2><p>Deterministic policy alerts remain independent of AI provider availability.</p>
        <div className="incident-counts">{['active','uncertain','stale','resolved'].map(s=><div key={s}><strong>{incidentLoaded?(incidentCounts[s]??0):'—'}</strong><span>{s}</span></div>)}</div>
        <div className="incident-grid"><section className="workspace"><h3>Incident timeline</h3><div className="controls"><label>Lifecycle<select value={incidentStateFilter} onChange={e=>setIncidentStateFilter(e.target.value)}><option value="">All states</option>{['active','uncertain','stale','resolved'].map(s=><option key={s}>{s}</option>)}</select></label><label>Severity<select value={incidentSeverityFilter} onChange={e=>setIncidentSeverityFilter(e.target.value)}><option value="">All severities</option>{['info','warning','critical'].map(s=><option key={s}>{s}</option>)}</select></label></div>{!session?<p>Create a replay session to view its persisted incidents.</p>:!connected?<p>Disconnected. Incident data will reload when the backend responds.</p>:!incidentLoaded?<p>Loading persisted incidents…</p>:visibleIncidents.length?<ol>{visibleIncidents.map(a=><li key={a.alert_id}><button className="text-button" onClick={()=>void selectIncident(a.alert_id)}>{a.policy.policy_id} v{a.policy_version} · {a.state} · {a.severity}</button><p>{a.triggered_at} · {a.object_class} · {a.zone_id??'zone unknown'} · {a.supported_duration_seconds}s supported</p></li>)}</ol>:<p>No policy alerts match this session and filter.</p>}</section>
        <section className="workspace"><h3>Selected incident</h3>{incidentDetail?<><p><strong>{incidentDetail.policy.policy_id} v{incidentDetail.policy_version}</strong> · {incidentDetail.severity} · {incidentDetail.state}</p><p>{incidentDetail.reason}</p><dl><dt>First active</dt><dd>{incidentDetail.triggered_at}</dd><dt>Last supported observation</dt><dd>{incidentDetail.last_supported_at}</dd><dt>Supported duration</dt><dd>{incidentDetail.supported_duration_seconds} seconds</dd><dt>Policy timezone</dt><dd>{incidentDetail.policy.property_timezone}</dd><dt>Zone / class</dt><dd>{incidentDetail.zone_id??'Unknown'} / {incidentDetail.object_class}</dd><dt>Uncertainty</dt><dd>{incidentDetail.uncertainties?.join(', ')||'No recorded temporal uncertainty'}</dd><dt>Resolution reason</dt><dd>{incidentDetail.resolution_reason??'Not resolved'}</dd></dl><h4>Supporting frame evidence</h4>{incidentEvidence.length?<ol className="incident-evidence-list">{incidentEvidence.map(e=><li key={e.observation_id}><button className="text-button" onClick={()=>void selectFrame(e.frame_id)}>{e.frame_id} · {e.event_time} · offset {e.source_offset_seconds}s</button><p>{e.description||'No frame description'}</p></li>)}</ol>:<p>No linked evidence records.</p>}{detail&&<div className="workspace"><h4>Inspected frame {detail.frame_id}</h4><p>{detail.event_time} · {detail.description}</p><p>{detail.observations?.map((o:Row)=>o.object_class).join(', ')}</p></div>}</>:<p>Select a persisted alert to inspect its policy, timeline, uncertainty and frame evidence.</p>}</section><AgentWorkspace sessionId={session?.session_id} alertId={incidentDetail?.alert_id} frameDetail={detail} onInspect={id=>void selectFrame(id)}/></div>
      </section>
    </>:view==='Memory + Ask'?<><section className="connection memory-overview"><h2>Persistent memory search</h2><p>Search uses persisted observations and temporal visits.</p>
      <div className="controls"><label>Object type<select value={objectFilter} onChange={e=>setObjectFilter(e.target.value)}><option value="">Any</option>{['person','car','truck','vehicle','unknown'].map(x=><option key={x}>{x}</option>)}</select></label>
      <label>Observed zone<input value={zoneFilter} onChange={e=>setZoneFilter(e.target.value)} placeholder="main_gate"/></label><button disabled={!session||busy} onClick={search}>Search frames</button><button disabled={!session||busy} onClick={searchEvents}>Search events</button></div>
      {query.object_class||query.zone?<p>Filters: {query.object_class||'any object'} · {query.zone||'any zone'}</p>:null}
      <h3>Persisted temporal events</h3><ul className="memory-events">{events.map(e=><li key={e.event_id}>{e.object_class} · {e.zone_id??'unknown zone'} · {e.state} · {e.supported_duration_seconds}s · {e.started_at}</li>)}</ul>
      <ul className="memory-frame-list">{frames.map(f=><li key={f.frame_id}><button className="text-button" onClick={()=>selectFrame(f.frame_id)}>{f.frame_id} · {f.event_time}</button> · {f.observations?.map((o:Row)=>`${o.object_class}${o.zone_id?` @ ${o.zone_id}`:''}`).join(', ')||'No analysed observations'}</li>)}</ul>
      <AgentWorkspace sessionId={session?.session_id} frameDetail={detail} onInspect={id=>void selectFrame(id)}/></section></>:<EvaluationWorkspace/>}
    <footer>Stored observations describe simulated text input; they are not computer vision. <span>Deterministic alerts stay operational if the AI provider is unavailable.</span></footer></main></div>;
}
createRoot(document.getElementById('root')!).render(<StrictMode><App/></StrictMode>);

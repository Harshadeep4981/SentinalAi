import { useCallback, useEffect, useState } from 'react';

type Row = Record<string, any>;
type Catalog = {dataset_version:string;provenance:string;scope:string;scenarios:Row[];checks:Row[];unsupported:Row[];synthetic_pilot?:Row|null};
type PublicSummary = {summary_id:string;measured_at:string;scope:string;datasets:Row;variants:Row[];engineering_verification:Row;provider_evidence:Row;limitations:string[]};
async function api<T=Row>(path:string,init?:RequestInit):Promise<T>{
  const response=await fetch(`/api${path}`,{...init,headers:{'content-type':'application/json',...init?.headers}});
  if(!response.ok){const body=await response.json().catch(()=>null);throw new Error(body?.error?.message??`HTTP ${response.status}`)}
  return response.json() as Promise<T>;
}
function getChecks(expected:Row,actual:Row){
  const checks:[string,unknown,unknown][]=[];
  if(Number.isInteger(expected.unique_frames))checks.push(['Unique frames',expected.unique_frames,actual.frames]);
  if(Number.isInteger(expected.visits))checks.push(['Visits',expected.visits,actual.visits]);
  if(Number.isInteger(expected.loitering_alerts))checks.push(['Loitering alerts',expected.loitering_alerts,actual.loiteringAlerts]);
  return checks.map(([label,want,got])=>({label,expected:want,actual:got,status:want===got?'PASS':'FAIL'}));
}

export function EvaluationWorkspace(){
  const[publicResults,setPublicResults]=useState<PublicSummary|null>(null);
  const[catalog,setCatalog]=useState<Catalog|null>(null);const[provider,setProvider]=useState<Row|null>(null);
  const[scenarioId,setScenarioId]=useState('');const[session,setSession]=useState<Row|null>(null);const[progress,setProgress]=useState<Row|null>(null);
  const[events,setEvents]=useState<Row[]>([]);const[alerts,setAlerts]=useState<Row[]>([]);const[frames,setFrames]=useState<Row[]>([]);
  const[selectedEvent,setSelectedEvent]=useState<Row|null>(null);const[selectedAlert,setSelectedAlert]=useState<Row|null>(null);
  const[evidence,setEvidence]=useState<Row[]>([]);const[frameDetail,setFrameDetail]=useState<Row|null>(null);const[investigation,setInvestigation]=useState<Row|null>(null);
  const[conversation,setConversation]=useState<Row|null>(null);const[messages,setMessages]=useState<Row[]>([]);const[question,setQuestion]=useState('');
  const[summary,setSummary]=useState<Row|null>(null);
  const[error,setError]=useState('');const[loading,setLoading]=useState(true);const[busy,setBusy]=useState(false);const[startedAt,setStartedAt]=useState<number|null>(null);
  const refresh=useCallback(async()=>{
    if(!session?.session_id)return;
    const sid=session.session_id;
    const p=await api<Row>(`/sessions/${sid}/progress`);setProgress(p);
    if(!['completed','failed','interrupted'].includes(p.state))return;
    const [ev,al,fr]=await Promise.all([
      api<{items:Row[]}>(`/sessions/${sid}/events?limit=200`),
      api<{items:Row[]}>(`/sessions/${sid}/alerts?limit=200`),
      api<{items:Row[]}>(`/sessions/${sid}/frames?limit=200`)
    ]);
    setEvents([...ev.items].sort((a,b)=>a.started_at.localeCompare(b.started_at)));
    setAlerts(al.items);setFrames(fr.items);
    if(selectedAlert){const job=await api<Row>(`/sessions/${sid}/alerts/${selectedAlert.alert_id}/investigation`);setInvestigation(job)}
  },[session?.session_id,selectedAlert?.alert_id]);
  useEffect(()=>{let live=true;void (async()=>{try{
    const response=await fetch('/evaluation-summary.json');if(!response.ok)throw new Error(`Public results unavailable (HTTP ${response.status})`);
    const publicData=await response.json() as PublicSummary;if(live)setPublicResults(publicData);
    if(import.meta.env.DEV){const c=await api<Catalog>('/evaluation/scenarios');if(!live)return;setCatalog(c);
      const [a,s]=await Promise.all([api<Row>('/agent/status'),api<{items:Row[]}>('/sessions?limit=10')]);setProvider(a);
      if(s.items[0]){setSession(s.items[0]);setScenarioId(s.items[0].scenario_id)}}
  }catch(e){if(live)setError(e instanceof Error?e.message:'Evaluation results could not be loaded')}
  finally{if(live)setLoading(false)}})();
    return()=>{live=false};},[]);
  useEffect(()=>{if(!session?.session_id)return;let stopped=false;let timer:ReturnType<typeof setTimeout>;
    const poll=async()=>{try{await refresh()}catch(e){if(!stopped)setError(e instanceof Error?e.message:'Could not refresh scenario results')}
      finally{if(!stopped)timer=setTimeout(poll,progress?.state==='running'?1000:5000)}};
    void poll();return()=>{stopped=true;clearTimeout(timer)};
  },[refresh,session?.session_id,progress?.state]);
  const run=async(id:string)=>{if(busy||progress?.state==='running')return;setBusy(true);setError('');setStartedAt(performance.now());
    setEvents([]);setAlerts([]);setFrames([]);setEvidence([]);setFrameDetail(null);setInvestigation(null);setConversation(null);setMessages([]);
    setSummary(null);
    try{const made=await api<Row>('/sessions',{method:'POST',body:JSON.stringify({scenario_id:id,execution_mode:'deterministic'})});setSession(made);setScenarioId(id);
      const started=await api<Row>(`/sessions/${made.session_id}/replay`,{method:'POST'});setProgress(started);
    }catch(e){setError(e instanceof Error?e.message:'Scenario run failed to start')}finally{setBusy(false)}};
  const selectEvent=async(event:Row)=>{if(!session)return;setSelectedEvent(event);setSelectedAlert(null);
    try{const page=await api<{items:Row[]}>(`/sessions/${session.session_id}/events/${event.event_id}/evidence?limit=100`);setEvidence(page.items)}catch(e){setError(e instanceof Error?e.message:'Event evidence unavailable')}};
  const selectAlert=async(alert:Row)=>{if(!session)return;setSelectedAlert(alert);setSelectedEvent(null);
    try{const [page,job]=await Promise.all([
      api<{items:Row[]}>(`/sessions/${session.session_id}/alerts/${alert.alert_id}/evidence?limit=100`),
      api<Row>(`/sessions/${session.session_id}/alerts/${alert.alert_id}/investigation`)
    ]);setEvidence(page.items);setInvestigation(job)}catch(e){setError(e instanceof Error?e.message:'Alert evidence unavailable')}};
  const inspect=async(id:string)=>{if(!session)return;try{setFrameDetail(await api<Row>(`/sessions/${session.session_id}/frames/${id}`))}catch(e){setError(e instanceof Error?e.message:'Frame unavailable')}};
  const ask=async()=>{if(!session||!question.trim()||busy)return;setBusy(true);setError('');
    try{let conv=conversation;if(!conv){conv=await api<Row>(`/sessions/${session.session_id}/conversations`,{method:'POST'});setConversation(conv)}
      await api(`/sessions/${session.session_id}/conversations/${conv.conversation_id}/messages`,{method:'POST',body:JSON.stringify({question:question.trim()})});setQuestion('');
      for(let attempt=0;attempt<60;attempt++){const result=await api<Row>(`/sessions/${session.session_id}/conversations/${conv.conversation_id}`);setMessages(result.items);
        if(result.items.length&&['completed','degraded','stale','failed'].includes(result.items.at(-1).state))break;
        await new Promise(resolve=>setTimeout(resolve,500));}
    }catch(e){setError(e instanceof Error?e.message:'Question failed')}finally{setBusy(false)}};
  const requestSummary=async()=>{if(!session||busy)return;setBusy(true);setError('');
    try{await api(`/sessions/${session.session_id}/summary`,{method:'POST'});
      for(let attempt=0;attempt<60;attempt++){const result=await api<Row>(`/sessions/${session.session_id}/summary`);setSummary(result);
        if(result.result||['failed','stale'].includes(result.state))break;await new Promise(resolve=>setTimeout(resolve,500));}
    }catch(e){setError(e instanceof Error?e.message:'Summary request failed')}finally{setBusy(false)}};
  if(loading)return <section className="workspace"><h2>Loading Evaluation</h2><p role="status">Loading local scenario catalog…</p></section>;
  if(!catalog)return <PublicEvaluation summary={publicResults} loading={loading} error={publicResults?null:error}/>;
  const chosen=catalog?.scenarios.find(item=>item.scenario_id===scenarioId);const actual={frames:progress?.indexed??0,observations:progress?.observation_count??0,
    visits:events.filter(e=>e.event_type==='visit').length,events:events.length,alerts:alerts.length,
    loiteringAlerts:alerts.filter(a=>a.policy_id==='gate_loitering').length,duplicates:progress?.duplicates??0};
  const comparisons=getChecks(chosen?.expectation??{},actual);const runSeconds=startedAt===null?null:progress&&['completed','failed'].includes(progress.state)?((performance.now()-startedAt)/1000).toFixed(2):null;
  const pilotSplits:Row[]=catalog?.synthetic_pilot?.fixed_and_held_out??[];
  const selectedState=selectedAlert?.state??selectedEvent?.state;
  return <section className="evaluation-workspace" aria-label="Scenario Lab and evaluation">
    <section className="connection"><div><p className="eyebrow">Development contract · not independent evaluation</p><h2>Scenario Lab</h2>
      <p>Runs use the normal persisted replay pipeline. Expected values are stored separately and never passed to ingestion, policy or agent code.</p>
      {catalog&&<p>Dataset {catalog.dataset_version} · {catalog.scenarios.length} source scenarios · {catalog.scope}</p>}
    </div><div className="eval-provider"><strong>Provider</strong><p>{provider?.configured?'Configured · availability unverified':'Unavailable · deterministic fallback active'}</p></div></section>
    {error&&<p role="alert" className="notice">{error}</p>}
    {pilotSplits.length>0&&<section className="eval-card" aria-label="Synthetic comparison pilot"><h3>Frozen synthetic comparison pilot</h3>
      <p>{catalog?.synthetic_pilot?.scope}. Newly authored synthetic cases only; external validation: none. Live C: {catalog?.synthetic_pilot?.live_variant_c}.</p>
      {pilotSplits.map(split=><div key={split.split}><h4>{split.split==='fixed'?'Fixed set':'Held-out challenge, scored once'} · {split.scenario_count} scenarios</h4>
        <table><thead><tr><th>Variant</th><th>TP / FP / FN</th><th>Precision / recall</th><th>Visit MAE</th><th>Index completeness</th><th>Duplicate alerts</th><th>Latency p50 / p95 ms</th></tr></thead>
        <tbody>{[
          ['A · frame-level',split.variant_a],['B · temporal',split.variant_b],['C · deterministic fallback',split.variant_c_fallback]
        ].map(([label,metric]:any)=><tr key={label}><td>{label}</td>
          <td>{metric.alert_metrics.tp} / {metric.alert_metrics.fp} / {metric.alert_metrics.fn}</td>
          <td>{metric.alert_metrics.precision===null?'n/a':metric.alert_metrics.precision} / {metric.alert_metrics.recall===null?'n/a':metric.alert_metrics.recall}</td>
          <td>{metric.visit_count_mae??'n/a'}</td><td>{metric.indexing_completeness??'n/a'}</td>
          <td>{metric.duplicate_alerts??'n/a'}</td><td>{metric.latency_ms_p50===undefined?'n/a':`${metric.latency_ms_p50} / ${metric.latency_ms_p95}`}</td></tr>)}</tbody></table>
        {split.variant_c_fallback.evidence_refs!==undefined&&<p>C fallback evidence references found: {split.variant_c_fallback.evidence_refs_found}/{split.variant_c_fallback.evidence_refs}; model requests {split.variant_c_fallback.model_requests}, tool calls {split.variant_c_fallback.tool_calls}. This is fallback grounding, not model grounding.</p>}
      </div>)}
    </section>}
    <section className="eval-layout"><div className="eval-catalog"><h3>Implemented scenarios</h3>{catalog?.scenarios.map(item=><article className="eval-card" key={item.scenario_id}>
      <h4>{item.name}</h4><p>{item.input_frames} source frames · source {String(item.source_hash).slice(0,12)}…</p>
      <p>{JSON.stringify(item.expectation)}</p><button disabled={busy||progress?.state==='running'} onClick={()=>void run(item.scenario_id)}>Run through replay pipeline</button>
    </article>)}
      <h3>Additional checks</h3>{catalog?.checks.map(check=><article className="eval-card" key={check.check_id}><h4>{check.name}</h4><p>{check.description}</p>
        <button disabled={busy||progress?.state==='running'||!session||!['completed','failed'].includes(progress?.state)}
          onClick={()=>{setQuestion(check.question);setTimeout(()=>document.getElementById('lab-question')?.focus(),0)}}>Prepare question</button></article>)}
      <details className="eval-card"><summary>Unsupported or unavailable</summary><ul>{catalog?.unsupported.map(item=><li key={item.scenario_id}><strong>{item.scenario_id}</strong>: {item.reason}</li>)}</ul></details>
    </div>
    <div className="eval-results"><h3>Actual run</h3>{!session?<p>Create a scenario run to inspect persisted results.</p>:<>
      <dl className="eval-stats"><dt>Run/session ID</dt><dd>{session.session_id}</dd><dt>Scenario</dt><dd>{session.scenario_id}</dd>
        <dt>Status</dt><dd>{progress?.state??session.state}</dd><dt>Frames indexed</dt><dd>{actual.frames} / {progress?.total_inputs??session.total_inputs}</dd>
        <dt>Observations</dt><dd>{actual.observations}</dd><dt>Temporal events</dt><dd>{actual.events} ({actual.visits} visits)</dd>
        <dt>Alerts</dt><dd>{actual.alerts}</dd><dt>Duplicate inputs</dt><dd>{actual.duplicates}</dd><dt>Duration</dt><dd>{runSeconds===null?(progress&&['completed','failed'].includes(progress.state)?'Not measured for restored run':'In progress'):`${runSeconds} s wall time`}</dd>
      </dl>
      {comparisons.length>0&&<><h4>Development contract checks</h4><table><thead><tr><th>Measure</th><th>Expected</th><th>Actual</th><th>Result</th></tr></thead><tbody>{comparisons.map(c=><tr key={c.label}><td>{c.label}</td><td>{String(c.expected)}</td><td>{String(c.actual)}</td><td>{c.status}</td></tr>)}</tbody></table><p>These comparisons use authored development expectations; they are not independent benchmark scores.</p></>}
      {progress?.state==='running'&&<progress value={actual.frames} max={progress.total_inputs??1}/>}
      <h4>Chronological event timeline</h4>{events.length?<ol>{events.map(event=><li key={event.event_id}><button className="text-button" onClick={()=>void selectEvent(event)}>{event.started_at} · {event.object_class} · {event.zone_id??'zone unknown'} · {event.state}</button></li>)}</ol>:<p>No temporal events committed.</p>}
      <h4>Alerts</h4>{alerts.length?<ul>{alerts.map(alert=><li key={alert.alert_id}><button className="text-button" onClick={()=>void selectAlert(alert)}>{alert.triggered_at} · {alert.policy_id} v{alert.policy_version} · {alert.state} · {alert.supported_duration_seconds}s supported</button></li>)}</ul>:<p>No alerts committed.</p>}
      {selectedState&&<section className="eval-detail"><h4>{selectedAlert?'Selected alert':'Selected event'}</h4><p>{selectedAlert?.reason??selectedEvent?.event_type} · supported {selectedAlert?.supported_duration_seconds??selectedEvent?.supported_duration_seconds}s</p>
        <p>Uncertainty: {(selectedAlert?.uncertainties??selectedEvent?.uncertainties??[]).join(', ')||'none recorded'}</p>
        {selectedAlert?.policy&&<p>Policy {selectedAlert.policy_id} version {selectedAlert.policy_version} · {selectedAlert.policy.property_timezone} · {selectedAlert.policy.zone_id??selectedAlert.zone_id}</p>}
        <h5>Linked evidence</h5>{evidence.length?<ol>{evidence.map(item=><li key={item.observation_id}><button className="text-button" onClick={()=>void inspect(item.frame_id)}>{item.frame_id} · {item.event_time} · offset {item.source_offset_seconds}s</button></li>)}</ol>:<p>No linked evidence.</p>}
        {selectedAlert&&<><h5>Investigation</h5><p>{investigation?.state??'loading'} · {investigation?.result?.origin??'waiting'}</p>{investigation?.result&&<><p>{investigation.result.summary} {investigation.result.interpretation}</p><p>{investigation.result.origin==='deterministic_fallback'?'Deterministic fallback; no model response claimed.':investigation.result.provider_id?`Model-assisted · ${investigation.result.provider_id} / ${investigation.result.model_id}`:'Test-double result; not live model evidence.'}</p></>}
          <details><summary>Actual tool trace ({investigation?.trace?.length??0})</summary><ol>{investigation?.trace?.map((item:Row)=><li key={item.sequence}>{item.kind} · {item.name} · {item.status} · {item.latency_ms} ms · {item.error_code??'ok'}<pre>{JSON.stringify(item.arguments,null,2)}</pre></li>)}</ol></details></>}
      </section>}
      {frameDetail&&<section className="eval-detail"><h4>Inspected evidence frame {frameDetail.frame_id}</h4><p>{frameDetail.event_time} · {frameDetail.source_offset_seconds}s · {frameDetail.description??'No description'}</p><p>Analysis: {frameDetail.analysis_status} · telemetry: {frameDetail.telemetry_status}</p><ul>{frameDetail.observations?.map((item:Row)=><li key={item.observation_id}>{item.observation_id} · {item.object_class} · {item.zone_id??'unknown zone'}</li>)}</ul></section>}
      <h4>Contextual Ask</h4><label htmlFor="lab-question">Question</label><textarea id="lab-question" value={question} maxLength={2000} onChange={e=>setQuestion(e.target.value)} placeholder="Ask about this session's persisted evidence"/>
      <button disabled={busy||!question.trim()||!['completed','failed'].includes(progress?.state)} onClick={()=>void ask()}>Ask about this run</button>
      {messages.length>0&&<ol>{messages.slice(-2).map(message=><li key={message.message_id}><strong>{message.role} · {message.state}</strong><p>{message.content}</p><small>{message.result?.origin??'pending'}{message.result?.provider_id?` · ${message.result.provider_id}`:''}</small></li>)}</ol>}
      <h4>One-sentence session summary</h4><button disabled={busy||!['completed','failed'].includes(progress?.state)} onClick={()=>void requestSummary()}>Request summary</button>
      {summary?.result&&<p>{summary.result.origin==='deterministic_fallback'?'Deterministic fallback; no model response claimed.':`Model-assisted · ${summary.result.provider_id??'provider unknown'}`} · {summary.result.result?.answer??summary.result.answer}</p>}
      {scenarioId==='instruction_text'&&!provider?.configured&&<p>Live-model prompt-injection resistance: NOT RUN because the provider is unconfigured. Fixture processing alone does not verify model behavior.</p>}
    </>}</div></section>
  </section>;
}

function PublicEvaluation({summary,loading,error}:{summary:PublicSummary|null;loading:boolean;error:string|null}){
  if(loading)return <section className="evaluation-workspace"><section className="eval-results" aria-busy="true"><h2>Evaluation results</h2><p role="status">Loading verified aggregate evidence…</p></section></section>;
  if(!summary)return <section className="evaluation-workspace"><section className="eval-results"><h2>Public evaluation results unavailable</h2><p role="alert">{error??'The sanitized results summary could not be loaded.'}</p></section></section>;
  const a=summary.variants.find(v=>v.id==='A')!,b=summary.variants.find(v=>v.id==='B')!,c=summary.variants.find(v=>v.id==='C-fallback')!;
  const pct=(value:unknown)=>typeof value==='number'?`${(value*100).toFixed(value===1||value===0?0:1)}%`:'Not applicable';
  return <section className="evaluation-workspace public-evaluation" aria-label="Public evaluation results">
    <section className="eval-results public-eval-intro"><div><p className="eyebrow">Read-only · historical local evidence</p><h2>Evaluation results</h2><p>{summary.scope}</p></div><div className="eval-provider"><strong>Summary version</strong><p>{summary.summary_id}</p><small>Measured {summary.measured_at}; not a current hosted benchmark.</small></div></section>
    <section className="public-metrics" aria-label="Experiment coverage">
      <article className="eval-card"><strong>{summary.datasets.fixed_synthetic_scenarios}</strong><span>Fixed synthetic scenarios</span></article>
      <article className="eval-card"><strong>{summary.datasets.held_out_challenge_scenarios}</strong><span>Held-out challenge scenarios, consumed once</span></article>
      <article className="eval-card"><strong>{summary.engineering_verification.acceptance_manifest.passed}/{summary.engineering_verification.acceptance_manifest.registered}</strong><span>Acceptance cases passed · {summary.engineering_verification.acceptance_manifest.not_run} not run</span></article>
      <article className="eval-card"><strong>{summary.engineering_verification.acceptance_manifest.p0_not_run}</strong><span>P0 cases still not run</span></article>
    </section>
    <section className="eval-results"><h3>Deterministic baseline comparison</h3><p>Fixed synthetic pilot only. Bar lengths show precision and recall from the recorded aggregate; they do not represent real-world accuracy.</p>
      <div className="comparison-grid">{[a,b,c].map(v=><article className="comparison-card" key={v.id}><div className="comparison-heading"><h4>{v.name}</h4><span className={`status-pill ${v.id==='C-fallback'?'fallback':''}`}>{v.id==='C-fallback'?'Fallback · no live model':'Deterministic'}</span></div>
        <div className="comparison-bars">{(['precision','recall'] as const).map(metric=><div className="metric-bar" key={metric}><span>{metric}</span><div className="bar-track"><i style={{width:typeof v[metric]==='number'?`${Math.max(0,Math.min(100,v[metric]*100))}%`:'0%'}}/></div><strong>{pct(v[metric])}</strong></div>)}</div>
        <dl className="eval-stats"><dt>Visit-count MAE</dt><dd>{v.visit_mae??'Not applicable'}</dd><dt>Indexed unique frames</dt><dd>{v.indexed_unique_frames?`${v.indexed_unique_frames}/${v.expected_unique_frames}`:'Not reported'}</dd><dt>Duplicate alerts</dt><dd>{v.duplicate_alerts??'Not reported'}</dd><dt>Latency p50 / p95</dt><dd>{v.latency_p50_ms!==undefined?`${v.latency_p50_ms} / ${v.latency_p95_ms} ms`:'Not reported'}</dd>
        {v.id==='C-fallback'&&<><dt>Evidence references found</dt><dd>{v.evidence_references_found}/{v.evidence_references_total}</dd><dt>Model requests / tool calls</dt><dd>{v.model_requests} / {v.tool_calls}</dd></>}</dl><p className="comparison-note">{v.interpretation}</p></article>)}</div>
    </section>
    <section className="eval-layout"><article className="eval-results"><h3>Engineering verification (historical local)</h3><dl className="eval-stats"><dt>Python regression</dt><dd>{summary.engineering_verification.python_regression.passed} passed, {summary.engineering_verification.python_regression.failed} failed</dd><dt>Frontend regression</dt><dd>{summary.engineering_verification.frontend_regression.passed} passed, {summary.engineering_verification.frontend_regression.failed} failed</dd><dt>Acceptance status</dt><dd>{summary.engineering_verification.acceptance_manifest.passed} PASS · {summary.engineering_verification.acceptance_manifest.not_run} NOT RUN · {summary.engineering_verification.acceptance_manifest.p0_not_run} P0 NOT RUN</dd></dl></article>
      <article className="eval-results"><h3>Provider evidence and limitations</h3><p>One genuine live Groq Ask completed in {summary.provider_evidence.live_groq_ask_seconds}s in the earlier local run. {summary.provider_evidence.subsequent_rate_limited_jobs_using_fallback} later jobs were rate-limited and used fallback. Live Variant C was not evaluated; public model calls are disabled.</p><ul>{summary.limitations.map(item=><li key={item}>{item}</li>)}</ul></article></section>
    <p className="evidence-caption">Source: frozen pilot and release evidence listed in the versioned public summary. No scenario labels, per-scenario ground truth, raw results or execution controls are published here.</p>
  </section>;
}

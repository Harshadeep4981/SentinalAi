import { useCallback, useEffect, useRef, useState } from 'react';

type Row = Record<string, any>;
class AgentApiError extends Error{constructor(message:string,readonly status:number,readonly retryAfterSeconds:number|undefined){super(message)}}
function responseOrigin(message:Row){
  const result=message.result??{};const code=String(result.error_code??'');
  if(result.origin==='deterministic_fallback'){
    if(code.includes('rate_limited'))return 'Evidence-based fallback · provider rate-limited.';
    if(code.includes('provider_unconfigured'))return 'Evidence-based fallback · live model disabled.';
    if(code.includes('timeout')||code.includes('unavailable')||code.includes('unconfigured'))return 'Evidence-based fallback · provider unavailable.';
    return 'Evidence-based fallback · no model answer claimed.';
  }
  return result.origin==='llm'?`Live model-assisted · ${result.provider_id??'provider'}`:'';
}
async function api<T=Row>(path:string,init?:RequestInit):Promise<T>{
  const response=await fetch(`/api${path}`,{...init,headers:{'content-type':'application/json',...init?.headers}});
  if(!response.ok){const body=await response.json().catch(()=>null);const value=Number(response.headers.get('retry-after'));throw new AgentApiError(body?.error?.message??`HTTP ${response.status}`,response.status,Number.isFinite(value)&&value>0?value:undefined)}
  return response.json() as Promise<T>;
}

export function AgentWorkspace({sessionId,alertId,onInspect,frameDetail}:{sessionId?:string;alertId?:string;onInspect:(frameId:string)=>void;frameDetail?:Row|null}){
  const[provider,setProvider]=useState<Row|null>(null);const[incident,setIncident]=useState<Row|null>(null);const[trace,setTrace]=useState<Row[]>([]);
  const[conversation,setConversation]=useState<Row|null>(null);const[messages,setMessages]=useState<Row[]>([]);const[question,setQuestion]=useState('');
  const[summary,setSummary]=useState<Row|null>(null);const[busy,setBusy]=useState(false);const[error,setError]=useState('');const[connected,setConnected]=useState(true);
  const refreshing=useRef(false);
  const retryDelayMs=useRef(15000);
  const refresh=useCallback(async()=>{
    if(!sessionId||refreshing.current)return;refreshing.current=true;
    retryDelayMs.current=15000;
    try{
      const status=await api<Row>('/agent/status');setProvider(status);setConnected(true);setError('');
      if(alertId){const result=await api<Row>(`/sessions/${sessionId}/alerts/${alertId}/investigation`);setIncident(result);setTrace(result.trace??[])}
      if(conversation?.conversation_id){const result=await api<Row>(`/sessions/${sessionId}/conversations/${conversation.conversation_id}`);setMessages(result.items)}
      else {const latest=await api<Row>(`/sessions/${sessionId}/conversations/latest`);if(latest.conversation){setConversation(latest.conversation);const result=await api<Row>(`/sessions/${sessionId}/conversations/${latest.conversation.conversation_id}`);setMessages(result.items)}}
      try{setSummary(await api<Row>(`/sessions/${sessionId}/summary`))}catch{setSummary(null)}
    }catch(e){setConnected(false);setError(e instanceof Error?e.message:'Unable to reach the agent API');
      retryDelayMs.current=e instanceof AgentApiError&&e.status===429?Math.max(15000,(e.retryAfterSeconds??15)*1000):15000}
    finally{refreshing.current=false}
  },[sessionId,alertId,conversation?.conversation_id]);
  const shouldPoll=Boolean(alertId||conversation?.conversation_id);
  useEffect(()=>{let stopped=false;let timer:ReturnType<typeof setTimeout>;
    const poll=async()=>{await refresh();if(shouldPoll&&!stopped)timer=setTimeout(poll,retryDelayMs.current)};
    void poll();return()=>{stopped=true;clearTimeout(timer)}
  },[refresh,shouldPoll]);
  const command=async(fn:()=>Promise<void>)=>{setBusy(true);setError('');try{await fn();await refresh()}catch(e){setError(e instanceof Error?e.message:'Request failed')}finally{setBusy(false)}};
  const createConversation=()=>command(async()=>{if(!sessionId)return;const value=await api<Row>(`/sessions/${sessionId}/conversations`,{method:'POST'});setConversation(value);setMessages([])});
  const submit=()=>command(async()=>{if(!sessionId||!conversation||!question.trim())return;await api(`/sessions/${sessionId}/conversations/${conversation.conversation_id}/messages`,{method:'POST',body:JSON.stringify({question:question.trim()})});setQuestion('');await refresh()});
  const askSummary=()=>command(async()=>{if(sessionId)await api(`/sessions/${sessionId}/summary`,{method:'POST'})});
  if(!sessionId)return <section className="workspace"><h2>Investigation and Ask</h2><p>Create a monitoring session to use persisted evidence.</p></section>;
  return <section className="workspace agent-workspace"><div className="panel-heading"><div><p className="eyebrow">Evidence-grounded assistance</p><h2>Investigation and Ask</h2></div><span className={`status-pill ${connected?'':'status-error'}`}>{connected?'Connected':'Disconnected'}</span></div>
    {!connected?<p role="status">Backend disconnected. Cached messages are not shown; reconnect to reload persisted results.</p>:<p className="provider-note">{provider?.configured?'Provider configured; live availability has not been verified.':'Live AI disabled in public demo. Evidence-based fallback is active.'}</p>}
    {error&&<p role="alert">{error}</p>}
    {alertId&&<section className="investigation-panel"><div className="panel-heading"><h3>Selected incident investigation</h3><span className="status-pill">{incident?.state??'Loading'}</span></div>{incident?.result&&<><p>{incident.result.summary}</p><ul>{(incident.result.facts??[]).map((fact:string,i:number)=><li key={i}>{fact}</li>)}</ul><p>{incident.result.interpretation}</p><p>Recommendation: {incident.result.recommendation}</p><p>{incident.result.origin==='deterministic_fallback'?'Evidence-based fallback · no model response claimed.':`Model-assisted · ${incident.result.provider_id} / ${incident.result.model_id}`}</p><div className="evidence-links">{incident.result.evidence?.map((e:Row)=><button className="text-button" key={e.frame_id} onClick={()=>onInspect(e.frame_id)}>Inspect {e.frame_id} · {e.event_time}</button>)}</div></>}{!incident?.result&&<p role="status">{['failed','stale'].includes(incident?.state)?'Investigation did not complete; committed alert evidence remains available.':'Loading investigation result…'}</p>}{['failed','stale'].includes(incident?.state)&&<button disabled={busy} onClick={()=>command(async()=>{await api(`/sessions/${sessionId}/alerts/${alertId}/investigation/retry`,{method:'POST'})})}>Retry investigation for current evidence</button>}<details><summary>Investigation trace ({trace.length})</summary>{trace.length?<ol>{trace.map((t:Row)=><li key={t.trace_id}>{t.stage} · {t.operation} · {t.status} · {t.latency_ms} ms · {t.error_code??'ok'}<details><summary>Validated arguments</summary><pre>{JSON.stringify(t.arguments??{},null,2)}</pre></details></li>)}</ol>:<p>No tool trace has been recorded.</p>}</details></section>}
    <section className="conversation-panel"><div className="panel-heading"><h3>Conversation</h3>{conversation&&<span className="count-badge">{messages.length} messages</span>}</div>{!conversation?<><p>Ask about persisted observations, event history or a selected incident.</p><button className="primary-action" disabled={busy||!connected} onClick={createConversation}>Start or resume conversation</button></>:<>{messages.length?<ol className="message-list">{messages.map((m:Row)=><li className={`message ${m.role==='user'?'message-user':'message-assistant'}`} key={m.message_id}><strong>{m.role==='user'?'You':`Sentinel · ${m.state}`}</strong><p>{m.content}</p>{m.role!=='user'&&m.result?.origin&&<small>{responseOrigin(m)}</small>}{m.role!=='user'&&m.result?.evidence?.map((e:Row)=><button className="text-button" key={e.frame_id} onClick={()=>onInspect(e.frame_id)}>Inspect evidence {e.frame_id} · {e.event_time}</button>)}</li>)}</ol>:<p className="empty-state">No messages yet. Ask a question about this session’s saved evidence.</p>}<label>Question<textarea value={question} maxLength={2000} onChange={e=>setQuestion(e.target.value)} placeholder="Ask about persisted observations, visits, or alerts"/></label><div className="action-row"><button className="primary-action" disabled={busy||!question.trim()||!connected} onClick={submit}>{busy?'Working…':'Send question'}</button><button disabled={busy||!connected} onClick={askSummary}>Request one-sentence summary</button></div></>}
    {summary&&<p className="summary-note">Summary · {summary.state??summary.status}: {summary.result?.result?.answer??summary.result?.answer??summary.answer??'Waiting for summary result'}{summary.result?.origin&&<small> {responseOrigin(summary.result)}</small>}</p>}</section>
    {frameDetail&&<div className="workspace" role="region" aria-label="Selected evidence frame"><h3>Selected evidence · {frameDetail.frame_id}</h3><p>{frameDetail.event_time} · {frameDetail.description||'No frame description'}</p><ul>{frameDetail.observations?.map((item:Row)=><li key={item.observation_id}>{item.object_class} · {item.zone_id??'zone unknown'}</li>)}</ul><p>Telemetry: {frameDetail.telemetry_status} · {frameDetail.telemetry_age_seconds??'unknown'} seconds old</p></div>}
    <p>Answers are limited to persisted session evidence. Missing evidence and unsupported boundary crossing remain explicit unknowns.</p>
  </section>;
}

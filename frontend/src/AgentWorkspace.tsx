import { useCallback, useEffect, useState } from 'react';

type Row = Record<string, any>;
async function api<T=Row>(path:string,init?:RequestInit):Promise<T>{
  const response=await fetch(`/api${path}`,{...init,headers:{'content-type':'application/json',...init?.headers}});
  if(!response.ok){const body=await response.json().catch(()=>null);throw new Error(body?.error?.message??`HTTP ${response.status}`)}
  return response.json() as Promise<T>;
}

export function AgentWorkspace({sessionId,alertId,onInspect,frameDetail}:{sessionId?:string;alertId?:string;onInspect:(frameId:string)=>void;frameDetail?:Row|null}){
  const[provider,setProvider]=useState<Row|null>(null);const[incident,setIncident]=useState<Row|null>(null);const[trace,setTrace]=useState<Row[]>([]);
  const[conversation,setConversation]=useState<Row|null>(null);const[messages,setMessages]=useState<Row[]>([]);const[question,setQuestion]=useState('');
  const[summary,setSummary]=useState<Row|null>(null);const[busy,setBusy]=useState(false);const[error,setError]=useState('');const[connected,setConnected]=useState(true);
  const refresh=useCallback(async()=>{
    if(!sessionId)return;
    try{
      const status=await api<Row>('/agent/status');setProvider(status);setConnected(true);setError('');
      if(alertId){const result=await api<Row>(`/sessions/${sessionId}/alerts/${alertId}/investigation`);setIncident(result);setTrace(result.trace??[])}
      if(conversation?.conversation_id){const result=await api<Row>(`/sessions/${sessionId}/conversations/${conversation.conversation_id}`);setMessages(result.items)}
      else {const latest=await api<Row>(`/sessions/${sessionId}/conversations/latest`);if(latest.conversation){setConversation(latest.conversation);const result=await api<Row>(`/sessions/${sessionId}/conversations/${latest.conversation.conversation_id}`);setMessages(result.items)}}
      try{setSummary(await api<Row>(`/sessions/${sessionId}/summary`))}catch{setSummary(null)}
    }catch(e){setConnected(false);setError(e instanceof Error?e.message:'Unable to reach the agent API')}
  },[sessionId,alertId,conversation?.conversation_id]);
  useEffect(()=>{void refresh();const timer=setInterval(()=>void refresh(),5000);return()=>clearInterval(timer)},[refresh]);
  const command=async(fn:()=>Promise<void>)=>{setBusy(true);setError('');try{await fn();await refresh()}catch(e){setError(e instanceof Error?e.message:'Request failed')}finally{setBusy(false)}};
  const createConversation=()=>command(async()=>{if(!sessionId)return;const value=await api<Row>(`/sessions/${sessionId}/conversations`,{method:'POST'});setConversation(value);setMessages([])});
  const submit=()=>command(async()=>{if(!sessionId||!conversation||!question.trim())return;await api(`/sessions/${sessionId}/conversations/${conversation.conversation_id}/messages`,{method:'POST',body:JSON.stringify({question:question.trim()})});setQuestion('');await refresh()});
  const askSummary=()=>command(async()=>{if(sessionId)await api(`/sessions/${sessionId}/summary`,{method:'POST'})});
  if(!sessionId)return <section className="workspace"><h2>Investigation and Ask</h2><p>Create a monitoring session to use persisted evidence.</p></section>;
  return <section className="workspace"><h2>Investigation and evidence grounded Ask</h2>
    {!connected?<p role="status">Backend disconnected. Cached messages are not shown; reconnect to reload persisted results.</p>:<p>Provider {provider?.availability??'checking'} · {provider?.configured?'configured, availability unverified':'unavailable; deterministic fallback is active'}</p>}
    {error&&<p role="alert">{error}</p>}
    {alertId&&<><h3>Alert investigation · {incident?.state??'loading'}</h3>{incident?.result&&<><p>{incident.result.summary}</p><ul>{(incident.result.facts??[]).map((fact:string,i:number)=><li key={i}>{fact}</li>)}</ul><p>{incident.result.interpretation}</p><p>Recommendation: {incident.result.recommendation}</p><p>{incident.result.origin==='deterministic_fallback'?'Deterministic fallback; this is not a model response.':`Model assisted · ${incident.result.provider_id} / ${incident.result.model_id}`}</p>{incident.result.evidence?.map((e:Row)=><p key={e.frame_id}><button className="text-button" onClick={()=>onInspect(e.frame_id)}>Inspect evidence {e.frame_id} · {e.event_time}</button></p>)}</>}{['failed','stale'].includes(incident?.state)&&<button disabled={busy} onClick={()=>command(async()=>{await api(`/sessions/${sessionId}/alerts/${alertId}/investigation/retry`,{method:'POST'})})}>Retry investigation for current evidence</button>}<details><summary>Investigation trace ({trace.length})</summary><ol>{trace.map((t:Row)=><li key={t.trace_id}>{t.stage} · {t.operation} · {t.status} · {t.latency_ms} ms · {t.error_code??'ok'}<details><summary>Validated arguments</summary><pre>{JSON.stringify(t.arguments??{},null,2)}</pre></details></li>)}</ol></details></>}
    <h3>Conversation</h3>{!conversation?<button disabled={busy||!connected} onClick={createConversation}>Start or resume conversation</button>:<><ol>{messages.map((m:Row)=><li key={m.message_id}><strong>{m.role==='user'?'You':'Sentinel'} · {m.state}</strong><p>{m.content}</p>{m.result?.origin&&<small>{m.result.origin==='deterministic_fallback'?'Deterministic fallback; no model answer claimed.':`Model-assisted · ${m.result.provider_id??''}`}</small>}{m.result?.evidence?.map((e:Row)=><p key={e.frame_id}><button className="text-button" onClick={()=>onInspect(e.frame_id)}>Inspect {e.frame_id} · {e.event_time}</button></p>)}</li>)}</ol><label>Question<textarea value={question} maxLength={2000} onChange={e=>setQuestion(e.target.value)} placeholder="Ask about persisted observations, visits, or alerts"/></label><button disabled={busy||!question.trim()||!connected} onClick={submit}>Send question</button><button disabled={busy||!connected} onClick={askSummary}>Request one sentence session summary</button></>}
    {summary&&<p>Summary · {summary.state??summary.status}: {summary.result?.result?.answer??summary.result?.answer??summary.answer??'Waiting for summary result'}</p>}
    {frameDetail&&<div className="workspace" role="region" aria-label="Selected evidence frame"><h3>Selected evidence · {frameDetail.frame_id}</h3><p>{frameDetail.event_time} · {frameDetail.description||'No frame description'}</p><ul>{frameDetail.observations?.map((item:Row)=><li key={item.observation_id}>{item.object_class} · {item.zone_id??'zone unknown'}</li>)}</ul><p>Telemetry: {frameDetail.telemetry_status} · {frameDetail.telemetry_age_seconds??'unknown'} seconds old</p></div>}
    <p>Answers are limited to persisted session evidence. Missing evidence and unsupported boundary crossing remain explicit unknowns.</p>
  </section>;
}

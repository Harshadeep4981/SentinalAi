// Real local API + Vite proxy + Edge walkthrough of the persisted incident path.
import { spawn } from 'node:child_process';
import { mkdirSync,mkdtempSync,rmSync,writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const root=fileURLToPath(new URL('../../',import.meta.url));
const py=join(root,'.venv','Scripts','python.exe');
const vite=join(root,'frontend','node_modules','vite','bin','vite.js');
mkdirSync(join(root,'.verification'),{recursive:true});
const temp=mkdtempSync(join(root,'.verification','phase3-ui-'));const children=[];let browser;let backend;
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
function start(exe,args,cwd,env={}){const child=spawn(exe,args,{cwd,windowsHide:true,stdio:'ignore',env:{...process.env,...env}});children.push(child);return child}
async function ready(url){for(let i=0;i<120;i++){try{const r=await fetch(url);if(r.ok)return}catch{}await wait(100)}throw Error(`Service did not start: ${url}`)}
async function stop(child){if(child.exitCode!==null)return;await new Promise(resolve=>{child.once('exit',resolve);child.kill()})}
try{
  backend=start(py,['-m','uvicorn','backend.app.main:create_app','--factory','--host','127.0.0.1','--port','8000','--workers','1'],root,
    {SENTINEL_DATABASE_PATH:join(temp,'phase3.sqlite3'),SENTINEL_BUILD_ID:'phase3-browser-smoke'});
  await ready('http://127.0.0.1:8000/health');
  start(process.execPath,[vite,'--host','127.0.0.1','--port','5173','--strictPort'],join(root,'frontend'));
  await ready('http://127.0.0.1:5173');
  browser=await chromium.launch({channel:'msedge',headless:true});
  const page=await browser.newPage({viewport:{width:1280,height:850}});const pageErrors=[];page.on('pageerror',error=>pageErrors.push(error.message));
  await page.goto('http://127.0.0.1:5173');await page.getByRole('heading',{name:'Monitor'}).waitFor();
  await page.locator('select').first().selectOption('midnight_gate');
  await page.getByRole('button',{name:'Create session'}).click();
  let sessionList=await(await fetch('http://127.0.0.1:8000/sessions')).json();
  for(let i=0;i<40&&!sessionList.items?.length;i++){await wait(50);sessionList=await(await fetch('http://127.0.0.1:8000/sessions')).json()}
  assert.ok(sessionList.items?.length,JSON.stringify(sessionList));
  const sid=sessionList.items[0].session_id;
  await page.getByRole('button',{name:'Start replay'}).click();
  let progress={};const progressLatencies=[];const deadline=Date.now()+20000;
  while(Date.now()<deadline){const requestAt=performance.now();const response=await fetch(`http://127.0.0.1:8000/sessions/${sid}/progress`);progressLatencies.push(performance.now()-requestAt);progress=await response.json();if(progress.state==='completed')break;assert.notEqual(progress.state,'failed');await wait(100)}
  assert.equal(progress.state,'completed');assert.equal(progress.indexed,181);assert.equal(progress.observation_count,181);
  const alertPage=await(await fetch(`http://127.0.0.1:8000/sessions/${sid}/alerts?state=active`)).json();
  assert.equal(alertPage.total,1);const alert=alertPage.items[0];
  assert.equal(alert.policy_id,'gate_loitering');assert.equal(alert.supported_duration_seconds,360);
  const evidence=await(await fetch(`http://127.0.0.1:8000/sessions/${sid}/alerts/${alert.alert_id}/evidence?limit=200`)).json();
  assert.equal(evidence.total,181);
  let investigation={};const investigationDeadline=Date.now()+10000;
  while(Date.now()<investigationDeadline){investigation=await(await fetch(`http://127.0.0.1:8000/sessions/${sid}/alerts/${alert.alert_id}/investigation`)).json();if(investigation.result)break;await wait(100)}
  assert.equal(investigation.result.origin,'deterministic_fallback');
  assert.equal(investigation.result.result.policy_id,alert.policy_id);
  assert.ok(investigation.result.result.evidence.length>0);
  await page.getByRole('button',{name:'Incidents'}).click();
  await page.getByText(/Persisted incident overview/).waitFor();
  await page.getByRole('button',{name:/gate_loitering v1/}).waitFor({timeout:10000});
  await page.getByRole('button',{name:/gate_loitering v1/}).click();
  await page.getByText(/Supported presence in gate/).waitFor();
  await page.getByRole('button',{name:/f0150/}).click();
  await page.getByText(/Inspected frame f0150/).waitFor();
  const selectedFrame=await(await fetch(`http://127.0.0.1:8000/sessions/${sid}/frames/f0150`)).json();
  const linkedFrame=evidence.items.find(item=>item.frame_id==='f0150');
  assert.equal(linkedFrame.event_time,selectedFrame.event_time);assert.equal(linkedFrame.source_offset_seconds,selectedFrame.source_offset_seconds);
  await page.getByText(new RegExp(selectedFrame.event_time.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'))).last().waitFor();
  await page.getByText(/Deterministic fallback/).waitFor({timeout:10000});
  await page.getByRole('button',{name:'Memory + Ask'}).click();
  await page.getByRole('button',{name:'Start or resume conversation'}).click();
  await page.getByLabel('Question').fill('Where was the person last seen?');
  await page.getByRole('button',{name:'Send question'}).click();
  await page.getByText(/The latest person observation/).waitFor({timeout:10000});
  await page.getByRole('button',{name:/Inspect f/}).first().click();
  await page.getByRole('region',{name:'Selected evidence frame'}).waitFor();
  await page.getByLabel('Question').fill('When did it leave?');
  await page.getByRole('button',{name:'Send question'}).click();
  await page.getByText(/No exit is established/).waitFor({timeout:10000});
  await page.getByLabel('Question').fill('Did the person trespass?');
  await page.getByRole('button',{name:'Send question'}).click();
  await page.getByText(/do not establish a boundary crossing/).waitFor({timeout:10000});
  await page.getByRole('button',{name:'Request one sentence session summary'}).click();
  await page.getByText(/Summary ·/).waitFor({timeout:10000});
  let summary={};const summaryDeadline=Date.now()+10000;
  while(Date.now()<summaryDeadline){summary=await(await fetch(`http://127.0.0.1:8000/sessions/${sid}/summary`)).json();if(summary.result?.result?.answer)break;await wait(100)}
  assert.ok(summary.result?.result?.answer,'summary job returned no persisted answer');
  assert.equal(summary.result.origin,'deterministic_fallback');
  assert.ok(summary.result.result.evidence.length>0,'summary did not cite persisted frame evidence');
  await page.setViewportSize({width:390,height:844});
  await page.reload();await page.getByRole('heading',{name:'Monitor'}).waitFor();
  await page.getByRole('button',{name:'Memory + Ask'}).click();
  await page.getByText(/No exit is established/).waitFor({timeout:10000});
  const conversations=await(await fetch(`http://127.0.0.1:8000/sessions/${sid}/conversations/latest`)).json();
  const history=await(await fetch(`http://127.0.0.1:8000/sessions/${sid}/conversations/${conversations.conversation.conversation_id}`)).json();
  assert.equal(history.items.length,6);assert.ok(history.items.some(m=>m.role==='assistant'&&m.result?.origin==='deterministic_fallback'));
  const oldBackend=backend;await stop(oldBackend);children.splice(children.indexOf(oldBackend),1);
  backend=start(py,['-m','uvicorn','backend.app.main:create_app','--factory','--host','127.0.0.1','--port','8000','--workers','1'],root,
    {SENTINEL_DATABASE_PATH:join(temp,'phase3.sqlite3'),SENTINEL_BUILD_ID:'phase3-browser-smoke'});
  await ready('http://127.0.0.1:8000/health');
  assert.equal((await(await fetch(`http://127.0.0.1:8000/sessions/${sid}/alerts`)).json()).total,1);
  assert.equal((await(await fetch(`http://127.0.0.1:8000/sessions/${sid}/conversations/${conversations.conversation.conversation_id}`)).json()).items.length,6);
  await page.getByRole('button',{name:'Incidents'}).click();
  await page.getByRole('button',{name:/gate_loitering v1/}).waitFor({timeout:10000});
  await page.getByRole('button',{name:/gate_loitering v1/}).click();
  await page.getByRole('button',{name:/f0150/}).waitFor();
  assert.deepEqual(pageErrors,[]);
  const percentile=(values,p)=>{const sorted=[...values].sort((a,b)=>a-b);return sorted[Math.min(sorted.length-1,Math.ceil(p*sorted.length)-1)]};
  const report={measured_at:new Date().toISOString(),build_id:'phase3-browser-smoke',status:'PASS',browser:browser.version(),
    checks:['real backend HTTP and frontend Vite proxy','deterministic midnight replay committed 181 frames and observations',
      'one persisted 300-second policy alert with 181 frame evidence references','Incident Center displayed stored alert and policy explanation',
      'deterministic fallback was explicitly labelled and displayed','frame evidence navigation opened the correct persisted frame',
      'session-scoped Ask answered a persisted last-seen question and linked evidence','follow-up departure question correctly abstained without exit evidence',
      'unauthorized-entry question explicitly declined to infer boundary crossing','one-sentence session summary requested and persisted',
      'browser refresh preserved investigation and conversation records','backend restart preserved alerts, evidence and conversation history','narrow viewport workspace rendered'],
    session_id:sid,alert_id:alert.alert_id,persisted_frame_count:progress.indexed,persisted_observation_count:progress.observation_count,
    persisted_event_count:(await(await fetch(`http://127.0.0.1:8000/sessions/${sid}/events`)).json()).total,
    persisted_alert_count:alertPage.total,evidence_total:evidence.total,
    progress_http_sample_count:progressLatencies.length,progress_http_ms_p50:Number(percentile(progressLatencies,.5).toFixed(3)),
    progress_http_ms_p95:Number(percentile(progressLatencies,.95).toFixed(3)),page_errors:pageErrors};
  mkdirSync(join(root,'docs','evidence'),{recursive:true});
  writeFileSync(join(root,'docs','evidence','phase3-browser-smoke.json'),JSON.stringify(report,null,2)+'\n');
  await page.screenshot({path:join(root,'docs','evidence','phase3-ask-mobile.png'),fullPage:true});
  console.log(JSON.stringify(report,null,2));
}catch(error){console.error(error);process.exitCode=1}
finally{if(browser)await browser.close();for(const child of children.reverse())await stop(child);try{rmSync(temp,{recursive:true,force:true,maxRetries:4,retryDelay:100})}catch{console.error(`Temporary browser database retained: ${temp}`)}}

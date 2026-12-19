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
const temp=mkdtempSync(join(root,'.verification','phase2-ui-'));const children=[];let browser;
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
function start(exe,args,cwd,env={}){const child=spawn(exe,args,{cwd,windowsHide:true,stdio:'ignore',env:{...process.env,...env}});children.push(child);return child}
async function ready(url){for(let i=0;i<120;i++){try{const r=await fetch(url);if(r.ok)return}catch{}await wait(100)}throw Error(`Service did not start: ${url}`)}
async function stop(child){if(child.exitCode!==null)return;await new Promise(resolve=>{child.once('exit',resolve);child.kill()})}
try{
  start(py,['-m','uvicorn','backend.app.main:create_app','--factory','--host','127.0.0.1','--port','8000','--workers','1'],root,
    {SENTINEL_DATABASE_PATH:join(temp,'phase2.sqlite3'),SENTINEL_BUILD_ID:'phase2-browser-smoke'});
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
  await page.getByRole('button',{name:'Incidents'}).click();
  await page.getByText(/Persisted incident overview/).waitFor();
  await page.getByRole('button',{name:/gate_loitering v1/}).waitFor({timeout:10000});
  await page.getByRole('button',{name:/gate_loitering v1/}).click();
  await page.getByText(/Supported presence in gate/).waitFor();
  await page.getByRole('button',{name:/f0150/}).click();
  await page.getByText(/Inspected frame f0150/).waitFor();
  await page.setViewportSize({width:390,height:844});
  await page.locator('.incident-grid').waitFor();
  await page.reload();await page.getByRole('heading',{name:'Monitor'}).waitFor();
  await page.getByRole('button',{name:'Incidents'}).click();
  await page.getByRole('button',{name:/gate_loitering v1/}).waitFor({timeout:10000});
  assert.deepEqual(pageErrors,[]);
  const percentile=(values,p)=>{const sorted=[...values].sort((a,b)=>a-b);return sorted[Math.min(sorted.length-1,Math.ceil(p*sorted.length)-1)]};
  const report={measured_at:new Date().toISOString(),build_id:'phase2-browser-smoke',status:'PASS',browser:browser.version(),
    checks:['real backend HTTP and frontend Vite proxy','deterministic midnight replay committed 181 frames and observations',
      'one persisted 300-second policy alert with 181 frame evidence references','Incident Center displayed stored alert and policy explanation',
      'frame evidence navigation opened the correct persisted frame','narrow viewport Incident Center rendered','browser refresh preserved the persisted incident'],
    session_id:sid,alert_id:alert.alert_id,persisted_frame_count:progress.indexed,persisted_observation_count:progress.observation_count,
    persisted_event_count:(await(await fetch(`http://127.0.0.1:8000/sessions/${sid}/events`)).json()).total,
    persisted_alert_count:alertPage.total,evidence_total:evidence.total,
    progress_http_sample_count:progressLatencies.length,progress_http_ms_p50:Number(percentile(progressLatencies,.5).toFixed(3)),
    progress_http_ms_p95:Number(percentile(progressLatencies,.95).toFixed(3)),page_errors:pageErrors};
  mkdirSync(join(root,'docs','evidence'),{recursive:true});
  writeFileSync(join(root,'docs','evidence','phase2-browser-smoke.json'),JSON.stringify(report,null,2)+'\n');
  await page.screenshot({path:join(root,'docs','evidence','phase2-incidents-mobile.png'),fullPage:true});
  console.log(JSON.stringify(report,null,2));
}catch(error){console.error(error);process.exitCode=1}
finally{if(browser)await browser.close();for(const child of children.reverse())await stop(child);try{rmSync(temp,{recursive:true,force:true,maxRetries:4,retryDelay:100})}catch{console.error(`Temporary browser database retained: ${temp}`)}}

// Phase 4: real local Scenario Lab pipeline, incident evidence, traces, Ask and fallback.
import { spawn } from 'node:child_process';
import { mkdirSync,mkdtempSync,rmSync,writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const root=fileURLToPath(new URL('../../',import.meta.url));
const py=join(root,'.venv','Scripts','python.exe');const vite=join(root,'frontend','node_modules','vite','bin','vite.js');
mkdirSync(join(root,'.verification'),{recursive:true});const temp=mkdtempSync(join(root,'.verification','phase4-ui-'));
const children=[];let browser;let backend;const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
function start(exe,args,cwd,env={}){const child=spawn(exe,args,{cwd,windowsHide:true,stdio:'ignore',env:{...process.env,...env}});children.push(child);return child}
async function ready(url){for(let i=0;i<150;i++){try{const r=await fetch(url);if(r.ok)return}catch{}await wait(100)}throw Error(`Service did not start: ${url}`)}
async function stop(child){if(child.exitCode!==null)return;await new Promise(resolve=>{child.once('exit',resolve);child.kill()})}
try{
  backend=start(py,['-m','uvicorn','backend.app.main:create_app','--factory','--host','127.0.0.1','--port','8000','--workers','1'],root,
    {SENTINEL_DATABASE_PATH:join(temp,'phase4.sqlite3'),SENTINEL_BUILD_ID:'phase4-local-20261220'});
  await ready('http://127.0.0.1:8000/health');
  start(process.execPath,[vite,'--host','127.0.0.1','--port','5173','--strictPort'],join(root,'frontend'));
  await ready('http://127.0.0.1:5173');browser=await chromium.launch({channel:'msedge',headless:true});
  const page=await browser.newPage({viewport:{width:1280,height:900}});const pageErrors=[];page.on('pageerror',e=>pageErrors.push(e.message));
  await page.goto('http://127.0.0.1:5173');await page.getByRole('button',{name:'Evaluation'}).click();
  await page.getByRole('heading',{name:'Scenario Lab'}).waitFor();await page.getByText(/development fixtures only/).waitFor();
  await page.getByRole('heading',{name:'Frozen synthetic comparison pilot'}).waitFor();
  await page.getByText('Fixed set · 4 scenarios',{exact:true}).waitFor();
  await page.getByText(/0\.25 \/ 0\.5/).waitFor();
  assert.ok(await page.getByText(/No authored independent multi-incident/).count());
  const midnight=page.getByRole('button',{name:'Run through replay pipeline'}).nth(1);await midnight.click();
  await page.getByText('181 / 181',{exact:true}).waitFor({timeout:25000});
  await page.getByText('PASS',{exact:true}).first().waitFor();
  const timeline=page.getByRole('button',{name:/person.*gate/}).first();await timeline.click();
  await page.getByRole('heading',{name:'Selected event'}).waitFor();
  await page.getByRole('button',{name:/f0150/}).waitFor();
  const alert=page.getByRole('button',{name:/gate_loitering v1/});await alert.click();
  await page.getByText(/Investigation/).last().waitFor();
  await page.getByText(/Deterministic fallback/).waitFor({timeout:10000});
  await page.getByRole('button',{name:/f0000/}).first().click();await page.getByText(/Inspected evidence frame f0000/).waitFor();
  const askCard=page.locator('.eval-card').filter({hasText:'Unsupported AI question'});
  await askCard.getByRole('button',{name:'Prepare question'}).click();
  await page.getByRole('button',{name:'Ask about this run'}).click();
  await page.getByText(/could not map that question to a supported read-only query/i).waitFor({timeout:10000});
  await page.getByRole('button',{name:'Request summary'}).click();
  await page.getByText(/Deterministic fallback; no model response claimed/).last().waitFor({timeout:10000});
  const sessions=await(await fetch('http://127.0.0.1:8000/sessions?limit=5')).json();const sid=sessions.items[0].session_id;
  const duration=await page.getByText(/\d+\.\d+ s wall time/).textContent();
  const report={measured_at:new Date().toISOString(),build_id:'phase4-local-20261220',status:'PASS',browser:browser.version(),
    checks:['local-only expected-value catalog is isolated from production route','implemented development scenario catalog and explicit unsupported list rendered',
      'midnight gate executed through persisted session/replay and matched development contract','actual chronological event and linked frame evidence navigated',
      'policy alert and investigation fallback/trace inspected','frozen synthetic A/B/C-fallback aggregate metrics rendered separately from development contracts',
      'unsupported question sent through persisted Ask pipeline and clarified',
      'one-sentence summary requested and returned with explicit fallback origin'],
    session_id:sid,scenario_id:'midnight_gate',run_wall_time:duration,page_errors:pageErrors,
    provider_state:'unconfigured; deterministic fallback only'};
  assert.deepEqual(pageErrors,[]);mkdirSync(join(root,'docs','evidence'),{recursive:true});
  writeFileSync(join(root,'docs','evidence','phase4-browser-smoke.json'),JSON.stringify(report,null,2)+'\n');
  await page.screenshot({path:join(root,'docs','evidence','phase4-scenario-lab.png'),fullPage:true});
  console.log(JSON.stringify(report,null,2));
}catch(error){console.error(error);process.exitCode=1}
finally{if(browser)await browser.close();for(const child of children.reverse())await stop(child);try{rmSync(temp,{recursive:true,force:true,maxRetries:4,retryDelay:100})}catch{console.error(`Temporary browser database retained: ${temp}`)}}

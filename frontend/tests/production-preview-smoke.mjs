import { spawn } from 'node:child_process';
import { mkdirSync,mkdtempSync,rmSync,writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
const root=fileURLToPath(new URL('../../',import.meta.url));
const py=join(root,'.venv','Scripts','python.exe');const vite=join(root,'frontend','node_modules','vite','bin','vite.js');
mkdirSync(join(root,'.verification'),{recursive:true});const temp=mkdtempSync(join(root,'.verification','production-preview-'));
const children=[];let browser;const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
function start(exe,args,cwd,env={}){const child=spawn(exe,args,{cwd,windowsHide:true,stdio:'ignore',env:{...process.env,...env}});children.push(child);return child}
async function ready(url){for(let i=0;i<150;i++){try{const r=await fetch(url);if(r.ok)return}catch{}await wait(100)}throw Error(`Service did not start: ${url}`)}
async function stop(child){if(child.exitCode!==null)return;await new Promise(resolve=>{child.once('exit',resolve);child.kill()})}
try{
 start(py,['-m','uvicorn','backend.app.main:create_app','--factory','--host','127.0.0.1','--port','8000','--workers','1'],root,
  {SENTINEL_ENVIRONMENT:'production',SENTINEL_BUILD_ID:'phase7-production-preview',SENTINEL_DATABASE_PATH:join(temp,'production.sqlite3'),SENTINEL_AGENT_ENABLED:'false',SENTINEL_PUBLIC_DEMO_MODE:'true'});
 await ready('http://127.0.0.1:8000/ready');
 const directApiReady=await(await fetch('http://127.0.0.1:8000/api/ready')).json();assert.equal(directApiReady.status,'ready');
 const health=await(await fetch('http://127.0.0.1:8000/health')).json();const readiness=await(await fetch('http://127.0.0.1:8000/ready')).json();
 const evalRoute=await fetch('http://127.0.0.1:8000/evaluation/scenarios');assert.equal(evalRoute.status,404);
 start(process.execPath,[vite,'preview','--host','127.0.0.1','--port','4173','--strictPort'],join(root,'frontend'));
 await ready('http://127.0.0.1:4173');browser=await chromium.launch({channel:'msedge',headless:true});
 const backendPage=await browser.newPage();const pageErrors=[];backendPage.on('pageerror',e=>pageErrors.push(e.message));
 await backendPage.goto('http://127.0.0.1:8000');await backendPage.getByRole('heading',{name:'Monitor'}).waitFor();
 await backendPage.getByText('Backend connected').waitFor();
 await backendPage.getByLabel('Development scenario').selectOption('midnight_gate');
 await backendPage.getByRole('button',{name:'Create session'}).click();
 let ownerSessions;for(let i=0;i<30;i++){ownerSessions=await backendPage.evaluate(async()=>await(await fetch('/api/sessions')).json());if(ownerSessions.total===1)break;await wait(100)}assert.equal(ownerSessions.total,1);
 const sid=ownerSessions.items[0].session_id;
 const stranger=await browser.newContext();const strangerPage=await stranger.newPage();await strangerPage.goto('http://127.0.0.1:8000');
 const strangerResult=await strangerPage.evaluate(async(id)=>({list:await(await fetch('/api/sessions')).json(),session:await fetch(`/api/sessions/${id}`).then(r=>r.status)}),sid);
 assert.equal(strangerResult.list.total,0);assert.equal(strangerResult.session,404);await stranger.close();
 await backendPage.getByRole('button',{name:'Start replay'}).click();
 let progress;for(let i=0;i<120;i++){progress=await backendPage.evaluate(async id=>await(await fetch(`/api/sessions/${id}/progress`)).json(),sid);if(['completed','failed'].includes(progress.state))break;await wait(250)}
 assert.equal(progress.state,'completed');assert.equal(progress.checkpoint,181);
 await backendPage.getByRole('button',{name:'Incidents'}).click();await backendPage.getByRole('heading',{name:'Persisted incident overview'}).waitFor();
 await backendPage.waitForFunction(()=>{const n=document.querySelector('.incident-counts strong');return n&&n.textContent!=='—'&&n.textContent!=='â€”'});
 const layout=[];for(const width of [1440,1280,768,390]){await backendPage.setViewportSize({width,height:1000});const size=await backendPage.evaluate(()=>({viewport:innerWidth,document:document.documentElement.scrollWidth,cards:[...document.querySelectorAll('.incident-counts>div')].map(e=>{const r=e.getBoundingClientRect();return{width:r.width,height:r.height}})}));assert.ok(size.document<=size.viewport,`horizontal overflow at ${width}`);assert.ok(size.cards.length===4&&size.cards.every(c=>c.width>=125&&c.height<100),`bad incident cards at ${width}`);layout.push(size);await backendPage.screenshot({path:join(root,'docs','evidence',`phase9-incidents-${width}.png`),fullPage:true})}
 await backendPage.setViewportSize({width:1440,height:1000});await backendPage.locator('.incident-grid>.workspace').first().locator('button.text-button').first().click();
 await backendPage.getByRole('heading',{name:'Supporting frame evidence'}).waitFor();await backendPage.locator('.incident-evidence-list button.text-button').first().click();await backendPage.getByRole('heading',{name:/Inspected frame/}).waitFor();
 await backendPage.screenshot({path:join(root,'docs','evidence','phase9-selected-incident.png'),fullPage:true});
 await backendPage.getByRole('button',{name:'Monitor'}).click();await backendPage.getByRole('heading',{name:'Monitor'}).waitFor();await backendPage.screenshot({path:join(root,'docs','evidence','phase9-monitor.png'),fullPage:true});
 await backendPage.getByRole('button',{name:'Memory + Ask'}).click();await backendPage.getByRole('heading',{name:'Persistent memory search'}).waitFor();
 await backendPage.getByRole('button',{name:/Start or resume conversation/}).click();await backendPage.getByLabel('Question').fill('Where was the person last seen?');await backendPage.getByRole('button',{name:'Send question'}).click();await backendPage.getByText(/Deterministic fallback/).first().waitFor({timeout:15000});
 await backendPage.screenshot({path:join(root,'docs','evidence','phase9-memory.png'),fullPage:true});
 await backendPage.getByRole('button',{name:'Evaluation'}).click();await backendPage.getByRole('heading',{name:'Evaluation unavailable'}).waitFor();await backendPage.screenshot({path:join(root,'docs','evidence','phase9-evaluation-restricted.png'),fullPage:true});
 const previewReady=await(await fetch('http://127.0.0.1:4173/api/ready')).json();assert.equal(previewReady.status,'ready');assert.deepEqual(pageErrors,[]);
 const result={measured_at:new Date().toISOString(),status:'PASS',browser:browser.version(),frontend:'Vite production preview',backend_environment:'production',
  checks:['production preview /api proxy reaches FastAPI','direct same-origin /api path reaches FastAPI','FastAPI serves the built frontend at /','/health responds','/ready verifies SQLite and schema','evaluation labels route returns 404 in production','browser owner cookie isolates session listing and retrieval','181-frame midnight replay completes','incident alert selection and frame evidence navigation','Incident card layout verified at 1440, 1280, 768 and 390px','Monitor, Incidents, Memory + Ask and restricted Evaluation workspaces load','zero browser page errors'],
  replay:{state:progress.state,indexed:progress.checkpoint,total:progress.total_inputs},incident_layout:layout,
  health,ready:readiness,evaluation_status:evalRoute.status,preview_ready:previewReady,page_errors:pageErrors,provider_enabled:false};
 writeFileSync(join(root,'docs','evidence','phase7-production-preview-smoke.json'),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result,null,2));
}catch(error){console.error(error);process.exitCode=1}
finally{if(browser)await browser.close();for(const child of children.reverse())await stop(child);try{rmSync(temp,{recursive:true,force:true,maxRetries:4,retryDelay:100})}catch{console.error(`Temporary production database retained: ${temp}`)}}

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
 const page=await browser.newPage();const pageErrors=[];page.on('pageerror',e=>pageErrors.push(e.message));
 await page.goto('http://127.0.0.1:4173');await page.getByRole('heading',{name:'Monitor'}).waitFor();
 const backendPage=await browser.newPage();backendPage.on('pageerror',e=>pageErrors.push(e.message));
 await backendPage.goto('http://127.0.0.1:8000');await backendPage.getByRole('heading',{name:'Monitor'}).waitFor();
 await backendPage.getByRole('button',{name:'Create session'}).click();
 const ownerSessions=await backendPage.evaluate(async()=>await(await fetch('/api/sessions')).json());assert.equal(ownerSessions.total,1);
 const sid=ownerSessions.items[0].session_id;
 const stranger=await browser.newContext();const strangerPage=await stranger.newPage();await strangerPage.goto('http://127.0.0.1:8000');
 const strangerResult=await strangerPage.evaluate(async(id)=>({list:await(await fetch('/api/sessions')).json(),session:await fetch(`/api/sessions/${id}`).then(r=>r.status)}),sid);
 assert.equal(strangerResult.list.total,0);assert.equal(strangerResult.session,404);await stranger.close();
 const previewReady=await(await fetch('http://127.0.0.1:4173/api/ready')).json();assert.equal(previewReady.status,'ready');assert.deepEqual(pageErrors,[]);
 const result={measured_at:new Date().toISOString(),status:'PASS',browser:browser.version(),frontend:'Vite production preview',backend_environment:'production',
  checks:['production preview /api proxy reaches FastAPI','direct same-origin /api path reaches FastAPI','FastAPI serves the built frontend at /','/health responds','/ready verifies SQLite and schema','evaluation labels route returns 404 in production','browser owner cookie isolates session listing and retrieval','Monitor UI loads with backend connected'],
  health,ready:readiness,evaluation_status:evalRoute.status,preview_ready:previewReady,page_errors:pageErrors,provider_enabled:false};
 writeFileSync(join(root,'docs','evidence','phase7-production-preview-smoke.json'),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify(result,null,2));
}catch(error){console.error(error);process.exitCode=1}
finally{if(browser)await browser.close();for(const child of children.reverse())await stop(child);try{rmSync(temp,{recursive:true,force:true,maxRetries:4,retryDelay:100})}catch{console.error(`Temporary production database retained: ${temp}`)}}

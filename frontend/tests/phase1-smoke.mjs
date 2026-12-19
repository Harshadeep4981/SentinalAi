// End-to-end local replay through the real backend, Vite proxy and Edge browser.
import { spawn } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

const root=fileURLToPath(new URL('../../',import.meta.url));
const py=join(root,'.venv','Scripts','python.exe');
const vite=join(root,'frontend','node_modules','vite','bin','vite.js');
mkdirSync(join(root,'.verification'),{recursive:true});
const tmp=mkdtempSync(join(root,'.verification','phase1-ui-'));
const children=[];let browser;
const wait=ms=>new Promise(r=>setTimeout(r,ms));
function start(bin,args,cwd,env={}){const child=spawn(bin,args,{cwd,windowsHide:true,stdio:'ignore',env:{...process.env,...env}});children.push(child);return child}
async function ready(url){for(let i=0;i<100;i++){try{const r=await fetch(url);if(r.ok)return}catch{} await wait(100)}throw Error(`Not ready: ${url}`)}
async function stop(child){if(child.exitCode!==null)return;await new Promise(resolve=>{child.once('exit',resolve);child.kill()})}
try{
  const backend=start(py,['-m','uvicorn','backend.app.main:create_app','--factory','--host','127.0.0.1','--port','8000','--workers','1'],root,{SENTINEL_DATABASE_PATH:join(tmp,'phase1.sqlite3'),SENTINEL_BUILD_ID:'phase1-smoke'});
  await ready('http://127.0.0.1:8000/health');
  const dev=start(process.execPath,[vite,'--host','127.0.0.1','--port','5173','--strictPort'],join(root,'frontend'));
  await ready('http://127.0.0.1:5173');
  browser=await chromium.launch({channel:'msedge',headless:true});
  const page=await browser.newPage({viewport:{width:1280,height:850}});const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto('http://127.0.0.1:5173');
  await page.getByRole('heading',{name:'Monitor'}).waitFor();
  const createResponse=page.waitForResponse(r=>r.url().endsWith('/sessions')&&r.request().method()==='POST'&&r.status()===201);
  await page.getByRole('button',{name:'Create session'}).click();
  await createResponse;
  const created=await fetch('http://127.0.0.1:8000/sessions');const list=await created.json();assert.equal(list.total,1);
  const sid=list.items[0].session_id;
  await page.getByRole('button',{name:'Start replay'}).click();
  let progress;
  for(let i=0;i<100;i++){progress=await (await fetch(`http://127.0.0.1:8000/sessions/${sid}/progress`)).json();if(progress.state==='completed')break;await wait(100)}
  assert.equal(progress.state,'completed');assert.equal(progress.indexed,10);assert.equal(progress.checkpoint,10);
  await page.getByText(/State: completed/).waitFor({timeout:10000});
  await page.reload();
  await page.getByText(/State: completed/).waitFor({timeout:10000});
  await page.getByRole('button',{name:'f0000'}).waitFor({timeout:10000});
  await Promise.all([page.waitForResponse(r=>r.url().endsWith('/frames/f0000')&&r.ok()),page.getByRole('button',{name:'f0000'}).click()]);
  await page.locator('.monitor-grid h2').getByText('f0000').waitFor();
  await page.getByText(/Parsed observations/).waitFor();
  assert.match(await page.locator('.monitor-grid').textContent(),/person/);
  assert.match(await page.locator('.monitor-grid').textContent(),/matched/);
  await wait(5200);
  assert.equal(await page.locator('.monitor-grid h2').textContent(),'f0000');
  const example=await (await fetch(`http://127.0.0.1:8000/sessions/${sid}/frames/f0000`)).json();
  assert.deepEqual(errors,[]);
  const report={date:new Date().toISOString(),status:'PASS',browser:browser.version(),checks:['real HTTP health and API','browser created deterministic replay','10 frames and observations persisted','browser refresh recovered committed session','selected evidence remains stable across polling','frame evidence and telemetry displayed','no page errors'],persistent_frames:progress.indexed,observation_count:progress.observation_count,example_evidence:example};
  const evidence=join(root,'docs','evidence','phase1-browser-smoke.json');mkdirSync(join(root,'docs','evidence'),{recursive:true});writeFileSync(evidence,JSON.stringify(report,null,2)+'\n');
  console.log(JSON.stringify(report,null,2));
}catch(error){console.error(error);process.exitCode=1;
}finally{
  if(browser)await browser.close();for(const child of [...children].reverse())await stop(child);
  try{rmSync(tmp,{recursive:true,force:true,maxRetries:4,retryDelay:100})}catch{console.error(`Temporary smoke database retained at ${tmp}`)}
}

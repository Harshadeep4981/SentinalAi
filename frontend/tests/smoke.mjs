// Real loopback HTTP + existing Edge browser. Own and clean up only spawned processes.
import { spawn } from 'node:child_process';
import { createWriteStream, mkdirSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { fetchHealth } from '../src/health.ts';

const root = fileURLToPath(new URL('../../', import.meta.url));
const evidenceDir = path.join(root, 'docs/evidence');
const logsDir = path.join(root, '.verification');
mkdirSync(evidenceDir, { recursive: true }); mkdirSync(logsDir, { recursive: true });
const python = path.join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
const backendArgs = ['-m', 'uvicorn', 'backend.app.main:create_app', '--factory', '--host', '127.0.0.1', '--port', '8000', '--workers', '1'];
const vite = path.join(root, 'frontend/node_modules/vite/bin/vite.js');
const result = { build_id: 'phase0-local-20261219', started_at: new Date().toISOString(), commands: [], checks: [], status: 'FAIL' };
const processes = new Set();
const streams = [];
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));

function start(executable, args, cwd, label) {
  result.commands.push({ executable, args, cwd });
  const log = createWriteStream(path.join(logsDir, `${label}.log`), { flags: 'a' }); streams.push(log);
  const child = spawn(executable, args, { cwd, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] });
  child.stdout.pipe(log, { end: false }); child.stderr.pipe(log, { end: false });
  child.on('error', error => { result.process_error = error.message; });
  processes.add(child); return child;
}
async function stop(child) {
  if (child.exitCode !== null) { processes.delete(child); return; }
  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('Owned process did not exit')), 5000);
    child.once('exit', () => { clearTimeout(timer); resolve(); });
    child.kill();
  });
  processes.delete(child);
}
async function waitReady(url, child) {
  for (let i = 0; i < 100; i++) {
    if (child.exitCode !== null || result.process_error) throw new Error(`Server failed: ${url}`);
    try { const response = await fetch(url, { signal: AbortSignal.timeout(500) }); if (response.ok) return response; } catch {}
    await pause(200);
  }
  throw new Error(`Server readiness timed out: ${url}`);
}
async function assertFree(url) {
  let occupied = false;
  try { await fetch(url, { signal: AbortSignal.timeout(500) }); occupied = true; } catch {}
  if (occupied) throw new Error(`Port already occupied; refusing to use/stop an unrelated service: ${url}`);
}
async function connected(page) {
  await page.waitForFunction(() => document.querySelector('[role="status"]')?.textContent?.startsWith('Connected'), { timeout: 20000 });
}

let browser;
try {
  for (const url of ['http://127.0.0.1:8000/health','http://127.0.0.1:5173','http://127.0.0.1:4173']) await assertFree(url);
  let backend = start(python, backendArgs, root, 'backend');
  await waitReady('http://127.0.0.1:8000/health', backend);
  result.health = await fetchHealth(undefined, 'http://127.0.0.1:8000/health');
  assert.equal(result.health.scope, 'process_and_config'); result.checks.push('Real GET /health and actual TypeScript API client');
  const missing = await fetch('http://127.0.0.1:8000/sessions');
  assert.equal(missing.status,404); assert.equal((await missing.json()).error.code,'http_404');
  result.checks.push('Real unimplemented endpoint returns meaningful 404');
  const dev = start(process.execPath,[vite,'--host','127.0.0.1','--port','5173','--strictPort'],path.join(root,'frontend'),'frontend-dev');
  const html = await waitReady('http://127.0.0.1:5173',dev);
  assert.match(await html.text(),/Sentinel AI/); result.checks.push('Dev HTML responds over HTTP');
  assert.deepEqual(await fetchHealth(undefined,'http://127.0.0.1:5173/api/health'),result.health);
  result.checks.push('Dev proxy reaches actual backend');
  browser=await chromium.launch({ channel:'msedge', headless:true });
  result.browser_version=browser.version();
  const page=await browser.newPage({viewport:{width:1280,height:850}});
  const pageErrors=[]; page.on('pageerror',error=>pageErrors.push(error.message));
  await page.goto('http://127.0.0.1:5173'); await connected(page);
  assert.equal(await page.title(),'Sentinel AI'); result.checks.push('Browser renders connected state');
  for(const view of ['Monitor','Incidents','Memory + Ask','Evaluation']) {
    await page.getByRole('button',{name:view,exact:true}).click();
    assert.equal(await page.locator('h1').textContent(),view);
    assert.match(await page.locator('.workspace').textContent(),/not available yet/);
  }
  result.checks.push('All four workspace buttons navigate to clearly labelled planned views');
  await page.getByRole('button',{name:'Monitor',exact:true}).click();
  await page.screenshot({path:path.join(evidenceDir,'shell-desktop.png'),fullPage:true});
  await stop(backend);
  await page.waitForFunction(()=>document.querySelector('[role="status"]')?.textContent?.startsWith('Disconnected'),{timeout:20000});
  assert.equal(await page.locator('.version').count(),0); result.checks.push('Actual backend shutdown clears stale status/version and shows disconnected');
  backend=start(python,backendArgs,root,'backend');
  await waitReady('http://127.0.0.1:8000/health',backend); await connected(page);
  result.checks.push('Automatic recovery after actual backend restart');
  await page.reload(); await connected(page); result.checks.push('Browser refresh rechecks actual process health');
  await page.setViewportSize({width:390,height:844});
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
  await page.screenshot({path:path.join(evidenceDir,'shell-mobile.png'),fullPage:true});
  result.checks.push('390px mobile layout has no horizontal overflow');
  const preview=start(process.execPath,[vite,'preview','--host','127.0.0.1','--port','4173','--strictPort'],path.join(root,'frontend'),'frontend-preview');
  await waitReady('http://127.0.0.1:4173',preview);
  assert.deepEqual(await fetchHealth(undefined,'http://127.0.0.1:4173/api/health'),result.health);
  await page.goto('http://127.0.0.1:4173'); await connected(page);
  result.checks.push('Production bundle preview and proxy connect in actual browser');
  assert.deepEqual(pageErrors,[]); result.checks.push('No uncaught browser JavaScript errors');
  result.status='PASS';
} catch(error) {
  result.error=String(error); process.exitCode=1;
} finally {
  if(browser) await browser.close();
  for(const child of processes) { try { await stop(child); } catch(error) { result.cleanup_error=String(error); result.status='FAIL'; process.exitCode=1; } }
  for(const stream of streams) stream.end();
  result.finished_at=new Date().toISOString();
  writeFileSync(path.join(evidenceDir,'local-smoke.json'),JSON.stringify(result,null,2)+'\n');
  console.log(JSON.stringify(result,null,2));
}

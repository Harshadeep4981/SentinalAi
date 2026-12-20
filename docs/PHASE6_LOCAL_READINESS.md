# Phase 6 — local deployment readiness

**Date:** 20 December 2026 (IST)
**Scope:** Local production packaging and safe deployment preparation. The user authorized Render free deployment and a push to `sentinel-release`; this report records only checks actually run locally. No Render URL has been provided or verified.

## Local build and launch

The checked-in app has a Vite production build and a FastAPI factory. The current verified commands are:

```powershell
# Build the frontend from the repository root
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build

# Run one backend worker from the repository root
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:create_app --factory --host 127.0.0.1 --port 8000 --workers 1

# In a second terminal, serve the production frontend bundle locally
npm.cmd --prefix frontend run preview
```

Open the Vite preview address printed by the command (normally `http://127.0.0.1:4173`). The local preview forwards `/api` to FastAPI; the public demo additionally handles `/api` at its ASGI boundary. Production preview evidence: `docs/evidence/phase7-production-preview-smoke.json`; it verified Vite proxy and direct same-origin API routing, `/health`, `/ready` schema v4, production evaluation route 404, Monitor UI, second-browser session isolation and zero page errors. This remains localhost evidence, not external-host verification.

## Configuration and persistent files

`backend.app.config.Settings` reads root `.env` and process environment. Render values are in `render.yaml`: production environment, public demo enabled, agent disabled, database `/tmp/sentinel-demo.sqlite3`, one free instance, one worker, `/ready` health path. No provider key is required. The public demo uses bundled synthetic scenarios only. Do not expose any provider key through `VITE_` variables.

Render's free plan has an ephemeral filesystem and cannot attach a persistent disk. This configuration stores SQLite at `/tmp/sentinel-demo.sqlite3`; all replay/session data may disappear on restart, redeploy or spin-down. This is restricted to ephemeral synthetic demonstration and is not a durable release.

## Readiness findings

| Check | Result | Evidence / limit |
|---|---|---|
| Frontend production build and preview routing | PASS locally | `npm.cmd run build`; 18 modules; Edge preview smoke verified `/api` proxy and Monitor. |
| Local HTTP and browser flow | PASS | Edge 159; current real replay, persisted API data, synthetic aggregate table, evidence navigation, fallback Ask/summary; 11.48 seconds, zero page errors. |
| Backend startup and health route | PASS for local process | Existing local smoke exercises the API. The added `/ready` route executes SQLite `SELECT 1` and reads the schema version; `/health` remains process/config only. Neither route verifies model availability. |
| API and frontend routing | PARTIALLY VERIFIED locally | Local Vite proxy and direct public-demo `/api` rewrite both work. External proxy behavior has not been exercised. |
| Database persistence | PASS locally | SQLite WAL store and restart recovery covered by existing regression tests; no host-volume restore test. |
| Session access control | PARTIALLY VERIFIED locally | Public-demo mode issues an opaque `Secure`, `HttpOnly`, `SameSite=Strict` owner cookie. A second browser context lists zero sessions and receives 404 for the first context's session. Ownership registry is in memory and relies on one worker; restart invalidates active session ownership. No external security review. |
| Expensive model request abuse limits | PARTIALLY VERIFIED | Per-job six-tool/30-second limits and bounded queue are implemented; new process-local API windows cap general requests and agent POST requests. The limiter is not distributed and must be paired with trusted host/gateway controls. No public rate-limit or abuse test; live provider is currently rate-limited. |
| Evaluation-label exclusion | PASS by source guard | Production `backend/app` cannot import/read the evaluation catalog or labels; local catalog adapter lives in `backend/local_lab.py`. |
| Secrets and private-spec exclusion | PASS by repository checks / current ignore rules | `.env` is ignored and was not printed or added. Recheck the final deployment artifact before packaging. |
| Public HTTPS, host health, external browser | NOT RUN | Blueprint prepared; Render service creation, assigned URL, hosted health and incognito browser checks are outstanding. |

## Required external actions before public release

1. Import `render.yaml` as a Blueprint from `sentinel-release`: free plan, Docker runtime, root `.`, Dockerfile `./Dockerfile`, Docker context `.`, auto-deploy on commit, one instance, `/ready` health check.
2. Confirm the Render URL then run health, routing and owner-isolation checks in a fresh/incognito browser. Local checks do not satisfy public acceptance case H08.
3. Leave the provider disabled for the public demonstration. Configure no provider key and do not accept public model requests.
4. Treat database/session data as disposable; free Render storage is ephemeral. Do not store private or durable evidence.
5. Verify actual host package, restart behavior, rate limits, health and browser operation. A successful Docker build alone is not deployment verification.

**Readiness decision:** local synthetic production preview is **PARTIALLY VERIFIED**. Render configuration is prepared, but actual deployment and public access remain **NOT RUN** pending Blueprint/service activation and a real URL. Free storage is ephemeral; model calls remain disabled.

## Release recovery verification and package boundary

The `/ready` check performs SQLite `SELECT 1` and reads the schema version. Updated local run evidence is summarized in `docs/evidence/phase8-release-verification.json`, with detailed artifacts `docs/evidence/phase8-pytest.xml` and `docs/evidence/phase7-production-preview-smoke.json`. The Docker build recipe excludes `.env`, private specs, evaluation/held-out fixtures and labels, test files, databases, caches and local verification output. Docker/Render image build has not been run locally because neither Docker nor Podman is installed in this environment.

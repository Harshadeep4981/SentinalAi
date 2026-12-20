# Phase 6 — local deployment readiness

**Date:** 20 December 2026 (IST)
**Scope:** Local preparation only. No host was provisioned and no external deployment or remote push was performed.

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

Open the Vite preview address printed by the command (normally `http://127.0.0.1:4173`). The preview server forwards `/api` to the backend using the local Vite configuration. The verified browser smoke used the development Vite server and real local FastAPI API; the production preview path was built but not separately browser-smoked in this phase.

## Configuration and persistent files

`backend.app.config.Settings` reads root `.env` and process environment. For a host, set server-side values for `SENTINEL_ENVIRONMENT`, `SENTINEL_BUILD_ID`, `SENTINEL_DATABASE_PATH`, `SENTINEL_PROPERTY_TIMEZONE`, the policy and bounded-input settings in `.env.example`, and (only if live inference is intended) `SENTINEL_AGENT_PROVIDER`, `SENTINEL_AGENT_MODEL_ID`, `SENTINEL_AGENT_BASE_URL`, and `SENTINEL_AGENT_API_KEY`. Keep the API key in the host's secret store. Never expose it through `VITE_` variables.

Mount a persistent writable volume at the parent directory of `SENTINEL_DATABASE_PATH`. Back up the SQLite database only when the application is stopped or through a SQLite-consistent backup procedure; WAL sidecar files are part of a live database state. Restore and backup procedures have not been exercised. Do not deploy with an ephemeral filesystem if evidence must survive restarts.

## Readiness findings

| Check | Result | Evidence / limit |
|---|---|---|
| Frontend production build | PASS | `npm.cmd run build`; 18 modules. |
| Local HTTP and browser flow | PASS | Edge 159; real replay, persisted API data, evidence navigation and fallback Ask; 9.87 seconds, zero page errors. |
| Backend startup and health route | PASS for local process | Existing local smoke exercises the API. Health reports process/config construction, not DB readiness or model availability. |
| API and frontend routing | PARTIALLY VERIFIED | Local Vite proxy and API routes work. Reverse-proxy behavior on an external host has not been exercised. |
| Database persistence | PASS locally | SQLite WAL store and restart recovery covered by existing regression tests; no host-volume restore test. |
| Session access control | BLOCKED for public exposure | API paths are session-ID scoped but there is no authentication/authorization layer. A guessable or leaked ID is not an access-control boundary. |
| Expensive model request abuse limits | PARTIALLY VERIFIED | Per-job six-tool/30-second limits and bounded queue are implemented. No public rate-limit or abuse test; live provider is currently rate-limited. |
| Evaluation-label exclusion | PASS by source guard | Production `backend/app` cannot import/read the evaluation catalog or labels; local catalog adapter lives in `backend/local_lab.py`. |
| Secrets and private-spec exclusion | PASS by repository checks / current ignore rules | `.env` is ignored and was not printed or added. Recheck the final deployment artifact before packaging. |
| Public HTTPS, host health, external browser | NOT RUN / BLOCKED | No hosting account or deployment authorization exists. |

## Required external actions before public release

1. Select and authorize a host that supports one Python worker, a persistent writable SQLite volume, HTTPS termination, and the built frontend/API routing.
2. Add authentication and authorization for session access before exposing session data publicly; session identifiers alone are insufficient.
3. Set environment variables and provider secrets in the host secret manager. The present Groq workflow hit provider rate limiting; do not represent live investigation as available until the provider confirms quota and the full persisted workflow passes.
4. Configure a health check that distinguishes process startup from database readiness. Add database backup/restore and external HTTP/browser smoke evidence.
5. Build from a clean, reviewed source tree and verify the package excludes `.env`, SQLite files, `private-specs/`, `.venv`, caches, `node_modules`, and model artifacts.
6. Re-run security, rate-limit, persistence, restart, and public-browser checks on the selected host.

**Readiness decision:** local development and demonstration are runnable. Public deployment is **BLOCKED** by absent hosting authorization, absent public session access control, unverified external routing/persistence, and provider rate-limit availability. This report does not claim deployment.

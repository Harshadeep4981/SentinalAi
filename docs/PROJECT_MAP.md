# Actual project map

Updated 20 December 2026 from the Phase 5 verified working tree. Phase 0–4 evidence is in separate reports. Phase 5 is partially verified; independent evaluation and live provider evidence remain blocked.

```text
SentinalAI/
  AGENTS.md                         standing engineering and authorized-phase scope
  STATUS.md                         implementation status and verification evidence
  README.md                         local setup, commands and scope
  backend/app/
    api.py                          sessions, replay, retrieval, investigation and Ask APIs
    config.py                       bounded runtime and optional server-side provider config
    agent/                          durable worker, typed tools, provider, grounding, fallback
    ingestion/                      simulation, frame validation and bounded replay
    perception/simulation.py        authored/text observations; no CV claim
    store.py                        SQLite schema, transactions, indexes and persistence
    temporal.py                     visits, supported duration, policies and deterministic alerts
  backend/local_lab.py              local-only read-only Scenario Lab catalog
  frontend/src/
    main.tsx                        Monitor, Incidents, Memory + Ask and Evaluation shell
    AgentWorkspace.tsx              investigation, Ask, summary, traces and evidence links
    EvaluationWorkspace.tsx         real replay runs, contract checks and incident evidence
  evaluation/
    acceptance_manifest.json        102 registered acceptance/boundary records
    development_expectations.json   authored development contracts; not independent labels
    scenario_lab_catalog.json       local QA checks and explicit unsupported scenarios
  fixtures/
    development/                    seven deterministic source-input fixtures
    evaluation/                     reserved for fixed independent input/label sets
    held_out/                       reserved for untouched challenge sets
  tests/
    integration/                    real storage, replay, API, temporal, agent and lab contracts
    unit/                           schemas, config, provider and pure-function contracts
  frontend/tests/
    phase3-smoke.mjs                real local backend/Vite/Edge Ask, recovery and evidence
    phase4-smoke.mjs                Scenario Lab, incident, Ask and summary browser gate
  scripts/
    benchmark_phase3.py             ingestion, alert, test-double and fallback measurements
    render_acceptance.py            render Markdown from the machine manifest
  docs/
    PHASE0_REPORT.md ... PHASE5_REPORT.md
    evidence/                       raw per-phase browser, test and benchmark records
```

Ignored local-only paths include `.git/`, `.venv/`, `private-specs/`, `.verification/`, `frontend/node_modules/`, `frontend/dist/`, and caches. Never commit `.env`, databases, credentials, private specifications, model files or generated dependencies.

The Scenario Lab runs the seven development source fixtures through the normal persisted replay path. It reads separately stored expectations only in the local-only catalog route and does not pass labels to ingestion, temporal, policy or agent code. Its comparisons are not independent evaluation results. The configured provider probe returned deterministic fallback, so live inference remains unverified. No independent fixed/held-out inputs or labels are present. There are no mutation/fault controls, real-video detector/tracker, crossing inference, biometric identity, public deployment, completed fixed/held-out evaluation, or Phase 6 implementation.

Recovery update (20 December 2026): one direct live Ask verified one get_object_history call; six persisted jobs then fell back after rate limiting. Fixed/held-out evaluation and M01/M03 remain unrun. Phase 6 local readiness is in docs/PHASE6_LOCAL_READINESS.md; public access remains blocked by absent session authentication and host authorization.

Phase 7 submission artifacts: docs/FINAL_TECHNICAL_REPORT.md, docs/VIDEO_WALKTHROUGH_SCRIPT.md, and sanitized one-run live tool metadata docs/evidence/phase5-live-ask-trace.json. These do not upgrade the 61/102 acceptance result or indicate public deployment.

## Release recovery additions (20 December 2026)

- `backend/app/ingestion/rate_limit.py`: bounded process-local per-client API limiter; test with integration tests, not proof of distributed/public abuse resistance.
- `backend/app/main.py`: `/ready` runs SQLite readiness/schema checks.
- `scripts/run_local_demo.ps1`: isolated loopback demo settings and separate SQLite path; provider disabled.
- `fixtures/evaluation/inputs-fixed.json`, `fixtures/held_out/inputs-held-out.json`, `evaluation/labels/`: frozen six-case synthetic pilot, labels outside runtime. Raw and hash evidence: `docs/evidence/phase5-synthetic-evaluation.json` and `phase5-evaluation-freeze.json`.
- `EvaluationWorkspace.tsx` and local-only catalog API render aggregate pilot metrics; raw scenario outputs and labels are not returned.
- Public deployment is prepared but unverified: Render free Blueprint plus local per-browser session ownership exist; no actual service URL, hosted routing or public incognito evidence exists. Free filesystem is ephemeral.
- `frontend/tests/production-preview-smoke.mjs`: production-mode FastAPI, static frontend, direct `/api` routing, Vite preview proxy, health/readiness and Edge session-isolation verification; artifact `docs/evidence/phase7-production-preview-smoke.json`. This does not represent an external deployment.

## Phase 6 deployment preparation update (20 December 2026)

- Added production-only browser owner cookies and fail-closed per-session checks. A local production-mode Edge smoke verifies session listing and retrieval isolation. Ownership is process memory only; one worker is required and active browser ownership is lost on restart.
- Added `Dockerfile`, `.dockerignore` and `render.yaml` for a one-instance Render free synthetic demo. The image includes only development fixtures and excludes private specs, evaluation/held-out data, labels, tests, secrets and databases. Provider is disabled.
- Production-mode FastAPI rewrites same-origin `/api/` paths and serves the built frontend. This fixed the mismatch that local Vite's proxy had masked.
- Render's free filesystem is ephemeral, so `/tmp/sentinel-demo.sqlite3` is disposable. Local verification does not prove Render build, public routing, HTTPS, or H08.

## Product UI and public aggregate results update (21 December 2026)

- `frontend/src/main.tsx` gives Monitor distinct replay controls, progress, real receipt/stat cards, temporal context and frame evidence; Memory + Ask now has bounded result panels and empty states. `frontend/src/AgentWorkspace.tsx` labels fallback and separates conversation roles/evidence.
- `frontend/src/EvaluationWorkspace.tsx` renders a public read-only dashboard from `frontend/public/evaluation-summary.json`. It never calls internal Scenario Lab execution for public results; production `/evaluation/scenarios` remains 404. The public file contains aggregate metrics and limitations only, no scenario-level labels or raw evaluation records.
- `frontend/src/styles.css` defines the shared dashboard tokens, teal action/status components and responsive workspace layouts.
- Production-mode Edge evidence: `docs/evidence/phase10-public-product-smoke.json`; current screenshots use `docs/evidence/phase10-*.png`. This is local production-preview evidence, not hosted Render verification.


## Recovery continuation (21 December 2026)

- `frontend/src/main.tsx`: session-scoped progress polling, Retry-After-aware 429 backoff, reduced background request volume, and active-session guards prevent delayed old-session responses from replacing current replay state.
- `frontend/src/AgentWorkspace.tsx`: bounded non-overlapping refreshes; no periodic agent polling until an alert or conversation is active; session-keyed remount; user messages display only their role/text while assistant messages carry origin/evidence labels.
- `backend/app/agent/answers.py`: deterministic fallback routes for object/class, event, zone, repeated track, first observation, duration, alert explanation and contextual evidence questions. Event evidence sampling spans the stored sequence rather than selecting only its beginning.
- `tests/integration/test_agent.py`: regression covers persisted object, event, zone, repeated-track, first-observation, duration and contextual follow-up records.
- Local production-preview artifacts: `docs/evidence/polling-production-preview-smoke.json` and `docs/evidence/fallback-ui-production-preview.json`. These do not constitute hosted deployment verification.

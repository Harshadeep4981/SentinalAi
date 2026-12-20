# Sentinel AI

Autonomous, evidence-grounded drone security intelligence — **Phase 4 local implementation**.

Currently implemented locally: SQLite WAL persistence; bounded simulation replay; temporal visits, policies and alerts; scoped retrieval; Monitor, Incidents, Memory + Ask and a local-only Evaluation Scenario Lab; bounded read-only investigation tools and persisted traces. The Scenario Lab runs seven development fixtures through the real replay path and labels comparisons as non-independent development contracts. Simulation uses authored observations/text and does not perform computer vision. When provider inference fails or is unavailable, the application labels deterministic fallback. See [STATUS.md](STATUS.md) and [Phase 4 report](docs/PHASE4_REPORT.md) and [Phase 5 report](docs/PHASE5_REPORT.md) for evidence and limits.

## Local setup (Windows PowerShell)

From the project root, using Python 3.12 and the installed Node 25.5.0/npm 11.8.0 (exact versions tested are recorded in the report):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
npm.cmd --prefix frontend ci
```

Use `npm.cmd` because this machine's PowerShell policy blocks `npm.ps1`. No virtual-environment activation or execution-policy change is needed. Dependencies are pinned in Python constraints and npm package-lock. Internet access is needed for first installation. No Docker, model downloads or API credentials are required.

Optional: `Copy-Item .env.example .env` if `.env` does not already exist. Defaults work without it. Never overwrite an existing configuration. Settings explicitly load the root `.env` and reject unknown dotenv keys/invalid values; environment variables override it. Live model inference is disabled until all of `SENTINEL_AGENT_PROVIDER=openai_compatible`, `SENTINEL_AGENT_MODEL_ID`, `SENTINEL_AGENT_BASE_URL`, and `SENTINEL_AGENT_API_KEY` are provided. Use a compatible provider/model that supports tool calls and JSON object output; provider URL must be HTTPS, except local loopback HTTP. Keep the key in server-side environment or ignored root `.env`; never use browser `VITE_` variables. Local test doubles do not establish live-provider availability. Property time zone is a configurable default, not inferred site location.

In terminal 1, from root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:create_app --factory --host 127.0.0.1 --port 8000 --workers 1
```

In terminal 2, from root:

```powershell
npm.cmd --prefix frontend run dev
```

Open **http://127.0.0.1:5173**. API health: **http://127.0.0.1:8000/health**; API documentation: **http://127.0.0.1:8000/docs**. Bindings are loopback only. Vite forwards `/api/health` to the backend; no wildcard CORS. Stop with Ctrl+C. If 8000 or 5173 is occupied, stop your own conflicting process or change both documented configuration/commands consistently; do not terminate unrelated processes. The frontend fails explicitly when its port is busy.

Health means the HTTP process responded and configuration validated at construction. It does **not** mean database readiness, real-video perception, or LLM investigation is operational. The UI clears stale connectivity on failure and retries automatically.

## Verification

From root:

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m compileall -q backend scripts tests
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

To serve the production bundle locally while the backend runs:

```powershell
npm.cmd --prefix frontend run preview
```

Preview: **http://127.0.0.1:4173**, with the same API proxy. Vite preview is for local verification, not a production hosting service. See the report for real HTTP/browser procedures and scope. No localhost URL is a public deployment.

For the Phase 3 browser walkthrough (stop local servers first so the test can own ports 8000 and 5173):

```powershell
.\.venv\Scripts\python.exe scripts/verify_phase1.py
.\.venv\Scripts\python.exe scripts/benchmark_ingestion.py
```

The smoke test uses existing Microsoft Edge through pinned `playwright-core`, starts loopback services, verifies deterministic replay, persisted frame/observation/telemetry evidence and browser refresh recovery. It does not download a browser. Without Edge, configure a compatible browser explicitly before this check. Both scripts write actual results to `docs/evidence/`.

Phase 2 and Phase 3 evidence runs are reproducible with:

```powershell
node frontend/tests/phase2-smoke.mjs
.\.venv\Scripts\python.exe scripts/benchmark_phase2.py
node frontend/tests/phase3-smoke.mjs
.\.venv\Scripts\python.exe scripts/benchmark_phase3.py
```

They reuse installed Edge and write actual evidence to `docs/evidence/`. Phase 3 benchmark provider results use an explicitly labelled scripted test double and deterministic fallback; no live model latency is implied.

The Phase 4 Scenario Lab browser gate is:

```powershell
node frontend/tests/phase4-smoke.mjs
```

It uses local Edge and loopback services, runs a real persisted scenario and records actual pipeline, incident, Ask, summary and evidence behavior. Development expectations are shown separately and are not independent evaluation results.

## Project references

- [Requirements](docs/REQUIREMENTS.md), [architecture/contracts](docs/ARCHITECTURE.md), [decisions/boundaries](docs/DECISIONS.md), [implementation plan](docs/IMPLEMENTATION_PLAN.md).
- [Acceptance tests](docs/ACCEPTANCE_TESTS.md), [machine manifest](evaluation/acceptance_manifest.json), [traceability](docs/TRACEABILITY.md), [evaluation method](docs/EVALUATION.md).
- [Dataset boundaries](fixtures/README.md), [actual project map](docs/PROJECT_MAP.md), [AI usage](docs/AI_USAGE_LOG.md), [standing agent instructions](AGENTS.md).

Render the acceptance document with `.\.venv\Scripts\python.exe scripts/render_acceptance.py`. Regenerate deterministic development inputs with `.\.venv\Scripts\python.exe scripts/generate_development_fixtures.py`. Neither command executes an intelligence pipeline. The independent fixed and held-out evaluation study is Phase 5 work; labels stay outside application processing. Keep private blueprints, credentials, databases, caches and model binaries out of Git.

Public deployment remains blocked: no host is authorized and session authentication/authorization is not implemented. Current state and incomplete acceptance gates are in [STATUS.md](STATUS.md). Evaluator-facing technical report: [docs/FINAL_TECHNICAL_REPORT.md](docs/FINAL_TECHNICAL_REPORT.md). Local walkthrough: [docs/VIDEO_WALKTHROUGH_SCRIPT.md](docs/VIDEO_WALKTHROUGH_SCRIPT.md). Phase 6 readiness: [docs/PHASE6_LOCAL_READINESS.md](docs/PHASE6_LOCAL_READINESS.md). Deadline user-confirmed: **20 December 2026, 12:00 IST**; receipt email was not independently inspected.
#

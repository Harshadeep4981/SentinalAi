# Sentinel AI

Autonomous, evidence-grounded drone security intelligence — **Phase 0 local foundation only**.

Currently implemented: validated configuration and proposed contracts, a FastAPI health endpoint, structured startup logs/error responses, a React/TypeScript shell with real backend connectivity, seven deterministic development inputs and an honest acceptance ledger. Ingestion, perception, persistent memory, security alerts and AI investigation are **not implemented**. See [STATUS.md](STATUS.md) and [Phase 0 report](docs/PHASE0_REPORT.md).

## Local setup (Windows PowerShell)

From the project root, using Python 3.12 and the installed Node 25.5.0/npm 11.8.0 (exact versions tested are recorded in the report):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
npm.cmd --prefix frontend ci
```

Use `npm.cmd` because this machine's PowerShell policy blocks `npm.ps1`. No virtual-environment activation or execution-policy change is needed. Dependencies are pinned in Python constraints and npm package-lock. Internet access is needed for first installation. No Docker, model downloads or API credentials are required.

Optional: `Copy-Item .env.example .env` if `.env` does not already exist. Defaults work without it. Never overwrite an existing configuration. Settings explicitly load the root `.env` and reject unknown dotenv keys/invalid values; environment variables override it. No provider is selected and no keys belong in browser variables. Property time zone is a configurable default, not inferred site location.

In terminal 1, from root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:create_app --factory --host 127.0.0.1 --port 8000 --workers 1
```

In terminal 2, from root:

```powershell
npm.cmd --prefix frontend run dev
```

Open **http://127.0.0.1:5173**. API health: **http://127.0.0.1:8000/health**; API documentation: **http://127.0.0.1:8000/docs**. Bindings are loopback only. Vite forwards `/api/health` to the backend; no wildcard CORS. Stop with Ctrl+C. If 8000 or 5173 is occupied, stop your own conflicting process or change both documented configuration/commands consistently; do not terminate unrelated processes. The frontend fails explicitly when its port is busy.

Health means the HTTP process responded and configuration validated at construction. It does **not** mean database, perception, temporal reasoning or LLM is operational. The UI clears stale connectivity on failure and retries automatically.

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

For recorded foundation checks and the real browser smoke test (stop local servers first so the test can own ports 8000, 5173 and 4173):

```powershell
.\.venv\Scripts\python.exe scripts/verify_phase0.py
node frontend/tests/smoke.mjs
```

The smoke test uses existing Microsoft Edge through pinned `playwright-core`, starts only loopback services, checks disconnect/recovery, writes evidence, and stops its own processes. It does not download a browser. Without Edge, configure a compatible browser explicitly before this check. These commands refresh evidence files.

## Project references

- [Requirements](docs/REQUIREMENTS.md), [architecture/contracts](docs/ARCHITECTURE.md), [decisions/boundaries](docs/DECISIONS.md), [implementation plan](docs/IMPLEMENTATION_PLAN.md).
- [Acceptance tests](docs/ACCEPTANCE_TESTS.md), [machine manifest](evaluation/acceptance_manifest.json), [traceability](docs/TRACEABILITY.md), [evaluation method](docs/EVALUATION.md).
- [Dataset boundaries](fixtures/README.md), [actual project map](docs/PROJECT_MAP.md), [AI usage](docs/AI_USAGE_LOG.md), [standing agent instructions](AGENTS.md).

Render the acceptance document with `.\.venv\Scripts\python.exe scripts/render_acceptance.py`. Regenerate deterministic development inputs with `.\.venv\Scripts\python.exe scripts/generate_development_fixtures.py`. Neither command executes an intelligence pipeline. Independent evaluation and held-out datasets are still planned; labels stay outside application input. Keep private blueprints, credentials, databases, caches and model binaries out of Git.

User requested local completion; public deployment is blocked until an authorized Python host is supplied. Deadline user-confirmed: **20 December 2026, 12:00 IST**; receipt email was not independently inspected. Phase 1 requires explicit approval after Phase 0 review.

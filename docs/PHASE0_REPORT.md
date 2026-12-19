# Phase 0 report — PASS WITH EXTERNAL BLOCKERS

Historical Phase 0 record. Phase 1 was subsequently approved and completed locally; current status and evidence are in [STATUS.md](../STATUS.md) and [PHASE1_REPORT.md](PHASE1_REPORT.md). The statements below describe the state as of the Phase 0 report date.

19 December 2026 · Asia/Kolkata · application 0.1.0 · build `phase0-local-20261219`.
The required local foundation is verified. No Phase 1 implementation occurred. Public hosting and future LLM configuration remain external blockers. User-confirmed deadline: **20 December 2026, 12:00 IST (06:30 UTC)**, not independently inspected in the receipt email.

## 1. Environment inspection

Windows 11 Home Single Language 10.0.26300; Python 3.12.1; Node 25.5.0; npm 11.8.0 via npm.cmd; Git 2.51.0.windows.1. Intel i5-1335U, 10 cores/12 logical processors, Intel Iris Xe graphics. Visible RAM 8,023,748 KiB (~7.65 GiB); free 521,512 KiB (~0.50 GiB) at the initial snapshot. Docker unavailable. Isolated `.venv` used. Ports 8000/5173/4173 bound successfully during smoke checks and were released afterward. No relevant project dependency conflicts (`pip check` exit 0); system-wide packages were not modified. No usable LLM configuration in the inspected process/workspace; no provider selected or API called. No authorized host. Full package/hardware record: [environment.json](evidence/environment.json).

## 2. Specifications and instructions read

Read the entire private `Sentinel_AI_Blueprint_v2_Codex_Reference (1).txt` and all 16 pages of `Sentinel_AI_Master_Blueprint_v2_Final.pdf`, plus the user's attached Phase 0 request. Preserved original names/content. The original assignment PDF and receipt email were unavailable; official classifications come from the blueprint. Read applicable Sites/local-preview and plugin-management skill guidance when evaluating tooling; no stack deviation or hosting occurred. [Source audit](evidence/spec-audit.json) matches all 82 source cases' descriptions, expected behaviours and priorities; this is transcription verification, not pipeline execution.

## 3. Files actually created or modified

The workspace initially contained only private specifications. Created 63 Git-visible project files listed in the actual tree below: permanent instructions, docs/status, exact dependency files, four backend Python modules, frontend shell/client/config/tests, meaningful foundation tests, acceptance manifest, seven fixture inputs, separate expectations, generators and evidence. Corrected CSS import typing after the first frontend build failure. No existing private source or unrelated user file modified. Generated virtualenv/dependencies/bundle/cache/local tooling are ignored.

## 4. Actual repository tree

```text
SentinalAI/
  .env.example
  .gitattributes
  .gitignore
  AGENTS.md
  README.md
  STATUS.md
  backend/
    app/
      __init__.py
      config.py
      main.py
      schemas.py
    constraints.txt
    requirements.txt
  docs/
    ACCEPTANCE_TESTS.md
    AI_USAGE_LOG.md
    ARCHITECTURE.md
    DECISIONS.md
    EVALUATION.md
    IMPLEMENTATION_PLAN.md
    PHASE0_REPORT.md
    PROJECT_MAP.md
    REQUIREMENTS.md
    TRACEABILITY.md
    evidence/
      documentation-audit.json
      environment.json
      foundation-verification.json
      local-smoke.json
      pytest.xml
      shell-desktop.png
      shell-mobile.png
      spec-audit.json
  evaluation/
    acceptance_manifest.json
    development_expectations.json
  fixtures/
    README.md
    development/
      ambiguous_observations.json
      duplicate_delayed.json
      instruction_text.json
      midnight_gate.json
      missing_telemetry.json
      normal_daytime.json
      repeated_visits.json
    evaluation/
      README.md
    held_out/
      README.md
  frontend/
    index.html
    package-lock.json
    package.json
    src/
      health.ts
      main.tsx
      styles.css
      vite-env.d.ts
    tests/
      health.test.mjs
      smoke.mjs
    tsconfig.json
    vite.config.ts
  pytest.ini
  requirements-dev.txt
  scripts/
    generate_development_fixtures.py
    render_acceptance.py
    verify_phase0.py
  tests/
    integration/
      test_api.py
    scenarios/
      README.md
    unit/
      test_catalog.py
      test_config.py
      test_schemas.py
```

For responsibilities and ignored local directories see [PROJECT_MAP.md](PROJECT_MAP.md). Future engine paths are explicitly labelled absent/planned there.

## 5. Design decisions

Frozen modular FastAPI/SQLite architecture retained; SQLite/engines remain future work. Pydantic validates proposed shape, not database truth. UI shows four planned workspaces and real connection state only. Use virtual event time, explicit unknowns/provenance, scoped keys and no fabricated confidence. Defaults: five-minute inclusive loitering threshold, [22:00,06:00) property-local window, two-second inclusive continuity/telemetry/reorder bounds, confidence cutoff 0.5, 1 MiB/1,000-frame input limits, queues 256/16, agent max six tools/30 seconds, 10-second attempt timeout and one bounded retry. Missing/stale intervals never extend duration. Complete equality, failure and policy-overlap semantics/rationale: [DECISIONS.md](DECISIONS.md).

## 6. Installed dependencies

Backend/runtime/test direct dependencies: fastapi 0.168.3, uvicorn 0.58.0, pydantic 2.14.4, pydantic-settings 2.16.4, tzdata 2026.6, pytest 9.2.0, httpx 0.29.0. Full transitive pins: `backend/constraints.txt`; runtime definitions: `backend/requirements.txt`; test definitions: `requirements-dev.txt`. pypdf 7.4.1 was used only for private specification review and is not an app dependency.

Frontend/build/test: react 19.3.1, react-dom 19.3.1, @types/react 19.3.4, @types/react-dom 19.3.0, @vitejs/plugin-react 6.3.1, playwright-core 1.66.1, typescript 7.1.2, vite 8.4.4. Exact lockfile: `frontend/package-lock.json`. Existing Edge 159.0.4402.55 was reused; no browser/model download. No vision or agent framework installed. Versions are verified on this Windows environment; other deployment environments are not verified.

## 7. Exact executed installation, verification and startup commands

From the project root unless stated:

```powershell
git init -b main .
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install pypdf
.\.venv\Scripts\python.exe -m pip install fastapi uvicorn pydantic pydantic-settings tzdata pytest httpx
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
# The following three installation commands were executed with frontend as cwd:
npm.cmd install --save-exact react react-dom
npm.cmd install --save-dev --save-exact vite typescript @vitejs/plugin-react @types/react @types/react-dom
npm.cmd install --save-dev --save-exact playwright-core
# From root: clean lockfile installation, exit 0 (26 packages, audit reported 0 vulnerabilities):
npm.cmd --prefix frontend ci
.\.venv\Scripts\python.exe scripts/generate_development_fixtures.py
.\.venv\Scripts\python.exe scripts/render_acceptance.py
.\.venv\Scripts\python.exe scripts/verify_phase0.py
node frontend/tests/smoke.mjs
```

The recorded verifier executes `pip check`, `compileall -q backend scripts tests`, `pytest -q --junitxml=docs/evidence/pytest.xml`, npm `typecheck`, `test`, `build`, and `git check-ignore`. Exact executable paths, argv, cwd, raw stdout/stderr, timestamps and individual exits are in [foundation-verification.json](evidence/foundation-verification.json). All seven command exits were 0. The smoke artifact records exact Uvicorn and Vite launch argv, including the backend restart. Uvicorn used:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:create_app --factory --host 127.0.0.1 --port 8000 --workers 1
```

Vite smoke invoked its installed Node CLI directly with the same args as the documented `npm.cmd --prefix frontend run dev` / `run preview` scripts: loopback, strict ports 5173/4173. README contains exact user setup/start/test commands. Inspection also executed `Get-Location`, `rg --files`, `Get-ChildItem`, `git status --short`, `git rev-parse --show-toplevel`, version commands, read-only WMI/port queries, environment-name filtering, source reads and `git remote -v`. No secret values were requested. One-time private transcription/source-audit/documentation helper scripts are ignored local tooling, not app functionality.

## 8. Actual test results and exits

| Check | Actual result |
|---|---|
| Python foundation suite | **58 PASS**, 0 fail, exit 0; final recorded duration 13.01s; one deprecation warning |
| Python syntax/imports | compileall exit 0; app/settings/schema imports and API construction executed |
| Dependency compatibility | pip check exit 0; locked requirements install exit 0 |
| Frontend client tests | **2 PASS**, 0 fail, exit 0 |
| Frontend TypeScript | exit 0 |
| Production build | exit 0; 16 modules; JS 222.28 kB (69.70 kB gzip), CSS 2.62 kB |
| Real HTTP/browser smoke | **12 checks PASS**, exit 0 |
| Manifest/source coverage | 82 blueprint cases +20 boundaries; 82 expected behaviours/description/priority source matches |
| Private exclusions | automated ignore checks PASS; private specs and secrets untracked |

Initial frontend build **failed** TS2882 (missing CSS import type declaration); fixed with standard Vite client type reference and rerun successfully. Initial network/WMI/console-encoding obstacles and retries are recorded in [AI_USAGE_LOG.md](AI_USAGE_LOG.md). No test was removed or weakened. The 58+2 tests and 12 browser assertions do not imply any of the full product scenarios passed.

## 9. Actual GET /health response

HTTP **200**, obtained from real running Uvicorn and through both Vite proxies:

```json
{
  "status": "ok",
  "application": "Sentinel AI",
  "version": "0.1.0",
  "build_id": "phase0-local-20261219",
  "scope": "process_and_config",
  "checks": {
    "http_handler": "ok",
    "configuration": "validated"
  },
  "unimplemented": [
    "ingestion",
    "perception",
    "persistence",
    "temporal_reasoning",
    "policies",
    "alerts",
    "llm"
  ]
}
```

No persistence, perception, policy, temporal or model-health claim is made.

## 10. Frontend build and connectivity

Real Edge browser rendered the shell, switched all four labelled views, showed disconnect after actual backend termination, cleared stale health/version, recovered after restart, rechecked after refresh, fit 390px without horizontal overflow, and loaded the built production preview with backend connectivity. No uncaught browser JavaScript errors. [Smoke record](evidence/local-smoke.json), [desktop screenshot](evidence/shell-desktop.png), [mobile screenshot](evidence/shell-mobile.png). Desktop screenshot visually inspected. Tests stopped their own services afterward.

## 11. Local URLs

- UI development: `http://127.0.0.1:5173`
- API health: `http://127.0.0.1:8000/health`; API docs: `http://127.0.0.1:8000/docs`
- Built preview: `http://127.0.0.1:4173`

These become available when started using README commands; verification servers are stopped. They are not public URLs.

## 12. Public deployment

**BLOCKED**, user requested local-only and has no authorized host. No public URL, account, paid resource, tunnel, remote push or provisioning. Future deployment needs an authorized Python host, permitted source/deployment access and persistent disk for SQLite. A Worker/static-only host does not satisfy the frozen backend. H08 remains NOT RUN; no localhost-as-deployment claim.

## 13. Acceptance manifest counts

**64** A01–H08, **12** K01–K12, **6** M01–M06, **20** BV01–BV20 = **102 entries, all NOT RUN**. M06 is fault recovery, not an expected-to-fail mutant. Seven development input examples exist; independent fixed evaluation/held-out sets are not complete. Ground truth is outside application inputs. [Manifest](../evaluation/acceptance_manifest.json), [acceptance document](ACCEPTANCE_TESTS.md), [traceability](TRACEABILITY.md).

## 14. Unimplemented features

Simulator/replay engine, ingestion, persistent frame indexing/SQLite, telemetry synchronization, detector/tracker, temporal memory, rules/alerts/deduplication, retrieval/evidence serving, tool-capable LLM/grounding/fallback, summaries/follow-up, Scenario Lab execution, A/B/C runners, independent/held-out datasets, public deployment, final technical report and candidate recording. Proposed contracts/configuration do not implement these features.

## 15. Known bugs, risks and limitations

No unresolved failure found in the executed local scope. Starlette 1.11.1 warns its httpx test-client integration is deprecated; current pinned tests pass, migration can be reviewed before dependency upgrades. Node 25.5.0 is this machine's tested runtime; hosting LTS/runtime choice remains unverified. Docker absent; low free RAM and integrated GPU constrain future real video. Schema validation cannot establish evidence existence or factual truth; future DB/agent validators are mandatory. Production deployment packaging/auth/resource enforcement are not implemented. No visual-model accuracy, security-incident performance, full acceptance success or benchmark measured. Public availability and receipt email were not independently verified.

## 16. Blockers requiring user action

No action required to run Phase 0 locally. Before public release: supply/authorize compatible hosting and persistent storage. Before the agent phase: select/verify a provider/model and configure credentials securely (never paste keys into reports). Before real video: provide a permitted clip and verify detector/compute feasibility. Candidate must author/record own-voice walkthrough and final submission. Review this phase and explicitly approve Phase 1 before any ingestion/persistence work.

## 17. Git state

Initialized isolated `main` repository in this workspace; the parent Desktop repository and its unrelated edits were left untouched. No remote configured or push performed. At report generation files are uncommitted; final local commit and clean-status result are reported separately after review of staging. Build `phase0-local-20261219` plus source fingerprints identifies verified code regardless of later documentation commit. Private specs, secrets, databases, virtualenv, node_modules, bundles/caches and local tooling/logs are excluded.

## 18. Plain-language explanation

Built the project's tested starting point: a small backend that honestly says what is running, a dashboard shell that checks it, and validated data shapes/defaults for future security intelligence. The documents and separate fixtures make later behavior testable without inventing results. The shell does not monitor a property or produce security conclusions yet.

## 19. Readiness assessment and stop

**PASS WITH EXTERNAL BLOCKERS**: required local Phase 0 foundation verified. Public hosting blocks future deployment/D-2/H08; missing model configuration blocks future agent execution; clip/compute feasibility affects conditional video extension. All required local foundation checks have evidence. Phase 1 has not started; stop here for user review and explicit approval.

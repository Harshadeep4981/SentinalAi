# Sentinel AI — technical report

**Build reference:** `phase5-local-20261220` with subsequent local recovery edits
**Verification date:** 20 December 2026 (IST)
**Release state:** Locally demonstrable; not a public release. Phase 5 evaluation and public deployment gates remain incomplete.

## Problem and feature specification

Sentinel AI is a local prototype for turning simulated drone observations and telemetry into time-aware, reviewable security evidence. The user can replay a scenario, inspect indexed frames and temporal events, review deterministic policy alerts, retrieve evidence, and ask questions through a bounded agent interface.

Implemented feature scope:

- Persist session, frame, telemetry, observation, track, event, policy, alert, investigation, conversation and trace records in SQLite.
- Index source frames independently of whether an observation is extracted; preserve event time separately from ingestion time.
- Aggregate supported observations into visits and events. Apply a property-local overnight monitored-gate policy with a configurable supported-duration threshold; emit deterministic alerts independently of the LLM.
- Retrieve session-scoped frames, observations, tracks, events, alerts and linked evidence.
- Queue bounded read-only investigations, validate structured claims against committed evidence, persist results and sanitized traces, and return labelled deterministic fallback on provider failure.
- Present actual replay progress and stored evidence in Monitor, Incident, Memory + Ask and the local Scenario Lab.

## Architecture

The application is a Python/FastAPI/Pydantic modular monolith with one replay worker and one bounded investigation worker. SQLite WAL provides durable transactional storage and indexes. Replay and direct ingestion share the storage and temporal path. The React/TypeScript/Vite frontend uses the local FastAPI API and polling.

The path is **simulation input → validation/indexing → observations → temporal memory → deterministic policy → optional investigation → evidence validation → UI**. The LLM has typed, read-only, session-scoped tools and limits of six tool executions and 30 seconds per job. Provider failure does not suppress deterministic alerts or retrieval.

Simulation emits authored observations and text-grammar results. OpenCV, a detector, ByteTrack, real video inference, drone control, biometric identity and physical identity matching are not implemented. Track IDs are temporary session identifiers.

## Temporal intelligence and security policies

Event time and ingestion time are stored separately. Simulation uses virtual event timestamps and accelerated replay. Duplicate frames are idempotent; conflicting evidence is rejected. Delayed frames are retained as evidence but excluded from live temporal state when outside the reorder buffer. Telemetry joins only to a prior fresh sample within the configured tolerance; missing or stale samples remain unknown.

Visits group observations by scoped track and zone. Supported intervals may bridge only the configured maximum observation gap. Gaps do not extend presence or prove departure. The default gate policy covers `gate` and `main_gate`, persons, local 22:00 inclusive to 06:00 exclusive, and 300 seconds of supported presence. Alert keys prevent duplicate alerts for an event/policy version. A configurable restricted-zone policy describes observed presence; it does not infer crossing or authorization.

## Agent, grounding and failure handling

The agent receives committed evidence through a bounded tool registry. The server fixes session scope. Retrieved text and user questions are treated as untrusted data. Structured facts must reference retrieved evidence and are checked against committed records; numeric values and rendered answers are recomputed by application code. Unsupported evidence produces clarification/abstention or deterministic fallback. Tool arguments and summaries are persisted with redaction; raw model reasoning is not retained.

The Groq GPT-OSS request path was corrected after diagnostics found that tool definitions combined with JSON-object response mode were rejected. Tool selection now omits JSON mode; a separate tool-free request obtains final JSON. Sequential tool calls and validation limits remain active. One genuine direct Ask completed in 3.208 seconds with a successful `get_object_history` call. Its sanitized metadata is in [phase5-live-ask-trace.json](evidence/phase5-live-ask-trace.json). A subsequent six-job workflow hit provider rate limits on every job and fell back. Retry-After support is covered by a local transport test after the recovery change; live quota recovery has not been retested.

## Technology and engineering decisions

- Python 3.12, FastAPI, Pydantic, SQLite/WAL, pytest.
- React, TypeScript, Vite, Node test runner and Playwright Core with installed Microsoft Edge.
- One modular process, one demo replay worker, no separate database, vector store or orchestration framework.
- Deterministic policy decisions remain separate from optional LLM investigation.
- Ground truth is excluded from production application imports; the Scenario Lab catalog adapter is in `backend/local_lab.py` and local-only.
- Provider and SQLite errors remain visible through status/fallback paths without logging secrets or provider bodies.

## Verification evidence

| Check | Actual result | Scope |
|---|---|---|
| Python regression | **164 passed, 0 failed**, 95.56 s; one Starlette/httpx deprecation warning | `.venv\Scripts\python.exe -m pytest -q --junitxml=docs/evidence/phase8-pytest.xml` |
| Frontend tests | **2 passed** | `npm.cmd test` in `frontend` |
| Typecheck | PASS | `npm.cmd run typecheck` |
| Production frontend build | PASS; 18 modules | `npm.cmd run build` |
| Local Edge/API smoke | PASS; 181 frames/observations, 1 event/visit/alert, 0 duplicate inputs, 0 page errors, 11.48 s | Edge 159; current synthetic aggregate table and deterministic fallback; `docs/evidence/phase4-browser-smoke.json` |
| Production preview and same-origin FastAPI routing | PASS locally | Edge 159; Vite proxy plus direct API path; FastAPI served the built Monitor; health/ready schema v4; evaluation route 404; second browser denied session listing/retrieval; zero page errors; `docs/evidence/phase7-production-preview-smoke.json` |
| Direct live Ask | PASS for one path; 1 tool execution, 3 model requests, 3.208 s | Temporary DB, one successful `get_object_history` call; no claim of general live reliability |
| Persisted multi-path live workflow | BLOCKED | Six jobs, all rate-limited and fell back |
| Compact synthetic A/B/C-fallback pilot | PARTIALLY VERIFIED | Fixed 4 cases and held-out challenge 2 cases; tiny synthetic scope, live C NOT RUN; see `phase5-synthetic-evaluation.json` |
| M01/M03 mutation checks | NOT RUN | Remain NOT RUN in manifest |
| Public deployment | NOT RUN | Render free Blueprint prepared; actual service, URL and public incognito smoke remain unverified; see final deployment update below |

Latest JUnit output is [phase8-pytest.xml](evidence/phase8-pytest.xml); historical machine-readable release evidence remains in [phase5-verification.json](evidence/phase5-verification.json). The manifest remains **63 PASS / 39 NOT RUN**. Passing the broad test suite does not promote unexecuted acceptance cases.

## Performance

Historical local measurements on Windows 11, Python 3.12.1, 12 logical processors and fresh SQLite WAL/FULL databases: 10-frame ingestion 77.58–86.91 fps, 181-frame replay 52.22–67.91 fps, and synthetic 1,000-frame/five-track ingestion 43.18 fps. Historical scripted test-double runner latency was p50/p95 54.08/65.39 ms; deterministic fallback 9.09/13.36 ms; indexed `get_alert` retrieval 8.61/12.26 ms. These are not live-provider latency or independent accuracy measurements. The latest browser replay took 9.87 seconds. The single direct live Ask was 3.208 seconds end-to-end; no provider-only timing was captured.

## Evaluation

Seven Scenario Lab fixtures remain development contracts. A separate tiny frozen synthetic pilot was later run as described in the dated release recovery addendum; it is not external validation. Its raw input/output evidence is local and deliberately excluded from the clean source archive. Held-out precision/recall are undefined and no QA abstention measurement exists. Live Variant C remains blocked by provider limits.

## AI-assisted development process

AI assistance was used to inspect and modify the provider adapter, runner, evidence grounding, persistence validation, tests and documentation. A provider diagnostic separated chat, tool, JSON and combined request behavior; the combined Groq tool-plus-JSON request was rejected. A corrected direct request produced one real model-selected tool call. The later multi-path workflow rate-limited and is reported as fallback. All model-facing development and test-double evidence is distinguished from the single live result. No secret value, private specification content, fabricated answer, or invented metric is included here.

## Limitations and release decision

The application is simulation-only. It has no real-video detector/tracker or independent external evaluation; the small synthetic pilot does not change this. Full live workflow acceptance remains unverified and provider rate-limited. Local production-mode session isolation is partially verified with a browser-owner cookie, but actual Render hosting, HTTPS routing, public-browser verification and hosted abuse behavior have not been tested. No public URL exists. Render free storage is ephemeral, so the prepared demo is not durable.

**Decision:** local synthetic production preview is partially verified with fallback clearly labelled. The Render deployment is prepared but not verified; do not claim public deployment or completed Phase 5 evaluation.

## 20 December release recovery addendum (12:22 IST pilot; current local changes)

A compact frozen synthetic pilot was authored and executed. The fixed split has four scenarios and the held-out challenge split has two. Input and label hashes are recorded in `docs/evidence/phase5-evaluation-freeze.json`; labels live under `evaluation/labels/`, outside runtime application code. The held-out split was consumed once and must not be described as unseen now.

Actual results are in `docs/evidence/phase5-synthetic-evaluation.json`. Fixed split: Variant A frame baseline TP/FP/FN 1/3/1 (precision 0.25, recall 0.50); Variant B temporal baseline 2/0/0 (precision/recall 1.0/1.0), visit MAE 0, unique indexing 161/161, zero duplicate alerts, latency p50/p95 63.047/80.587 ms. Variant C was deterministic fallback, not live model: same deterministic alerts, two fallback jobs, zero model requests/tool calls, and 14/14 evidence references found. Held-out two-scenario split had no positive alerts, so precision/recall are undefined; B indexed 7/7 unique frames, visit MAE 0, one duplicate input and zero duplicate alerts. Its B latency p50/p95 was 74.174 ms. No question-answer prompts were included, so abstention quality was not measured. Live C remains BLOCKED / NOT RUN due recent provider limits. These tiny synthetic results are a pilot only and do not establish independent accuracy or satisfy full evaluation gates.

Local hardening adds bounded per-client HTTP request windows and `/ready` SQLite/schema checks. Targeted API tests pass. `scripts/run_local_demo.ps1` launches loopback-only with an isolated SQLite file and disables the provider. This does not provide authentication: session identifiers are not access control. Public exposure remains BLOCKED pending authentication, authorized host, external routing/persistence checks and browser verification. The process-local limiter is not a substitute for trusted gateway controls and can see a proxy address in hosted deployments.

Current manifest remains 63 PASS / 39 NOT RUN. G07, G08, BV18, M01 and M03 remain NOT RUN; the pilot does not upgrade acceptance cases. Final Python regression, frontend tests/typecheck/production build, and Edge/API smoke have now been run; exact Python count is in `docs/evidence/phase7-pytest.xml`, frontend tests were 2/2, typecheck/build passed, and browser smoke passed with zero page errors.

## Final deployment-readiness update (20 December 2026, local evidence only)

The current working tree adds a Render free-plan Docker Blueprint (`render.yaml`) and production packaging. Render settings: service `sentinel-ai-demo`; Docker runtime; root directory `.`; Dockerfile `./Dockerfile`; Docker context `.`; branch `sentinel-release`; auto-deploy on commit; one instance; health check `/ready`; no paid resources. Docker builds the Vite production frontend in Node 22 and runs Python 3.12 as a non-root user. Runtime command is `sh -c 'exec uvicorn backend.app.main:create_app --factory --host 0.0.0.0 --port ${PORT:-10000} --workers 1'`. Render supplies `PORT`; the fallback is for local runs. The environment sets production mode, public demo mode, a separate `/tmp/sentinel-demo.sqlite3` database, small request/client caps, and `SENTINEL_AGENT_ENABLED=false`. No credential or provider secret is part of the package.

The Docker context excludes `.env`, private specifications, tests, evaluation and held-out fixtures/labels, databases, generated verification files, caches, and local build output. Only bundled development synthetic scenarios ship. Production evaluation catalog access returns 404. The app serves the built frontend and handles same-origin `/api/...` requests directly; the local Vite proxy was not relied on for the FastAPI production-mode browser check.

Production-mode local Edge verification at `docs/evidence/phase7-production-preview-smoke.json` passed. It opened Monitor through both Vite preview and the FastAPI static mount; exercised direct and proxied API paths; checked `/health`, `/ready` and SQLite schema v4; confirmed the evaluation route returns 404; created a session in one browser context; and confirmed another context sees no session and receives 404 for the session ID. Browser reported zero page errors. This is localhost evidence only.

**Deployment status:** no Render Blueprint import/build, assigned URL, public HTTPS, or public incognito check has been verified. Do not submit a URL until Render assigns one and the hosted smoke completes. Reviewer access after service activation: open the actual assigned Render URL in a fresh browser; no account or API key should be required; use Monitor to create a synthetic session. Each browser receives an isolated owner cookie. Active ownership is in process memory, so a restart invalidates access to existing sessions. Render's free filesystem is ephemeral, may spin down, and has no persistent disk; all SQLite data is disposable. This configuration is for a temporary synthetic demonstration only, not durable production or confidential evidence.

The actual local Docker image build was not run because Docker/Podman are unavailable here. Render startup, hosted routing, HTTPS, cold start, and public request behavior remain NOT RUN. A pushed Blueprint file alone would not prove Render created a service.

### Acceptance and remaining blockers

The manifest remains 63 PASS / 39 NOT RUN. Current local production browser evidence does not pass H08, which requires an actual public URL/incognito flow. The remaining 19 P0 cases are A02, A07, B08, D03, E08, G07, H01, H08, K01, K07, M01, M03, BV09, BV11, BV12, BV16, BV17, BV19 and BV20. G07 prompt-injection and G08 automatic live explanation are blocked by recent provider rate limits. BV18's six-call/seventh-call portion passed a targeted test, but exact deadline cancellation at 30 seconds was not run, so it remains NOT RUN. No isolated frame-deduplication or telemetry-validation mutant runner exists for M01/M03; no mutation result is claimed. Local ownership evidence is not a substitute for public H08.

The fixed/held-out synthetic pilot remains unchanged and consumed; Variant C was fallback, not live. No new live request is claimed. The public Render profile disables model inference. The technical walkthrough is a script and must be recorded by the user in their own voice; no voice file is present.

Machine-readable latest local sprint results: [`phase8-release-verification.json`](evidence/phase8-release-verification.json). The acceptance manifest's 63/39 total is unchanged; H08 now records the partial local browser evidence while remaining NOT RUN.
# Product quality and public results addendum — 21 December 2026

The follow-up UI sprint added a dedicated responsive Monitor layout, clearer replay progress and state controls, evidence panels, consistent controls/status components, bounded Memory + Ask result lists and explicit empty states. The displayed `gate` search example matches the development fixture observations. Conversation roles, evidence links and deterministic fallback origin are visually distinct. Live AI remains disabled in the public profile.

The public Evaluation workspace now renders `frontend/public/evaluation-summary.json`, a versioned sanitized aggregate built from `phase5-synthetic-summary.json`, `phase5-verification.json` and `phase8-release-verification.json`. It displays the frozen four-case synthetic pilot, two consumed challenge cases, historical A/B results, C fallback grounding, historical test and acceptance totals, and limitations. It does not load the internal Scenario Lab API, ground-truth labels or raw per-scenario outputs. The production Scenario Lab route remains verified as 404 in local production mode.

Verification on 21 December: `npm.cmd test` 4/4 passed; `npm.cmd run typecheck` passed; `npm.cmd run build` passed (Vite 18 modules). Edge 159 production-preview smoke passed with midnight replay 181/181, daytime replay 10/10, incident selection/evidence navigation, fallback Ask and one-sentence summary. Monitor, Incidents, Memory + Ask and Evaluation were checked in no-session and populated/no-session states at 1440, 1280, 768 and 390 pixels; measured document width equalled viewport width and zero visible controls crossed viewport bounds. Browser page errors, request failures and requests to the internal Evaluation API were zero. Artifact: `docs/evidence/phase10-public-product-smoke.json`; representative screenshots: `docs/evidence/phase10-evaluation-public-1440.png`, `phase10-memory-empty-1440.png`, `phase10-incidents-empty-1440.png`, and `phase10-monitor-populated.png`.

This evidence comes from a local production-mode preview, not the public Render service. The new hosted build and browser behavior remain UNVERIFIED until Render serves the commit. Historical synthetic measurements and the 164-Python/2-frontend counts are not current hosted or independent model accuracy. Acceptance remains 63 PASS / 39 NOT RUN, including 19 P0 NOT RUN. Do not describe this work as externally evaluated or deployed/verified.


## Final recovery continuation — 21 December 2026

This addendum records only new local results from the recovery continuation. The hosted Render deployment remains commit `6db45d1`; these local changes have not been pushed or deployed.

The E04 `104/181` report followed a generic “Replay complete” UI wait and was not tied to the new session ID. A corrected hosted fresh-context UI wait did match the new ID and showed `Replay complete · 181 / 181`. That run’s owner-scoped evidence read was not completed, and a subsequent session attempt was rate-limited. Hosted midnight alert/evidence remains BLOCKED, not failed or passed. In a local production-mode FastAPI preview with a 60/min per-IP limiter, the exact-session midnight run completed 181/181, persisted 181 observations, one gate visit with 360 seconds supported presence, exactly one `gate_loitering` alert and 100 linked evidence rows. The normal daytime fixture completed 10/10 with no alerts.

The rate-limit source was verified in code: one-second Monitor refreshes loaded progress, frames, tracks and events, while AgentWorkspace separately polled provider, conversation and summary state. The app now polls only progress every three seconds while running, performs full evidence reconciliation after terminal state, refreshes idle data every 15 seconds, honors `Retry-After` on 429, and avoids periodic AgentWorkspace reads unless a conversation or selected alert is active. Session-keyed components and active-session checks prevent stale responses from replacing the selected session. The local two-scenario browser trace recorded 61 HTTP 200 and 2 HTTP 201 responses, zero 429, zero failed requests, and zero page errors (12 health requests were exempt from the limiter; 51 requests counted against the 60/min window).

The fallback router now answers object/class summaries, person events, filtered zone observations, repeat track evidence, first-observation queries, duration, alert explanation, and contextual zone/evidence follow-ups from persisted records. It distinguishes distinct tracks, indexed frames and observation records. Event-grounded duration/alert evidence references span the first, intermediate, configured policy-threshold crossing and final evidence rows when those records exist. In the local Edge smoke, a user message displayed only “You” and its question; the assistant response carried the fallback origin and evidence. The response is still deterministic fallback in the public profile.

A one-job local provider probe used existing configured OpenAI-compatible/Groq settings without printing credential values. One genuine model-selected `get_event_statistics` read-only tool executed successfully. Subsequent provider 429s and an invalid tool-arguments response caused deterministic fallback, which returned the evidence-backed 6-minute (360-second) answer with four spread-out frame references. This is partial local live-agent evidence: no live final model answer, contextual live follow-up, or hosted live request was verified. Public model calls remain disabled.

Regression evidence after these changes: full Python `pytest -q --junitxml=docs/evidence/recovery-pytest.xml`: **165 passed, 0 failed**, 59.65 seconds, one existing Starlette/httpx TestClient deprecation warning. Frontend `npm.cmd test`: **4 passed, 0 failed**; `npm.cmd run typecheck`: PASS; `npm.cmd run build`: PASS. Local Edge production preview: midnight 181/181, 360-second event, one alert, linked evidence; daytime 10/10 and no alerts; fallback Ask and role rendering worked; no 429 or browser errors. Evidence: `polling-production-preview-smoke.json`, `fallback-ui-production-preview.json`, `live-groq-probe.json`.

The 32-case hosted evaluator totals remain **19 PASS / 4 FAIL / 9 BLOCKED**. E04, E20 and E25 remain blocked for hosted proof; local evidence does not upgrade them. The other known failures are E08, E13, E14 and E21 on the current hosted release. No new acceptance-manifest PASS is claimed. No release commit, push, or Render deployment was made during this addendum; the stable hosted release is unchanged.

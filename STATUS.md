# Sentinel AI status

**Phase 0:** PASS WITH EXTERNAL BLOCKERS at baseline `acc385e`.
**Phase 1:** PASS WITH EXTERNAL BLOCKERS; evidence preserved in `docs/PHASE1_REPORT.md`.
**Phase 2:** VERIFIED locally; evidence preserved in `docs/PHASE2_REPORT.md`.
**Phase 3:** Locally verified with a later bounded live Ask request passing; complete live workflows remain provider-rate-limited. Corrective evidence is appended to `docs/PHASE3_REPORT.md`.
**Phase 4:** VERIFIED locally; evidence preserved in `docs/PHASE4_REPORT.md`.
**Phase 5:** PARTIALLY VERIFIED / GATE BLOCKED. A compact synthetic pilot was frozen and executed (fixed 4 cases, held-out challenge 2 cases, A/B/C-fallback); live C was not run. Current release checks and outcomes are in `docs/evidence/phase5-verification.json` and `docs/evidence/phase7-pytest.xml`. Acceptance remains 63 PASS / 39 NOT RUN; G07/G08/BV18/M01/M03 remain NOT RUN.
**Phase 6:** Local production packaging and session isolation are PARTIALLY VERIFIED. Render free Blueprint, Dockerfile, production API routing, per-browser session ownership, bounded local request limits, and production exclusion of ground-truth routes were added. Local Edge production-preview smoke passed; Render deployment and public incognito verification remain NOT RUN. The free filesystem is ephemeral; the demonstration is synthetic and model calls are disabled. See `docs/PHASE6_LOCAL_READINESS.md`.
**Phase 7:** Technical report, walkthrough script, and clean source archive are prepared. The report now records the local production-preview evidence and external deployment blocker. A real public URL has not been verified. Archive: `release/sentinel-ai-demo-source-20261220.zip` (must be regenerated from the final verified tree before submission; excludes secrets, private specs, evaluation labels/inputs and raw per-scenario results). See `docs/FINAL_TECHNICAL_REPORT.md` and `docs/VIDEO_WALKTHROUGH_SCRIPT.md`.
**Final completion sprint:** Python regression 164/164 passed (95.56 s, one deprecation warning); frontend tests 2/2, typecheck and production build passed; Edge 159 production-mode local smoke passed at 09:20 UTC. Acceptance remains 63 PASS / 39 NOT RUN. Render config is prepared but no actual service URL or public-browser verification exists. See `docs/FINAL_TECHNICAL_REPORT.md` final deployment-readiness update.
**Local recovery snapshot:** commit `0e4cb39`, explicitly partial and unpushed. Branch `main` remains divergent from `origin/main`; only a pre-existing untracked `.vscode/` directory remains outside the snapshot.

## 21 December product polish sprint

Commit `fa4f057` is the previous release-branch UI correction. The follow-up Monitor, workspace and public Evaluation results changes are locally verified and do not alter backend behavior. The sanitized aggregate summary is `frontend/public/evaluation-summary.json`; its source data are linked in that file and the UI identifies results as historical local synthetic evidence. The local production-mode Edge smoke passed on 21 December 2026: two scenarios completed (midnight 181/181, normal daytime 10/10), incident evidence navigation, fallback Ask, one-sentence summary, no-session and populated views across four workspaces at 1440/1280/768/390px, no clipped controls or horizontal overflow, no browser errors/request failures, and no requests to the internal evaluation API; the internal route still returned 404 when checked directly. Exact measurements and browser details: `docs/evidence/phase10-public-product-smoke.json`. Frontend tests passed 4/4; TypeScript typecheck and production build passed. Public Render deployment for this new sprint commit is NOT YET VERIFIED. The earlier hosted deployment and public access limits remain distinct from this local production-preview evidence.

## Phase 3 delivered

The existing project now has an optional OpenAI-compatible provider, a durable bounded investigation worker, automatic investigation jobs for committed alerts, six-call/30-second limits, typed session-scoped read-only tools, structured claim/evidence validation, persisted results and redacted tool traces, contextual conversations and deterministic one-sentence/session-date summaries. The frontend integrates Memory + Ask, investigation state, labelled fallback, trace details and selected evidence frames. Provider absence/failure does not gate deterministic alerts or retrieval.

At the Phase 3 baseline, live inference was not attempted because provider configuration was absent. In the Phase 5 recovery, configuration fields were present without values being printed; one direct Ask completed with one model-selected history tool. A six-job persisted workflow later hit provider rate limits on all jobs. No key value was read, echoed, or added to the project. See the corrective addendum in `docs/PHASE3_REPORT.md`.

## Verification evidence

`docs/evidence/phase3-verification.json` records the historical Phase 3 baseline. Its original full Python run passed **150/150**; current Phase 5 recovery regression passed **159/159** (see `docs/evidence/phase5-verification.json`). Frontend tests passed **2/2**, TypeScript typecheck and production build passed. Edge smoke passed; current Phase 5 smoke completed in 9.87 seconds with 181 indexed frames/observations, one event/visit/alert and zero page errors.

The benchmark in `docs/evidence/phase3-benchmark.json` ran on Windows 11, Python 3.12.1, 12 logical processors, fresh local SQLite WAL/FULL databases. Three 10-frame runs measured 77.58–86.91 fps; three 181-frame runs measured 52.22–67.91 fps; synthetic 1,000-frame/five-track ingestion measured 43.18 fps. Thirty scripted test-double runner cases completed with validated output (p50/p95 54.08/65.39 ms); deterministic fallback (zero provider/tool calls) measured 9.09/13.36 ms; indexed `get_alert` retrieval measured 8.61/12.26 ms. These exclude live model latency and result persistence. Python `tracemalloc` is not whole-process RSS.

## Implementation status and boundaries

| Area | Status | Evidence / limit |
|---|---|---|
| SQLite v4 persistence, indexes and result/trace lifecycle | VERIFIED locally | Python regression, persistence guard, restart recovery, browser backend restart. Temporary local databases only. |
| Automatic alert investigation and worker recovery | VERIFIED with deterministic fallback and test doubles | Durable jobs, restart recovery, deduplication, provider outage and alert continuity tests. |
| Typed tools, structured claims and evidence validation | PARTIALLY VERIFIED | Actual `get_alert` test-double path and one genuine live `get_object_history` selection; malformed/unsupported claims rejected. Full live workflow remains provider-rate-limited. |
| Ask, contextual follow-up, summary and Monitor/Incident UI | VERIFIED for local fallback and test-double paths | Integration tests and real Edge flow. Live model reasoning and response quality not verified. |
| Provider timeout, rate limit, malformed response, size and auth handling | VERIFIED with mocked HTTP transport/test doubles | No real provider request or credentials. |
| Prompt injection resistance | PARTIALLY VERIFIED | Prompt treats external text as untrusted, allowlist is read-only, and deterministic fixture path was exercised. No live-model injection test. G07 remains NOT RUN. |
| Acceptance manifest | PARTIALLY VERIFIED | 63/102 cases PASS; 39 remain NOT RUN. Phase 3 G08 and full BV18 boundary remain NOT RUN. |
| Real-video perception, public hosting and held-out evaluation | BLOCKED / DEFERRED | No video/model/labels or authorized host supplied. Localhost is not public deployment. |

The Phase 3 frontend regression emitted one Starlette/httpx `TestClient` deprecation warning; there were no failures. See `docs/PHASE3_REPORT.md` for exact Phase 3 commands, acceptance IDs and limits.

## Phase 4 gate

The fourth workspace now runs all seven implemented development scenarios through the real session/replay/SQLite path. Separately stored expectations are only exposed by a read-only Scenario Lab catalog in local mode and do not enter ingestion, policy or agent logic. The UI shows actual progress/counts, development-contract checks, event timeline, policy and uncertainty, evidence frames, investigation origin/trace, contextual Ask and a one-sentence summary. Unsupported simultaneous incidents, safety diagnosis, 10,000-frame UI runs, live video and injected provider failure are labelled as unsupported.

Phase 4 Python integration tests passed **3/3**; frontend tests passed **2/2**, typecheck and production build passed. Real Edge/API smoke passed with 181 frames/observations, 1 event/visit, 1 alert, 0 duplicate inputs and 0 browser page errors. Details: [`PHASE4_REPORT.md`](docs/PHASE4_REPORT.md), [`phase4-verification.json`](docs/evidence/phase4-verification.json), [`phase4-browser-smoke.json`](docs/evidence/phase4-browser-smoke.json). The fixture expectations are development contracts, not independent evaluation evidence.

## Phase 5?7 release gate

A fixed synthetic four-scenario set and separate two-scenario challenge set were hash-frozen before evaluation. Variant A fixed results: TP/FP/FN 1/3/1, precision 0.25, recall 0.50. Variant B: 2/0/0, precision/recall 1.0/1.0, visit MAE 0, unique indexing 161/161, zero duplicate alerts, p50/p95 63.047/80.587 ms. Variant C was deterministic fallback with zero model and tool calls and 14/14 evidence references found. Held-out precision/recall are undefined because there are no positive alert labels; B indexing was 7/7, visit MAE 0, one duplicate input and zero duplicate alerts. This is a tiny synthetic pilot, not independent validation; live C was not run.

API hardening includes process-local request windows and `/ready` database/schema checks. The loopback-only launcher uses a separate SQLite DB and disables the provider. No session authentication exists, so public deployment remains BLOCKED. A clean source archive excludes `.env`, private specifications, evaluation labels/inputs, raw scenario outputs, databases, dependencies and caches.

Acceptance remains **63 PASS / 39 NOT RUN**; public local-preview checks do not satisfy the public URL case H08. G07, G08, BV18, M01 and M03 remain NOT RUN. The new production owner-cookie test verifies browser separation locally, but no public incognito test has run. Full per-case status remains in `evaluation/acceptance_manifest.json`.


## Final recovery continuation â€” 21 December 2026

- Corrected the E04 audit harness to bind terminal-state checks to the newly created session ID. A fresh hosted UI run showed `Replay complete`, 181/181. The owner-scoped alert/evidence read was not completed; the next hosted create returned 429. E04 remains BLOCKED for hosted alert/evidence proof, not a confirmed replay failure.
- Root cause of audit 429s: Renderâ€™s per-IP limiter is 60/min, while the Monitor previously polled progress, frames, tracks and events every second; AgentWorkspace independently polled provider/conversation/summary state. Reduced active replay polling to progress-only at three seconds, idle refresh to 15 seconds, used Retry-After backoff, stopped AgentWorkspace polling until an alert or conversation is active, and keyed session workspaces to prevent stale conversation reuse.
- Added deterministic fallback routes for object/class summaries, person/event lists, zone observations, repeat track evidence, first observation and contextual zone/evidence follow-ups. Duration/alert evidence now samples first, intermediate and last records; durations are human-readable. User messages no longer receive assistant status/evidence metadata.
- Verification: full Python suite 165 passed, 0 failed (59.65 s; one existing Starlette/httpx TestClient deprecation warning); frontend tests 4/4, typecheck PASS, production build PASS. Production-mode Edge preview verified midnight 181/181, 360-second visit, one gate_loitering alert, 100 evidence rows, daytime 10/10/no alerts, and no 429s. The two-scenario run issued 51 requests counted against the limiter plus 12 health requests exempt from it; 63 responses were 61 HTTP 200 and 2 HTTP 201.
- One bounded local Groq probe used existing configuration without printing credentials. A genuine model-selected `get_event_statistics` tool executed, then later provider rate limit and invalid tool JSON led to deterministic fallback. This is partial local evidence, not a verified live final answer or hosted live AI. Public model inference remains disabled.
- Hosted deployment remains at 6db45d1; candidate changes are uncommitted and not deployed. Hosted E04 alert/evidence, E20 and full E25 remain BLOCKED. See `docs/evidence/polling-production-preview-smoke.json`, `docs/evidence/fallback-ui-production-preview.json`, `docs/evidence/live-groq-probe.json` and the hosted evaluator audit. Acceptance remains historical 63 PASS / 39 NOT RUN; no hosted case was upgraded from local evidence.

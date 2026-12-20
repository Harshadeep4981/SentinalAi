# Sentinel AI status

**Phase 0:** PASS WITH EXTERNAL BLOCKERS at baseline `acc385e`.
**Phase 1:** PASS WITH EXTERNAL BLOCKERS; evidence preserved in `docs/PHASE1_REPORT.md`.
**Phase 2:** VERIFIED locally; evidence preserved in `docs/PHASE2_REPORT.md`.
**Phase 3:** Locally verified with a later bounded live Ask request passing; complete live workflows remain provider-rate-limited. Corrective evidence is appended to `docs/PHASE3_REPORT.md`.
**Phase 4:** VERIFIED locally; evidence preserved in `docs/PHASE4_REPORT.md`.
**Phase 5:** PARTIALLY VERIFIED / GATE BLOCKED. Final full Python regression passed 160/160 in 93.04 seconds; frontend tests 2/2, typecheck, production build, and Edge/API smoke passed. A bounded direct live Ask completed with one successful `get_object_history` tool call, but a six-job persisted workflow subsequently hit provider rate limits on every job. Fixed/held-out datasets, A/B/C evaluation, and complete live acceptance cases remain outstanding. See `docs/PHASE5_REPORT.md`.
**Phase 6:** Local readiness documented; public deployment blocked. No host, external deployment, or remote push was authorized or performed. See `docs/PHASE6_LOCAL_READINESS.md`.
**Phase 7:** Submission preparation artifacts are ready for review; application release remains partial and public deployment is blocked. See `docs/FINAL_TECHNICAL_REPORT.md` and `docs/VIDEO_WALKTHROUGH_SCRIPT.md`.
**Local recovery snapshot:** commit `0e4cb39`, explicitly partial and unpushed. Branch `main` remains divergent from `origin/main`; only a pre-existing untracked `.vscode/` directory remains outside the snapshot.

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
| Acceptance manifest | PARTIALLY VERIFIED | 61/102 cases PASS across prior phases and this phase; 41 remain NOT RUN. Phase 3 G08 and full BV18 boundary remain NOT RUN. |
| Real-video perception, public hosting and held-out evaluation | BLOCKED / DEFERRED | No video/model/labels or authorized host supplied. Localhost is not public deployment. |

The Phase 3 frontend regression emitted one Starlette/httpx `TestClient` deprecation warning; there were no failures. See `docs/PHASE3_REPORT.md` for exact Phase 3 commands, acceptance IDs and limits.

## Phase 4 gate

The fourth workspace now runs all seven implemented development scenarios through the real session/replay/SQLite path. Separately stored expectations are only exposed by a read-only Scenario Lab catalog in local mode and do not enter ingestion, policy or agent logic. The UI shows actual progress/counts, development-contract checks, event timeline, policy and uncertainty, evidence frames, investigation origin/trace, contextual Ask and a one-sentence summary. Unsupported simultaneous incidents, safety diagnosis, 10,000-frame UI runs, live video and injected provider failure are labelled as unsupported.

Phase 4 Python integration tests passed **3/3**; frontend tests passed **2/2**, typecheck and production build passed. Real Edge/API smoke passed with 181 frames/observations, 1 event/visit, 1 alert, 0 duplicate inputs and 0 browser page errors. Details: [`PHASE4_REPORT.md`](docs/PHASE4_REPORT.md), [`phase4-verification.json`](docs/evidence/phase4-verification.json), [`phase4-browser-smoke.json`](docs/evidence/phase4-browser-smoke.json). The fixture expectations are development contracts, not independent evaluation evidence.

## Phase 5 gate

The latest full Python regression passed **160/160** in **93.04 seconds** on 20 December 2026 after provider integration and bounded Retry-After handling. Frontend tests passed **2/2**, TypeScript passed, production build passed, and the real Edge Scenario Lab/API smoke passed with 181 frames indexed, 181 observations, one event/visit, one alert, zero duplicates and zero page errors. Current exact results are in `docs/evidence/phase5-verification.json` and `docs/evidence/phase5-pytest.xml`.

The first Phase 5 probe exposed a Groq GPT-OSS incompatibility when tool definitions and JSON response mode were sent together. Tool selection and final JSON requests are now separate. A direct bounded live Ask completed with origin `llm`, one successful `get_object_history` call, three model requests including final JSON, and 3.208 seconds end-to-end. A later persisted workflow attempted automatic alert analysis, supported Ask, follow-up, unsupported query, summary and instruction-like input; all six jobs fell back after provider rate-limit retries. This does not satisfy G07/G08 or establish full live workflow quality.

The acceptance manifest remains 61 PASS / 41 NOT RUN; G07, G08, BV18, M01 and M03 remain NOT RUN. Fixed/held-out inputs, A/B/C execution and independent metrics are not present. Full current Python regression passed 160/160. Phase 6 local readiness and Phase 7 submission artifacts are documented; public hosting remains blocked. Exact evidence is in [PHASE5_REPORT.md](docs/PHASE5_REPORT.md), [phase5-verification.json](docs/evidence/phase5-verification.json), [PHASE6_LOCAL_READINESS.md](docs/PHASE6_LOCAL_READINESS.md), and [FINAL_TECHNICAL_REPORT.md](docs/FINAL_TECHNICAL_REPORT.md).

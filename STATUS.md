# Sentinel AI status

**Phase 0:** PASS WITH EXTERNAL BLOCKERS at baseline `acc385e`.
**Phase 1:** PASS WITH EXTERNAL BLOCKERS; evidence preserved in `docs/PHASE1_REPORT.md`.
**Phase 2:** VERIFIED locally; evidence preserved in `docs/PHASE2_REPORT.md`.
**Phase 3:** LOCALLY VERIFIED / LIVE PROVIDER BLOCKED. User authorized Phase 3 on 20 December 2026. Stop after its report; Phase 4 needs new approval.
**Build reference:** `phase3-local-20261220`; no remote push or hosting provisioned.

## Phase 3 delivered

The existing project now has an optional OpenAI-compatible provider, a durable bounded investigation worker, automatic investigation jobs for committed alerts, six-call/30-second limits, typed session-scoped read-only tools, structured claim/evidence validation, persisted results and redacted tool traces, contextual conversations and deterministic one-sentence/session-date summaries. The frontend integrates Memory + Ask, investigation state, labelled fallback, trace details and selected evidence frames. Provider absence/failure does not gate deterministic alerts or retrieval.

Live inference was **not attempted**. Checks confirmed none of `SENTINEL_AGENT_PROVIDER`, `SENTINEL_AGENT_MODEL_ID`, `SENTINEL_AGENT_BASE_URL`, or `SENTINEL_AGENT_API_KEY` is present in the environment, and no root `.env` exists. To verify a live call, the user must supply all four server-side settings, with a tool-capable OpenAI-compatible model and HTTPS base URL (loopback HTTP only for local providers). No key value was read, echoed, or added to the project.

## Verification evidence

`docs/evidence/phase3-verification.json` records commands, results and scope. The full Python regression passed **150/150** in 52.33 seconds; pip check and compileall passed. Frontend tests passed **2/2**, TypeScript typecheck passed and production Vite build passed. Edge 159 real HTTP/browser smoke passed: 181 frames and observations, one event, one deterministic alert and 181 linked frames; Ask, fallback labels, summary, frame navigation, refresh and backend restart were verified with zero page errors. Browser evidence is `docs/evidence/phase3-browser-smoke.json` and `phase3-pytest.xml` contains the full Python result.

The benchmark in `docs/evidence/phase3-benchmark.json` ran on Windows 11, Python 3.12.1, 12 logical processors, fresh local SQLite WAL/FULL databases. Three 10-frame runs measured 77.58–86.91 fps; three 181-frame runs measured 52.22–67.91 fps; synthetic 1,000-frame/five-track ingestion measured 43.18 fps. Thirty scripted test-double runner cases completed with validated output (p50/p95 54.08/65.39 ms); deterministic fallback (zero provider/tool calls) measured 9.09/13.36 ms; indexed `get_alert` retrieval measured 8.61/12.26 ms. These exclude live model latency and result persistence. Python `tracemalloc` is not whole-process RSS.

## Implementation status and boundaries

| Area | Status | Evidence / limit |
|---|---|---|
| SQLite v4 persistence, indexes and result/trace lifecycle | VERIFIED locally | Python regression, persistence guard, restart recovery, browser backend restart. Temporary local databases only. |
| Automatic alert investigation and worker recovery | VERIFIED with deterministic fallback and test doubles | Durable jobs, restart recovery, deduplication, provider outage and alert continuity tests. |
| Typed tools, structured claims and evidence validation | PARTIALLY VERIFIED | Actual `get_alert` and `get_object_history` selections in labelled test doubles; malformed/unsupported claims rejected. Live provider output not verified. |
| Ask, contextual follow-up, summary and Monitor/Incident UI | VERIFIED for local fallback and test-double paths | Integration tests and real Edge flow. Live model reasoning and response quality not verified. |
| Provider timeout, rate limit, malformed response, size and auth handling | VERIFIED with mocked HTTP transport/test doubles | No real provider request or credentials. |
| Prompt injection resistance | PARTIALLY VERIFIED | Prompt treats external text as untrusted, allowlist is read-only, and deterministic fixture path was exercised. No live-model injection test. G07 remains NOT RUN. |
| Acceptance manifest | PARTIALLY VERIFIED | 61/102 cases PASS across prior phases and this phase; 41 remain NOT RUN. Phase 3 G08 and full BV18 boundary remain NOT RUN. |
| Real-video perception, public hosting and held-out evaluation | BLOCKED / DEFERRED | No video/model/labels or authorized host supplied. Localhost is not public deployment. |

The frontend emits one Starlette/httpx `TestClient` deprecation warning in Python tests; no failures. See `docs/PHASE3_REPORT.md` for exact test commands, pass/unrun acceptance IDs, remaining limitations and handoff.

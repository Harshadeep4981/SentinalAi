# Sentinel AI status

**Phase 0:** PASS WITH EXTERNAL BLOCKERS at baseline `acc385e`.
**Phase 1:** PASS WITH EXTERNAL BLOCKERS; historical evidence remains in `docs/PHASE1_REPORT.md`.
**Phase 2:** VERIFIED locally on 19 December 2026. Public deployment remains BLOCKED because no authorized hosting account is available and the user requested local-only work.
**Phase 3:** Not started; requires new approval.
**Build reference:** `phase2-local-20261219`; implementation commit `f16119e`, report closure `4a82e54` (both local; no push).

## Phase 2 scope and evidence

Persistent temporal tracks/visits, evidence links, deterministic policy evaluation and alert lifecycle; session-scoped retrieval APIs; Incident Center, Monitor and event search; replay recovery; and local performance measurement are implemented. Simulation uses authored observations and conservative text extraction; no real video detector/tracker, polygon crossing, biometric identity, LLM, or hosted service is present.

The final gate is captured in [`phase2-verification.json`](docs/evidence/phase2-verification.json): dependency check, Python compilation, **131 Python tests passed**, frontend typecheck, **2 frontend tests passed**, production build, real Edge browser/HTTP smoke, and repeatable 10/181/1,000-frame benchmark all exited 0. One Starlette/httpx test-client deprecation warning remains. Browser evidence is in [`phase2-browser-smoke.json`](docs/evidence/phase2-browser-smoke.json); benchmark measurements are in [`phase2-benchmark.json`](docs/evidence/phase2-benchmark.json).

## Current implementation state

| Area | Status | Evidence / boundary |
|---|---|---|
| SQLite schema v3, additive v2 migration, WAL, session scoped indexes and atomic writes | VERIFIED | Ingestion/temporal integration tests, migration, fault rollback, reopen and foreign-key checks; temporary local DB only. |
| Frame, observation, telemetry and gap ingestion | VERIFIED | A01/A03/A04/A05/A06/A08 and targeted failure/boundary tests; source timestamps retained. |
| Temporal tracks, visits, duration and uncertainty | VERIFIED | 100-observation aggregation, explicit departure, zone changes, gaps, confidence and midnight tests. Track IDs are source-hint scoped in simulation. |
| Gate/optional policies and alert lifecycle | VERIFIED | 299/300/301/600 boundaries, day/night, midnight, dedup, gap uncertainty and explicit departure tests. Restricted-zone presence is supported; crossing/entry inference is not. |
| Replay lifecycle/recovery | VERIFIED | Replay integration group 9/9; commit groups of 8 preserve atomic checkpoint recovery; pause, resume, restart and pacing tested. |
| Retrieval APIs and functional Monitor/Incident Center | VERIFIED | Combined filters and evidence APIs; real Edge 159 browser smoke verified 181 frames, 181 observations, one event, one alert and 181 links; refresh and evidence navigation passed. |
| Actual performance | VERIFIED | Fresh local WAL+FULL SQLite databases; 10, 181 and 1,000 frames, raw repeat results in benchmark JSON. tracemalloc is Python allocation peak, not total RSS. |
| Public deployment / live video / LLM | BLOCKED / DEFERRED | No host/account, video source/model, or Phase 3 authorization. |

Phase 2 does not include temporal event review/editor tooling, polygon boundaries, detector feasibility, a conversational agent, public hosting, or Phase 3. The acceptance manifest preserves unverified scenarios as NOT RUN and records partial observations separately.

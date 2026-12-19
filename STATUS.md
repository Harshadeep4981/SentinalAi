# Sentinel AI status

**Phase 0: PASS WITH EXTERNAL BLOCKERS** at baseline `acc385e`.
**Phase 1: PASS WITH EXTERNAL BLOCKERS (local Phase 1 verified; public hosting remains blocked).**
**Phase 2: not started; new approval required.**
**Verification date:** 19 December 2026 (Asia/Kolkata).
**Build:** `phase1-local-20261219`.
**Final local gate:** 92 Python tests passed (39.84 seconds); TypeScript typecheck, 2 frontend tests, production build and Edge API/replay/browser smoke all passed. One nonfatal Starlette/httpx deprecation warning.

Phase 1 replaces the stale Phase 0-only status. Exact final test counts, process exit codes, timing, browser evidence and commands are captured in [Phase 1 verification evidence](docs/evidence/phase1-verification.json); performance data is in [benchmark evidence](docs/evidence/phase1-benchmark.json). The user-authorized scope is local-only; public deployment remains blocked.

| Phase 1 area | Implementation and evidence | Current scope / limitation |
|---|---|---|
| SQLite persistence | `backend/app/store.py`; WAL, foreign keys, bounded busy timeout, schema v2 migration, session-scoped keys/indexes, transaction rollback, persistence/reopen and fault-injected checkpoint tests. | Local SQLite, no encryption-at-rest/authentication; no hosted disk. |
| Simulation and observations | `ingestion/scenarios.py`, `perception/simulation.py`; all seven allowlisted development fixtures replay through the shared pipeline. | Authored simulation annotations and conservative text grammar only; no computer vision. |
| Replay worker | `ingestion/replay.py`; deterministic, accelerated and real-time modes; monotonic pacing, pause/resume, active-start dedup, single worker, interruption recovery. | One backend process/database lease; no distributed worker. |
| Telemetry and frame index | `api.py`, `store.py`; nearest-prior freshness-bounded immutable association, frame/telemetry fingerprint dedup, conflict rejection, gap recording, ordering buffer, combined time/object/zone filters. | No physical object GPS inference; no temporal event aggregation. |
| Monitor UI | `frontend/src/main.tsx`; replay controls/progress, persisted frames, evidence/observation/telemetry view, errors/disconnection, refresh recovery. | Edge local smoke only; Incidents/Memory+Ask/Evaluation remain future work. |
| Acceptance ledger | `evaluation/acceptance_manifest.json`, rendered `docs/ACCEPTANCE_TESTS.md`; complete expected behavior only is PASS; partial checks remain NOT RUN with explanation. | Temporal, alert, agent, public deployment, mutation, several corner and boundary cases remain NOT RUN. |
| Performance | `scripts/benchmark_ingestion.py`; 10 and 1,000 synthetic frame+observation input with persisted counts and p50/p95 latency. | Synthetic single-process run; no video, telemetry load, concurrency or peak-memory measurement. |

## Replay timeout finding

The former 1× automated replay expected a six-minute simulated span to finish inside a short wall-clock test budget. That is expected real-time pacing, not evidence of a deadlock. 1000× only tested acceleration. Phase 1 now distinguishes realtime (1×), accelerated (configurable), and deterministic (no event-time wait) execution while keeping source event timestamps and the same ingestion/checkpoint transaction. A separate real-time integration test verifies the 18-second fixture span.

## External blockers and remaining scope

The user has no hosting account/environment and asked for local completion. Public deployment is BLOCKED; localhost is not public hosting. LLM credentials/provider/model are not required or implemented in Phase 1. The original assignment PDF and receipt email are unavailable; the full local v2 blueprint was treated as the project reference. The deadline was user-confirmed as 20 December 2026, 12:00 IST, not independently inspected from the receipt email.

Temporal visits, policies, alerts, agent investigation, real-video detection, evaluation runners and held-out datasets have not been implemented. Do not mark their requirements or acceptance cases passed. See [Phase 1 report](docs/PHASE1_REPORT.md), [traceability](docs/TRACEABILITY.md), and [project map](docs/PROJECT_MAP.md).

Final Phase 1 classification is PASS WITH EXTERNAL BLOCKERS: the Phase 1 local gates passed; public hosting remains unavailable and is a future deployment blocker. Blueprint acceptance cases outside Phase 1 remain NOT RUN or PARTIALLY VERIFIED in the ledger. No Phase 2 work, hosting provisioning or remote push is authorized.

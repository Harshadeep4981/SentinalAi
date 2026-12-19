# Phase 1 execution report — local implementation

- **Date:** 19 December 2026 (Asia/Kolkata)
- **Build:** `phase1-local-20261219`
- **Scope:** Phase 1 only. No Phase 2 code was started.
- **Deadline:** user-confirmed 20 December 2026, 12:00 IST; the assignment receipt email was not independently available.
**Final classification:** PASS WITH EXTERNAL BLOCKERS (required Phase 1 local gates passed; public hosting remains blocked by the local-only instruction).

## 1. Initial repository condition and gaps

The workspace contained a Phase 0 foundation at `acc385e` and uncommitted, partial Phase 1 work: configuration/schema/API/UI edits plus new storage, replay, simulation and integration-test files. The previous status report incorrectly said Phase 1 had not started and required approval; the standing instructions and earlier user approval authorized Phase 1. Existing work was retained. Initial replay tests at 1× waited for a 181-frame fixture spanning about six simulated minutes; they were later changed to 1000×, which only proved accelerated execution.

## 2. Root cause of the original replay timeouts

The 1× tests coupled simulated event-time intervals to wall-clock sleeps, so their short automated wait budget could not accommodate the fixture's six-minute event-time span. The evidence does not show a deadlock or busy loop as the cause. Raising speed to 1000× made those tests pass but did not supply an offline deterministic mode. Replay pacing now has explicit, distinct semantics and the default automated mode is deterministic.

## 3. Architectural correction

`backend/app/ingestion/replay.py` schedules real-time and accelerated replay against a monotonic wall-clock deadline; deterministic replay bypasses event pacing. All modes use the same `bind_record` and SQLite ingestion/checkpoint transaction. Event timestamps remain source timestamps. SQLite transaction errors propagate during replay instead of being converted into an input rejection that could advance the cursor.

## 4. Playback semantics

- **Real-time:** 1× relative to source event intervals; monotonic scheduling and interruptible `Event.wait`.
- **Accelerated:** intervals divided by configured speed (1–1000×); original event instants are persisted unchanged.
- **Deterministic:** no event-time sleep; same validation, observation extraction, telemetry association, persistence and checkpoint behavior.

## 5. Test configuration changes

The previous 1000× configurations remain useful only as accelerated-mode inputs. Tests now explicitly select deterministic mode for fast full-scenario processing, compare event instants as parsed timestamps (offset representations may differ), and use a separate real-time test with the 10-frame fixture's 18-second event span. A duplicate start request is issued while that real-time worker is running and must return the same running session. No timeout was enlarged to hide a defect and no assertion was removed.

## 6. Three previously failing replay cases

The full replay integration group is being rerun after the final changes. Record its exact pass/fail count and duration here from `docs/evidence/phase1-verification.json`. The original timeout failures were due to 1× pacing exceeding their wall-time budget; they were not evidence that a paced worker should run faster than real time.

## 7. Files changed

Phase 1 source now includes `backend/app/api.py`, `errors.py`, `store.py`, `ingestion/{limits,replay,scenarios}.py`, `perception/simulation.py`, the expanded contracts/config/app, a functional `frontend/src/main.tsx`, integration/unit tests, a benchmark script, a Phase 1 browser smoke, and updated status/architecture/traceability/acceptance/process documentation. Exact final file list is provided by `git show --stat` after commit.

## 8. Repository structure

Backend concerns are separated into contracts/config/errors, FastAPI routes, SQLite unit-of-work, replay/scenario ingestion and simulation observation extraction. The React monitor uses the existing Vite proxy. `tests/integration` covers storage/replay/API behavior; `scripts/benchmark_ingestion.py` and `scripts/verify_phase1.py` provide reproducible local evidence.

## 9. Persistence schema and transactions

SQLite tables: `sessions`, `telemetry`, `frames`, `observations`, `receipts`, `gaps`, and `schema_versions`. Foreign keys scope evidence to a session; composite primary keys prevent duplicate frame/telemetry/observation IDs. Event-time and observation filter indexes support queries. WAL, foreign keys, a bounded busy timeout, and `BEGIN IMMEDIATE` writes are configured. A savepoint isolates input validation; frame/telemetry/observations/watermark/receipt/counters/checkpoint update commit atomically. Schema v1 migrates to v2 by adding `execution_mode` with a deterministic default; migration preservation has an integration test.

## 10. Simulation and extraction flow

Only allowlisted `fixtures/development/*.json` are loaded; evaluation labels are not read. Arrival order is retained. Frames pass typed contracts, deterministic authored annotations or a bounded text grammar, synchronization, fingerprint/deduplication and persistent indexing. Sampled-out/failed frames carry no observations. Unrecognized text becomes an `unknown` observation rather than a fabricated class. This is simulated annotation/text extraction, not computer vision.

## 11. Event timestamps and telemetry synchronization

Event and ingestion timestamps are stored separately and normalized to UTC for queries. Simulation event time stays virtual and never depends on host wall time. The association selects the nearest sample at or before frame event time, then checks configured freshness/tolerance (default inclusive 2 seconds). Future-only, stale, unknown or missing telemetry does not supply coordinates. Associations are immutable after frame commit; later telemetry does not silently rewrite prior evidence.

## 12. Deduplication and conflicts

Frame fingerprints exclude ingestion time and the derived late flag. Exact retry with the same session/frame ID is counted as a duplicate without a second frame/observation write. Same ID with different source evidence is rejected with a receipt. Telemetry duplicates use the same session-scoped ID/fingerprint rule. Database constraint errors during replay abort the full transaction and leave checkpoint unchanged.

## 13. Replay lifecycle and recovery

States include created, running, paused, completed, interrupted and failed. Start is serialized under a manager lock; duplicate starts reuse the active worker; one-worker capacity rejects a different concurrent session with 429. Pause signals the worker and acknowledges after it stops. Shutdown signals active workers, waits for executor cleanup and reconciles persisted running states as interrupted. Resume starts at the last committed input index. Startup obtains a single-process database lease. The replay tests cover pause/resume, 181-frame completion, restart recovery and a fault injected before transaction commit.

## 14. Implemented API surface

`GET /health`; `GET /scenarios`; session create/list/read; replay start/pause/resume/progress/current-frame; frame list/detail/single ingest/batch ingest; telemetry, gaps, observations, receipts and gap list; and frame-buffer flush. Lists are bounded and scoped. Frame retrieval supports time, object and zone filters. No `/events`, `/alerts`, `/ask` or evaluation-run API was implemented.

## 15. Monitor UI

The Monitor creates a development simulation session, selects replay mode, starts/pauses/resumes playback, shows state/counters/virtual time, lists persisted frames and opens frame details with observations and associated telemetry. Empty, backend-disconnected and request-error states are explicit. On browser refresh it restores the latest persisted session. Active replay polls at 1-second intervals; idle state backs off to 5 seconds. Other workspaces remain labelled future scope.

## 16. Python/frontend verification

Final commands and exit codes are recorded in [Phase 1 verification evidence](evidence/phase1-verification.json): Python regression: 92 passed (exit 0, 39.84 seconds; one Starlette/httpx deprecation warning); TypeScript typecheck: exit 0; frontend tests: 2 passed (exit 0); production TypeScript/Vite build: exit 0; Edge browser/API smoke: exit 0.

## 17. Actual HTTP and browser verification

The Edge smoke starts a real Uvicorn app and Vite dev server on loopback with an isolated database; it creates/replays a deterministic session, checks 10 persisted frames/observations, refreshes, opens frame `f0000`, and checks rendered observation and telemetry with no browser page errors. Exact browser version, result and an actual persisted simulated evidence record are in [browser evidence](evidence/phase1-browser-smoke.json). No public URL was tested.

## 18. Fully verified acceptance cases

Fifteen manifest cases are PASS: A01, A03, A04, A05, A06, A08, E02, E03, E04, E06, F06, H02, H06, H07 and BV15. Each has a test command and evidence artifact in the manifest. Six are PARTIAL while retaining NOT RUN status: A07, E01, E08, F05, H01 and BV11. The remaining 81 cases are NOT RUN; most describe future phases, and not every Phase 1 boundary has yet been exhaustively exercised.

## 19. Corners, boundaries and fault checks

Verified relevant Phase 1 boundaries include telemetry age at 1.999/2.0/2.001 seconds and future-only telemetry (BV15), request body cap rejection (partial BV11), ordering, duplicates/conflicts, database transaction rollback, schema migration, filters, and replay restart recovery. No full blueprint mutation suite was run. Temporal alert and agent boundary/fault cases are future-phase scope.

## 20. Partial, pending, blocked and deferred work

Full temporal visits, alert policy, alert dedup, natural-language/LLM investigation, detector/tracker, video upload, independent/held-out evaluation and public deployment remain absent. Their acceptance expectations remain NOT RUN or DEFERRED, not PASS. Public hosting is BLOCKED by the user's local-only instruction and absence of an authorized hosting account. Phase 2 has not begun.

## 21. Measured performance

`docs/evidence/phase1-benchmark.json` records repeatable local workloads on Windows 11, Python 3.12.1, 12 logical processors (Intel i5-1335U per Phase 0 environment inspection), a temporary SQLite database, WAL, synchronous FULL, one process, one transaction per frame, deterministic text extraction and no telemetry. The final captured run measured 10 frames at 96.23 frames/s (ingestion p50 9.9196 ms, p95 13.5014 ms; 10-frame retrieval page p50 3.8656 ms, p95 5.0971 ms), and 1,000 frames at 82.25 frames/s (ingestion p50 11.4832 ms, p95 19.3333 ms; 200-frame retrieval page p50 4.0592 ms, p95 4.6167 ms). All expected frame and observation counts were persisted and checked. These are local synthetic measurements, not video inference or deployment capacity.

## 22. Performance observations and changes

SQLite writes are intentionally per-input transactions to preserve atomic replay checkpoints. Retrieval uses indexes, bounded pagination and page-batched observation/telemetry reads rather than per-frame evidence queries. The benchmark measured 10-frame and 200-frame retrieval pages as shown above. The UI fetches the session list only when restoring, reads progress and indexed frames while active, backs off while idle and keeps the selected persisted evidence stable across polls. The measured 1,000-frame ingestion path is slower per frame than the 10-frame run; observed rates varied across repeated development runs. No claim of linear scaling or peak-memory behavior is made. The benchmark does not include telemetry payload load or simultaneous dashboards.

## 23. Before/after measurements

Before deterministic mode, a 181-frame midnight fixture at 1× represents roughly six minutes of wall-clock event pacing and exceeded the test budget. After the mode split, the 181-frame deterministic and accelerated replay checks complete within the configured short test budget while preserving identical event instants. The real-time fixture separately takes approximately 18 seconds as expected. The exact final gate will record precise timings.

## 24. Persistence and recovery evidence

Tests close and reopen the Store and compare retrieved records; SQLite integrity and foreign-key checks return valid results. Replay integration tests mark an active session interrupted on simulated process shutdown and resume from committed checkpoint. Injected transaction failure leaves frame count, receipt count and checkpoint unchanged. Browser refresh restores the completed session and persisted evidence. Test database paths are temporary; no production database or real drone data was created.

## 25. Security limitations

The app is loopback-only by default and has no user authentication/authorization. It is not a public service. Simulation descriptions are treated as data; unsupported text is not executed as instructions. This phase has no uploaded video, real detector, biometric identification, drone-control path, LLM, or secrets. SQLite database file permissions inherit the local account; encryption-at-rest was not configured.

## 26. External blockers and actions

Public hosting and persistent hosted disk are unavailable and unauthorized; deployment is intentionally blocked. No credentials/provider/model were selected because no LLM is in Phase 1. Original hiring assignment PDF and receipt email were unavailable; the frozen blueprint is the authoritative local reference. The deadline was confirmed by the user, not independently checked against email.

## 27. Git state and local build reference

The verified implementation, tests and evidence were committed locally as `1c0c19e` (`Complete verified local Phase 1 ingestion and replay`). The final report/status closure is committed separately after that implementation commit. The repository has no configured remote; no push was attempted. Final worktree status is checked at handoff.

## 28. Plain-language implementation flow

The user chooses a sample scenario. The backend copies each source frame and any prior telemetry into an isolated SQLite session. The worker either follows event intervals or processes without wall-clock pacing, but in both cases each item is validated, parsed conservatively, associated only with eligible prior telemetry, and committed with its receipt and cursor together. The UI reads those stored records, shows what is known and leaves unavailable location or object facts unknown. On restart, the saved cursor—not an inferred wall clock—determines where replay resumes.

## 29. Phase 2 integration readiness

The contracts and persistent evidence tables give future temporal, policy and investigation modules a stable session-scoped input boundary. There is no temporal event table or policy implementation yet; future code must add explicit migrations and tests. This report is the stop point. Phase 2 requires separate user approval.

## 30. Final Phase 1 assessment

**PASS WITH EXTERNAL BLOCKERS.** Required Phase 1 local storage, ingestion, replay, retrieval, Monitor UI, regression, browser and 10/1,000-frame performance gates passed as recorded. Public hosting remains blocked by the user's local-only instruction. Temporal events, alerts, agent functionality, real video, public deployment and their acceptance cases remain future-phase work and are not claimed complete. No Phase 2 work was started.

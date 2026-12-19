# Phase 2 execution report

**Execution date:** 19 December 2026 (Asia/Kolkata)  
**Build:** `phase2-local-20261219`; local code/evidence commit is recorded below.  
**Scope:** local Phase 2 only. Phase 3 was not started. Public hosting remains BLOCKED under the user's local-only instruction and lack of a hosting account.

## Result

Phase 2 local implementation is **VERIFIED** for the tested simulation and authored-observation scope. The final automated gate passed: dependency check, Python compilation, **131 Python tests**, frontend typecheck, **2 frontend tests**, production frontend build, real browser/HTTP smoke, and repeatable performance benchmark. The exact commands, return codes, raw outputs, and timestamps are recorded in [phase2-verification.json](evidence/phase2-verification.json). One upstream Starlette/httpx test-client deprecation warning remains; no test failed in the final gate.

The deliverable adds durable tracks and evidence, temporal visit aggregation, supported-duration accounting, uncertainty/stale lifecycle, configurable deterministic policies, deduplicated alerts, scoped APIs, and a working Monitor/Memory/Incident Center. No detector or visual tracker runs; the app processes simulation fixtures and authored source annotations only.

## Replay timeout finding and correction

The final-gate reproduction before the correction failed `test_realtime_and_accelerated_modes_keep_source_event_times` at its five-second wall-clock budget. It had committed 156 of 181 inputs and was still running. There was no deadlock, `sleep`, or simulated-time wait in deterministic mode. Profiling evidence points to per-frame `synchronous=FULL` SQLite commit cost plus progress polling: the same test passed alone in 4.48 seconds before the correction, but failed under full-suite load. This was a real execution-budget miss, not a reason to widen the assertion.

Replay now gathers at most eight already-paced inputs and commits that bounded group in one SQLite transaction. Each input's frame, observations, temporal/policy state, evidence links, receipt and checkpoint update remain inside the same transaction. A group failure rolls the entire group back, so restart begins at the last durable cursor. Pause/restart waits for or abandons a whole uncommitted group; no transaction is held while real-time pacing waits. Event-time watermarks and the realtime/accelerated monotonic schedule are preserved.

Evidence for the fix: the replay API group passed **9/9 in 24.26 seconds**; its formerly slow two-mode test took **1.43 seconds**. A new fault test injects a failure on input two, verifies zero group frames/receipts and checkpoint 0, then retries and verifies checkpoint/frame count 3. The final full Python suite passed **131/131 in 35.65 seconds**.

## Implemented behavior

- SQLite schema v3 adds persistent source indexing, tracks, track evidence, temporal events, event evidence, policy snapshots/progress, and alerts; the additive migration retains Phase 1 records.
- Every valid source frame remains indexed once. Exact duplicates are idempotent; conflicting IDs fail visibly. Late frames stay in source history but do not rewind temporal state.
- Telemetry association is nearest prior, freshness/tolerance bounded and immutable after frame commit. Event time and ingestion time remain distinct.
- Simulation observations support source hints; unassociated inputs receive observation-scoped track IDs. Conflicting, unknown, low-quality, stale, or ambiguous observations do not extend supported duration. Explicit gaps mark uncertainty; missing detections do not imply exit.
- Visits track explicit observed zone presence, support bounded observation intervals, and resolve only with observed departure/zone change. Night gate policy accumulates overlap with local restricted hours; optional restricted-zone presence and extended-presence policies are configuration-gated.
- Alert uniqueness is enforced by a session/event/policy/version key. Alerts update as evidence grows, resolve on supported departure, and become uncertain when continuity breaks.
- APIs expose bounded session-scoped tracks/evidence, events/evidence, policies, alerts/evidence and combined filters. The UI shows persisted progress, tracks, events, alert details, explanations and linked frame evidence with loading/error/disconnected states. Ask is labelled Phase 3 pending; no fake answer is generated.

## Verification evidence

| Gate | Actual result | Artifact / command |
|---|---|---|
| Dependency integrity | `pip check`: no broken requirements | `scripts/verify_phase2.py` |
| Python compile | exit 0 | `scripts/verify_phase2.py` |
| Full Python regression | 131 passed, 1 deprecation warning, 35.65s | [JUnit XML](evidence/phase2-pytest.xml) |
| Replay integration group | 9 passed, 1 warning, 24.26s | `tests/integration/test_replay_api.py` |
| Frontend typecheck | exit 0 | `npm.cmd --prefix frontend run typecheck` |
| Frontend tests | 2 passed, 0 failed | `npm.cmd --prefix frontend test` |
| Production frontend build | exit 0; Vite emitted 234.73 kB JS (72.71 kB gzip) and 3.31 kB CSS (1.27 kB gzip) | `npm.cmd --prefix frontend run build` |
| Real HTTP/browser | Edge 159.0.4402.72; real backend HTTP + Vite proxy, refresh, 390×844 viewport, persisted alert and frame evidence, zero page errors | [Browser evidence](evidence/phase2-browser-smoke.json), `node frontend/tests/phase2-smoke.mjs` |
| Browser persisted counts | 181 frames, 181 observations, 1 event, 1 alert, 181 alert evidence links | Browser evidence JSON |
| Persistence/recovery | Migration, close/reopen, restart interruption/resume, alert/evidence persistence and failed-transaction rollback passed | JUnit XML and replay/temporal integration tests |
| Acceptance mutations | M02 temporal aggregation mutation detected; M05 duplicate alert row rejected by uniqueness constraint. Other mutation cases were not run. | `tests/integration/test_temporal.py` |

## Measured performance

Measured on Windows 11 build 10.0.26300, Python 3.12.1, 12 logical processors (Phase 0 environment inspection identifies an Intel i5-1335U), one local process, fresh temporary SQLite databases using WAL and `synchronous=FULL`. Inputs were validated simulation frames/observations; the 1,000-frame synthetic case used five source-hint tracks. These are development measurements, not video or public-host capacity. `tracemalloc` records Python allocations only, not whole-process RSS or native SQLite memory.

| Workload | Repetitions / result | Persisted result | Transaction latency p50 / p95 |
|---|---|---|---|
| 10-frame daytime simulation | 76.84, 92.77, 96.12 frames/s | 10 frames, 1 track, 1 visit, 0 alerts | Per-repetition p50 9.63–9.91 ms; p95 10.51–22.70 ms |
| 181-frame midnight simulation | 78.72, 79.35, 63.60 frames/s | 181 frames, 1 track, 1 visit, 1 alert; no duplicate alert keys | p50 11.00–14.56 ms; p95 18.24–22.42 ms |
| 1,000-frame synthetic, five tracks | 52.70 frames/s | 1,000 frames, 5 tracks, 5 visits, 5 alerts; no duplicate alert keys | p50 17.89 ms; p95 26.07 ms |

The 1,000-frame SQLite footprint including WAL was 7,102,464 bytes; Python traced allocation peak was 205,040 bytes; foreign-key check found zero violations. Across 30 alert-rule input calls in each 181-frame run, p50 was 10.47–15.04 ms and p95 was 11.11–18.81 ms. The 1,000-frame five-track case's 698 alert-rule calls had p50 18.24 ms and p95 26.84 ms. Full raw repetitions are in [phase2-benchmark.json](evidence/phase2-benchmark.json).

## Acceptance status

The rendered [acceptance ledger](ACCEPTANCE_TESTS.md) is derived from `evaluation/acceptance_manifest.json`: **46 PASS and 56 NOT RUN** out of 102 cases. NOT RUN records may include an explicitly described partial execution; they are not upgraded to PASS. Cases such as restricted-zone entry remain NOT RUN because only configured presence is supported and no boundary crossing is observed. Visual re-association after disappearance, independent evaluation fixtures, complete mutation coverage, actual video, held-out metrics, 10,000-frame scale, and public deployment are not claimed.

## Limitations and blockers

- No actual video decoding, CV detector, ByteTrack/visual tracker, geofence polygon, or restricted-boundary crossing inference.
- Cross-frame association uses simulation source hints; similar appearance is not identity evidence. No cross-session identity, biometrics, criminal intent, or drone control.
- No authenticated multi-user/public service, hosted disk, or public link. Deployment is BLOCKED pending user authorization and a compatible host.
- Conversational AI, LLM provider/tool calls, and Ask are Phase 3 and not implemented. Safety/fall detection and policy editing are absent.
- Evaluation/held-out acceptance fixture corpus and broad mutation suite are incomplete. Some boundary IDs stay NOT RUN or are marked partial.
- One non-failing Starlette/httpx test-client deprecation warning appears in Python tests.

## Git and handoff

Implementation, tests and primary report/evidence commit: `f16119e` (`Complete verified local Sentinel AI Phase 2`). This repository has a configured `origin` remote, but no fetch or push was performed. The worktree was clean immediately after that commit; this report-closure update will be committed locally as a separate documentation commit. No hosting action occurred. The complete report is the Phase 2 stop point; Phase 3 requires new approval.

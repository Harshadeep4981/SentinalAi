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
| Python regression | **160 passed, 0 failed**, 93.04 s; one Starlette/httpx deprecation warning | `.venv\Scripts\python.exe -m pytest -q --junitxml=docs/evidence/phase5-pytest.xml` |
| Frontend tests | **2 passed** | `npm.cmd test` in `frontend` |
| Typecheck | PASS | `npm.cmd run typecheck` |
| Production frontend build | PASS; 18 modules | `npm.cmd run build` |
| Local Edge/API smoke | PASS; 181 frames/observations, 1 event/visit/alert, 0 duplicate inputs, 0 page errors, 9.87 s | Edge 159; deterministic fallback path; `docs/evidence/phase4-browser-smoke.json` |
| Direct live Ask | PASS for one path; 1 tool execution, 3 model requests, 3.208 s | Temporary DB, one successful `get_object_history` call; no claim of general live reliability |
| Persisted multi-path live workflow | BLOCKED | Six jobs, all rate-limited and fell back |
| Fixed/held-out A/B/C experiment | NOT RUN | No independent synthetic input/label sets or frozen experiment artifacts exist |
| M01/M03 mutation checks | NOT RUN | Remain NOT RUN in manifest |
| Public deployment | BLOCKED | No host authorization; no public session authentication/authorization |

JUnit output is [phase5-pytest.xml](evidence/phase5-pytest.xml). Machine-readable status is [phase5-verification.json](evidence/phase5-verification.json). The manifest remains **61 PASS / 41 NOT RUN**. Passing the broad test suite does not promote unexecuted acceptance cases.

## Performance

Historical local measurements on Windows 11, Python 3.12.1, 12 logical processors and fresh SQLite WAL/FULL databases: 10-frame ingestion 77.58–86.91 fps, 181-frame replay 52.22–67.91 fps, and synthetic 1,000-frame/five-track ingestion 43.18 fps. Historical scripted test-double runner latency was p50/p95 54.08/65.39 ms; deterministic fallback 9.09/13.36 ms; indexed `get_alert` retrieval 8.61/12.26 ms. These are not live-provider latency or independent accuracy measurements. The latest browser replay took 9.87 seconds. The single direct live Ask was 3.208 seconds end-to-end; no provider-only timing was captured.

## Evaluation

The seven Scenario Lab fixtures are development fixtures, not independent evaluation data. No fixed or held-out dataset, frozen matching protocol, A/B/C raw prediction file, or independent precision/recall, visit error, unsupported-claim or abstention metric exists. A/B/C claims and winner claims are therefore withheld. The live Variant C comparison is blocked by provider rate limits.

## AI-assisted development process

AI assistance was used to inspect and modify the provider adapter, runner, evidence grounding, persistence validation, tests and documentation. A provider diagnostic separated chat, tool, JSON and combined request behavior; the combined Groq tool-plus-JSON request was rejected. A corrected direct request produced one real model-selected tool call. The later multi-path workflow rate-limited and is reported as fallback. All model-facing development and test-double evidence is distinguished from the single live result. No secret value, private specification content, fabricated answer, or invented metric is included here.

## Limitations and release decision

The application is simulation-only. It has no real-video detector/tracker and no independent evaluation. Full live workflow acceptance remains unverified and provider rate-limited. Public session access control is absent; a session ID is not authentication. External hosting, HTTPS routing, mounted-volume persistence, backup/restore and public-browser verification have not been tested. No public URL exists.

**Decision:** safe for a local, supervised demonstration with fallback clearly labelled. **Not ready for public deployment or a claim of completed Phase 5 evaluation.**

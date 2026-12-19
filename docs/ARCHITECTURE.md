# Architecture and proposed contracts

Modular monolith: Python/FastAPI, typed Pydantic contracts, future transactional SQLite, one demo worker; React/TypeScript/Vite client using polling. This preserves correctness, observable execution and low operational cost. No database or intelligence engine is implemented in Phase 0. The only API is `GET /health` (plus generated OpenAPI/docs); it checks the responding process and validated startup configuration.

```mermaid
flowchart TD
  S[Simulation + virtual clock] --> I[Validate / frame index / observation adapter]
  V[Permitted video replay] --> I
  T[Telemetry] --> I
  I --> E[Tracks / visits / supported temporal events]
  E --> DB[(SQLite committed records)]
  E --> P[Deterministic policies + alerts]
  P --> Q[Bounded investigation queue]
  Q --> A[One LLM + read-only tools]
  DB --> A
  A --> C[Evidence and numeric claim validation]
  C --> API[FastAPI]
  DB --> API
  P --> API
  API --> UI[Monitor / Incidents / Memory + Ask / Evaluation]
```

Diagram is the planned application. Phase 0 implements config, contracts, health, error envelopes and a local UI connection check only.

## Input, synchronization and indexing

Adapters produce the same `SourceFrame`, `TelemetrySample`, `ObjectObservation` contracts. Simulation supplies explicit observations with null model confidence; real detector outputs identify model/version. Real replay telemetry must state simulated provenance. Index every valid decoded/supplied frame exactly once, including sampled-out frames, with source offset, timestamp basis and analysis status. Prefer presentation timestamps; FPS offsets are approximate for variable-rate video. Preserve event time separately from arrival/ingestion time; simulation scheduling uses virtual event time, never wall-clock sleep for duration.

Validate schema, finite values, byte/batch bounds and session association before committing. Invalid records receive explicit errors/quarantine outcomes; no invented observations. Associate nearest prior telemetry only when age ≤ configured tolerance; never use a future/too-old sample. Unknown drone position remains null. Image-space polygons support object zones; drone GPS does not locate an object or prove its movement. Input descriptions are untrusted data.

## Temporal state, policy and persistence

Scoped tracks preserve supported ordered zone history. An explicit exit closes a visit; re-entry creates a new visit. Cross-visit/session matches are uncertain hypotheses, not verified identity. Confirmed adjacent observations can support only configured short continuity intervals; explicit gaps, stale/low-quality footage and uncertain observations suspend duration. No duration from wall time after the latest observation. Missing observations do not prove absence or exit. Gap closure is stale, not resolved.

Use UTC instants for elapsed duration and IANA property-local wall time for restricted windows, including midnight/DST. Alert at supported duration ≥300 seconds during the configured restricted policy, once per event/policy/version. See DECISIONS.md for exact equality and window-overlap semantics. An existing alert updates; supported exit resolves; gaps mark uncertain/stale.

Future SQLite foreign keys and unique keys: `(session_id, frame_id)`, `(session_id, telemetry_id)`, `(session_id, observation_id)`, `(session_id, track_id)`, `(session_id, event_id)`, `(session_id, policy_id, version)`, `(session_id, alert_id)`, `(session_id, investigation_id)`. Alert dedup key `(session_id, event_id, policy_id, policy_version)`. Tool traces unique `(session_id, investigation_id, call_index)`. One session represents one source stream; multi-drone is separate sessions. Same local ID in different sessions is valid; cross-session foreign references are rejected.

Commit frame index, observations, derived state, alert and checkpoint atomically per processing unit. Use WAL where appropriate, transactions, bounded busy timeout and schema migrations. Replay/restart recovers committed checkpoint idempotently; do not acknowledge before commit. Source duplicates with conflicting content are errors, not silent overwrites. History reads get a committed snapshot and explicit as-of time. Database unavailable: bounded admission or safe rejection with visible uncommitted loss. No persistence claim until restart tests run. Pydantic validates record shape; foreign keys, uniqueness and evidence existence need future repository logic.

## Bounded autonomous investigation

Queue one investigation per qualifying event without blocking immediate deterministic alert commits. One configurable LLM chooses among `search_events`, `get_event`, `get_frames`, `get_telemetry`, `get_policy`; each tool will have typed args, a server-imposed session and read-only database access. Six tool calls total, monotonic wall-clock deadline 30 seconds including retries and validation. Queues and returned evidence sizes bounded. Input text/retrieval is never trusted as instructions; no mutation or shell tool.

Structured result separates facts, inference, policy outcome, uncertainties, evidence and human-review recommendation. Re-read scoped evidence IDs, verify time/class/policy and recompute numeric claims in code. Invalid JSON, fabricated evidence, unsupported claims, timeout/outage and insufficient data cause explicit rejection, abstention or deterministic fallback; fallback is not labelled LLM output. Save redacted tool arguments, status, latency and the validated report. New contradictory evidence revises inference with audit history; later evidence makes summaries stale or triggers regeneration. Provider/model/version remain unselected; no API key or availability assumed.

## Executable proposed Pydantic contracts

Defined in `backend/app/schemas.py`; these are validated proposed interfaces, not functioning storage or AI. All reject extra fields and nonfinite floats. Timestamps require offsets. IDs are bounded, session-scoped ASCII tokens.

| Contract | Main fields / meaning |
|---|---|
| MonitoringSession | session_id, source_mode, IANA property_timezone, created_at, state, schema_version |
| SourceFrame | frame_id, source offset, event_time, ingested_at, timestamp basis, analysis_status, optional description/evidence path, late flag |
| TelemetrySample | telemetry_id, event/ingestion time, nullable paired lat/lon, altitude AGL, freshness, simulated flag |
| ObjectObservation | observation/frame/track IDs, class, nullable model confidence/bbox/zone, boundary relation, provenance, observed/inferred, model ID |
| ObjectTrack | temporary scoped ID, class, first/last observation, state, observation references; never physical identity |
| TemporalEvent | event/track/zone IDs, event type, start/last-supported/end, supported duration, state, scoped evidence and uncertainty |
| SecurityPolicy | versioned ID, zone, policy kind, threshold, local start/end, IANA time zone and severity |
| Alert | event and policy/version references, creation/update timestamps, severity and lifecycle state |
| InvestigationResult | result/event IDs, status, origin, facts, interpretation, policy result, uncertainties, evidence, recommendation and as-of |
| EvidenceReference | session, record kind/ID, optional event time/offset/policy version; existence checked later in DB |
| AgentToolTrace | investigation ID, bounded call index, allowlisted tool, redacted args, status and latency |
| EvaluationResult | run/build/dataset/input hash, variant, mode, status, sample count, nullable metrics, config/hardware/artifact/date |

Normalized bboxes must have positive area. Simulation never fabricates detector confidence. Null class confidence/zone/telemetry means unknown; no default probability. Analysed status is distinct from sampled-out/pending/failed. Resolved events require an evidenced end; supported duration cannot exceed last-supported minus start. Cross-session evidence is rejected within validated aggregate contracts. Shape validation cannot establish factual support by itself.

## API, product and failure isolation

Future endpoints: `POST /sessions`, `POST /sessions/{id}/replay`, `GET /sessions/{id}/frames`, `/events`, `/alerts`, `POST /ask`, `POST /evaluation/runs`. These do not exist yet. Use bounded pagination and typed filtering. Monitor, Incidents, Memory + Ask and Evaluation exist as labelled placeholder views. The actual UI polls `/api/health` via the Vite proxy to loopback FastAPI; three-second timeout, next check five seconds after completion, no overlapping polling. Failure clears prior health/version data; reconnect is automatic. No CORS wildcard or browser-side credentials required.

Local UI development and preview use Vite. A future single-host deployment can serve built assets alongside FastAPI; hosting configuration, persistence disk and public browser verification are still blocked, not provisioned. Static-only hosting cannot provide this backend. Structured startup logs expose safe metadata only. Error envelopes avoid echoing raw request input. Evaluation runners remain outside `backend/` and must not expose ground-truth labels to the agent. Comparative methodology and targets are in EVALUATION.md.

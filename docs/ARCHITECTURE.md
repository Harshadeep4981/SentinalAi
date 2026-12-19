# Architecture and proposed contracts

Modular monolith: Python/FastAPI, typed Pydantic contracts, SQLite WAL, one replay worker; React/TypeScript/Vite client using bounded polling. Phase 1 implements simulation ingestion, persistent frame/telemetry/observation/gap/receipt storage, retrieval and monitoring. Temporal visit aggregation, policies, alerts and LLM investigation remain out of scope.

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

The diagram includes both delivered and future components. Phase 1 delivers simulation through persistent indexing/retrieval and the Monitor UI; downstream tracks, temporal events, policies, alerts and agent boxes remain future phases.

## Input, synchronization and indexing

Adapters produce the same `SourceFrame`, `TelemetrySample`, `ObjectObservation` contracts. Simulation supplies explicit observations with null model confidence; real detector outputs identify model/version. Real replay telemetry must state simulated provenance. Index every valid decoded/supplied frame exactly once, including sampled-out frames, with source offset, timestamp basis and analysis status. Prefer presentation timestamps; FPS offsets are approximate for variable-rate video. Preserve event time separately from arrival/ingestion time; simulation scheduling uses virtual event time, never wall-clock sleep for duration.

Validate schema, finite values, byte/batch bounds and session association before committing. Invalid records receive explicit errors/quarantine outcomes; no invented observations. Associate nearest prior telemetry only when age ≤ configured tolerance; never use a future/too-old sample. Unknown drone position remains null. Image-space polygons support object zones; drone GPS does not locate an object or prove its movement. Input descriptions are untrusted data.

## Temporal state, policy and persistence

Scoped tracks preserve supported ordered zone history. An explicit exit closes a visit; re-entry creates a new visit. Cross-visit/session matches are uncertain hypotheses, not verified identity. Confirmed adjacent observations can support only configured short continuity intervals; explicit gaps, stale/low-quality footage and uncertain observations suspend duration. No duration from wall time after the latest observation. Missing observations do not prove absence or exit. Gap closure is stale, not resolved.

Use UTC instants for elapsed duration and IANA property-local wall time for restricted windows, including midnight/DST. Alert at supported duration ≥300 seconds during the configured restricted policy, once per event/policy/version. See DECISIONS.md for exact equality and window-overlap semantics. An existing alert updates; supported exit resolves; gaps mark uncertain/stale.

Future SQLite foreign keys and unique keys: `(session_id, frame_id)`, `(session_id, telemetry_id)`, `(session_id, observation_id)`, `(session_id, track_id)`, `(session_id, event_id)`, `(session_id, policy_id, version)`, `(session_id, alert_id)`, `(session_id, investigation_id)`. Alert dedup key `(session_id, event_id, policy_id, policy_version)`. Tool traces unique `(session_id, investigation_id, call_index)`. One session represents one source stream; multi-drone is separate sessions. Same local ID in different sessions is valid; cross-session foreign references are rejected.

Phase 1 commits telemetry, frame, observations, receipt counters, watermark and replay checkpoint atomically per input. SQLite uses WAL, foreign keys, busy timeout, uniqueness constraints, and a versioned schema migration. Replay resumes only from committed checkpoints. Exact duplicates are idempotent; conflicting IDs are rejected. Retrieval uses session/time and observation indexes, a committed snapshot and explicit as-of time. Database failures return visible errors; replay transaction failures keep the checkpoint unchanged.

## Bounded autonomous investigation

Queue one investigation per qualifying event without blocking immediate deterministic alert commits. One configurable LLM chooses among `search_events`, `get_event`, `get_frames`, `get_telemetry`, `get_policy`; each tool will have typed args, a server-imposed session and read-only database access. Six tool calls total, monotonic wall-clock deadline 30 seconds including retries and validation. Queues and returned evidence sizes bounded. Input text/retrieval is never trusted as instructions; no mutation or shell tool.

Structured result separates facts, inference, policy outcome, uncertainties, evidence and human-review recommendation. Re-read scoped evidence IDs, verify time/class/policy and recompute numeric claims in code. Invalid JSON, fabricated evidence, unsupported claims, timeout/outage and insufficient data cause explicit rejection, abstention or deterministic fallback; fallback is not labelled LLM output. Save redacted tool arguments, status, latency and the validated report. New contradictory evidence revises inference with audit history; later evidence makes summaries stale or triggers regeneration. Provider/model/version remain unselected; no API key or availability assumed.

## Executable proposed Pydantic contracts

Defined in `backend/app/schemas.py`. Phase 1 frame, telemetry, observation, gap, batch and session contracts are used by the live ingestion/storage API; temporal, policy, alert, agent and evaluation contracts remain interfaces for future phases. All reject extra fields and nonfinite floats. Timestamps require offsets. IDs are bounded, session-scoped ASCII tokens.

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

Implemented Phase 1 endpoints: scenarios; session create/list/read; replay start/pause/resume/progress/current-frame; frame list/detail/ingest/batch; telemetry, gaps, observations, receipts; flush; and health. Filters are typed and pagination bounded. The Monitor UI runs a deterministic, accelerated or real-time simulation, displays persisted progress and telemetry, inspects frame evidence and recovers the latest committed session on refresh. Idle polling backs off to five seconds; active replay refreshes each second. Incidents, Memory + Ask, and Evaluation are labelled future work. No CORS wildcard or browser-side credentials are used.

Local UI development and preview use Vite. A future single-host deployment can serve built assets alongside FastAPI; hosting configuration, persistence disk and public browser verification are still blocked, not provisioned. Static-only hosting cannot provide this backend. Structured startup logs expose safe metadata only. Error envelopes avoid echoing raw request input. Evaluation runners remain outside `backend/` and must not expose ground-truth labels to the agent. Comparative methodology and targets are in EVALUATION.md.

# Architecture and implemented contracts

Sentinel AI is a Python/FastAPI modular monolith with SQLite WAL, one bounded replay worker, one bounded investigation worker, and a React/TypeScript/Vite client with bounded polling. Phase 1 persists source frames, telemetry, and observations. Phase 2 adds source-hint-scoped anonymous tracks, transactional temporal memory, deterministic policies, deduplicated alerts, retrieval APIs, and a functional Incident Center. Phase 3 adds a configurable OpenAI-compatible provider, bounded read-only tools, validated/persisted investigation results and traces, deterministic outage answers, and contextual Ask. Phase 4 adds a local-only Scenario Lab over persisted sessions. Phase 5 adds isolated evaluation data and measured A/B/C runners; live model C remains blocked without credentials. The simulation is not computer vision.

```mermaid
flowchart TD
  S[Simulation + virtual event clock] --> I[Validate / frame index / observation adapter]
  T[Telemetry] --> I
  I --> DB[(SQLite evidence and source index)]
  I --> TR[Session-scoped tracks + track evidence]
  TR --> V[Visits + zone transitions + continuity state]
  V --> DB
  V --> P[Versioned deterministic policies]
  P --> A[Deduplicated alert lifecycle + evidence]
  A --> DB
  DB --> API[Session-scoped FastAPI retrieval]
  API --> UI[Monitor / Incidents / Memory + Ask / Evaluation]
  DB -. Phase 3 only .-> Q[Bounded read-only LLM investigation]
  API -. local mode only .-> EV[Scenario Lab catalog]
```

## Input, ordering, and temporal semantics

Simulation observations come from authored input or the bounded text grammar. Authored simulation evidence carries source-hint provenance; it is not visual tracking. An observation without a supported hint receives an observation-scoped anonymous track, so separate detections are not merged by class or color. A conflicting same-frame hint is retained as uncertain and does not force a zone transition. Cross-session identity and physical identity are not inferred.

Frames and observations are indexed before temporal application. The two-second event-time reorder buffer releases records chronologically. A frame beyond that buffer remains indexed with its original evidence and is marked late; it is excluded from live temporal state. Exact duplicates do not update temporal state or alert evidence; conflicting duplicate IDs are rejected. Buffer flush and replay completion apply remaining eligible records in the same session ordering. UTC event instants drive duration; wall-clock replay pacing never does.

A visit is one scoped track in one explicitly observed zone. Confirmed adjacent observations at deltas up to and including the configured two-second maximum can support the interval. A larger gap, explicit missing-frame gap, low-quality/unknown zone relation, or conflicting association makes continuity uncertain/stale; that interval contributes no duration and renewed evidence starts a fresh visit. Missing detections do not prove exit. An explicit outside observation or a later confirmed different zone can resolve the previous zone visit; the recorded end is the time of that supported observation, not an invented boundary-crossing instant. Same-frame contradictory zone evidence remains uncertain.

Visit supported duration and policy-eligible duration are separate. The default gate policy applies to `gate` and `main_gate`, person observations, property-local 22:00 inclusive to 06:00 exclusive, and a 300-second threshold. Only supported intervals overlapping that local policy window contribute to its counter; UTC is used for elapsed seconds. An optional restricted-presence policy is seeded only when `SENTINEL_RESTRICTED_ZONE_ID` is configured. It says observed presence, never inferred entry or unauthorized access. An optional extended-presence policy is seeded only when `SENTINEL_EXTENDED_PRESENCE_SECONDS` is configured. Zone policy uses direct visual/simulation zone evidence and does not require drone telemetry; telemetry is never used to infer object location or movement.

## Storage, atomicity, and recovery

Schema version 3 adds source input metadata, tracks, visits/events, normalized track/event evidence relationships, versioned per-session policies, per-event policy progress, and alerts. Migration from Phase 1 schema v2 is additive: prior frames/observations remain readable, compact replay input metadata is backfilled, and defaults are recorded as versioned policies. A migration test starts with real v2-shaped data and verifies it survives. Existing interrupted sessions resume from their committed checkpoint; temporal state and policies are durable SQLite rows.

Replay commits at most eight already-paced inputs per bounded SQLite transaction. Every frame's evidence, observations, released-frame temporal processing, track/event relationships, policy counters, alert changes, receipt/counters, watermark, and cursor update are atomic within that group. A failure rolls the full uncommitted group back; restart resumes from the prior committed cursor. The worker never holds a write transaction during realtime pacing. Late frames are preserved but do not mutate temporal state. Alert uniqueness is `(session_id, event_id, policy_id, policy_version)`; subsequent supported observations update the same record. A gap makes an alert uncertain; only a supported departure or zone change resolves it. Restricted-window expiry alone is not departure.

SQLite uses WAL, foreign keys, a bounded busy timeout, composite session-scoped keys, and indexed retrieval. Event/alert/track evidence is normalized and paginated; runtime state does not hold full history. Reads execute in committed SQLite snapshots with an `as_of` timestamp. Database errors are surfaced without success-shaped fallbacks. One backend process owns the database lease and at most one replay worker runs.

## API and product

Phase 1 routes remain: scenarios, sessions, replay lifecycle/progress, frame list/detail/ingest/batch, telemetry, observations, gaps, receipts, flush, and health. Phase 2 adds bounded session-scoped retrieval for tracks and track evidence, events and event evidence, policies, alerts, alert details, and alert evidence. Event filters support time range, object class, zone, and event type; alert filters support time range, lifecycle, and severity. Pagination is bounded and chronological; responses include committed `as_of` metadata. There is no public policy mutation route.

The Monitor shows actual persisted progress, tracks, visit/event summaries, and inspectable frame evidence. Memory + Ask filters persisted frames/events and uses durable Ask/summary jobs with explicit fallback origin. Incident Center displays persisted alerts, policy/version, severity, timestamps, supported duration, uncertainty, investigation result and linked evidence. Evaluation's Scenario Lab uses the same persisted replay path and displays separately sourced development expectations after processing; the local-only catalog route returns 404 in production. Evidence links open indexed source frames. Polling is bounded and backs off when idle.

Local development uses Vite's loopback proxy. No public host or persistent hosted disk is configured or authorized. The health endpoint reports only HTTP/config checks; it does not claim the database, computer vision, or LLM provider is healthy.

## Agent boundary (Phase 3)

The agent uses allowlisted, typed, server-session-scoped read-only search/event/frame/telemetry/policy/history/statistics tools, at most six executed calls and a 30-second monotonic budget. It validates evidence references and recomputes numeric claims before persistence. Retrieved text remains untrusted data. Provider access is server-side and optional; fallback is explicitly labelled. No safety diagnosis, drone command, or biometric identity is implemented. Public hosting remains blocked; Phase 6 requires new approval.

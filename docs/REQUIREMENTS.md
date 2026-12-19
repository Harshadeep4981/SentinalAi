# Requirements

Source: frozen v2 blueprint, all 16 pages read; its text extraction was cross-read. Original official assignment PDF and receipt email were not supplied, so the official classification below is the blueprint's transcription, not independent verification. Deadline: user-confirmed 20 December 2026 at 12:00 IST. This is a Phase 0 foundation, not a completed assignment.

Rubric: experimentation/innovation 30%; correctness/model performance 25%; reasoning/scalability 25%; documentation/process 20%. Decisions and validation must support these criteria. A working public app, technical report and candidate's own-voice 5–8 minute recording are required final deliverables; a repository is not a substitute. Code sharing is not required according to the blueprint.

## Official mandatory assignment requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-1 | Simulated video frames and telemetry produce meaningful object/event logs. | P0 |
| FR-2 | Rule-defined security/safety alerts include context. | P0 |
| FR-3 | Frame-by-frame indexing and retrieval by time or object. | P0 |
| D-1 | Feature specification with 2–3 key requirements, architecture, AI-assisted component creation/testing, decisions and actual process/test evidence in the report. | P0 |
| D-2 | Public interactive application, public report link, candidate's own-voice 5–8 minute walkthrough; all accessible without sign-in and submitted through the assignment portal. | P0 |

## Official brownie points

| ID | Requirement | Project priority |
|---|---|---|
| BP-DASH | Usable dashboard. | P0 basic monitor; P1 evidence workspaces |
| BP-SUMMARY | Grounded one-sentence AI video summary. | P1 |
| BP-ASK | Grounded follow-up questions. | P1 |

## Project-specific P0 release gates

These strengthen the assignment; they are not claimed as official wording.

| ID | Gate |
|---|---|
| P0-FOUNDATION | Reproducible local API/UI, validated configuration and typed contracts; documented actual verification. |
| P0-INPUT | Validated bounded text frames, virtual clock, nearest-prior telemetry within tolerance, unknown handling, idempotency, late-frame/gap handling. |
| P0-IDENTITY | Anonymous session-scoped tracks; shared simulation/video observations; no unsupported make/model, GPS or identity. |
| P0-TEMPORAL | Tracks, separate visits, supported duration, midnight/time-zone semantics, stale uncertainty and committed recovery. |
| P0-ALERTS | Versioned configurable policies; deterministic alerts independent of LLM; inclusive threshold, deduplication and supported resolution. |
| P0-STORE | Transactional persistent SQLite frame index/checkpoints; index sampled-out frames; scoped keys and restart safety. |
| P0-SEARCH | Time/object/zone filters, chronological results, correct evidence offsets, no fabricated skipped-frame labels or universal absence claims. |
| P0-RESILIENCE | Explicit degradation, bounded buffers/backpressure/retries, visible errors, no silent loss; core alert/search continuity during agent failure. |
| P0-GROUNDING | Untrusted text isolation, evidence validation, unknown/confidence provenance, no unsupported facts or false fallback attribution. |
| P0-TESTS | Automated unit/integration checks; P0 scenarios and applicable corners pass; mutation/fault evidence; honest ledger. |
| P0-DEPLOY | Early deployment feasibility; final public scenario verified in clean browser, current build and all deliverable links. |
| P0-PROCESS | Actual AI log, requirements traceability, architecture, decisions, current project map; protect private data/secrets. |

## P1 competitive differentiators

| ID | Feature |
|---|---|
| P1-AGENT | One tool-capable LLM, autonomous read-only retrieval, max six calls/30 seconds; typed tools, scoped queries, verification, traces and deterministic fallback. |
| P1-CONTEXT | Long/cross-session retrieval, uncertain possible matches, inference revision/audit, grounded summary and follow-up clarification. |
| P1-EVIDENCE | Four coherent workspaces, evidence links/timelines, policy version and human-review recommendation. |
| P1-EVAL | Controlled A/B/C experiment on identical input; locked independent labels and held-out scenarios; raw measurable metrics. |
| P1-LAB | Real-pipeline Scenario Lab: normal, midnight, repeated visits, simultaneous incidents, missing telemetry, duplicate/late input, unsupported question, outage, safety, scale and injection. |
| P1-VIDEO | One permitted real clip using verified lightweight detector/tracker if stable; explicit simulated telemetry; separately measured real-video accuracy. |
| P1-SCALE | 1,000-frame coverage/latency, concurrent incidents, session isolation across dashboard users, network/API/rate-limit/DB recovery. |

## P2 stretch goals

| ID | Feature |
|---|---|
| P2-SCALE | 10,000-frame and multi-drone/multi-user stress evaluation with bounded resources. |
| P2-UX | Human feedback, zone editor, custom bounded Scenario Lab input. |
| P2-VISION | Additional permitted clips, adaptive sampling and richer VLM captions. |
| P2-EXPERIMENT | Optional frame-wise/contextual/hybrid LLM comparison with same model and declared token budget, after primary A/B/C. |

Do not add microservices, Kubernetes, vector/graph databases, custom training, unnecessary multi-agent orchestration, physical drone control, biometric identification or automated security dispatch. Architecture or numeric-limit changes must be recorded with rationale, consequences and affected requirements. No P0 gate is waived by scope reduction; Phase 0 verifies only its foundation slice.

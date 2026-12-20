# Phase 4 execution report

**Date:** 20 December 2026 (IST)  
**Build:** `phase4-local-20261220`  
**Scope:** product experience and Scenario Lab only. Phase 5 experimentation follows separately. No live provider call, public deployment, or Phase 6 work.

## Phase 4 gate: PASS

The Evaluation workspace now contains a Scenario Lab while preserving Monitor, Incidents, and Memory + Ask. It runs source scenarios through the existing persisted FastAPI session/replay path, then compares actual counts with separately stored development expectations. Those expectations never enter the ingestion, temporal, policy, or agent execution path. The UI labels them development contracts rather than independent evaluation scores.

The local-only catalog lists the seven actual fixtures with source hashes and expected values. `GET /evaluation/scenarios` returns 404 in production configuration; no fault-injection or mutation endpoint was added. Unsupported and unavailable work is shown with reasons. The workspace displays run/session status, progress, frame/observation/event/alert counts, duplicates, wall duration, expected-versus-actual checks, chronological events, alert policy details, uncertainty, supporting frames, investigation origin/traces, contextual Ask, and summary origin. Selected evidence resolves to the committed frame.

### Verification

| Command / procedure | Result |
|---|---|
| `.venv\Scripts\python.exe -m pytest tests/integration/test_evaluation_api.py -q` | 3 passed, including all seven listed scenarios run through replay, production catalog denial, and label/input separation. |
| `npm.cmd run test` | 2 passed, 0 failed. |
| `npm.cmd run typecheck` | Passed. |
| `npm.cmd run build` | Passed; 18 modules bundled. Generated output remains ignored. |
| `node frontend/tests/phase4-smoke.mjs` | PASS in Edge `159.0.4402.72`; local API + Vite + browser. |

The browser scenario executed `midnight_gate`: 181/181 frames indexed, 181 observations, one event/visit, one alert, no duplicates, and 9.27 seconds measured browser wall time in the latest regression check. Development contract checks passed. The browser then opened the event and evidence frame, inspected alert policy/fallback trace, submitted an unsupported question and observed clarification, and requested a one-sentence deterministic summary. There were zero page errors. Machine-readable evidence: `docs/evidence/phase4-browser-smoke.json`; screenshot: `docs/evidence/phase4-scenario-lab.png`.

## Supported and unsupported scope

The seven development fixtures are normal daytime, midnight gate, repeated visits, duplicate/delayed frames, missing telemetry, ambiguous observations, and instruction-like source text. Integration verification ran all seven through actual replay and checked their expectation fields. These examples are not the independent fixed evaluation dataset.

The UI identifies simultaneous multi-incident input, possible safety events, 10,000-frame UI runs, live video, and injected provider failure as unsupported. Provider-unconfigured fallback can be exercised; it does not simulate a provider outage. Prompt-injection resistance against a live model remains NOT RUN because no provider is configured. Nothing in Phase 4 claims real video or live AI.

## Changes

- Added `backend/local_lab.py` for a local-only, read-only catalog adapter; core ingestion and agent modules do not import it.
- Added `evaluation/scenario_lab_catalog.json` for supported auxiliary checks and explicit unsupported reasons.
- Added `frontend/src/EvaluationWorkspace.tsx` and integrated the fourth workspace without replacing existing workspaces.
- Added `tests/integration/test_evaluation_api.py` and `frontend/tests/phase4-smoke.mjs`.
- Updated scenario metadata to expose source hashes and refreshed the local workspace label.

## Remaining work / handoff

Live provider execution remains blocked by missing provider/model/base URL/API key. The Scenario Lab does not expose fault-injection controls. The comparative fixed-dataset A/B/C study, independently specified evaluation/held-out splits, complete outstanding-case review, 10,000-frame measurement, and evaluation dashboard metrics are Phase 5 work. Public hosting remains blocked by the local-only instruction and absent authorized host. No Phase 5 result is claimed in this report.

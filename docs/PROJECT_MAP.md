# Actual project map

Updated 20 December 2026 from the Phase 4 verified working tree. Phase 0–4 evidence is in separate reports. Phase 5 is authorized; public hosting and live provider execution remain blocked.

```text
SentinalAI/
  AGENTS.md                         standing engineering and authorized-phase scope
  STATUS.md                         implementation status and verification evidence
  README.md                         local setup, commands and scope
  backend/app/
    api.py                          sessions, replay, retrieval, investigation and Ask APIs
    evaluation.py                   local-only read-only Scenario Lab catalog
    config.py                       bounded runtime and optional server-side provider config
    agent/                          durable worker, typed tools, provider, grounding, fallback
    ingestion/                      simulation, frame validation and bounded replay
    perception/simulation.py        authored/text observations; no CV claim
    store.py                        SQLite schema, transactions, indexes and persistence
    temporal.py                     visits, supported duration, policies and deterministic alerts
  frontend/src/
    main.tsx                        Monitor, Incidents, Memory + Ask and Evaluation shell
    AgentWorkspace.tsx              investigation, Ask, summary, traces and evidence links
    EvaluationWorkspace.tsx         real replay runs, contract checks and incident evidence
  evaluation/
    acceptance_manifest.json        102 registered acceptance/boundary records
    development_expectations.json   authored development contracts; not independent labels
    scenario_lab_catalog.json       local QA checks and explicit unsupported scenarios
  fixtures/
    development/                    seven deterministic source-input fixtures
    evaluation/                     reserved for fixed independent input/label sets
    held_out/                       reserved for untouched challenge sets
  tests/
    integration/                    real storage, replay, API, temporal, agent and lab contracts
    unit/                           schemas, config, provider and pure-function contracts
  frontend/tests/
    phase3-smoke.mjs                real local backend/Vite/Edge Ask, recovery and evidence
    phase4-smoke.mjs                Scenario Lab, incident, Ask and summary browser gate
  scripts/
    benchmark_phase3.py             ingestion, alert, test-double and fallback measurements
    render_acceptance.py            render Markdown from the machine manifest
  docs/
    PHASE0_REPORT.md ... PHASE4_REPORT.md
    evidence/                       raw per-phase browser, test and benchmark records
```

Ignored local-only paths include `.git/`, `.venv/`, `private-specs/`, `.verification/`, `frontend/node_modules/`, `frontend/dist/`, and caches. Never commit `.env`, databases, credentials, private specifications, model files or generated dependencies.

The Scenario Lab runs the seven development source fixtures through the normal persisted replay path. It reads separately stored expectations only in the local-only catalog route and does not pass labels to ingestion, temporal, policy or agent code. Its comparisons are not independent evaluation results. There are no mutation/fault controls, real-video detector/tracker, crossing inference, biometric identity, public deployment, completed fixed/held-out evaluation, or Phase 6 implementation.

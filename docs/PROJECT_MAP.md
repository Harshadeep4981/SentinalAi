# Actual project map

Updated 20 December 2026 from the Phase 3 working tree. Phase 0–2 evidence is preserved in their existing reports; Phase 3 status and limits are in [PHASE3_REPORT.md](PHASE3_REPORT.md). Public hosting is blocked and live provider execution is unverified.

```text
SentinalAI/
  AGENTS.md                         standing engineering and phase scope
  STATUS.md                         current phase and evidence summary
  backend/app/
    api.py                          session, replay, retrieval, investigations, Ask APIs
    config.py                       validated limits and optional server-side provider config
    agent/
      manager.py                    one bounded durable investigation worker
      runner.py                     bounded model/tool state machine and deterministic fallback
      provider.py                   OpenAI-compatible async HTTP adapter and safe status
      tools.py                      typed, scoped read-only retrieval allowlist
      grounding.py                  evidence and claim validation
      persistence.py                durable queue and independent result validation
      answers.py                    evidence-backed deterministic answers/summary
      fallback.py                   outage and validation fallback
    ingestion/                      simulation, bounded replay, ordering and extraction
    perception/simulation.py        authored simulation observation adapter; no CV claim
    store.py                        SQLite schema, transactions, indexes, retrieval and lifecycle
    temporal.py                     visits, supported time, policies and deterministic alerts
  frontend/src/
    main.tsx                        Monitor, Memory + Ask, Incident Center integration
    AgentWorkspace.tsx              conversation, investigation trace and evidence UI
  tests/
    integration/test_agent.py       durable worker, recovery, fallback, tool/grounding and QA contracts
    unit/test_agent_provider.py     HTTP parsing, credentials, retry errors, timeout and response bounds
    integration/                    ingestion, replay, temporal and API regression
  frontend/tests/phase3-smoke.mjs   real loopback HTTP, Edge, Ask, restart and evidence smoke
  scripts/
    benchmark_phase3.py             SQLite/alert and test-double/fallback performance measurements
    render_acceptance.py            render Markdown from acceptance manifest
  evaluation/acceptance_manifest.json
                                    source of truth for 102 acceptance and boundary cases
  docs/
    PHASE0_REPORT.md, PHASE1_REPORT.md, PHASE2_REPORT.md, PHASE3_REPORT.md
    evidence/                        captured test, browser and benchmark results
```

Ignored local-only paths include `.git/`, `.venv/`, `private-specs/`, `.verification/`, `frontend/node_modules/`, `frontend/dist/`, and caches. Do not commit local databases, `.env`, credentials, private specifications or model files. `.env.example` contains only inert defaults and commented optional provider key names.

The agent supports scoped event search, event/frame/telemetry/policy/object history/alert/statistics tools; its result and tool trace are persisted. The UI renders explicit fallback status and clickable frame evidence. Automatic model output remains unverified because the provider credentials are absent. There is no real-video detector, tracker, crossing inference, biometric identity, public deployment, Scenario Lab or Phase 4 implementation.

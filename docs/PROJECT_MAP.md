# Actual project map

Generated from Git-visible existing files on 19 December 2026. The workspace directory is `SentinalAI`; product identity is **Sentinel AI**. All files below exist. This is a local foundation, not the full blueprint architecture.

```text
SentinalAI/
  .env.example
  .gitattributes
  .gitignore
  AGENTS.md
  README.md
  STATUS.md
  backend/
    app/
      __init__.py
      config.py
      main.py
      schemas.py
    constraints.txt
    requirements.txt
  docs/
    ACCEPTANCE_TESTS.md
    AI_USAGE_LOG.md
    ARCHITECTURE.md
    DECISIONS.md
    EVALUATION.md
    IMPLEMENTATION_PLAN.md
    PHASE0_REPORT.md
    PROJECT_MAP.md
    REQUIREMENTS.md
    TRACEABILITY.md
    evidence/
      documentation-audit.json
      environment.json
      foundation-verification.json
      local-smoke.json
      pytest.xml
      shell-desktop.png
      shell-mobile.png
      spec-audit.json
  evaluation/
    acceptance_manifest.json
    development_expectations.json
  fixtures/
    README.md
    development/
      ambiguous_observations.json
      duplicate_delayed.json
      instruction_text.json
      midnight_gate.json
      missing_telemetry.json
      normal_daytime.json
      repeated_visits.json
    evaluation/
      README.md
    held_out/
      README.md
  frontend/
    index.html
    package-lock.json
    package.json
    src/
      health.ts
      main.tsx
      styles.css
      vite-env.d.ts
    tests/
      health.test.mjs
      smoke.mjs
    tsconfig.json
    vite.config.ts
  pytest.ini
  requirements-dev.txt
  scripts/
    generate_development_fixtures.py
    render_acceptance.py
    verify_phase0.py
  tests/
    integration/
      test_api.py
    scenarios/
      README.md
    unit/
      test_catalog.py
      test_config.py
      test_schemas.py
```

Local-only ignored paths also exist: `.git/` (isolated repository), `.venv/` (dependencies), `private-specs/` (the original text/PDF, preserved), `.verification/` (one-time local tooling/service logs), `frontend/node_modules/`, `frontend/dist/` and Python/pytest caches. They are not source deliverables. No real `.env`, sensitive database or model binary was created.

Responsibilities: `backend/app/config.py` validates settings; `schemas.py` defines proposed record contracts; `main.py:create_app` exposes health and errors. `frontend/src/main.tsx` renders four planned views and polls actual health via `health.ts`; Vite proxies loopback API. `tests/unit/` and `tests/integration/` verify foundations only. `frontend/tests/smoke.mjs` owns real test servers and checks existing Edge. `evaluation/acceptance_manifest.json` is the NOT RUN behavioural ledger. Expected development outputs reside only in `evaluation/development_expectations.json`. Fixture generator emits input only. `scripts/verify_phase0.py` captures actual test evidence and source fingerprints.

Explicitly **PLANNED, absent**: `backend/app/store.py`, `temporal.py`, `policies.py`, `ingestion/`, `perception/`, `agent/`, SQLite migrations, scenario runners, independent evaluation inputs, held-out inputs, deployment configuration, final hiring report and candidate recording. Do not cite these as implemented. Existing evaluation/held-out/scenarios README files only define boundaries.

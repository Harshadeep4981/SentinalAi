# Requirements traceability

Statuses reflect complete requirements, not only code presence. Acceptance cases are PASS only where the complete stated behavior was executed. Phase 0, Phase 1 and Phase 2 evidence are in their reports and `docs/evidence/`; public deployment and Phase 3 work remain blocked/deferred.

| Requirement | Priority | Intended component / planned path | Acceptance IDs | Expected demonstration evidence | Actual path now | Status |
|---|---|---|---|---|---|---|
| FR-1 | P0 | ingestion/, perception/, temporal.py | A01-A08, B01-B08, C01-C08, H01 | Replay to objects/events with source timestamps | backend/app/ingestion/, perception/simulation.py, temporal.py, store.py; simulation/source hints only; independent visual inference absent | PARTIALLY VERIFIED |
| FR-2 | P0 | policies/, store.py | D01-D08, F01, F04, K03-K04, K07, K12 | Threshold alert, policy context, dedup/fallback | backend/app/temporal.py, store.py; configured deterministic policies and lifecycle verified; restricted-zone crossing, LLM fallback deferred | PARTIALLY VERIFIED |
| FR-3 | P0 | store.py, retrieval API | E01-E08, A05-A06 | Every frame indexed once, time/object query and evidence click | backend/app/store.py, api.py; frames/events/alerts and evidence endpoints, combined filters, browser incident evidence navigation | PARTIALLY VERIFIED |
| D-1 | P0 | docs/, final report, evaluation/ | M01-M06 + report review | Feature spec, architecture, actual AI/test log and concise report | PHASE1_REPORT.md and AI_USAGE_LOG.md complete; mutation runs not performed | PARTIALLY VERIFIED |
| D-2 | P0 | host, final report/video | H08 + public link checks | Interactive public app and two public deliverable links | None | BLOCKED |
| BP-DASH | P0/P1 | frontend/ | H06, H08, E08 | Working monitor/evidence UI | frontend/src/main.tsx; local Monitor and Incident Center tested in Edge with persisted alert/frame evidence; public hosting blocked, E08 timestamp/offset end-to-end partial | PARTIALLY VERIFIED |
| BP-SUMMARY | P1 | agent/, Memory + Ask | G01, G05, G07–G08 | One grounded sentence with source scope | None | PLANNED |
| BP-ASK | P1 | agent/, retrieval | E05, G01–G08 | Tool-based follow-up and clarification | None | PLANNED |
| P0-FOUNDATION | P0 | API config/contracts, shell | Foundation tests (outside behavioural IDs) | Actual HTTP, validated errors/config, build, UI connectivity | backend/app/, frontend/, tests/; evidence in STATUS.md | VERIFIED |
| P0-INPUT | P0 | ingestion/ | A01-A08, H07, BV11, BV15-16, BV19 | Validated bounded/idempotent input and telemetry association | api.py, schemas.py, store.py; A01/A03/A04/A06/A08/BV15 and oversized-body handling covered; remaining boundaries documented | PARTIALLY VERIFIED |
| P0-IDENTITY | P0 | perception/, temporal.py | B01–B08, K02, K05, K08, BV09–10 | Independent temporary tracks and supported zones | Source-hint-scoped tracks and observation-scoped unassociated IDs; no real visual re-association; some identity cases partial/unrun | PARTIALLY VERIFIED |
| P0-TEMPORAL | P0 | temporal.py | C01–C08, B04–B05, K01, K07, BV14, BV20 | Correct visits, supported dwell, midnight and gaps | Persistent event/evidence tables, supported duration, explicit departure, uncertainty and midnight tests; DST and some boundaries remain unrun | PARTIALLY VERIFIED |
| P0-ALERTS | P0 | temporal.py, store.py | D01–D04, D07–D08, K03–K04, BV01–08 | Exactly one alert at supported threshold | Configurable deterministic policy snapshots, dedup constraint, alert state and evidence; restricted crossing and LLM fallback not implemented | PARTIALLY VERIFIED |
| P0-STORE | P0 | store.py, migrations | C08, F05-F06, H06, K06, K11 | Atomic commits, restart and snapshot consistency | store.py; migration, persistence, transaction fault rollback, restart/checkpoint and browser refresh tested; full DB-loss/snapshot scenarios unrun | PARTIALLY VERIFIED |
| P0-SEARCH | P0 | retrieval API/store | E01-E08, G05, BV13 | Correct filters, offsets, empty-result uncertainty | api.py, store.py; frame and event/alert filters, evidence paging, empty-result wording tested; natural-language search absent and E08 timestamp/offset assertion partial | PARTIALLY VERIFIED |
| P0-RESILIENCE | P0 | ingestion/store/agent queues | F01-F08, K03-K04, K06-K07, BV12, BV17 | Visible bounded failures and deterministic continuity | Replay capacity/transitions/recovery, SQLite rollback and visible API errors tested; future agent/network/burst cases unrun | PARTIALLY VERIFIED |
| P0-GROUNDING | P0 | agent/validator | G05, G07–G08, B08, K08–K09, K12 | Reject fabricated claims/evidence and injected instructions | Result contracts and untrusted input fixture only | PLANNED |
| P0-TESTS | P0 | tests/, evaluation/ | A01-H08, K01-K12, M01-M06, BV01-BV20 | Actual case artifacts, restored healthy mutation regression | Phase 2 full Python suite (131 passed), frontend suite/build, real browser, targeted temporal boundaries and M02/M05 mutations recorded; full blueprint acceptance/independent fixtures not run | PARTIALLY VERIFIED |
| P0-DEPLOY | P0 | authorized Python host | H08 | Fresh-browser public scenario on current build | No host; user requested local-only | BLOCKED |
| P0-PROCESS | P0 | docs/, AGENTS.md | Documentation/ignore/source audit | Honest status, process, protected private sources | AGENTS.md, docs/, .gitignore; Phase 0 evidence in STATUS.md | VERIFIED |
| P1-AGENT | P1 | agent/tools.py, runner.py | F01–F04, G01–G08, K04, K12, BV18 | Actual selected tools, six-call/30s bounds, validated result/fallback | AgentToolTrace/InvestigationResult contracts | PLANNED |
| P1-CONTEXT | P1 | retrieval/agent | C05–C07, E05, E07, G01–G06, K09 | Earlier context, revised inference and uncertainty | None | PLANNED |
| P1-EVIDENCE | P1 | frontend/, retrieval | E08, G08, D06 | Correct frames/timeline/policy and review recommendation | Labelled workspace placeholders only | PLANNED |
| P1-EVAL | P1 | evaluation runners | All applicable scenarios + held-out | Locked A/B/C raw predictions, counts and latency | EVALUATION.md, EvaluationResult contract | PLANNED |
| P1-LAB | P1 | scenario runner/API/UI | A–H, K01–K12 | Actual results, traces and failure details | Acceptance manifest only | PLANNED |
| P1-VIDEO | P1 | perception/video adapter | B01–B08, E08, K05, K08 | Licensed replay, actual detector/tracker output and metrics | None; no clip/model selected | PLANNED |
| P1-SCALE | P1 | queues/store/API | H02, H05, D06, F02–F03, F05, F07–F08 | 1,000-frame metrics, isolated users and recovery | None | PLANNED |
| P2-SCALE | P2 | stress runner, scoped streams | H03–H05, K10 | 10,000-frame memory/latency, stream/user isolation | None | PLANNED |
| P2-UX | P2 | feedback/zone editor/custom lab | New tests to be specified; G08/H07 regression | Review audit, valid polygons and bounded custom input | None | PLANNED |
| P2-VISION | P2 | optional adapters/sampling | B/E regression, new clip cases | Separate extra-clip metrics and honest sampled coverage | None | PLANNED |
| P2-EXPERIMENT | P2 | additional baseline runners | Held-out QA/grounding cases | Same-model/budget frame/context/hybrid comparison | Methodology only | PLANNED |

Blueprint priority conflicts are preserved rather than flattened: full multi-user stress is P2 while H05 session isolation is P1; real-video work is P1 conditional on stability; foundational grounding/recovery cases retain their P0 labels even though the agent extension is P1. M02 and M04 remain P1. No scenario is silently reclassified.

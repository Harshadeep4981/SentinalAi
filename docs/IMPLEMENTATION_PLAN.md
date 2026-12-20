# Phased implementation plan

Phase 0–4 are complete locally to their documented scope. Phase 5 was explicitly authorized on 20 December 2026 and is partially verified with its evaluation gate blocked. See `docs/PHASE4_REPORT.md` for the completed Phase 4 gate. User-confirmed deadline: 20 December 2026, 12:00 IST; receipt email was not inspected. Stop after the Phase 5 report. Phase 6 requires new approval. Public hosting remains blocked because no authorized host/account is available.

| Phase / blueprint allocation | Work | Verification gate |
|---|---|---|
| 0 / 0–2h | Environment, private source review, contracts, fixtures/expectations, reproducible API/UI, local verification and hosting feasibility. | Complete; see `docs/PHASE0_REPORT.md` and preserved Phase 0 evidence. |
| 1 / 2–5h | Simulator, frame index, telemetry, SQLite transactions, replay modes, recovery, Monitor UI and measured throughput. | Complete; historical evidence in `docs/PHASE1_REPORT.md`. |
| 2 / 5–8h | Temporal engine, policies, deduplicated alerts and monitor. | Locally verified; 131 Python tests, frontend checks/build, real browser, replay recovery and actual 10/181/1,000-frame measurements in `docs/PHASE2_REPORT.md` and `docs/evidence/`. |
| 3 / 8–11h | Bounded tool agent, evidence validation, Ask and summary. | Locally verified tool selection, evidence validation, persistence, deterministic fallback and browser UI; live model requires credentials. |
| 4 / 11–14h | Evidence views, Scenario Lab and coverage. | Complete; local replay/evidence/Ask/summary gate passed. See Phase 4 report. |
| 5 / 14–17h | A/B/C experiment, P0/corner regression, mutations; disclose P1/P2 gaps. | Partial verification; full local regression passed but independent fixed/held-out data is absent, no A/B/C metrics exist, and live C fell back. |
| 6 / 17–20h | Four-view polish, authorized deployment, clean-browser verification, feature freeze. | Public scenario and current build verified; no new features afterward. |
| 7 / 20–24h | Concise report, 5–8 minute own-voice demo, three public links and portal submission. | All links open without sign-in; app stays available for review. |

Phase 4 passed its local gate before Phase 5 implementation. Phase 5 results must separate real provider, test-double and fallback evidence. Simulation-only input is not measured visual inference.

Final report covers feature spec, architecture, provenance, verified model/tools, controlled method/results, failures, tradeoffs/scaling, actual AI process and next steps. Walkthrough target: 0:00–0:30 problem; 0:30–2:15 replay/index/memory; 2:15–3:45 alert/tools/evidence; 3:45–5:35 questions/comparison/failure; 5:35–7:00 actual workflow/decisions/limits. About 80% demonstration and 20% process, candidate's voice. Do not invent candidate actions or a recording.

Final definition of done remains all P0/applicable critical corners passed, honest key P1 demonstration, disclosed unrun/failed P1/P2, public deployment, saved raw evaluation, report/video complete and candidate able to explain the system. No hiring-score claim.

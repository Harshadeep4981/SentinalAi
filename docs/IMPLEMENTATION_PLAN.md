# Phased implementation plan

Phase 0 is complete. Phase 1 was approved on 19 December 2026 and is the only active implementation scope. User-confirmed deadline: 20 December 2026, 12:00 IST; receipt email was not inspected. The blueprint's 48-hour/24-focused-hour schedule is a planning baseline, not a claim that that time remains. Preserve sleep/contingency; prioritize completion evidence over feature count.

| Phase / blueprint allocation | Work | Verification gate |
|---|---|---|
| 0 / 0–2h | Environment, private source review, contracts, fixtures/expectations, reproducible API/UI, local verification and hosting feasibility. | Complete; see `docs/PHASE0_REPORT.md` and preserved Phase 0 evidence. |
| 1 / 2–5h | Simulator, frame index, telemetry, SQLite transactions, replay modes, recovery, Monitor UI and measured throughput. | Current evidence in `docs/PHASE1_REPORT.md`; local work is complete to the tested scope, with explicitly listed phase acceptance gaps. Stop for report; Phase 2 requires new approval. |
| 2 / 5–8h | Temporal engine, policies, deduplicated alerts and monitor. | Normal/violation, supported duration, midnight, dedup and missing telemetry pass. |
| 3 / 8–11h | Bounded tool agent, evidence validation, Ask and summary. | Actual tool traces, grounded output, unsupported-evidence rejection and outage fallback. |
| 4 / 11–14h | Evidence views, Scenario Lab, coverage; real clip only if stable. | P0 + core agent gates stable before video complexity. |
| 5 / 14–17h | A/B/C experiment, P0/corner regression, mutations; disclose P1/P2 gaps. | Independent reproducible raw outputs; fix highest-impact failures. |
| 6 / 17–20h | Four-view polish, authorized deployment, clean-browser verification, feature freeze. | Public scenario and current build verified; no new features afterward. |
| 7 / 20–24h | Concise report, 5–8 minute own-voice demo, three public links and portal submission. | All links open without sign-in; app stays available for review. |

After Phase 2 the P0 loop must work before adding real video. After Phase 3, blocked LLM host/credentials need resolution or an explicit limitation; do not pretend fallback is AI. After Phase 4 freeze stable demo and cut optional VLM/sampling. After Phase 6 protect submission time. Simulation-only input meets the blueprint's official allowance; it is not measured visual inference.

Final report covers feature spec, architecture, provenance, verified model/tools, controlled method/results, failures, tradeoffs/scaling, actual AI process and next steps. Walkthrough target: 0:00–0:30 problem; 0:30–2:15 replay/index/memory; 2:15–3:45 alert/tools/evidence; 3:45–5:35 questions/comparison/failure; 5:35–7:00 actual workflow/decisions/limits. About 80% demonstration and 20% process, candidate's voice. Do not invent candidate actions or a recording.

Final definition of done remains all P0/applicable critical corners passed, honest key P1 demonstration, disclosed unrun/failed P1/P2, public deployment, saved raw evaluation, report/video complete and candidate able to explain the system. No hiring-score claim.

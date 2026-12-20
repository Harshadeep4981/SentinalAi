# Evaluation methodology — Phase 4 Scenario Lab verified; Phase 5 gate blocked

The local Scenario Lab runs seven existing development fixtures through the normal persisted replay path and checks separately authored development expectations. These checks are diagnostic development contracts, not independent fixed-evaluation evidence. The catalog route is available only when `SENTINEL_ENVIRONMENT=local`; ingestion, temporal rules and the agent do not load expected labels. Phase 4 browser evidence is in `docs/evidence/phase4-browser-smoke.json`.

Primary controlled comparison: **A** independent frame-level rules; **B** same observations/policies with tracks/temporal events; **C** identical B deterministic alerts plus a grounded tool agent. A cannot infer dwell and receives no future context. C is not expected to improve deterministic alert recall over B by design. Do not assume any variant wins. Optional P2 frame-wise/contextual/hybrid LLM comparison uses one provider/model and declared token budget; it cannot replace A/B/C.

Before tuning, split complete scenarios/clips into development, fixed evaluation and held-out sets. Freeze independent ground truth, policy/config, dataset version, source hashes, matching tolerance and metrics before evaluation; labels never enter production or agent inputs. Seven development examples and separately authored development expectations exist. A small separately authored synthetic fixed set (four scenarios) and challenge set (two scenarios) were later frozen and scored once. They are a pilot, not independent external validation, and do not cover the complete acceptance suite. Do not call the development examples an A/B/C study. Synthetic and manually annotated permitted-video results must be separate. Clip rights are unverified. No visual accuracy, metric improvements or cost estimates are claimed.

For event matching, require identical event type and zone, then one-to-one matching within a predeclared time tolerance (proposed 2 seconds inclusive, lock before measurement); unmatched predictions FP and labels FN. Precision TP/(TP+FP), recall TP/(TP+FN); report counts and null/undefined denominator, never replace undefined with perfect accuracy. Count absolute visit error. Index coverage unique valid indexed / valid decoded or supplied frames; separately report analysed / decoded and invalid supplied records. Record detector outputs once for equivalent variant inputs.

Measure rule latency from observation-ready to committed alert, independent of virtual event time; report median/p95, sample count and hardware. Separately measure model/end-to-end latency, throughput and peak memory. Agent quality: supported claims/checked claims, correct abstentions and opportunities, evidence completeness, tools, latency, actual tokens/cost only when available. Recommendations need human review, not assertions of criminal intent or diagnosis.

| Proposed target | Evidence needed; currently NOT RUN |
|---|---|
| 100% P0 and applicable P0 corners pass | Actual runner output; failures block release |
| Full 64-scenario +12-corner coverage | Explicit PASS/FAIL/NOT RUN/DEFERRED for every priority |
| 100% valid indexing | Unique indexed vs valid source counts |
| Zero duplicate alerts | Event/policy/version key audit |
| Zero unsupported factual QA claims in checked set | Sampled claims, evidence support and abstentions disclosed |
| Simulated precision and recall each ≥95% | TP/FP/FN and sample sizes, not rounded invented totals |
| Rule p95 <1 second | Wall-clock samples after observation ready |
| 10,000 frames P2; zero observed demo crashes | Bounded stress run and stated observation period, not universal guarantee |

The synthetic pilot records the hash freeze in `docs/evidence/phase5-evaluation-freeze.json` and actual A/B/C-fallback run data in `docs/evidence/phase5-synthetic-evaluation.json`; dashboard-safe aggregate metrics are in `docs/evidence/phase5-synthetic-summary.json`. These are small synthetic measurements and do not satisfy the full intended dataset, coverage, live C, QA or mutation protocol.

Scenario Lab must execute the real pipeline and show actual outcomes, evidence, timing and errors for normal activity, midnight loitering, repeated visits, simultaneous incidents, missing telemetry, duplicates/late frames, unsupported questions, LLM outage, possible safety incident, scale, injection and cross-midnight. Custom bounded inputs are P2. M01–M05 isolated mutants must expose invariant failures; M06 outage must verify fallback and alert continuity. Record killed/surviving mutants, restore healthy code and run regression; never expose production mutation flags.

## 20 December release recovery addendum (12:22 IST pilot; current local changes)

A compact frozen synthetic pilot was authored and executed. The fixed split has four scenarios and the held-out challenge split has two. Input and label hashes are recorded in `docs/evidence/phase5-evaluation-freeze.json`; labels live under `evaluation/labels/`, outside runtime application code. The held-out split was consumed once and must not be described as unseen now.

Actual results are in `docs/evidence/phase5-synthetic-evaluation.json`. Fixed split: Variant A frame baseline TP/FP/FN 1/3/1 (precision 0.25, recall 0.50); Variant B temporal baseline 2/0/0 (precision/recall 1.0/1.0), visit MAE 0, unique indexing 161/161, zero duplicate alerts, latency p50/p95 63.047/80.587 ms. Variant C was deterministic fallback, not live model: same deterministic alerts, two fallback jobs, zero model requests/tool calls, and 14/14 evidence references found. Held-out two-scenario split had no positive alerts, so precision/recall are undefined; B indexed 7/7 unique frames, visit MAE 0, one duplicate input and zero duplicate alerts. Its B latency p50/p95 was 74.174 ms. No question-answer prompts were included, so abstention quality was not measured. Live C remains BLOCKED / NOT RUN due recent provider limits. These tiny synthetic results are a pilot only and do not establish independent accuracy or satisfy full evaluation gates.

Local hardening adds bounded per-client HTTP request windows and `/ready` SQLite/schema checks. Targeted API tests pass. `scripts/run_local_demo.ps1` launches loopback-only with an isolated SQLite file and disables the provider. This does not provide authentication: session identifiers are not access control. Public exposure remains BLOCKED pending authentication, authorized host, external routing/persistence checks and browser verification. The process-local limiter is not a substitute for trusted gateway controls and can see a proxy address in hosted deployments.

Current manifest remains 63 PASS / 39 NOT RUN. G07, G08, BV18, M01 and M03 remain NOT RUN; the pilot does not upgrade acceptance cases. Final Python regression passed 163/163 in 53.21 seconds; frontend tests 2/2, typecheck/build and Edge/API smoke passed. These results do not upgrade acceptance cases.

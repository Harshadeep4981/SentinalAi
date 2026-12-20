# Evaluation methodology — Phase 4 Scenario Lab verified; Phase 5 gate blocked

The local Scenario Lab runs seven existing development fixtures through the normal persisted replay path and checks separately authored development expectations. These checks are diagnostic development contracts, not independent fixed-evaluation evidence. The catalog route is available only when `SENTINEL_ENVIRONMENT=local`; ingestion, temporal rules and the agent do not load expected labels. Phase 4 browser evidence is in `docs/evidence/phase4-browser-smoke.json`.

Primary controlled comparison: **A** independent frame-level rules; **B** same observations/policies with tracks/temporal events; **C** identical B deterministic alerts plus a grounded tool agent. A cannot infer dwell and receives no future context. C is not expected to improve deterministic alert recall over B by design. Do not assume any variant wins. Optional P2 frame-wise/contextual/hybrid LLM comparison uses one provider/model and declared token budget; it cannot replace A/B/C.

Before tuning, split complete scenarios/clips into development, fixed evaluation and held-out sets. Freeze independent ground truth, policy/config, dataset version, source hashes, matching tolerance and metrics before evaluation; labels never enter production or agent inputs. Seven development examples and separately authored expectations exist, but the final independent/held-out datasets do not. The repository has no split-isolated fixed or held-out inputs and no corresponding independent labels. Do not call the development examples an A/B/C study. Synthetic and manually annotated permitted-video results must be separate. Clip rights are unverified. No visual accuracy, metric improvements or cost estimates are claimed.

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

Each run saves run ID, commit/build, fixture hash, dataset, variant, model/version/config, hardware, counts, timestamps, raw predictions, match assignments, timing and failures. EvaluationResult contract enforces evidence metadata for executed results; no result file is fabricated. Manifest null actual/artifact/build/date fields remain null until execution.

Scenario Lab must execute the real pipeline and show actual outcomes, evidence, timing and errors for normal activity, midnight loitering, repeated visits, simultaneous incidents, missing telemetry, duplicates/late frames, unsupported questions, LLM outage, possible safety incident, scale, injection and cross-midnight. Custom bounded inputs are P2. M01–M05 isolated mutants must expose invariant failures; M06 outage must verify fallback and alert continuity. Record killed/surviving mutants, restore healthy code and run regression; never expose production mutation flags.

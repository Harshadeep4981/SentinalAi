# Phase 5 execution report

**Date:** 20 December 2026 (IST)
**Build reference:** `phase5-local-20261220`, based on Phase 4 commit `cd759a4`
**Readiness:** **NOT READY — Phase 5 evaluation gate blocked**

## What was verified

- Full Python suite: **153 passed, 0 failed**, 60.28 seconds; one Starlette/httpx `TestClient` deprecation warning. Raw JUnit output: `docs/evidence/phase5-pytest.xml`.
- Frontend tests: **2 passed**. TypeScript typecheck passed. Production frontend build passed (18 modules).
- Real local FastAPI + Vite + Edge 159.0.4402.72 smoke passed: `midnight_gate` indexed 181/181 frames and observations, produced one event/visit and one alert, reported zero duplicates and zero page errors. Measured Scenario Lab replay wall time was **9.27 seconds**. Evidence: `docs/evidence/phase4-browser-smoke.json` and `docs/evidence/phase4-scenario-lab.png`.
- Scenario Lab API integration: **3 passed**; seven development scenarios ran through persisted replay, labels remained in a local-only presentation catalog, and production access returned 404.
- One structural regression appeared in the first complete Python run: the Scenario Lab adapter was inside `backend/app` and the ground-truth dependency guard rejected it. Moved the local presentation adapter to `backend/local_lab.py`; the guard plus Scenario Lab integration tests passed **6/6**, then the full suite passed **153/153**.
- Provider configuration is present in the current ignored local `.env`; no values were inspected or printed. Two bounded real application Ask requests were accepted (HTTP 202) but completed with deterministic fallback, zero tool calls, in **2.031 seconds** and **2.292 seconds**. The probe now exits 3 when live model provenance is absent; latest exit was 3. No live model result was produced. This proves fallback continuity only. Provider/model/base URL/key correctness and external reachability remain unverified.

## Why the experimental gate is blocked

`fixtures/evaluation/` and `fixtures/held_out/` contain README files only. The repository has no independent fixed-evaluation inputs/labels and no held-out challenge inputs/labels. The seven existing fixtures and `development_expectations.json` are explicitly development-only. I did not relabel or reuse them as independent ground truth.

Consequently, no honest A/B/C event precision/recall, visit-count error, supported-claim/abstention quality, alert latency, independent retrieval results, held-out comparison, or synthetic-versus-real-video results can be reported. A frame-only A baseline, temporal B baseline and tool-augmented C comparison were not run on fixed independent inputs. Live-provider C is also blocked: the request returned deterministic fallback. No test-double C result was substituted for a live result.

The acceptance manifest remains **61 PASS / 41 NOT RUN**. G07 (live injection), G08 (full model-selected alert explanation), BV18 (complete call/deadline boundary), M01 and M03 remain NOT RUN, along with the other 36 unrun cases. The complete Python suite passing does not upgrade these acceptance cases because their expected end-to-end behavior was not executed. No mutation suite was run as a separate isolated experiment in this phase.

## Actual measurements and scope

| Measurement | Result | Scope |
|---|---:|---|
| Scenario Lab midnight replay | 9.27 s wall time | Edge browser + local API/Vite, 181 simulated inputs; not a 10k workload. |
| Live-provider probe requests | 2.031 s and 2.292 s end-to-end, both fallback with zero tools | Includes application/job overhead; not provider latency and not live inference. Latest probe exit code 3. |
| Agent test-double runner | 54.08 ms p50 / 65.39 ms p95 | Historical Phase 3, 30 scripted runs, validated output; no real model. |
| Deterministic fallback | 9.09 ms p50 / 13.36 ms p95 | Historical Phase 3, 30 runs, zero provider/tool calls. |
| Scoped `get_alert` retrieval | 8.61 ms p50 / 12.26 ms p95 | Historical Phase 3, 30 local samples. |
| Simulation ingestion | 10 frames: 77.58–86.91 fps; 181 frames: 52.22–67.91 fps; synthetic 1,000 frames: 43.18 fps | Historical Phase 3 benchmark; Windows 11, Python 3.12.1, 12 logical processors, fresh SQLite WAL/FULL databases. Not independent perception accuracy. |

Raw historical benchmark: `docs/evidence/phase3-benchmark.json`. The Phase 5 gate did not produce current A/B/C or 10,000-frame measurements. Hardware for the Phase 4/5 browser run was the local Windows workstation; browser version is recorded above. CPU/RSS for the 9.27-second smoke was not sampled.

## Packaging and external blockers

The frontend production bundle builds locally and the documented local Python/FastAPI startup path is available. SQLite remains a local persistent file. There is no authorized host/account, public health check, HTTPS deployment, fresh external-browser smoke, public abuse/rate-limit audit, or backup/restore test in this phase. No image/container deployment was created. No remote push or external provisioning occurred.

The provider probe requires a valid server-side `SENTINEL_AGENT_PROVIDER`, `SENTINEL_AGENT_MODEL_ID`, `SENTINEL_AGENT_BASE_URL`, and `SENTINEL_AGENT_API_KEY` configuration. The current `.env` supplies nonempty settings, but the app falls back; check provider endpoint/model/tool-call and JSON-output compatibility plus credential validity without placing a key in chat, frontend variables, logs, or Git. This exact failure cannot be narrowed further from the bounded, redacted probe evidence.

## Phase 5 decision

Phase 5 is **partially verified and blocked**, not complete. Local regressions, build and browser workflow are healthy; mandatory independent evaluation, live provider execution and outstanding acceptance cases are not verified. Do not claim an A/B/C winner or readiness. Phase 6 was not started. No remote changes or deployment occurred.

Exact machine-readable results: `docs/evidence/phase5-verification.json`. Git/build details are in the final handoff and local Git status.

## Recovery verification addendum (20 December 2026)

The provider adapter was corrected after the earlier blocked probe. The exact integration defect found in bounded diagnostics was that Groq GPT-OSS rejected a request combining tool definitions with `response_format: json_object` (HTTP 400). The runner now performs sequential tool selection without JSON mode and asks for the constrained final JSON in a separate tool-free request; assistant tool history includes the required function names. Grounding validation remains enabled.

One later direct request completed as a genuine live-model Ask: HTTP 202 enqueue, origin `llm`, one successful `get_object_history` tool execution, three model requests including final JSON, and 3.208 seconds end-to-end. This is a single bounded question path, not full workflow acceptance.

A persisted six-job workflow then exercised automatic committed-alert investigation, a supported Ask, contextual follow-up, unsupported query, one-sentence summary and instruction-like input. All six requests hit provider rate limiting after bounded retries; the jobs persisted deterministic fallback, and zero of six were live-model results. The direct probe succeeding shortly before this workflow does not change the rate-limit failure or prove the other behaviors with a model. G07 and G08 remain NOT RUN.

The complete Python regression was rerun after the provider changes: **159 passed, 0 failed** in **66.46 seconds**, then a run with JUnit output also passed **159/159** in **53.27 seconds**. After adding bounded Retry-After handling and the runner-level delay assertion, the final full suite passed **160/160** in **93.04 seconds**. The final full run has one Starlette/httpx deprecation warning; its JUnit file is `docs/evidence/phase5-pytest.xml`. Frontend tests passed **2/2**, TypeScript typecheck passed, Vite production build passed (18 modules), and Edge 159 local HTTP/browser smoke passed in **9.87 seconds** with zero page errors. Browser flow used deterministic fallback. The browser result is in `docs/evidence/phase4-browser-smoke.json`.

Phase 5 still fails its required experimental gate: fixed and held-out inputs/labels and A/B/C raw results are absent; M01 and M03 have not been run in isolation; BV18 and live G07/G08 are incomplete. The acceptance total remains **61 PASS / 41 NOT RUN**. The report therefore remains **PARTIALLY VERIFIED / BLOCKED**, not complete. Phase 6 local readiness was prepared separately; public deployment is blocked by absent host authorization and missing public session authentication/authorization.

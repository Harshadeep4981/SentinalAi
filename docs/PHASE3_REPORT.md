# Phase 3 execution report

**Execution date:** 20 December 2026 (IST)
**Build reference:** `phase3-local-20261220`
**Scope:** locally completed Phase 3 only. No Phase 4, public hosting, remote push, paid resource, or live provider request.

## Outcome

The existing Phase 3 work was completed and locally verified. The implementation supports automatic investigations for committed deterministic alerts, one durable bounded investigation worker, typed session-scoped read-only tools, evidence-validated structured claims, persistent results and execution traces, contextual Ask, deterministic summaries/fallback, and integrated Monitor/Incident/Memory UI. Deterministic alerts continue independently when the provider is unconfigured or fails.

**Readiness: PARTIALLY READY.** The local implementation and fallback path passed regression and real browser checks. Live-provider behavior and public deployment are still blocked. Do not describe the app as having executed a live AI model. G07 (live prompt-injection response), G08 (complete model-selected alert explanation) and full BV18 six-call/deadline boundary remain NOT RUN; the acceptance manifest includes the partial evidence.

## Implementation and corrective work

- Preserved the existing FastAPI/SQLite and React/TypeScript/Vite structure and the existing Phase 3 worker, tools, provider, validators, persistence and workspace.
- Completed and hardened provider streaming with a total request deadline, bounded response bytes, typed auth/rate/server/network/schema errors, server-only credentials and HTTPS-or-loopback URL validation.
- Avoided an unnecessary deterministic-summary DB query when a configured provider can serve a job; deterministic fallback queries are computed only when needed.
- Added persistence-time validation as an independent guard against unsupported classes/policy facts/evidence, even if a runner check is bypassed.
- Added explicit invalid tool-argument rejection, improved tool-argument trace display, and evidence-frame inspection in Ask.
- Added property-local “today” summary behavior based on the latest committed source frame. The fallback is a single evidence-backed sentence with explicit date basis and timezone.
- Added a scripted test-double path for a model-selected history tool and grounded last-seen answer. This verifies orchestration and validation, not a real model's reasoning quality.
- Corrected `.env.example` to match current defaults and documented optional provider settings. The existing Phase 3 AGENTS phase restriction was already updated in the authorized working baseline; all permanent architecture and quality rules were retained.

## Provider availability

Checked configuration presence without reading any credential value. No root `.env` exists and none of the four required settings is present:

```text
SENTINEL_AGENT_PROVIDER=openai_compatible
SENTINEL_AGENT_MODEL_ID=<tool-capable model identifier>
SENTINEL_AGENT_BASE_URL=<OpenAI-compatible HTTPS base URL; loopback HTTP only for local provider>
SENTINEL_AGENT_API_KEY=<provider credential>
```

The provider must support tool calls and JSON-object output. Supply the key only in the backend environment or ignored root `.env`; never in a `VITE_` variable. Because configuration is absent, no provider call was attempted. Test doubles and deterministic fallback are labelled separately from live inference in tests and benchmark evidence.

## Verification results

| Check | Result | Evidence / scope |
|---|---|---|
| `python -m pip check` | PASS | No broken requirements. |
| `python -m compileall -q backend scripts tests` | PASS | Python compilation. |
| Full Python suite with JUnit output | **150 passed, 0 failed, 0 skipped** in 52.33 s | `docs/evidence/phase3-pytest.xml`; one Starlette/httpx TestClient deprecation warning. |
| Focused agent/provider tests | 18 passed before the added grounded-history case; that case then passed individually | Final full suite includes all 19 Phase 3 agent/provider tests. |
| Frontend tests | **2 passed, 0 failed** | `npm.cmd run test`. |
| TypeScript | PASS | `npm.cmd run typecheck`. |
| Production frontend build | PASS | `npm.cmd run build`; generated `frontend/dist` remains ignored. |
| Real local HTTP and Edge browser | PASS | Edge `159.0.4402.72`; `docs/evidence/phase3-browser-smoke.json`. 181 frames and observations, 1 event, 1 alert, 181 evidence links, refresh/restart recovery, Ask/follow-up/summary/frame navigation, 0 page errors. |
| Performance benchmark | PASS | `docs/evidence/phase3-benchmark.json`; Windows 11, Python 3.12.1, 12 logical processors, simulation, fresh SQLite WAL/FULL databases. |
| Live provider | **NOT RUN / BLOCKED** | No provider/model/URL/key configuration. |
| Public URL deployment smoke | **BLOCKED** | User confirmed no hosting account/environment; work is local-only. |

### Measured performance

| Workload | Measured result |
|---|---|
| 10 simulated frames, 3 runs | 77.58–86.91 frames/s; per-frame transaction p50/p95 recorded per run in JSON. |
| 181-frame midnight replay, 3 runs | 52.22–67.91 frames/s; 181 frames, 181 observations, 1 visit and 1 alert per run. |
| Synthetic 1,000 frames / 5 tracks | 43.18 frames/s; 1,000 frames, 5 visits, 5 alerts; zero duplicate alert keys and zero foreign-key violations. |
| Tool retrieval (`get_alert`), 30 local samples | p50 8.61 ms / p95 12.26 ms. |
| Tool-using runner with scripted provider, 30 samples | p50 54.08 ms / p95 65.39 ms to a validated result. No live inference or token usage. |
| Deterministic fallback, 30 samples | p50 9.09 ms / p95 13.36 ms; zero provider requests and tool calls. |

The agent benchmark measures runner-to-validated-result time and excludes durable result persistence and any live-provider latency. Ingestion and alert measurements use simulation, not decoded video. `tracemalloc` reports Python allocation peak, not whole-process RSS. Raw samples and database sizes are in the benchmark JSON.

## Acceptance status

The 102-case manifest currently has **61 PASS and 41 NOT RUN** across the project phases. Phase 3 added these complete PASS cases:

- **E05** typed tool selection for a supported natural-language query.
- **F01–F04** provider-unavailable fallback, bounded timeout/rate-limit retry and malformed-output fallback.
- **G01–G06** date-scoped summary, visit count, linked last-seen answer, contextual no-exit follow-up, unknown-object abstention and unsupported-query clarification.
- **K04, K09** deterministic alert continuity under provider outage and stale summary after evidence revision.
- **M04, M06** persistence-guard rejection of a forged claim and provider-outage recovery while alert/evidence remain intact.

**Still NOT RUN:** G07 was only partially checked through the untrusted-text prompt contract/allowlisted tools; model behavior on injected frame text needs a live provider. G08's deterministic policy/evidence UI was observed, but a complete model-selected alert explanation was not exercised. BV18 rejected the seventh tool call, but exact six-call success and 29.999/30.0-second wall-deadline edges were not fully executed. Other unrun acceptance cases and independent/held-out evaluation remain as marked in `evaluation/acceptance_manifest.json` and rendered `docs/ACCEPTANCE_TESTS.md`.

## Limitations and external blockers

- No provider credentials/model were available, so live inference, token use, provider latency, live prompt-injection behavior and answer quality are unverified.
- No authorized host/account exists. Local loopback verification is not a public deployment.
- Simulation uses authored observations and text extraction; no real-video detector/tracker, crossing inference, biometric identification, or physical drone control is present.
- No independent evaluation/held-out dataset, 10,000-frame run, multi-user load test, or full model-based ablation was performed.
- One Starlette/httpx deprecation warning remains; it did not fail tests.
- 41 manifest scenarios remain NOT RUN. Partial evidence does not upgrade a case to PASS.

## Git and handoff

This Phase 3 work was uncommitted at handoff start. No remote push or provisioning was performed. Final commit and working-tree status are reported in the execution handoff; private specifications, `.env`, local databases, virtual environments, caches, `node_modules` and generated frontend output must remain untracked/ignored. Phase 4 has not started and requires new approval.

## Corrective live-provider addendum (20 December 2026)

The earlier report's provider-unavailable finding describes the Phase 3 baseline and remains historically accurate for that run. In the later Phase 5 recovery, configuration fields were confirmed present without reading or printing their values. Groq diagnostics isolated an incompatibility: tool definitions combined with JSON-object response mode were rejected. The provider flow now separates sequential tool-selection calls from the final tool-free JSON request.

A genuine bounded Ask subsequently completed with `origin=llm`, one successful `get_object_history` tool execution, three model requests, and 3.208 seconds end-to-end. A separate persisted workflow covering automatic alert investigation, Ask/follow-up, summary, unsupported query and instruction-like input was then rate-limited across all six jobs; those results were deterministic fallback. Thus live connectivity and one grounded tool path were observed, but complete Phase 3 live workflow, prompt-injection and alert-explanation acceptance remain unverified. No model text or credential value was recorded. See `docs/PHASE5_REPORT.md` and `docs/evidence/phase5-verification.json` for current evidence.

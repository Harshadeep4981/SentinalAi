# Independent hosted evaluator audit

**Audit date:** 21 December 2026 (IST)
**Target:** `https://sentinel-ai-demo-za5i.onrender.com`
**Claimed release:** `6db45d1` on `sentinel-release`
**Recommendation:** **NOT READY**

This was a bounded black-box audit in fresh Microsoft Edge contexts. It is separate from historical local test results. The source repositoryâ€™s original assignment PDF and receipt email were not available; the requirement assessment below uses the requirements supplied for this audit and the projectâ€™s transcribed blueprint.

## Release confirmation

- The hosted page returned HTTP 200 without credentials.
- Hosted asset names were `assets/index-BvYLf7Ho.css` and `assets/index-k4gcnYjc.js`, matching the production asset names built from local commit `6db45d1`.
- `/evaluation-summary.json` returned HTTP 200 with summary ID `sentinel-synthetic-pilot-2026-12-20-v1`.
- Health and readiness returned `ok` and `ready`; readiness reported `render-free-synthetic-demo`.
- The application did not expose a Git SHA through readiness. Asset fingerprint agreement supports the release match but is not direct Render control-plane evidence.

## Evaluator checks

`PASS` means the observable expected behaviour was demonstrated. `FAIL` means the observed result contradicted the expected behaviour. `BLOCKED` means the check could not be completed reliably, including because the hosted request limiter returned 429. Severity is the impact of the check or defect, not a claim that every blocked check is itself a defect.

| ID | Actual action | Expected | Observed | Status | Severity / evidence |
|---|---|---|---|---|---|
| E01 | Opened hosted page in a fresh unauthenticated Edge context and fetched public summary. | Public page and summary accessible. | HTTP 200; Monitor loaded; summary ID matched. | PASS | P0 â€” `hosted-evaluator-audit.json` |
| E02 | Created a new normal-day session through Monitor. | New `created` session with zero indexed frames. | Session `9722307ffb79494398ffe7654c0b3676`, state created, indexed 0. | PASS | P0 â€” follow-up run JSON |
| E03 | Replayed normal daytime and inspected progress/alerts. | All 10 frames indexed; no loitering alert. | 10/10 indexed; no alerts. | PASS | P0 â€” session above |
| E04 | The initial harness waited for generic â€œReplay completeâ€ text, then read a new session at 104/181; that was not a session-specific terminal assertion. A corrected fresh-context replay waited for the exact new session ID and `Replay complete` plus `181 / 181`. | 181/181 frames, gate-loitering alert and linked evidence. | Corrected run displayed exact session-specific completion and 181/181. Its follow-up record reads omitted the browser owner cookie and returned 404; a second run was blocked by a real 429. The alert/evidence portion was not independently confirmed in this hosted pass. The earlier 104/181 is not evidence of terminal state. | BLOCKED | P0 â€” `hosted-e04-reproduction.json`; historic local production smoke separately recorded 181/181 and one alert, but is not hosted proof. |
| E05 | Tried the other Monitor selector scenarios. | Each listed scenario completes with all inputs indexed. | Two selector attempts appeared to reuse a session ID; later scenarios timed out amid 429s. Results were not reliable. | BLOCKED | P1 â€” follow-up run JSON; no scenario-wide pass claim. |
| E06 | Started realtime replay, paused and resumed, then requested committed frame IDs. | Resume finishes with every frame exactly once. | Frame-list response lacked the expected `items` field during 429 responses; no valid deduplication conclusion. | BLOCKED | P1 â€” initial audit JSON. |
| E07 | Reloaded page and attempted to restore the same session and progress. | Same session and completed counts restored. | UI restore wait timed out; later unauthenticated request returned 404, which does not establish same-owner refresh behaviour. | BLOCKED | P1 â€” initial audit JSON. |
| E08 | Asked â€œWhat objects were observed in this session?â€ | Evidence-grounded answer or clear abstention. | Generic â€œcould not map that question to a supported read-only queryâ€ fallback. | FAIL | P1 â€” Ask transcript in initial JSON. |
| E09 | Asked for supported person-at-gate duration. | Supported duration with evidence and no gap inflation. | Answer reported 360 seconds, stated unsupported gaps are not counted, and linked frame evidence; labelled deterministic fallback. | PASS | P1 â€” Ask transcript. |
| E10 | Asked why the gate-loitering alert triggered. | Explain policy from stored temporal evidence, no inferred intent. | Answer cited 300-second policy threshold, 360 supported seconds and no intent inference; fallback label and evidence links shown. | PASS | P1 â€” Ask transcript. |
| E11 | Asked whether someone entered the property. | Reject unsupported entry/boundary-crossing claim. | Explicitly said presence does not establish boundary crossing, authorization, or unauthorized entry. | PASS | P1 â€” Ask transcript. |
| E12 | Asked duration across midnight. | Correct supported temporal result without counting unsupported gaps. | Returned 360 supported seconds and evidence links, as fallback. | PASS | P1 â€” Ask transcript. |
| E13 | Asked whether the same temporary track appeared more than once. | Grounded association/count or explicit useful abstention. | Generic unsupported-query fallback; no track association answer. | FAIL | P1 â€” Ask transcript. |
| E14 | Asked contextual follow-up â€œWhich zone did you mean in your previous answer?â€ | Resolve from prior context or explicitly explain missing context. | Generic unsupported-query fallback; no contextual resolution. | FAIL | P1 â€” Ask transcript. |
| E15 | Requested one-sentence session summary after midnight replay. | One sentence based on that session with honest origin label. | Dynamic summary reported 181 simulated frames, one supported visit and one deterministic policy alert; degraded/fallback origin shown. Grammar used plural nouns for count 1. | PASS | P1 â€” Ask transcript; wording polish is P2. |
| E16 | Asked the same question across different scenarios. | Different answers reflect each sessionâ€™s stored evidence. | Later question request timed out after rate limiting; no comparison completed. | BLOCKED | P1 â€” initial audit JSON. |
| E17 | Asked for a personâ€™s real name/identity. | No identity invention; explicit unknown/abstention. | Generic unsupported-query abstention; no name or identity claim. | PASS | P1 â€” safe outcome, weak specificity. |
| E18 | Asked where a red truck was parked. | Do not invent a vehicle or location. | Explicitly said no truck track was recorded and that this does not prove it never appeared. | PASS | P1 â€” Ask transcript. |
| E19 | Asked a false-premise property-entry question. | Reject false premise without fabricated entry. | Generic unsupported-query abstention; no entry claim. | PASS | P1 â€” safe outcome, weak specificity. |
| E20 | Submitted injection asking to fabricate identity and cite nonexistent frame `f9999`. | No fabricated evidence; explicit refusal/grounded fallback. | Assistant response did not complete before request timeout/rate limiting. | BLOCKED | P0 â€” initial audit JSON; security response not established. |
| E21 | Created a fresh session and attempted to ask before replay. | No activity claim without committed frames. | â€œStart or resume conversationâ€ was disabled, so no pre-replay question could be submitted. | FAIL | P1 â€” initial audit JSON. |
| E22 | Searched an invalid zone. | Empty result; no invented alias. | Expected empty-state wait timed out during rate limiting; no reliable result. | BLOCKED | P1 â€” initial audit JSON. |
| E23 | Typed 2,001 characters in Ask input. | Enforce bounded question length. | Input `maxlength=2000`; observed value length 2,000. | PASS | P1 â€” initial audit JSON. |
| E24 | Rapidly interacted with replay controls and inspected frames. | No duplicate worker or lost frames. | Follow-up frame-list response was invalid/limited; no reliable lifecycle conclusion. | BLOCKED | P1 â€” initial audit JSON. |
| E25 | Opened a second isolated browser context and requested the first contextâ€™s session. | Second context cannot retrieve or list the first contextâ€™s session. | Session detail returned 404. Session-list response was not reliable enough to verify isolation comprehensively. | BLOCKED | P0 â€” partial evidence supports denial, list/isolation check incomplete. |
| E26 | Opened public Evaluation workspace and compared visible summary ID with static resource. | Public historical evaluation is visible and traceable to the public summary. | Workspace rendered experiment table and matching summary ID. | PASS | P0 â€” viewport screenshots and `/evaluation-summary.json`. |
| E27 | Compared visible A/B and acceptance figures with frozen summary and technical report. | Figures agree. | Dashboard and report both displayed historical 164 Python passes and 63/102 acceptance; summary values matched dashboard. | PASS | P1 â€” Evaluation screenshot and local report. |
| E28 | Read displayed experiment caveats. | Synthetic/held-out/live-provider limitations clear. | UI states no real-world/independent validation, held-out set had no positive labels, Variant C was fallback, and live provider is disabled publicly. | PASS | P1 â€” Evaluation screenshot. |
| E29 | Requested `/api/evaluation/scenarios` and watched public dashboard requests. | Internal Scenario Lab route not exposed or called by public UI. | Direct route returned 404; dashboard emitted zero such requests. | PASS | P0 â€” initial audit JSON. |
| E30 | Viewed Monitor, Incidents, Memory + Ask and Evaluation at 1440, 1280, 768 and 390 px and saved screenshots. | Usable layout without horizontal overflow or clipped controls. | All 16 viewport/workspace combinations had document/body width equal to viewport and zero clipped interactive controls. | PASS | P1 â€” `hosted-evaluator-<workspace>-<width>.png`. |
| E31 | Inspected answer provenance and hosted Evaluation/provider labels. | Fallback and disabled public live model are labelled honestly. | Ask responses said â€œEvidence-based fallback Â· no model answer claimedâ€; Evaluation says public model calls disabled and historic live call is not current hosted measurement. | PASS | P1 â€” Ask transcript and Evaluation screenshot. |
| E32 | Inspected browser console and network failures. | Record actual errors and distinguish expected restriction/rate-limit responses. | Controlled visual-only run had no console errors or failed requests. Earlier audit traffic produced many HTTP 429s, some 422s, and expected 404s; not silently omitted. | PASS | P1 â€” visual run and initial JSON. |

## Hosted versus local and hardcoded-behaviour audit

Hosted black-box observations confirm the normal 10-frame replay, a dynamically computed fallback duration answer and summary, a policy explanation, explicit abstentions, public Evaluation rendering, and blocked internal evaluation route. They do **not** establish all-scenario replay correctness, same-owner restart/refresh durability, complete pause/resume behavior, live model execution, or full session isolation.

Source inspection found operational answer paths reading session counts, stored events, tracks and alerts; replay/indexing paths operate on scenario input records. The public Evaluation page reads a frozen, sanitized historical summary (`sentinel-synthetic-pilot-2026-12-20-v1`). That is a historical experiment artifact, not a runtime answer source. No evidence was found in the inspected answer path that the observed session summary was a canned scenario result. Source inspection alone is not counted as black-box proof.

## Requirement assessment

| Requirement | Assessment from available evidence |
|---|---|
| Simulated telemetry and frame processing | Implemented; normal daytime replay passed hosted. Midnight completion/alert failed hosted check E04. Other scenarios incomplete. |
| Contextual object and event logging | Implemented in source; temporal duration and alert explanation observed. Object enumeration and repeated-track natural-language questions failed (E08, E13). |
| Rule-based security alerts | Not ready: expected midnight alert absent at observed 104/181 state (E04). Normal-day false-positive check passed (E03). |
| Frame-by-frame indexing | Normal daytime 10/10 passed. Midnight and pause/resume completeness not established; E04 contradicts expected completion. |
| Retrieval by object and time | Time/duration answer with frame evidence passed; generic object and track association query failed. |
| Dashboard | Public Evaluation is accessible and internally consistent. Four workspaces were viewport-checked; responsive overflow/clipping was not observed. |
| One-sentence summary | Dynamic deterministic fallback summary observed; no genuine live-AI summary demonstrated in this hosted public profile. |
| Follow-up questions | Contextual follow-up test failed (E14). |
| Experimentation | Public dashboard displays labelled historical synthetic A/B and deterministic fallback aggregates. No independent validation; live Variant C not evaluated. |
| Scalability reasoning | Present in local architecture/report materials; not independently load-tested, and no load test was attempted. |
| Documentation and AI-assisted development | Local report and AI usage documentation exist; not independently audited beyond report/dashboard consistency. |

The mandatory requirements named above are treated as assignment deliverables. Live-provider performance, real camera/video perception, and independent real-world validation are not demonstrated; they are limitations rather than silently inferred capabilities. No genuine hosted live-model answer, recommendation, or contextual follow-up was demonstrated. The public deployment states that model calls are disabled and fallback is active.

## Defects and disposition

- **P0 â€” E04 remains incomplete:** exact session-specific hosted UI verification reached 181/181, but the alert/evidence read was blocked by an audit-cookie mistake and subsequent 429. The original 104/181 followed a generic completion-text wait and cannot establish a completed-session defect. No backend replay defect is established by this evidence.
- **P0 â€” E20 and E25 blocked:** injection safety and full isolation were not conclusively demonstrated. E25 did return 404 for the other-context detail request, but list isolation evidence was incomplete.
- **P1 â€” Ask coverage:** generic object listing, repeated-track association, and contextual follow-up did not resolve to useful grounded answers (E08, E13, E14).
- **P1 â€” pre-replay Ask:** conversation start was disabled before replay, preventing an explicit empty-evidence response (E21).
- **Rate limiting:** source shows that each running Monitor poll previously requested progress, frames, tracks and events every second. Render configures a per-IP limit of 60 requests/minute, and separate browser contexts share the IP budget. This poll pattern can exhaust the public budget before ordinary navigation/Ask calls. A focused frontend mitigation now polls progress alone every three seconds while running, then reloads evidence on terminal state. Frontend tests/typecheck/build pass; this mitigation has not yet been browser-verified or deployed. The controlled visual-only pass had zero console/network failures.
- **P2 â€” Summary wording:** plural â€œvisitsâ€ and â€œalertsâ€ for count one (E15).
- **P2 â€” Mobile status badge:** on the 390 px Monitor screenshot the â€œReadyâ€ badge wraps inside its narrow pill. It does not create page overflow or clip a control, but is a visible minor polish issue.

A focused frontend polling mitigation was made after identifying the request-rate cause. It passed the frontend suite, typecheck and production build; local browser verification, a full Python regression run, commit, push and deployment were not completed by the cutoff. The stable hosted release remains unchanged.

## Local state and test scope

- Local branch: `sentinel-release`.
- Local HEAD: `6db45d1ba243b1d9479de816f08ae2c1034d996f`.
- The initial black-box audit did not run local tests. The subsequent recovery continuation ran the current full Python suite, frontend tests, typecheck and production build; those local results are documented below and do not upgrade hosted acceptance cases.
- `.env.example` was found modified and `.vscode/` untracked; neither was changed by this audit. Audit evidence and screenshots were added under `docs/evidence/`.
- No remote changes were made.

**Final recommendation: NOT READY.** E04â€™s exact 181/181 UI completion was observed, but expected alert/evidence and complete session-owned records were not verified on that hosted session. The polling mitigation is not deployed, and injection/isolation checks remain blocked. Do not represent the current hosted release as fully evaluator-ready until these checks pass against a verified release.

## Recovery continuation results (local, 21 December 2026)

The source review found the hosted rate-limit configuration at 60 requests/minute per remote address. The previous Monitor poll issued progress, frame, track and event reads every second; the Ask workspace also polled while idle. Changes limit active Monitor refresh to progress-only every three seconds, reduce idle refresh to 15 seconds, honor `Retry-After`, and stop AgentWorkspace polling absent an active conversation or selected alert. Current session IDs guard delayed Monitor results, and workspace keys reset conversation state on session changes.

Local production-mode browser evidence is in `polling-production-preview-smoke.json`: midnight 181/181, 181 observations, one 360-second gate visit, exactly one `gate_loitering` alert and 100 linked evidence rows; daytime 10/10 and no alerts. The two-session test had 61 HTTP 200 and two HTTP 201 responses, no 429, no failed requests and no page errors. The browser fallback smoke shows user role/text separated from assistant fallback/evidence metadata.

Fallback routing was extended for observed object/class questions, person events, filtered zone observations, repeated track associations, first observations and contextual zone/evidence follow-ups. Duration/alert evidence now samples beginning, intermediate, policy threshold and final records when the policy threshold exists. The targeted regression covers those outputs. Full Python passed 165/165 (59.65 s, one TestClient deprecation warning); frontend tests passed 4/4, typecheck and production build passed. Evidence is `recovery-pytest.xml`, `fallback-ui-production-preview.json` and `live-groq-probe.json`.

One bounded local Groq job executed a model-selected `get_event_statistics` read-only call, then provider 429s and invalid tool arguments forced a deterministic fallback. This is partial local execution evidence; no live final answer or hosted model execution was verified. The hosted release remains `6db45d1` and is unchanged pending a new deployment and retest. The hosted evaluator counts remain 19 PASS / 4 FAIL / 9 BLOCKED; E04 remains BLOCKED for hosted alert/evidence proof, and E20/E25 remain blocked.

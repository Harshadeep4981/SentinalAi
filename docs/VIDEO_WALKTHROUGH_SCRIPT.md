# Sentinel AI — 6-minute walkthrough script

**Target length:** about 6 minutes. Keep roughly 5 minutes in the product and 1 minute on architecture/engineering. Use only a local supervised session. Do not claim public deployment, real-video perception, or consistently available live-model behavior.

## Before recording

From the repository root, start the backend in terminal 1:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:create_app --factory --host 127.0.0.1 --port 8000 --workers 1
```

Start the frontend in terminal 2:

```powershell
npm.cmd --prefix frontend run dev
```

Open `http://127.0.0.1:5173`, confirm the health indicator, and make sure the provider state shown by the app is accurate. Leave any existing `.env` untouched. If the provider reports rate limiting, keep fallback visible and do not retry repeatedly. The prior successful live tool evidence is a separate captured run in `docs/evidence/phase5-live-ask-trace.json`.

## Script

### 0:00–0:20 — What this prototype does

**Show:** Monitor landing page.

**Say:** “Sentinel AI turns simulated drone observations and telemetry into persistent event history and deterministic policy alerts. It is a local prototype: observations here are authored simulation data, not computer vision from a real camera.”

### 0:20–1:35 — Monitor and replay

**Show:** Monitor session controls, scenario selector, replay progress and actual counts.

**Do:** Select the midnight gate development scenario and start replay. Point to progress and indexed frame/observation counts as they change. Let the replay complete.

**Say:** “Each valid source frame is indexed. Event time is separate from ingestion time, and replay uses virtual timestamps. The dashboard counts come from this replay response and stored records; they are not fixture labels.”

### 1:35–2:30 — Deterministic alert and temporal history

**Show:** Incident Center and event/visit timeline.

**Do:** Open the policy alert, then the linked event and evidence list. Point out object class, zone, supported duration, policy and uncertainty fields.

**Say:** “The monitored-gate rule is deterministic and runs independently of the model. The alert reflects supported observations across the configured gap limit. A gap does not prove an exit, and the app does not infer intent or physical identity.”

### 2:30–3:10 — Inspect frame evidence

**Show:** Alert evidence navigation into a selected frame.

**Do:** Open a linked frame and show its source timestamp and observation details; return to the incident.

**Say:** “This is the underlying stored evidence. The event and alert link back to frame records so the reviewer can inspect what supports the result.”

### 3:10–4:00 — Ask Sentinel and graceful degradation

**Show:** Memory + Ask. Ask: “Where was the person last seen? Cite the supporting observation.” Then ask: “Was an exit observed afterward?”

**Say:** “The agent has read-only, session-scoped tools and validates claims against committed evidence. The provider may be rate-limited, so this screen can return a clearly labelled deterministic fallback. I’ll describe the origin shown by the app instead of presenting fallback as model reasoning.”

If the UI shows an actual tool trace, open it and describe only the recorded tool, status and evidence. Otherwise say: “A separate earlier live run captured one successful `get_object_history` call in 3.208 seconds; the saved sanitized metadata is in the report evidence. The current run is fallback.” Do not imply the separate trace came from this recording.

### 4:00–4:45 — Scenario Lab

**Show:** Evaluation / Scenario Lab.

**Do:** Open one of the seven development scenarios, show the actual run state and expected contract comparison separately, then show one explicitly unsupported scenario/capability.

**Say:** “These seven cases are development contracts, not an independent evaluation set. A tiny frozen synthetic pilot is shown separately: fixed A scored 0.25 precision/0.50 recall, temporal B scored 1.0/1.0 on four cases, and C used fallback with zero model calls. The two-case held-out split had no positive alerts, so its precision/recall are undefined. This is not independent validation or a live-model comparison.”

### 4:45–5:20 — Reliability and current test evidence

**Show:** Status panel or report summary, then point to the fallback state if visible.

**Say:** “The latest regression totals are in the release evidence. The production-mode Edge check served this built Monitor directly from FastAPI, verified the API, health and database readiness, hid the evaluation route, and confirmed a second browser could not access the first browser’s session. That is local evidence; there is no verified public URL yet. Render free storage is temporary and model calls are disabled.”

### 5:20–6:00 — Architecture and engineering decisions

**Show:** Architecture section in `docs/FINAL_TECHNICAL_REPORT.md` or a simple source view.

**Say:** “The implementation is a FastAPI modular monolith, SQLite/WAL persistence, a React/TypeScript interface, and bounded replay and investigation workers. Deterministic policies stay separate from the optional model. The public demonstration uses synthetic scenarios, browser-owner cookies and conservative request limits; its in-memory ownership and free-plan database state do not survive a restart.”

## Recording checks

- Keep the UI state and provider origin visible when discussing any answer.
- Never show `.env`, credentials, database contents outside the intended evidence UI, private blueprint files, or raw provider payloads.
- Do not call the run a public deployment, independent evaluation, real-video perception, or fully verified Phase 5 release.
- If a screen differs from the expected flow, narrate the observed state and preserve the failure rather than staging or fabricating a result.
- If the Render service has not been activated and checked at its assigned URL, call it deployment preparation only. Do not read a placeholder URL as a real deployment.
- The user must record their own voice; this document is a script and contains no voice recording.

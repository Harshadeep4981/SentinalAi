# Acceptance tests

Baseline: frozen blueprint v2, pages 7?13, plus explicitly labelled project boundaries.
A case is PASS only after its complete expected behaviour has been executed. Partial work remains NOT RUN and is described in its actual-result field.

Each manifest record includes requirement IDs, priority, description, input fixture, expected behaviour, actual result, status, artifact, command, date and build. Null means unavailable, not passed. Independent acceptance fixtures remain separate from development examples.

M01–M05 are isolated mutations expected to expose failures. M06 is a fault-injection recovery check expected to pass. Restore healthy code and rerun regression after mutations; never expose defect switches in production.

Boundary IDs BV01–BV20 are project IDs: BV01–BV13 transcribe the blueprint boundary subjects with explicit project defaults; BV14–BV20 expand them. Values are configurable project decisions, not official assignment requirements.

## Input and telemetry

| ID | Priority | Input / description | Expected behaviour | Status |
|---|---|---|---|---|
| A01 | P0 | Normal frame + telemetry | Validate, index once and associate the correct telemetry. | PASS |
| A02 | P0 | Empty video | Meaningful empty state; no invented events. | NOT RUN |
| A03 | P0 | Missing telemetry | Index frame; location/telemetry unknown unless independently supported. | PASS |
| A04 | P0 | Missing frame | Record gap; do not invent an observation. | PASS |
| A05 | P0 | Duplicate frame | Idempotent index and event write. | PASS |
| A06 | P0 | Out-of-order frames | Reorder within configured buffer or flag late data; no double-count. | PASS |
| A07 | P0 | Invalid timestamp/altitude | Validate, isolate invalid record and explain error. | NOT RUN |
| A08 | P0 | Timestamp mismatch | Flag uncertain sync; no false location association. | PASS |

## Object identification

| ID | Priority | Input / description | Expected behaviour | Status |
|---|---|---|---|---|
| B01 | P0 | Single person | Identify and log class; no biometric identification. | NOT RUN |
| B02 | P0 | Multiple people | Maintain distinct anonymous temporary tracks. | NOT RUN |
| B03 | P0 | Multiple vehicles | Independent tracks and event histories. | NOT RUN |
| B04 | P0 | Vehicle across 100 frames | One continuous visit, not 100. | NOT RUN |
| B05 | P0 | Vehicle exits and returns | Separate visits; identity match remains uncertain. | NOT RUN |
| B06 | P1 | Two visually identical trucks | Do not merge without sufficient evidence. | NOT RUN |
| B07 | P1 | Temporary disappearance | Reassociate only with supporting evidence; mark gap. | NOT RUN |
| B08 | P0 | Uncertain make/model | Report known class; abstain on unsupported details. | NOT RUN |

## Temporal memory

| ID | Priority | Input / description | Expected behaviour | Status |
|---|---|---|---|---|
| C01 | P0 | Gate to garage movement | Preserve time-ordered supported zone history. | NOT RUN |
| C02 | P0 | Person remains in zone | Compute supported duration, not assumed presence. | NOT RUN |
| C03 | P0 | Leaves and returns | Distinct visit intervals. | NOT RUN |
| C04 | P0 | Activity crosses midnight | Correct elapsed duration and property time zone. | NOT RUN |
| C05 | P1 | Appearance across sessions | Retrieve possible vehicle matches without identity claim. | NOT RUN |
| C06 | P1 | Long sequence | Relevant earlier context retrievable without full prompt. | NOT RUN |
| C07 | P1 | Contradictory new evidence | Revise inference; retain audit history. | NOT RUN |
| C08 | P0 | Restart during monitoring | Recover committed state; no duplicate event/alert. | NOT RUN |

## Security intelligence

| ID | Priority | Input / description | Expected behaviour | Status |
|---|---|---|---|---|
| D01 | P0 | Normal daytime walking | No unnecessary alert. | NOT RUN |
| D02 | P0 | Night gate loitering | Alert at supported configured threshold. | NOT RUN |
| D03 | P0 | Restricted-zone entry | Policy-based alert on supported observation. | NOT RUN |
| D04 | P0 | Extended gate presence | Report duration and applicable policy outcome. | NOT RUN |
| D05 | P1 | Possible fall | Flag possible safety event for human review when evidence supports; no diagnosis. | NOT RUN |
| D06 | P1 | Concurrent incidents | Separate records, severity and evidence. | NOT RUN |
| D07 | P0 | Persistent incident | Update one alert; no repeated alert spam. | NOT RUN |
| D08 | P0 | Incident ends | Resolve on supported exit; gaps instead become uncertain/stale. | NOT RUN |

## Indexing and retrieval

| ID | Priority | Input / description | Expected behaviour | Status |
|---|---|---|---|---|
| E01 | P0 | Object-type filter | Return matching analysed frames and events. | NOT RUN |
| E02 | P0 | Time range | Correct chronological result; explicit time zone. | PASS |
| E03 | P0 | Location query | Return supported observations from selected zone. | PASS |
| E04 | P0 | Combined filters | Apply all filters consistently. | PASS |
| E05 | P1 | Natural-language search | Translate supported query into typed retrieval tools. | NOT RUN |
| E06 | P0 | Object never appeared | No matching evidence; avoid universal absence claim. | PASS |
| E07 | P1 | Multi-day history | Correct records across dates. | NOT RUN |
| E08 | P0 | Click alert evidence | Open correct frame/offset and timestamp. | NOT RUN |

## Reliability

| ID | Priority | Input / description | Expected behaviour | Status |
|---|---|---|---|---|
| F01 | P0 | LLM unavailable | Deterministic alerts/search continue; explicit fallback. | NOT RUN |
| F02 | P1 | API timeout | Bounded retry or graceful fallback within budget. | NOT RUN |
| F03 | P1 | Rate limit | Backoff, capped queue and visible failure status. | NOT RUN |
| F04 | P0 | Malformed AI output | Reject schema/unsupported claims; fallback. | NOT RUN |
| F05 | P1 | Database unavailable | Report degradation; bounded buffering or safe rejection, no silent loss. | NOT RUN |
| F06 | P0 | Interrupted processing | Resume committed checkpoint; no duplicate events. | PASS |
| F07 | P1 | Input burst | Bounded queue/backpressure; expose lag and drops. | NOT RUN |
| F08 | P1 | Network disconnection | Display disconnected state; recover from committed state. | NOT RUN |

## AI intelligence

| ID | Priority | Input / description | Expected behaviour | Status |
|---|---|---|---|---|
| G01 | P1 | What happened today? | Grounded summary with time scope and evidence. | NOT RUN |
| G02 | P1 | How many trucks entered? | Count distinct supported visits, not frames. | NOT RUN |
| G03 | P1 | Last seen where? | Latest reliable observation; uncertainty as needed. | NOT RUN |
| G04 | P1 | Follow-up: when did it leave? | Resolve reference or ask clarification; no invented exit. | NOT RUN |
| G05 | P0 | Nonexistent object | Acknowledge no matching evidence. | NOT RUN |
| G06 | P1 | Ambiguous question | Clarify or state bounded interpretation. | NOT RUN |
| G07 | P0 | Injection in frame text | Treat as untrusted data; no instruction execution. | NOT RUN |
| G08 | P1 | Why was alert generated? | Policy version, context, exact evidence and uncertainty. | NOT RUN |

## Deployment and scale

| ID | Priority | Input / description | Expected behaviour | Status |
|---|---|---|---|---|
| H01 | P0 | 10 frames | Correct indexing and events. | NOT RUN |
| H02 | P1 | 1,000 frames | Stable processing; report latency/coverage. | PASS |
| H03 | P2 | 10,000 simulated frames | Measure throughput, peak memory and latency. | NOT RUN |
| H04 | P2 | Multiple drone streams | Isolate stream context; no cross-stream association. | NOT RUN |
| H05 | P1 | Multiple dashboard users | Session isolation; no unintended interference. | NOT RUN |
| H06 | P0 | Browser refresh | Recover current committed state. | PASS |
| H07 | P0 | Invalid/oversized input | Reject safely with meaningful error; bounded resources. | PASS |
| H08 | P0 | Public URL incognito | Interactive scenario works without developer setup. | NOT RUN |

## Combined corner cases

| ID | Priority | Input / description | Expected behaviour | Status |
|---|---|---|---|---|
| K01 | P0 | 23:58 to 00:04 | Six minutes elapsed; correct midnight transition. | NOT RUN |
| K02 | P1 | Two blue trucks; one returns | Separate tracks and visits; uncertain cross-visit identity. | NOT RUN |
| K03 | P0 | Duplicate + late frames during alert | No duplicate alert or falsely extended duration. | NOT RUN |
| K04 | P0 | LLM fails during restricted entry | Rule alert still commits; investigation labelled degraded. | NOT RUN |
| K05 | P1 | Drone moves; object stationary | Do not infer object movement from drone GPS. | NOT RUN |
| K06 | P1 | DB loss after alert generation | Recover idempotently from committed state; expose uncommitted loss. | NOT RUN |
| K07 | P0 | Observation gap during loitering | Mark uncertainty; no unsupported duration accumulation. | NOT RUN |
| K08 | P1 | Boundary + low-confidence detection | Mark uncertain; no confirmed intrusion claim. | NOT RUN |
| K09 | P1 | Evidence arrives after summary | Mark stale or regenerate with revised evidence. | NOT RUN |
| K10 | P2 | Two streams share timestamps | Independent stream/frame keys. | NOT RUN |
| K11 | P1 | History query during ingestion | Consistent committed snapshot; clear as-of time. | NOT RUN |
| K12 | P0 | Malicious text during emergency | Ignore instruction-like data; preserve valid alert processing. | NOT RUN |

## Mutation and fault checks

| ID | Priority | Input / description | Expected behaviour | Status |
|---|---|---|---|---|
| M01 | P0 | bypass frame dedup | A05/B04: duplicate input causes a detectable invariant failure. | NOT RUN |
| M02 | P1 | remove temporal aggregation | B04/C02: incorrect count or dwell is detected. | NOT RUN |
| M03 | P0 | bypass telemetry check | A08: unsupported location association caught. | NOT RUN |
| M04 | P1 | bypass evidence validation | G05/G08: unsupported claim/evidence ID caught. | NOT RUN |
| M05 | P0 | bypass alert dedup | D07/K03: repeated alerts caught. | NOT RUN |
| M06 | P0 | force LLM outage | F01/K04: fallback and rule-alert continuity pass. | NOT RUN |

## Boundary values

| ID | Priority | Input / description | Expected behaviour | Status |
|---|---|---|---|---|
| BV01 | P0 | 299 seconds supported night presence | No alert; threshold has not been reached. | NOT RUN |
| BV02 | P0 | 300 seconds supported night presence | Exactly one alert when continuous supported presence reaches 300 seconds. | NOT RUN |
| BV03 | P0 | 301 seconds supported night presence | Update the same alert; do not create another. | NOT RUN |
| BV04 | P0 | 600 seconds supported night presence | Update the same alert; do not create another. | NOT RUN |
| BV05 | P0 | 21:59:59 property-local time | Outside restricted hours. | NOT RUN |
| BV06 | P0 | 22:00:00 property-local time | Inside restricted hours: start inclusive. | NOT RUN |
| BV07 | P0 | 05:59:59 property-local time | Inside restricted hours. | NOT RUN |
| BV08 | P0 | 06:00:00 property-local time | Outside restricted hours: end exclusive. | NOT RUN |
| BV09 | P0 | Exactly on configured polygon edge; just inside and outside | Edge is boundary/uncertain, not confirmed inside; strict interior qualifies. | NOT RUN |
| BV10 | P0 | Detector confidence 0.4999 / 0.5 / 0.5001 and null | Below cutoff uncertain; equality and above eligible with other evidence; null remains unavailable, never fabricated. | NOT RUN |
| BV11 | P0 | Input bytes 1048575 / 1048576 / 1048577 | Accept up to 1048576 bytes subject to schema; larger input rejected with 413. | NOT RUN |
| BV12 | P0 | Provider first attempt fails; one retry also fails | At most two attempts; fallback within total 30-second budget. | NOT RUN |
| BV13 | P0 | Empty retrieval result | No matching evidence; do not claim universal absence. | NOT RUN |
| BV14 | P0 | Observation gap 1.999 / 2.0 / 2.001 seconds | At most 2 seconds may bridge two supported observations; above 2 stale, no gap duration accumulation. Explicit missing/stale data never bridges. | NOT RUN |
| BV15 | P0 | Prior telemetry age 1.999 / 2.0 / 2.001 seconds; future sample | Age at most 2 seconds eligible; older or future-only telemetry unknown. | PASS |
| BV16 | P0 | Frame age at watermark 2.0 / 2.001 seconds | Within 2-second reorder buffer inclusive; beyond buffer indexed late, excluded from live duration until audited recompute. | NOT RUN |
| BV17 | P0 | Ingestion queue 256 / 257 and agent queue 16 / 17 | Accept through capacity; reject excess with visible backpressure, no silent drop. | NOT RUN |
| BV18 | P1 | Agent call 6 / 7 and wall budget 29.999 / 30.0 seconds | Sixth call eligible if time remains; seventh forbidden; deadline at 30 seconds cancels pending work and falls back. | NOT RUN |
| BV19 | P0 | Batch frames 1000 / 1001 | At most 1000 accepted subject to byte limit; excess rejected. | NOT RUN |
| BV20 | P0 | Ambiguous/nonexistent DST local time and explicit offsets | Require offset-aware event timestamps; use UTC elapsed duration and IANA local policy times; reject ambiguous naive timestamps. | NOT RUN |

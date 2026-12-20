# Fixed synthetic evaluation inputs ? frozen pilot

`inputs-fixed.json` is a compact, synthetic four-scenario pilot. Its separate expected outcomes are in `evaluation/labels/fixed-v1.json`. Input and label hashes were frozen before execution in `docs/evidence/phase5-evaluation-freeze.json`; raw A/B/C-fallback results are in `docs/evidence/phase5-synthetic-evaluation.json`. This is not independent external validation and does not cover the complete acceptance suite. Do not silently alter frozen fixtures; version and freeze any future changes separately.

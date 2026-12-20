# Held-out synthetic challenge pilot

`inputs-held-out.json` is a separate two-scenario synthetic challenge fixture. It and its labels in `evaluation/labels/held-out-v1.json` were hash-frozen before evaluation and consumed once. It is no longer unseen after that execution. Raw outcomes are in `docs/evidence/phase5-synthetic-evaluation.json`. Precision and recall are undefined because this split contains no positive alert labels. This small pilot is not independent validation or a substitute for full blueprint coverage.

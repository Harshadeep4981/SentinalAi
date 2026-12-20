# Evaluation labels boundary

Labels are evaluator-only ground truth and are stored outside `backend/app` and outside runtime inputs. Production processing must not import or read this directory. Frozen hashes and execution results are recorded in `docs/evidence/phase5-evaluation-freeze.json` and `docs/evidence/phase5-synthetic-evaluation.json`. The synthetic held-out pilot was consumed once; do not describe it as unseen after that run.

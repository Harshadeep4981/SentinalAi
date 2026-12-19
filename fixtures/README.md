# Dataset boundaries

`development/` contains seven authored, deterministic simulation inputs for future development. They are not measured detector outputs. No randomness is used (seed not applicable). Reproduce with `.\.venv\Scripts\python.exe scripts/generate_development_fixtures.py` from the root. These files contain only source input, never expected engine outputs.

Expected development results are separately authored in `evaluation/development_expectations.json`; application code must never import/read them. Matching a fixture's schema is not proof that its event/alert expectations pass.

`evaluation/` is reserved for fixed independent labelled scenarios. `held_out/` is reserved for challenge inputs not used during tuning. Neither dataset is complete. Split by full scenario/clip, never adjacent frames; freeze version, input hashes, independent labels, policy and time-match tolerance before evaluation. Public demo fixtures are development data. Never tune on held-out labels. Real clip rights and manual annotations are unverified; no video data was invented or downloaded.

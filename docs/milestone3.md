# Milestone 3 — Root Cause, Duplicate Detection and Remediation

## Objective
Extend the Milestone 2 triage and log-analysis pipeline with historical retrieval, root-cause hypotheses, duplicate detection and remediation recommendations.

## Implementation
- Reuses the Milestone 2 `triage_agent` and `log_analysis_agent`.
- Reuses the Milestone 1 `Retrieval` class, embedding model and ChromaDB collection.
- Root Cause Agent searches historical records and returns retrieved evidence, recorded resolutions and a cautious primary hypothesis derived from recognizable error patterns.
- Duplicate Detection compares the current report with historical KB records and earlier submissions. It uses normalized embeddings and configurable thresholds:
  - `BUG_DUPLICATE_THRESHOLD`, default `0.86`
  - `BUG_RELATED_THRESHOLD`, default `0.70`
- Remediation Agent returns rule-based debugging recommendations, historical resolutions where available, and suggested validation steps.
- The orchestrator combines results under schema version `3.0` and records partial failures without silently presenting failed agents as successful.

## Output and interpretation
Root-cause output distinguishes heuristic inference from retrieved historical evidence. Duplicate classifications are `likely_duplicate`, `related` or `new_or_unmatched` according to the configured similarity thresholds. A high similarity is only a candidate match and does not establish that two reports are identical.

Remediation recommendations are suggestions. Historical resolutions must be checked against the current code and environment, and proposed changes must be validated with regression tests.

## Limitations
The agents are deterministic baselines, not LLM-based reasoning. Root-cause hypotheses are not verified causal findings. Duplicate thresholds are configurable but have not been calibrated against a large labeled benchmark. The quality of historical evidence is limited by the records actually indexed. The current dataset manifest identifies the included demo dataset as synthetic and records zero downloaded rows for Mozilla, Apache and Eclipse.

## Validation
The repository's automated suite currently reports 20 passing tests across the project. This is evidence that the tested software behavior passes those tests; it is not a benchmark accuracy result.

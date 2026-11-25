# Milestone 2 — Bug Triage, Log Analysis & Orchestration

## Scope and status

This version implements explainable **deterministic baseline agents**, not LLM-powered inference. All predictions are heuristic and require human review. In particular, confidence is a rule-based score, **not a calibrated probability**. Classifications can be wrong and failure points are hypotheses.

## Flow

Bug submission (`POST /api/bugs`) → SQLite submission saved → `orchestrate` invokes independent Triage and Log Analysis agents → result persisted in SQLite table `bug_analyses` → returned to UI and API. Both agent outputs share a versioned object for downstream root-cause, duplicate and remediation agents. Reanalysis is available through `POST /api/bugs/{id}/analyze`; retrieve prior analysis through `GET /api/bugs/{id}/analysis`.

## Triage schema

`{severity: Critical|High|Medium|Low, priority: P0|P1|P2|P3, component: string, confidence: float(0..1), reasoning: string, method: "rule-based-v1"}`.

High severity is triggered by crashes, exceptions, timeouts and failed logins. Critical is reserved for explicit data loss/corruption, security breaches or production-wide outages. Minor cosmetic defects are Low. Unclassified impact defaults to Medium; urgency may independently escalate priority. Component is inferred from keywords or returned as Unknown.

## Log Analysis schema

`{exception_type, error_message, failure_point: {file, class, method, line}, code_path: [frames], format, confidence, method, notes}`. The parser recognizes common Python, Java, JavaScript/Node, .NET and basic HTTP/error-log patterns. It does not infer real source-code ownership or causal certainty. Python tracebacks select the last frame as the likely failure point, while Java/JS/.NET generally select the first frame. It does not yet support advanced multi-exception chains, async frame collapsing, fully reliable multiline vendor-specific logs, or code-path control-flow reconstruction.

## Test and validation

Run from project root:

```powershell
python -m pip install pytest
python -m pytest -q
python -m scripts.validate_m2
```

The `tests/m2_validation.csv` file is a small curated regression set, **not** evidence of generalization. The validation script reports accuracy per label when ground truth is present and prints mismatches. For an actual Milestone 2 accuracy claim, manually label a diverse, held-out selection of real Mozilla, Apache and Eclipse reports; many public issue records lack verified severity, component or stack-trace ground truth. Record dataset size, class balance, source, labeling rules and confusion matrices before reporting percentages.

## Milestone 3 integration

Downstream agents should consume the versioned combined analysis and optionally historical RAG context. Avoid assuming that a high-confidence heuristic means a verified root cause. Future milestones can replace the baseline models without changing API output fields.

# Milestone 4 — Analytics and Controlled Knowledge-Base Growth

## Objective
Add defect analytics and a controlled workflow for incorporating resolved, confirmed defects into the existing historical knowledge base.

## Analytics
The analytics implementation joins saved submissions with their persisted analysis records and supports optional filters for severity, component, start date and end date. It produces distributions for:
- Total submissions
- Severity and priority
- Affected components
- Exception types
- Duplicate classifications
- Root-cause hypotheses
- Daily submission dates

The results depend on the analyses stored for submitted bugs. Missing values may be grouped as `Unknown`. The daily date distribution is based on the stored submission timestamps.

## Knowledge-base candidate workflow
1. A candidate is submitted with title, description, component, error, root cause and resolution.
2. Validation rejects missing required values.
3. The `confirmed_fix` field must be true.
4. A content fingerprint is used to reject duplicate candidate records.
5. A valid candidate is saved with `pending` status.
6. An explicit approval operation retrieves the candidate and checks its status and confirmed-fix flag.
7. The approved record is transformed into the existing retrieval record format.
8. The existing `Retrieval.index()` method indexes it using the same Sentence Transformer model and ChromaDB collection.

The workflow does not create a second embedding model or vector collection. Approval is intended to be a human-controlled action.

## API routes
- `GET /api/analytics`
- `GET /api/knowledge-base/candidates`
- `POST /api/knowledge-base/candidates`
- `POST /api/knowledge-base/candidates/{candidate_id}/approve`

## Validation and limitations
The project test suite reports 20 passing tests. These tests should be described as software tests, not proof of diagnostic accuracy. The workflow should be further evaluated with duplicate-candidate tests, indexing-failure recovery tests, approval idempotency tests and retrieval checks against approved records.

The analytics currently reports distributions from saved agent outputs; it should not be described as a sophisticated clustering or predictive-trend model. Time-series interpretation is limited to available submission timestamps. Knowledge-base content quality depends on human confirmation and the correctness of submitted resolution details.

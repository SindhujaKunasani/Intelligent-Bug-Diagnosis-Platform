# Intelligent Bug Diagnosis Platform with Fix Recommendation Assistance
## Technical Research, Architecture and Design

## 1. Project overview
The platform accepts software bug reports, stack traces and error logs; stores submissions; retrieves semantically similar historical defects; and runs a sequence of explainable diagnosis agents. It also provides submission analytics and a controlled workflow for adding resolved, confirmed defects to the existing knowledge base.

The current implementation is a local research prototype. It uses deterministic rules and semantic retrieval rather than an LLM. Agent outputs are suggestions and hypotheses that require developer review.

## 2. Defect-analysis workflow
The implemented workflow is:

1. Submit a bug report and optional stack trace, error log or supported text file.
2. Validate and store the report in SQLite.
3. Run triage to estimate severity, priority and affected component.
4. Parse available logs and stack traces for exception details and likely failure location.
5. Retrieve semantically similar historical defects from ChromaDB.
6. Produce a cautious root-cause hypothesis using error patterns and retrieved evidence.
7. Compare the report with historical defects and earlier application submissions.
8. Recommend debugging actions and surface recorded historical resolutions.
9. Display the combined analysis in the web interface and expose it through the API.
10. Aggregate submissions for analytics; optionally submit a resolved defect for approval and indexing.

Historical similarity is supporting evidence, not proof that two defects have the same cause or fix.

## 3. Retrieval-Augmented Generation (RAG) design
The project implements the retrieval part of a RAG-style architecture. It does not currently call a generative LLM.

### Ingestion
- Normalize source records into common fields.
- Clean text and split title, description, stack trace, comments and resolution into overlapping character chunks.
- Encode chunks using `sentence-transformers/all-MiniLM-L6-v2` by default.
- Store vectors, documents and metadata in the persistent ChromaDB collection `historical_defects_v1`.
- Use stable IDs scoped by source, bug ID, section and chunk index.

### Query
- Build a query from the submitted report and agent-derived details.
- Encode the query with the same embedding model used during indexing.
- Search the cosine-distance collection.
- Convert distance to a similarity ranking indicator using `1 - cosine_distance`.
- Deduplicate returned chunks by source and bug ID.

The displayed similarity is not a calibrated probability. Retrieval results and historical resolutions must be reviewed before use.

## 4. Embeddings and chunking
The default model is `sentence-transformers/all-MiniLM-L6-v2`. Embeddings are normalized before indexing and querying. Character-based chunking uses a default maximum of 900 characters and 120-character overlap. This is a practical prototype approach; token-aware and stack-frame-aware chunking are possible future improvements.

## 5. Agent design

| Agent | Main inputs | Main outputs | Method |
|---|---|---|---|
| Triage | Title, description, stack trace, error logs | Severity, priority, component, confidence, reasoning | Deterministic keyword/rule baseline |
| Log Analysis | Stack trace, error logs, description | Exception type, message, failure point, code path, format | Regex-based parser |
| Root Cause | Bug text, triage, log analysis, retrieval results | Primary hypothesis, alternative evidence-based hypotheses, retrieved evidence | Error-pattern heuristics plus semantic retrieval |
| Duplicate Detection | Submitted report, historical KB, earlier submissions | Similar matches, similarity, classification | Embedding similarity and configurable thresholds |
| Remediation | Error details, triage, root-cause evidence | Suggested debugging actions, historical resolutions, validation steps | Rule-based recommendations |

All agent results are advisory. Confidence values are heuristic indicators and are not calibrated probabilities.

## 6. Orchestration
The orchestration layer executes triage and log analysis, then uses the existing retriever for root-cause evidence and duplicate comparisons. Remediation uses the available error details and retrieved historical resolutions. Agent failures are represented as partial failures so that one failing agent does not necessarily discard all other outputs.

The combined analysis uses a versioned JSON structure (`schema_version` 3.0 in the M3 orchestration implementation).

## 7. Data model

### SQLite: submissions
The core submission table contains:
- `id`: integer primary key
- `title`: report title
- `description`: report description
- `stack_trace`: stack trace text
- `error_logs`: error log text
- `filename`: optional uploaded filename
- `created_at`: UTC timestamp

### SQLite: bug_analyses
Stores the serialized analysis result keyed by `bug_id`, with an analysis timestamp.

### SQLite: kb_candidates
Stores proposed knowledge-base records, including title, description, component, error, root cause, resolution, confirmed-fix flag, status, fingerprint, creation time and approval time. Candidates remain pending until approved.

### ChromaDB
Persistent collection: `historical_defects_v1`.

Metadata includes source, bug ID, section, title, status, resolution and URL. Chunk IDs use `source:bug_id:section:index`.

## 8. Controlled knowledge-base growth
A candidate must include title, description, component, error, root cause and resolution, and `confirmed_fix` must be true. A fingerprint prevents duplicate candidate content. New candidates are stored as pending. An explicit approval operation sends the record through the existing retriever's indexing method, reusing the existing embedding model and Chroma collection.

This workflow is intended to reduce incomplete or unverified knowledge entering the retrieval corpus. Approval should be performed only after a human has confirmed the fix.

## 9. Analytics
The analytics API aggregates saved submissions and analysis records. Current distributions include severity, priority, component, exception type, duplicate classification, root-cause hypothesis and daily submission dates. Filters include severity, component, start date and end date. The data available in the database determines which categories can be populated; missing analysis fields may appear as `Unknown`.

## 10. API overview
The implemented API routes include:
- `GET /` — web interface
- `GET /api/health` — service health/status
- `POST /api/bugs` — submit a bug report
- `GET /api/bugs/{bug_id}` — retrieve a submission
- `POST /api/search` — semantic historical-defect search
- `GET /api/bugs/{bug_id}/analysis` — retrieve saved analysis
- `POST /api/bugs/{bug_id}/analyze` — re-run analysis
- `GET /api/analytics` — analytics with optional filters
- `GET /api/knowledge-base/candidates` — list KB candidates
- `POST /api/knowledge-base/candidates` — create a pending candidate
- `POST /api/knowledge-base/candidates/{candidate_id}/approve` — approve and index a candidate

Interactive API documentation is available at `/docs` while the local FastAPI server is running.

## 11. Technology stack
- Python
- FastAPI and Uvicorn
- SQLite
- ChromaDB
- Sentence Transformers (`all-MiniLM-L6-v2`)
- HTML, CSS and JavaScript
- Pandas / CSV ingestion utilities
- Pytest
- Git and GitHub

## 12. Security, limitations and responsible use
This is a local research prototype, not a production diagnostic service. It does not provide production authentication, authorization, rate limiting or a secure multi-user deployment model. Bug reports can contain credentials, personal information or proprietary code; redact sensitive data before submission or indexing. Do not execute uploaded content.

The current public dataset manifest records that Mozilla, Apache and Eclipse public datasets have not been downloaded into the starter archive. The included demo CSV is synthetic. Therefore, results must not be presented as validation on real public-project datasets.

The agents use deterministic heuristics, regular expressions and retrieval similarity. They do not understand full program semantics, inspect source repositories, prove causality or apply code fixes automatically. Similarity scores are ranking signals, not probabilities. Historical resolutions are references, not guaranteed solutions.

## 13. Evaluation plan
Evaluate with a manually reviewed, held-out collection of diverse reports. Measure severity/component classification quality where ground truth exists, log parsing success by format, Recall@K and MRR@K for retrieval, duplicate precision/recall, search latency, analysis latency, and knowledge-base indexing integrity. Record dataset source, license, extraction date, row count, labeling rules and class balance. The current automated test suite reports 20 passing tests; this is software test evidence, not a claim of model accuracy or generalization.

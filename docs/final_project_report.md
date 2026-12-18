# Final Project Report
# Intelligent Bug Diagnosis Platform with Fix Recommendation Assistance

## Abstract
Software defect diagnosis often requires developers to inspect bug descriptions, stack traces, logs and previously reported issues. This project presents a local research prototype that organizes these activities into a web-based workflow. Users can submit bug reports and log information, retrieve semantically similar historical defects, and receive explainable baseline analysis from multiple agents. The platform includes triage, log analysis, root-cause hypothesis generation, duplicate detection, remediation suggestions, defect analytics and a controlled process for adding resolved defects to the knowledge base.

The implementation combines FastAPI, SQLite, ChromaDB and Sentence Transformers. Its agents use deterministic rules, regular expressions and semantic retrieval; it does not currently use a generative LLM or automatically modify source code. The current automated test suite reports 20 passing tests. The included demo defect data is synthetic, and public Mozilla, Apache and Eclipse datasets have not been downloaded into the project archive. Accordingly, the prototype demonstrates an integrated workflow rather than validated diagnostic accuracy on large real-world datasets.

## 1. Introduction
Software defects can arise in application logic, databases, authentication, APIs, user interfaces, storage and network dependencies. Diagnosing them involves reading reports, interpreting error messages, locating relevant stack frames, comparing earlier incidents and testing possible fixes. This project aims to consolidate these tasks in one interface and provide traceable evidence to support developer decisions.

## 2. Problem statement
Manual defect triage and diagnosis can be time-consuming and inconsistent. Historical issue records may be difficult to search using exact keywords, while raw logs can be lengthy and difficult to interpret. Developers need a workflow that organizes report intake, extracts useful log evidence, retrieves related defects and presents cautious remediation guidance.

## 3. Objectives
- Accept bug descriptions and supported log/stack-trace input.
- Store submissions and analysis results.
- Classify severity, priority and likely component.
- Extract exception information and likely failure locations.
- Retrieve semantically similar historical defects.
- Generate root-cause hypotheses and identify possible duplicates.
- Suggest remediation and validation actions.
- Provide analytics over saved submissions.
- Support human-approved growth of the historical knowledge base.

## 4. Scope
The delivered application is a local research prototype. It provides a browser interface and FastAPI endpoints backed by SQLite and ChromaDB. It does not provide production-grade identity management, distributed deployment, automatic code repair or LLM-generated diagnoses.

## 5. System architecture
The system is organized into:
1. Presentation layer: HTML, CSS and JavaScript interface.
2. API layer: FastAPI endpoints for submissions, search, analysis, analytics and knowledge-base management.
3. Agent layer: triage, log analysis, root cause, duplicate detection and remediation.
4. Persistence layer: SQLite submission, analysis and candidate records.
5. Retrieval layer: Sentence Transformer embeddings and a persistent ChromaDB collection.
6. Knowledge-base growth layer: candidate validation, pending status, approval and indexing.

Refer to `system_architecture.png` for the existing architecture illustration. Update that diagram separately if it still labels implemented agents as future work.

## 6. Technology stack
- Language: Python
- API framework/server: FastAPI, Uvicorn
- Relational storage: SQLite
- Vector store: ChromaDB
- Embedding model: `sentence-transformers/all-MiniLM-L6-v2`
- Frontend: HTML, CSS, JavaScript
- Testing: Pytest
- Version control: Git and GitHub

## 7. Methodology and implementation

### 7.1 Bug submission
The API accepts bug report fields and supported uploaded text/log content, validates input and stores the report in SQLite. The application returns an identifier used for later retrieval and analysis.

### 7.2 Historical retrieval
Historical records are normalized and split into overlapping character chunks. The embedding model converts chunks into vectors, which are stored with metadata in the `historical_defects_v1` ChromaDB collection. Queries use the same model and cosine similarity. Search results are deduplicated by source and bug ID.

### 7.3 Triage Agent
The Triage Agent uses keyword and impact rules to estimate severity, priority and component. It returns reasoning and a heuristic confidence score. This score is not a calibrated probability.

### 7.4 Log Analysis Agent
The Log Analysis Agent uses regular expressions to recognize common Python, Java, JavaScript and .NET stack-frame patterns, along with exception and HTTP error patterns. It extracts observable evidence and reports unknown locations when frames cannot be parsed.

### 7.5 Root Cause Agent
The Root Cause Agent searches the historical knowledge base and generates cautious hypotheses from recognized exception types and error messages. It returns retrieved records separately from inferred hypotheses so users can distinguish evidence from inference.

### 7.6 Duplicate Detection Agent
The Duplicate Detection Agent compares the current report with historical records and earlier submissions using embeddings. Configurable similarity thresholds categorize candidates as likely duplicates, related reports or new/unmatched reports. Similarity does not prove identity.

### 7.7 Remediation Agent
The Remediation Agent proposes rule-based debugging steps based on available error information and surfaces historical resolutions where present. It also recommends reproduction, regression testing and validation. It does not apply code changes automatically.

### 7.8 Analytics
The analytics API aggregates saved submissions and analysis results into distributions for severity, priority, component, exception, duplicate classification, root-cause hypothesis and daily submissions. Optional filters include severity, component and date range.

### 7.9 Controlled knowledge-base growth
A resolved defect can be submitted as a candidate only when required fields are present and the fix is confirmed. Candidates are stored as pending and require explicit approval. Approval indexes the record through the existing retriever, reusing the current embedding model and vector collection.

## 8. Database design
SQLite stores:
- `submissions`: submitted bug details and timestamps.
- `bug_analyses`: serialized agent output associated with each submission.
- `kb_candidates`: validated candidate content, fingerprint, status and approval timestamps.

ChromaDB stores chunk documents, embeddings and metadata for historical and approved defects.

## 9. API summary
- `POST /api/bugs` — submit a bug.
- `GET /api/bugs/{bug_id}` — retrieve a bug.
- `POST /api/search` — semantic search.
- `GET /api/bugs/{bug_id}/analysis` — retrieve analysis.
- `POST /api/bugs/{bug_id}/analyze` — re-run analysis.
- `GET /api/analytics` — retrieve analytics.
- `GET /api/knowledge-base/candidates` — list candidates.
- `POST /api/knowledge-base/candidates` — submit a candidate.
- `POST /api/knowledge-base/candidates/{candidate_id}/approve` — approve and index a candidate.
- `GET /api/health` — service health/status.

Interactive API documentation is available at `/docs` when the server is running.

## 10. Testing and results
The current repository test run reports **20 passed**. This indicates that the automated tests included in the repository passed in the local development environment. It must not be interpreted as 20 end-to-end production scenarios or a measured model-accuracy score.

Before final academic submission, record reproducible demonstrations for at least five distinct bug reports. For each, capture the submitted report, triage output, parsed log evidence, root-cause hypothesis, duplicate results, remediation suggestions and any retrieved historical evidence. Also demonstrate analytics filtering and the pending-to-approved knowledge-base workflow.

## 11. Dataset status
The repository's dataset manifest states that the included `data/demo_synthetic_defects.csv` is synthetic and used for smoke testing. Public Mozilla, Apache and Eclipse datasets have not been downloaded into the starter archive; their manifest row counts are zero. Do not report public-dataset evaluation unless those datasets are later acquired, documented and imported.

## 12. Limitations
- Rule-based agent outputs may be incorrect and require human review.
- Root-cause output is a hypothesis, not verified causality.
- Similarity scores and confidence values are not calibrated probabilities.
- Retrieval quality depends on the size and quality of the indexed corpus.
- The current included dataset is synthetic and small.
- The system does not execute uploaded content or inspect the application's source repository.
- The system does not automatically generate or apply code patches.
- Production authentication, authorization, rate limiting, monitoring and hardened deployment are outside the current prototype scope.

## 13. Future scope
- Acquire and document licensed public defect datasets.
- Evaluate retrieval and agent outputs against manually labeled held-out reports.
- Add token-aware and stack-frame-aware chunking.
- Calibrate duplicate thresholds using a labeled benchmark.
- Add optional LLM reasoning grounded in retrieved evidence, with citations and uncertainty controls.
- Add secure authentication, role-based approval and production deployment controls.
- Integrate source-code context and automated patch suggestions with sandboxed test execution.

## 14. Conclusion
The project delivers an integrated prototype for bug intake, semantic historical retrieval, explainable baseline analysis, duplicate candidate identification, remediation guidance, analytics and human-approved knowledge-base growth. Its main contribution is combining these capabilities in one traceable workflow while distinguishing heuristic inference from retrieved evidence. Further dataset acquisition, benchmark evaluation and production hardening are required before making claims about general diagnostic accuracy or operational readiness.

## Appendix: Reproducibility
From the repository root with the project virtual environment active:
```powershell
python -m pytest -q
uvicorn app.main:app --reload
```
Open `http://127.0.0.1:8000/docs` for interactive API testing.

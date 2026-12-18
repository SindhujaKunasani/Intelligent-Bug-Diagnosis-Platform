
"""
Milestone 3: Root Cause, Duplicate Detection and Remediation Agents.

Uses the existing Milestone 2 agents and Milestone 1 retrieval system.
No additional model or API key is required.
"""

import os
from .agents import triage_agent, log_analysis_agent
from .core import clean_text, connection


DUPLICATE_THRESHOLD = float(os.getenv("BUG_DUPLICATE_THRESHOLD", "0.86"))
RELATED_THRESHOLD = float(os.getenv("BUG_RELATED_THRESHOLD", "0.70"))


def _bug_text(bug):
    """Build a single searchable representation of a submitted bug."""
    fields = (
        bug.get("title", ""),
        bug.get("description", ""),
        bug.get("stack_trace", ""),
        bug.get("error_logs", ""),
    )
    return "\n".join(clean_text(value) for value in fields if clean_text(value))


def _cause_from_error(log_result):
    """Return a cautious heuristic hypothesis, not a confirmed root cause."""
    error = clean_text(log_result.get("exception_type", "")).lower()
    message = clean_text(log_result.get("error_message", "")).lower()
    combined = f"{error} {message}"

    patterns = [
        (("nullpointerexception", "attributeerror", "noneType"),
         "A null or missing object may be accessed without validation."),
        (("connectionrefused", "connection refused"),
         "A required service or database may be unavailable or unreachable."),
        (("timeout", "timed out"),
         "A dependency or operation may be exceeding its configured timeout."),
        (("integrityerror", "constraint"),
         "A database constraint or data-integrity requirement may be violated."),
        (("modulenotfounderror", "importerror"),
         "A required module or dependency may be missing or incorrectly configured."),
        (("permissionerror", "access denied", "permission denied"),
         "The application may lack permission to access a required resource."),
        (("401", "unauthorized"),
         "Authentication credentials may be missing, invalid or expired."),
        (("403", "forbidden"),
         "The current user or service may lack the required authorization."),
        (("404", "not found"),
         "A requested route or resource may be missing or incorrectly referenced."),
        (("syntaxerror",),
         "A syntax error may prevent the affected code from executing."),
        (("keyerror",),
         "The application may be accessing a missing dictionary key."),
        (("indexerror",),
         "The application may be accessing an invalid list or sequence index."),
    ]

    for terms, hypothesis in patterns:
        if any(term in combined for term in terms):
            return hypothesis

    if error:
        return f"The reported {error} may be related to the failure; inspect the failing code path and its inputs."

    return "The available error information is insufficient to identify a specific technical cause."


def root_cause_agent(bug, triage, log_analysis, retriever):
    """Retrieve historical evidence and generate explainable root-cause hypotheses."""
    query_parts = [
        bug.get("title", ""),
        bug.get("description", ""),
        triage.get("component", ""),
        triage.get("severity", ""),
        log_analysis.get("exception_type", ""),
        log_analysis.get("error_message", ""),
        log_analysis.get("failure_point", ""),
        log_analysis.get("code_path", ""),
    ]
    query = "\n".join(clean_text(x) for x in query_parts if clean_text(x))

    try:
        matches = retriever.search(query, top_k=6) if query else []
    except Exception:
        matches = []

    evidence = []
    for match in matches:
        evidence.append({
            "bug_id": match.get("bug_id"),
            "source": match.get("source"),
            "title": match.get("title"),
            "section": match.get("section"),
            "similarity": match.get("similarity", 0.0),
            "excerpt": match.get("excerpt", ""),
            "historical_resolution": match.get("resolution", ""),
            "url": match.get("url", ""),
        })

    heuristic = _cause_from_error(log_analysis)
    best_similarity = max(
        (item["similarity"] for item in evidence), default=0.0
    )

    hypotheses = [{
        "hypothesis": heuristic,
        "basis": "Agent reasoning based on the submitted error information.",
        "confidence": round(min(0.65, 0.30 + best_similarity * 0.35), 2),
        "evidence_type": "inference",
    }]

    resolved_evidence = [
        item for item in evidence
        if clean_text(item.get("historical_resolution"))
    ]

    for item in resolved_evidence[:3]:
        hypotheses.append({
            "hypothesis": (
                "A potentially related historical defect has a recorded resolution. "
                "Compare its failure conditions with the current report."
            ),
            "basis": (
                f"Historical defect {item['bug_id']} from {item['source']} "
                f"has similarity {item['similarity']}."
            ),
            "confidence": item["similarity"],
            "evidence_type": "retrieved_historical_evidence",
            "historical_bug_id": item["bug_id"],
        })

    enough_evidence = bool(evidence) and best_similarity >= 0.35

    return {
        "status": "evidence_found" if enough_evidence else "insufficient_evidence",
        "primary_hypothesis": heuristic,
        "confidence": hypotheses[0]["confidence"],
        "hypotheses": hypotheses,
        "retrieved_evidence": evidence,
        "agent_reasoning": (
            "The primary hypothesis is inferred from the submitted error. "
            "Historical matches are supporting references, not proof that "
            "the current bug has the same root cause."
        ),
        "insufficient_evidence": not enough_evidence,
    }


def _submitted_bug_matches(bug, retriever, top_k=5):
    """Compare the new report with earlier user submissions using the same embeddings."""
    current_id = bug.get("id")
    current_text = _bug_text(bug)

    if not current_text:
        return []

    try:
        with connection() as db:
            rows = db.execute(
                """
                SELECT id, title, description, stack_trace, error_logs, created_at
                FROM submissions
                WHERE id != ?
                """,
                (current_id if current_id is not None else -1,),
            ).fetchall()

        if not rows:
            return []

        candidates = [dict(row) for row in rows]
        candidate_texts = [
            _bug_text(candidate) for candidate in candidates
        ]

        valid = [
            (candidate, text)
            for candidate, text in zip(candidates, candidate_texts)
            if text
        ]

        if not valid:
            return []

        query_vector = retriever.embed([current_text])[0]
        candidate_vectors = retriever.embed([item[1] for item in valid])

        scored = []
        for (candidate, _), vector in zip(valid, candidate_vectors):
            # Embeddings are normalized by the existing Retrieval.embed method.
            similarity = sum(a * b for a, b in zip(query_vector, vector))
            similarity = max(0.0, min(1.0, float(similarity)))

            scored.append({
                "bug_id": candidate["id"],
                "title": candidate["title"],
                "description": candidate["description"][:400],
                "similarity": round(similarity, 4),
                "source": "submitted_bug",
                "created_at": candidate["created_at"],
            })

        return sorted(
            scored, key=lambda item: item["similarity"], reverse=True
        )[:top_k]

    except Exception:
        return []


def duplicate_detection_agent(bug, retriever):
    """Find duplicate and related bugs in historical and submitted reports."""
    query = _bug_text(bug)

    try:
        historical = retriever.search(query, top_k=5) if query else []
    except Exception:
        historical = []

    submitted = _submitted_bug_matches(bug, retriever)

    matches = []

    for item in historical:
        matches.append({
            "bug_id": item.get("bug_id"),
            "title": item.get("title"),
            "source": item.get("source"),
            "similarity": item.get("similarity", 0.0),
            "section": item.get("section"),
            "resolution": item.get("resolution", ""),
            "url": item.get("url", ""),
            "match_reason": (
                "Semantic similarity to a historical defect indexed in the knowledge base."
            ),
        })

    for item in submitted:
        matches.append({
            **item,
            "match_reason": (
                "Semantic similarity to an earlier bug submitted through this application."
            ),
        })

    matches.sort(
        key=lambda item: item.get("similarity", 0.0), reverse=True
    )

    # Avoid returning repeated records for the same source and bug ID.
    unique = []
    seen = set()
    for item in matches:
        key = (item.get("source"), str(item.get("bug_id")))
        if key not in seen:
            seen.add(key)
            unique.append(item)

    top_matches = unique[:5]
    best = top_matches[0]["similarity"] if top_matches else 0.0

    if best >= DUPLICATE_THRESHOLD:
        classification = "likely_duplicate"
    elif best >= RELATED_THRESHOLD:
        classification = "related"
    else:
        classification = "new_or_unmatched"

    return {
        "classification": classification,
        "best_similarity": round(best, 4),
        "duplicate_threshold": DUPLICATE_THRESHOLD,
        "related_threshold": RELATED_THRESHOLD,
        "matches": top_matches,
        "reasoning": (
            "Classification uses configurable cosine-similarity thresholds. "
            "A high similarity indicates a candidate match, not guaranteed identity. "
            "Review the titles, descriptions and resolutions before merging reports."
        ),
    }


def remediation_agent(bug, root_cause, duplicates, triage, log_analysis):
    """Recommend cautious actions and surface recorded historical resolutions."""
    historical_fixes = []

    for item in root_cause.get("retrieved_evidence", []):
        resolution = clean_text(item.get("historical_resolution", ""))
        if resolution:
            historical_fixes.append({
                "bug_id": item.get("bug_id"),
                "source": item.get("source"),
                "resolution": resolution,
                "similarity": item.get("similarity"),
                "url": item.get("url", ""),
                "evidence_type": "historical_recorded_resolution",
            })

    exception = clean_text(log_analysis.get("exception_type", "")).lower()
    message = clean_text(log_analysis.get("error_message", "")).lower()
    combined = f"{exception} {message}"

    recommendations = []

    if any(term in combined for term in ("timeout", "timed out")):
        recommendations.extend([
            "Measure the duration of the failing operation and identify the slow dependency.",
            "Review timeout configuration and add bounded retries only where operations are safe to retry.",
        ])
    elif any(term in combined for term in ("connectionrefused", "connection refused")):
        recommendations.extend([
            "Verify that the dependent service or database is running and reachable.",
            "Check connection settings, service discovery and network configuration.",
        ])
    elif any(term in combined for term in ("nullpointerexception", "attributeerror", "nonetype")):
        recommendations.extend([
            "Validate inputs and object state before accessing object attributes.",
            "Add appropriate handling for missing or null values at the failing code path.",
        ])
    elif any(term in combined for term in ("401", "unauthorized", "403", "forbidden")):
        recommendations.extend([
            "Verify authentication credentials, token expiry and authorization rules.",
            "Check role and permission configuration for the affected endpoint or resource.",
        ])
    elif any(term in combined for term in ("modulenotfounderror", "importerror")):
        recommendations.extend([
            "Verify dependency installation and the active Python environment.",
            "Check package names, import paths and dependency version compatibility.",
        ])
    elif any(term in combined for term in ("integrityerror", "constraint")):
        recommendations.extend([
            "Validate incoming data before database writes.",
            "Review the violated database constraint and the transaction's input values.",
        ])
    else:
        recommendations.extend([
            "Inspect the reported failure point and reproduce the issue with the same inputs.",
            "Add focused logging and a regression test for the failing scenario.",
        ])

    if triage.get("component") and triage["component"] != "Unknown":
        recommendations.append(
            f"Review the affected {triage['component']} component and its dependencies."
        )

    return {
        "status": "recommendations_available",
        "recommendations": recommendations,
        "historical_fixes": historical_fixes[:5],
        "confidence": (
            "moderate" if historical_fixes else "low"
        ),
        "confidence_note": (
            "Historical resolutions are references, not verified fixes for this submission. "
            "General recommendations are proposed actions and must be tested."
        ),
        "validation_steps": [
            "Reproduce the original failure before applying a change.",
            "Add or update a regression test.",
            "Run the relevant unit and integration tests.",
            "Verify that the original error no longer occurs.",
        ],
    }


def orchestrate(bug, retriever=None):
    """
    Run the complete Milestone 2 + Milestone 3 diagnosis pipeline.

    The optional retriever argument preserves compatibility with existing
    calls to orchestrate(bug).
    """
    errors = {}
    result = {
        "schema_version": "3.0",
        "bug_id": bug.get("id"),
        "title": bug.get("title", ""),
        "description": bug.get("description", ""),
    }

    try:
        result["triage"] = triage_agent(bug)
    except Exception:
        result["triage"] = None
        errors["triage"] = "Triage agent failed."

    try:
        result["log_analysis"] = log_analysis_agent(bug)
    except Exception:
        result["log_analysis"] = None
        errors["log_analysis"] = "Log analysis agent failed."

    if retriever is None:
        try:
            from .core import Retrieval
            retriever = Retrieval()
        except Exception:
            retriever = None
            errors["retrieval"] = "Historical retrieval system unavailable."

    if retriever is not None:
        triage = result.get("triage") or {}
        logs = result.get("log_analysis") or {}

        try:
            result["root_cause"] = root_cause_agent(
                bug, triage, logs, retriever
            )
        except Exception:
            result["root_cause"] = {
                "status": "insufficient_evidence",
                "hypotheses": [],
                "retrieved_evidence": [],
                "insufficient_evidence": True,
            }
            errors["root_cause"] = "Root cause agent failed."

        try:
            result["duplicate_detection"] = duplicate_detection_agent(
                bug, retriever
            )
        except Exception:
            result["duplicate_detection"] = {
                "classification": "unknown",
                "matches": [],
            }
            errors["duplicate_detection"] = "Duplicate detection agent failed."

        try:
            result["remediation"] = remediation_agent(
                bug,
                result.get("root_cause") or {},
                result.get("duplicate_detection") or {},
                triage,
                logs,
            )
        except Exception:
            result["remediation"] = {
                "status": "unavailable",
                "recommendations": [],
                "historical_fixes": [],
            }
            errors["remediation"] = "Remediation agent failed."
    else:
        result["root_cause"] = {
            "status": "insufficient_evidence",
            "hypotheses": [],
            "retrieved_evidence": [],
            "insufficient_evidence": True,
        }
        result["duplicate_detection"] = {
            "classification": "unknown",
            "matches": [],
        }
        result["remediation"] = {
            "status": "retrieval_unavailable",
            "recommendations": [
                "Restore the retrieval system before using historical recommendations."
            ],
            "historical_fixes": [],
        }

    result["errors"] = errors
    result["status"] = "complete" if not errors else "partial_failure"
    return result

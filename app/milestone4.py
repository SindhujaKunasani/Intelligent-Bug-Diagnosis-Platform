
"""Milestone 4: Defect analytics and controlled knowledge-base growth."""

import hashlib
import json
from datetime import datetime, timezone

from .core import connection, clean_text


def validate_kb_record(record):
    """Validate the minimum information required for a resolved defect."""
    required = (
        "title", "description", "component", "error",
        "root_cause", "resolution"
    )

    cleaned = {key: clean_text(record.get(key, "")) for key in required}

    missing = [key for key, value in cleaned.items() if not value]
    if missing:
        raise ValueError("Missing required fields: " + ", ".join(missing))

    if record.get("confirmed_fix") is not True:
        raise ValueError("Only records with a confirmed fix can be approved.")

    return cleaned


def _fingerprint(record):
    content = "|".join(
        clean_text(record.get(key, "")).lower()
        for key in (
            "title", "description", "component", "error",
            "root_cause", "resolution"
        )
    )
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def init_milestone4_db():
    with connection() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS kb_candidates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                component TEXT NOT NULL,
                error TEXT NOT NULL,
                root_cause TEXT NOT NULL,
                resolution TEXT NOT NULL,
                confirmed_fix INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                fingerprint TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL,
                approved_at TEXT
            )
        """)


def submit_kb_candidate(record):
    cleaned = validate_kb_record(record)
    fingerprint = _fingerprint(cleaned)

    try:
        with connection() as db:
            cursor = db.execute("""
                INSERT INTO kb_candidates (
                    title, description, component, error,
                    root_cause, resolution, confirmed_fix,
                    status, fingerprint, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, 1, 'pending', ?, ?)
            """, (
                cleaned["title"], cleaned["description"],
                cleaned["component"], cleaned["error"],
                cleaned["root_cause"], cleaned["resolution"],
                fingerprint, datetime.now(timezone.utc).isoformat()
            ))
            candidate_id = cursor.lastrowid
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise ValueError("This knowledge-base record already exists.")
        raise

    return {
        "id": candidate_id,
        "status": "pending",
        "message": "Candidate saved. Approval is required before indexing."
    }


def list_kb_candidates():
    with connection() as db:
        rows = db.execute("""
            SELECT id, title, component, status, confirmed_fix,
                   created_at, approved_at
            FROM kb_candidates
            ORDER BY id DESC
        """).fetchall()

    return [dict(row) for row in rows]


def approve_kb_candidate(candidate_id, retriever):
    with connection() as db:
        row = db.execute(
            "SELECT * FROM kb_candidates WHERE id = ?",
            (candidate_id,)
        ).fetchone()

    if row is None:
        raise KeyError("Knowledge-base candidate not found.")

    record = dict(row)

    if record["status"] == "approved":
        return {
            "id": candidate_id,
            "status": "approved",
            "message": "This record has already been indexed."
        }

    if record["status"] != "pending":
        raise ValueError("Only pending candidates can be approved.")

    if record["confirmed_fix"] != 1:
        raise ValueError("The fix must be confirmed before approval.")

    # Preserve component and root-cause details in indexed text.
    indexed_record = {
        "source": "ApprovedUserKB",
        "bug_id": str(candidate_id),
        "title": record["title"],
        "description": (
            record["description"]
            + "\nComponent: " + record["component"]
            + "\nError: " + record["error"]
            + "\nRoot cause: " + record["root_cause"]
        ),
        "comments": (
            "Component: " + record["component"]
            + "\nRoot cause: " + record["root_cause"]
        ),
        "resolution": record["resolution"],
        "status": "RESOLVED",
        "stack_trace": ""
    }

    # Reuse the existing embedding model and ChromaDB collection.
    indexing_result = retriever.index([indexed_record])

    with connection() as db:
        db.execute("""
            UPDATE kb_candidates
            SET status = 'approved', approved_at = ?
            WHERE id = ? AND status = 'pending'
        """, (datetime.now(timezone.utc).isoformat(), candidate_id))

    return {
        "id": candidate_id,
        "status": "approved",
        "message": "Confirmed defect added to the historical knowledge base.",
        "indexing": indexing_result
    }


def _distribution(values):
    counts = {}
    for value in values:
        label = clean_text(value) or "Unknown"
        counts[label] = counts.get(label, 0) + 1
    return [
        {"name": key, "count": value}
        for key, value in sorted(
            counts.items(), key=lambda item: item[1], reverse=True
        )
    ]


def build_analytics(rows):
    """Build analytics from submission and saved analysis records."""
    severity = []
    priority = []
    components = []
    exceptions = []
    duplicates = []
    root_causes = []
    trends = []

    for row in rows:
        analysis = row.get("analysis") or {}
        triage = analysis.get("triage") or {}
        logs = analysis.get("log_analysis") or {}
        root = analysis.get("root_cause") or {}
        duplicate = analysis.get("duplicate_detection") or {}

        severity.append(triage.get("severity"))
        priority.append(triage.get("priority"))
        components.append(triage.get("component"))
        exceptions.append(logs.get("exception_type"))
        duplicates.append(duplicate.get("classification"))

        cause = root.get("primary_hypothesis")
        root_causes.append(cause)

        timestamp = clean_text(row.get("created_at", ""))
        if timestamp:
            trends.append(timestamp[:10])

    return {
        "total_bugs": len(rows),
        "severity_distribution": _distribution(severity),
        "priority_distribution": _distribution(priority),
        "component_distribution": _distribution(components),
        "exception_distribution": _distribution(exceptions),
        "duplicate_distribution": _distribution(duplicates),
        "root_cause_distribution": _distribution(root_causes),
        "daily_submissions": _distribution(trends),
    }


def get_analytics(severity=None, component=None, start_date=None, end_date=None):
    with connection() as db:
        rows = db.execute("""
            SELECT s.*, a.analysis_json
            FROM submissions s
            LEFT JOIN bug_analyses a ON a.bug_id = s.id
            ORDER BY s.created_at DESC
        """).fetchall()

    filtered = []

    for raw in rows:
        row = dict(raw)
        try:
            analysis = json.loads(row.pop("analysis_json") or "{}")
        except (TypeError, ValueError):
            analysis = {}

        row["analysis"] = analysis
        triage = analysis.get("triage") or {}

        if severity and triage.get("severity", "").lower() != severity.lower():
            continue

        if component and triage.get("component", "").lower() != component.lower():
            continue

        date = clean_text(row.get("created_at", ""))[:10]

        if start_date and date < start_date:
            continue

        if end_date and date > end_date:
            continue

        filtered.append(row)

    result = build_analytics(filtered)
    result["filters"] = {
        "severity": severity,
        "component": component,
        "start_date": start_date,
        "end_date": end_date
    }
    return result

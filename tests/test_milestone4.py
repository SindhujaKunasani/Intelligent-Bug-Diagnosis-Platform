
import pytest

from app.milestone4 import (
    validate_kb_record,
    build_analytics,
)


def valid_record():
    return {
        "title": "Database connection timeout",
        "description": "Database connection fails during login.",
        "component": "Database",
        "error": "ConnectionTimeoutError",
        "root_cause": "Connection pool is exhausted.",
        "resolution": "Released connections correctly.",
        "confirmed_fix": True,
    }


def test_valid_kb_record():
    result = validate_kb_record(valid_record())

    assert result["title"] == "Database connection timeout"
    assert result["component"] == "Database"


def test_kb_record_without_confirmed_fix():
    record = valid_record()
    record["confirmed_fix"] = False

    with pytest.raises(ValueError):
        validate_kb_record(record)


def test_kb_record_missing_required_field():
    record = valid_record()
    del record["root_cause"]

    with pytest.raises(ValueError):
        validate_kb_record(record)


def test_kb_record_with_empty_title():
    record = valid_record()
    record["title"] = "   "

    with pytest.raises(ValueError):
        validate_kb_record(record)


def test_analytics_counts_total_bugs():
    rows = [
        {
            "analysis": {
                "triage": {
                    "severity": "High",
                    "priority": "P1",
                    "component": "Database"
                },
                "log_analysis": {
                    "exception_type": "ConnectionError"
                },
                "root_cause": {
                    "primary_hypothesis": "Connection pool exhausted"
                },
                "duplicate_detection": {
                    "classification": "Unique"
                }
            },
            "created_at": "2026-12-18"
        },
        {
            "analysis": {
                "triage": {
                    "severity": "Low",
                    "priority": "P3",
                    "component": "Frontend"
                },
                "log_analysis": {
                    "exception_type": "TypeError"
                },
                "root_cause": {
                    "primary_hypothesis": "Invalid input"
                },
                "duplicate_detection": {
                    "classification": "Duplicate"
                }
            },
            "created_at": "2026-12-18"
        }
    ]

    result = build_analytics(rows)

    assert result["total_bugs"] == 2


def test_analytics_severity_distribution():
    rows = [
        {
            "analysis": {
                "triage": {
                    "severity": "High",
                    "priority": "P1",
                    "component": "Database"
                }
            },
            "created_at": "2026-12-18"
        },
        {
            "analysis": {
                "triage": {
                    "severity": "High",
                    "priority": "P1",
                    "component": "Database"
                }
            },
            "created_at": "2026-12-18"
        }
    ]

    result = build_analytics(rows)

    assert result["severity_distribution"] == [
        {"name": "High", "count": 2}
    ]


def test_analytics_component_distribution():
    rows = [
        {
            "analysis": {
                "triage": {"component": "Database"}
            }
        },
        {
            "analysis": {
                "triage": {"component": "Database"}
            }
        },
        {
            "analysis": {
                "triage": {"component": "Frontend"}
            }
        }
    ]

    result = build_analytics(rows)

    assert result["component_distribution"] == [
        {"name": "Database", "count": 2},
        {"name": "Frontend", "count": 1}
    ]


def test_analytics_exception_distribution():
    rows = [
        {
            "analysis": {
                "log_analysis": {"exception_type": "TypeError"}
            }
        },
        {
            "analysis": {
                "log_analysis": {"exception_type": "TypeError"}
            }
        }
    ]

    result = build_analytics(rows)

    assert result["exception_distribution"] == [
        {"name": "TypeError", "count": 2}
    ]


def test_analytics_unknown_values():
    result = build_analytics([{"analysis": {}}])

    assert result["severity_distribution"] == [
        {"name": "Unknown", "count": 1}
    ]



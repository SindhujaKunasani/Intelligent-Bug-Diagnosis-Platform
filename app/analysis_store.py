"""Persistence for analysis results; original M1 submissions table is unchanged."""
import json
from .core import connection


def init_analysis_db():
    with connection() as db:
        db.execute('''CREATE TABLE IF NOT EXISTS bug_analyses (
            bug_id INTEGER PRIMARY KEY,
            analysis_json TEXT NOT NULL,
            analyzed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (bug_id) REFERENCES submissions(id))''')


def save_analysis(bug_id: int, result: dict):
    with connection() as db:
        db.execute('''INSERT INTO bug_analyses (bug_id, analysis_json, analyzed_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(bug_id) DO UPDATE SET
            analysis_json=excluded.analysis_json, analyzed_at=CURRENT_TIMESTAMP''',
            (bug_id, json.dumps(result, ensure_ascii=False)))


def get_analysis(bug_id: int):
    with connection() as db:
        row = db.execute('SELECT analysis_json FROM bug_analyses WHERE bug_id=?', (bug_id,)).fetchone()
    return json.loads(row[0]) if row else None

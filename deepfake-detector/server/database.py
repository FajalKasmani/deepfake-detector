"""
database.py — SQLite Storage Layer
------------------------------------
Stores each analysis result in a local SQLite DB.
"""

import sqlite3
import json
import os
from datetime import datetime


DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data.db")


def init_db():
    """Create the analyses table if it doesn't exist."""
    conn = sqlite3.connect(DB_PATH)
    cur  = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS analyses (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            file_id       TEXT NOT NULL,
            filename      TEXT NOT NULL,
            result        TEXT NOT NULL,
            confidence    REAL NOT NULL,
            risk          TEXT NOT NULL,
            fake_score    REAL NOT NULL,
            details       TEXT,
            rule_scores   TEXT,
            waveform_path TEXT,
            spec_path     TEXT,
            created_at    TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def save_analysis(
    file_id: str,
    filename: str,
    result: dict,
    waveform_path: str,
    spec_path: str,
):
    """Persist a completed analysis to the database."""
    conn = sqlite3.connect(DB_PATH)
    cur  = conn.cursor()
    cur.execute("""
        INSERT INTO analyses
            (file_id, filename, result, confidence, risk, fake_score,
             details, rule_scores, waveform_path, spec_path, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        file_id,
        filename,
        result["result"],
        result["confidence"],
        result["risk"],
        result["fake_score"],
        json.dumps(result.get("details", {})),
        json.dumps(result.get("rule_scores", {})),
        waveform_path,
        spec_path,
        datetime.utcnow().isoformat(),
    ))
    conn.commit()
    conn.close()


def get_recent_analyses(limit: int = 20) -> list:
    """Fetch most recent analyses."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM analyses ORDER BY id DESC LIMIT ?", (limit,)
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows

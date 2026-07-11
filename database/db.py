"""
database/db.py — SQLite database layer for AI Video Analysis System
Handles schema creation and all CRUD operations.
"""

import sqlite3
import json
from datetime import datetime
from pathlib import Path

import config


def get_connection() -> sqlite3.Connection:
    """Return a SQLite connection with row_factory set to Row."""
    conn = sqlite3.connect(str(config.DATABASE_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """Create all tables if they don't exist."""
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS videos (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                filename    TEXT    NOT NULL,
                filepath    TEXT    NOT NULL,
                status      TEXT    NOT NULL DEFAULT 'queued',
                error_msg   TEXT,
                duration    REAL,
                file_size   INTEGER,
                upload_time TEXT    NOT NULL,
                updated_at  TEXT    NOT NULL
            );

            CREATE TABLE IF NOT EXISTS transcripts (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                video_id        INTEGER NOT NULL UNIQUE,
                full_text       TEXT    NOT NULL,
                segments_json   TEXT,
                language        TEXT,
                created_at      TEXT    NOT NULL,
                FOREIGN KEY (video_id) REFERENCES videos(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS summaries (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                video_id        INTEGER NOT NULL UNIQUE,
                summary_text    TEXT    NOT NULL,
                key_topics      TEXT,
                key_entities    TEXT,
                created_at      TEXT    NOT NULL,
                FOREIGN KEY (video_id) REFERENCES videos(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS chat_history (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                video_id        INTEGER NOT NULL,
                question        TEXT    NOT NULL,
                answer          TEXT    NOT NULL,
                question_type   TEXT    NOT NULL DEFAULT 'content',
                answer_timestamp TEXT,
                created_at      TEXT    NOT NULL,
                FOREIGN KEY (video_id) REFERENCES videos(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS frame_captions (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                video_id        INTEGER NOT NULL,
                frame_path      TEXT    NOT NULL,
                timestamp_sec   REAL    NOT NULL,
                caption         TEXT,
                created_at      TEXT    NOT NULL,
                FOREIGN KEY (video_id) REFERENCES videos(id) ON DELETE CASCADE
            );
        """)


# ── Videos ────────────────────────────────────────────────────────────────────

def create_video(filename: str, filepath: str, file_size: int) -> int:
    """Insert a new video record and return its ID."""
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO videos (filename, filepath, status, file_size, upload_time, updated_at) "
            "VALUES (?, ?, 'queued', ?, ?, ?)",
            (filename, filepath, file_size, now, now)
        )
        return cur.lastrowid


def update_video_status(video_id: int, status: str, error_msg: str = None,
                        duration: float = None):
    """Update processing status (and optionally duration / error)."""
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        conn.execute(
            "UPDATE videos SET status=?, error_msg=?, updated_at=?, "
            "duration=COALESCE(?, duration) WHERE id=?",
            (status, error_msg, now, duration, video_id)
        )


def get_video(video_id: int) -> dict | None:
    """Return a single video record as a dict, or None."""
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM videos WHERE id=?", (video_id,)).fetchone()
    return dict(row) if row else None


def get_all_videos() -> list[dict]:
    """Return all videos ordered by newest first."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM videos ORDER BY upload_time DESC"
        ).fetchall()
    return [dict(r) for r in rows]


# ── Transcripts ───────────────────────────────────────────────────────────────

def save_transcript(video_id: int, full_text: str, segments: list, language: str):
    """Insert or replace transcript for a video."""
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO transcripts "
            "(video_id, full_text, segments_json, language, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (video_id, full_text, json.dumps(segments), language, now)
        )


def get_transcript(video_id: int) -> dict | None:
    """Return transcript record with parsed segments."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM transcripts WHERE video_id=?", (video_id,)
        ).fetchone()
    if not row:
        return None
    result = dict(row)
    result["segments"] = json.loads(result["segments_json"] or "[]")
    return result


# ── Summaries ─────────────────────────────────────────────────────────────────

def save_summary(video_id: int, summary_text: str, key_topics: list,
                 key_entities: list):
    """Insert or replace summary for a video."""
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO summaries "
            "(video_id, summary_text, key_topics, key_entities, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (video_id, summary_text,
             json.dumps(key_topics), json.dumps(key_entities), now)
        )


def get_summary(video_id: int) -> dict | None:
    """Return summary record with parsed JSON fields."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM summaries WHERE video_id=?", (video_id,)
        ).fetchone()
    if not row:
        return None
    result = dict(row)
    result["key_topics"] = json.loads(result["key_topics"] or "[]")
    result["key_entities"] = json.loads(result["key_entities"] or "[]")
    return result


# ── Chat History ──────────────────────────────────────────────────────────────

def save_chat(video_id: int, question: str, answer: str,
              question_type: str, answer_timestamp: str = None) -> int:
    """Append a Q&A pair to chat history and return its ID."""
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO chat_history "
            "(video_id, question, answer, question_type, answer_timestamp, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (video_id, question, answer, question_type, answer_timestamp, now)
        )
        return cur.lastrowid


def get_chat_history(video_id: int) -> list[dict]:
    """Return all Q&A pairs for a video, oldest first."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM chat_history WHERE video_id=? ORDER BY created_at ASC",
            (video_id,)
        ).fetchall()
    return [dict(r) for r in rows]


# ── Frame Captions ────────────────────────────────────────────────────────────

def save_frame_caption(video_id: int, frame_path: str,
                       timestamp_sec: float, caption: str = None):
    """Store an extracted frame's path and optional caption."""
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO frame_captions "
            "(video_id, frame_path, timestamp_sec, caption, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (video_id, frame_path, timestamp_sec, caption, now)
        )


def get_frame_captions(video_id: int) -> list[dict]:
    """Return all frame records for a video, sorted by timestamp."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM frame_captions WHERE video_id=? "
            "ORDER BY timestamp_sec ASC",
            (video_id,)
        ).fetchall()
    return [dict(r) for r in rows]

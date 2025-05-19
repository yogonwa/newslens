import os
import sqlite3
from typing import Optional, Tuple, List, Dict, Any
from loguru import logger
from datetime import datetime

# Constants
def get_data_dir() -> str:
    try:
        base = os.path.dirname(__file__)
        return os.path.abspath(os.path.join(base, "..", "..", "data"))
    except NameError:
        return os.path.abspath("./data")

DATA_FOLDER = get_data_dir()
DB_FILENAME = 'scrape_status.db'
DB_PATH = os.path.join(DATA_FOLDER, DB_FILENAME)
TABLE_NAME = 'scrape_status'

# SQL Schema
CREATE_TABLE_SQL = f'''
CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
    date TEXT NOT NULL,
    slot TEXT NOT NULL,
    source TEXT NOT NULL,
    status TEXT NOT NULL,
    last_attempt_time TEXT NOT NULL,
    actual_capture_time TEXT,
    error_message TEXT,
    attempt_count INTEGER DEFAULT 1,
    last_failed_stage TEXT,
    PRIMARY KEY (date, slot, source)
);
'''

_db_initialized = False

def ensure_data_folder() -> None:
    """Ensure the data folder exists."""
    os.makedirs(DATA_FOLDER, exist_ok=True)

def init_db_once() -> None:
    global _db_initialized
    if not _db_initialized:
        ensure_data_folder()
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(CREATE_TABLE_SQL)
        _db_initialized = True

def log_db_error(e: Exception, context: Dict[str, Any]) -> None:
    """Log DB errors with standardized extra fields."""
    logger.error("Failed to write scrape status", extra={
        **context,
        "error_type": type(e).__name__,
        "error_message": str(e),
    })

def normalize_status(status: str) -> str:
    if status in ("failure", "failed"):
        return "failed"
    if status in ("success", "successful"):
        return "success"
    return status

def record_status(
    date: str,
    slot: str,
    source: str,
    status: str,
    last_attempt_time: str,
    actual_capture_time: Optional[str] = None,
    error_message: Optional[str] = None,
    last_failed_stage: Optional[str] = None,
) -> None:
    """
    Upsert the scrape status for a given (date, slot, source).
    Raises on DB error.
    """
    status = normalize_status(status)
    assert status in ("failed", "success"), f"Invalid status: {status}"
    init_db_once()
    context = {
        "source": source,
        "slot": slot,
        "stage": last_failed_stage or ("success" if status == "success" else "unknown"),
        "status": status,
    }
    try:
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute(f'''
                INSERT INTO {TABLE_NAME} (date, slot, source, status, last_attempt_time, actual_capture_time, error_message, attempt_count, last_failed_stage)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
                ON CONFLICT(date, slot, source) DO UPDATE SET
                    status=excluded.status,
                    last_attempt_time=excluded.last_attempt_time,
                    actual_capture_time=excluded.actual_capture_time,
                    error_message=excluded.error_message,
                    attempt_count=attempt_count + 1,
                    last_failed_stage=excluded.last_failed_stage;
            ''', (
                date, slot, source, status, last_attempt_time, actual_capture_time, error_message, last_failed_stage
            ))
            conn.commit()
    except Exception as e:
        log_db_error(e, context)
        raise

def record_status_safe(*args, **kwargs) -> None:
    """
    Wrapper for record_status that logs DB errors but does not raise.
    """
    try:
        record_status(*args, **kwargs)
    except Exception as e:
        # Context is built inside record_status, so just log here as fallback
        logger.error(f"record_status_safe: DB write failed: {e}")

def get_failed_slots(date_range: Optional[Tuple[str, str]] = None) -> List[Dict[str, Any]]:
    """
    Return a list of failed slots within the given date range (inclusive).
    Each item is a dict with all columns.
    """
    init_db_once()
    query = f"SELECT * FROM {TABLE_NAME} WHERE status='failed'"
    params = []
    if date_range:
        query += " AND date >= ? AND date <= ?"
        params.extend(date_range)
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.execute(query, params)
        return [dict(row) for row in cursor.fetchall()]

def get_status(date: str, slot: str, source: str) -> Optional[Dict[str, Any]]:
    """
    Get the status row for a specific (date, slot, source) combination.
    Returns None if not found.
    """
    init_db_once()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.execute(f"""
            SELECT * FROM {TABLE_NAME} WHERE date=? AND slot=? AND source=?
        """, (date, slot, source))
        row = cursor.fetchone()
        return dict(row) if row else None

def get_daily_summary(date: str) -> List[Dict[str, Any]]:
    init_db_once()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.execute(f'''
            SELECT source, slot, status FROM {TABLE_NAME} WHERE date=?
        ''', (date,))
        return [dict(row) for row in cursor.fetchall()] 
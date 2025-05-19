import json
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

# Path to the status log file (can be configured as needed)
STATUS_LOG_PATH = Path("slot_status_log.json")


def load_status_log() -> List[Dict[str, Any]]:
    """
    Load the status log from disk. Returns an empty list if the file does not exist.
    """
    if STATUS_LOG_PATH.exists():
        with open(STATUS_LOG_PATH, "r") as f:
            return json.load(f)
    return []


def save_status_log(log: List[Dict[str, Any]]) -> None:
    """
    Save the status log to disk as pretty-printed JSON.
    """
    with open(STATUS_LOG_PATH, "w") as f:
        json.dump(log, f, indent=2, default=str)


def record_attempt(
    source_id: str,
    slot_datetime: datetime,
    attempt_type: str,
    status: str,
    failed_stage: Optional[str] = None,
    error_message: Optional[str] = None,
) -> None:
    """
    Record the result of a (source, slot) attempt.
    - source_id: Unique identifier for the news source.
    - slot_datetime: Datetime of the slot (should be UTC, ISO format for storage).
    - attempt_type: 'initial' or 'rerun'.
    - status: 'success' or 'failure'.
    - failed_stage: Which pipeline stage failed (if any).
    - error_message: Error message if failed.
    """
    log = load_status_log()
    log.append({
        "source_id": source_id,
        "slot_datetime": slot_datetime.isoformat(),
        "attempt_type": attempt_type,
        "status": status,
        "failed_stage": failed_stage,
        "error_message": error_message,
        "timestamp": datetime.utcnow().isoformat(),
    })
    save_status_log(log)


def get_latest_status() -> Dict[tuple, Dict[str, Any]]:
    """
    Get the latest status entry for each (source_id, slot_datetime) pair.
    Returns a dict keyed by (source_id, slot_datetime) with the latest entry as value.
    """
    log = load_status_log()
    latest = {}
    for entry in log:
        key = (entry["source_id"], entry["slot_datetime"])
        if key not in latest or entry["timestamp"] > latest[key]["timestamp"]:
            latest[key] = entry
    return latest


def get_failed_slots() -> List[Dict[str, Any]]:
    """
    Return a list of the latest failed (source, slot) attempts.
    """
    latest = get_latest_status()
    return [entry for entry in latest.values() if entry["status"] == "failure"]


def get_successful_slots() -> List[Dict[str, Any]]:
    """
    Return a list of the latest successful (source, slot) attempts.
    """
    latest = get_latest_status()
    return [entry for entry in latest.values() if entry["status"] == "success"] 
from datetime import datetime, timedelta, timezone
from typing import List, Tuple, Dict, Optional

def assign_unique_snapshots(
    target_slots: List[datetime],
    snapshots: List[list],  # Now expects list of lists (header + data rows)
    window_minutes: int = 15
) -> Dict[str, Optional[Tuple[str, str]]]:
    """
    Assign each time slot a unique closest snapshot from a list of Wayback snapshots.
    Args:
        target_slots: List of datetime objects for each slot
        snapshots: List of CDX API rows (header row first)
        window_minutes: Time window for matching (default ±15min)
    Returns:
        Dict mapping slot key (e.g., '06:00') to (timestamp, url) or None if no match
    """
    if not snapshots or len(snapshots) < 2:
        return {slot_dt.strftime("%H:%M"): None for slot_dt in target_slots}
    header = snapshots[0]
    try:
        ts_idx = header.index("timestamp")
        url_idx = header.index("original")
    except ValueError:
        raise ValueError("CDX header missing required columns: 'timestamp' and/or 'original'")
    parsed_snapshots = []
    for row in snapshots[1:]:
        try:
            ts_str = row[ts_idx]
            url = row[url_idx]
            dt = datetime.strptime(ts_str, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
            parsed_snapshots.append((dt, ts_str, url))
        except Exception:
            continue  # skip malformed rows
    assigned = {}
    used_ts = set()
    for slot_dt in target_slots:
        slot_key = slot_dt.strftime("%H:%M")
        window_start = slot_dt - timedelta(minutes=window_minutes)
        window_end = slot_dt + timedelta(minutes=window_minutes)
        print(f"\nSlot: {slot_key} UTC: {slot_dt} | Window: {window_start} to {window_end}")
        candidates = [
            (abs((snap_dt - slot_dt).total_seconds()), ts_str, url, snap_dt)
            for snap_dt, ts_str, url in parsed_snapshots
            if ts_str not in used_ts and window_start <= snap_dt <= window_end
        ]
        print(f"  Candidates ({len(candidates)}): {[c[3] for c in candidates]}")
        if not candidates:
            print(f"  No candidates found for slot {slot_key}")
            assigned[slot_key] = None
            continue
        candidates.sort()
        best = candidates[0]
        print(f"  Chosen snapshot: {best[1]} at {best[3]}")
        assigned[slot_key] = (best[1], best[2])
        used_ts.add(best[1])
    return assigned 
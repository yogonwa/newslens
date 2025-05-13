# Refactor Plan: Unique Snapshot Assignment per Time Slot (NewsLens)

## 🎯 Goal

Ensure that each target time slot (e.g., 06:00, 09:00, 12:00, 15:00, 18:00) for a given source and day is assigned a **unique Wayback Machine snapshot**, even if the closest snapshot is shared between multiple slots. This avoids visual/analytical duplication in the NewsLens 5x5 grid and ensures semantic integrity of each cell.

## 🧱 Assumptions

* The `process_day()` function loops over all sources for a given date.
* Snapshots are fetched for the **entire day** per source (not per slot).
* Existing pipeline handles screenshot capture, cropping, S3 upload, headline extraction, and MongoDB persistence.
* Snapshot metadata includes `display_timestamp` (target slot) and `actual_timestamp` (Wayback timestamp).
* MongoDB document schema and frontend display logic do **not need to change**.

## 📦 Required Updates

### ✅ New Utility Function: `assign_unique_snapshots()`

**Path:** `backend/utils/wayback_assignment.py`

```python
from datetime import datetime, timedelta
from typing import List, Tuple, Dict, Optional

def assign_unique_snapshots(
    target_slots: List[datetime],
    snapshots: List[Tuple[str, str, str]],
    window_minutes: int = 15
) -> Dict[str, Optional[Tuple[str, str]]]:
    """
    Assign each time slot a unique closest snapshot from a list of Wayback snapshots.
    """
    parsed_snapshots = []
    for _, ts_str, url in snapshots[1:]:  # skip header
        dt = datetime.strptime(ts_str, "%Y%m%d%H%M%S")
        parsed_snapshots.append((dt, ts_str, url))

    assigned = {}
    used_ts = set()

    for slot_dt in target_slots:
        slot_key = slot_dt.strftime("%H:%M")
        window_start = slot_dt - timedelta(minutes=window_minutes)
        window_end = slot_dt + timedelta(minutes=window_minutes)

        candidates = [
            (abs((snap_dt - slot_dt).total_seconds()), ts_str, url)
            for snap_dt, ts_str, url in parsed_snapshots
            if ts_str not in used_ts and window_start <= snap_dt <= window_end
        ]

        if not candidates:
            assigned[slot_key] = None
            continue

        candidates.sort()
        best = candidates[0]
        assigned[slot_key] = (best[1], best[2])
        used_ts.add(best[1])

    return assigned
```

---

### ✅ Refactored `process_day()`

**Path:** `main_scraper.py`

```python
async def process_day(date: datetime, times: List[str], services: Services):
    for source in SOURCES:
        target_slots = [combine_date_time(date, t) for t in times]

        try:
            snapshot_data = await services.wayback.fetch_snapshots_for_day(source["url"], date)
        except Exception as e:
            logger.error(f"[{source['key']}] Failed to fetch snapshot list: {e}")
            continue

        assignments = assign_unique_snapshots(target_slots, snapshot_data)
        failures = []

        for slot_dt in target_slots:
            slot_str = slot_dt.strftime("%H:%M")
            result = assignments.get(slot_str)

            if not result:
                logger.warning(f"[{source['key']}][{slot_str}] No usable snapshot")
                services.tracker.record_missing(source["key"], slot_dt)
                continue

            ts_str, wayback_url = result

            try:
                await process_snapshot_with_metadata(
                    source=source,
                    display_dt=slot_dt,
                    wayback_url=wayback_url,
                    wayback_ts=ts_str,
                    services=services
                )
            except Exception as e:
                logger.error(f"[{source['key']}][{slot_str}] Failed snapshot: {e}")
                failures.append(slot_str)
                continue

        if failures:
            logger.warning(f"[{source['key']}] Slots failed: {failures}")
```

---

### ✅ `process_snapshot_with_metadata()` Template

**Location:** `main_scraper.py` or `processors/snapshot_processor.py`

```python
async def process_snapshot_with_metadata(source, display_dt, wayback_url, wayback_ts, services):
    image = await services.screenshot.capture(wayback_url)
    cropped, crop_meta = crop_by_source(source['key'], image)
    s3_url = await services.storage.upload_screenshot(cropped, source['key'], display_dt)
    headlines = await services.extractor.extract_headlines(source['key'], wayback_url)

    await services.db.save_snapshot(
        source_id=source['id'],
        display_timestamp=display_dt,
        actual_timestamp=datetime.strptime(wayback_ts, "%Y%m%d%H%M%S"),
        headlines=headlines,
        screenshot_url=s3_url,
        metadata={
            'wayback_url': wayback_url,
            'capture_time': datetime.utcnow(),
            'crop': crop_meta
        }
    )
```

---

## 📋 Best Practices

* **Deduplication is local** to each (source, day) batch.
* **Always fetch all snapshots first**, then assign all 5 slots.
* **Windowing** should be symmetrical (e.g. ±15min) but can be adjusted via `config.py`.
* **Slots with no snapshot** should be logged via `services.tracker.record_missing(...)`.
* Log structured metadata for observability (`stage`, `status`, `display_timestamp`, `actual_timestamp`, etc.).
* Retry `fetch`, `screenshot`, `extract`, and `upload` operations with `tenacity`.

---

## 🧪 Manual Verification

```bash
python main_scraper.py --start-date 2025-02-06 --times "06:00" "09:00" "12:00" "15:00" "18:00" --verbose
```

Ensure logs confirm:

* Snapshot fetch success
* Assigned timestamps
* Deduplicated values
* Skipped/missing slots
* Uploaded files in S3
* Documents saved to Mongo

---

## 📎 Related References

* `wayback/fetcher.py`: Snapshot fetching logic (CDX API)
* `screenshot_service/playwright_capture.py`: Screenshot capture
* `crop_rules/{source}.py`: Cropping parameters
* `extractors/{source}.py`: Headline parsing
* `db_service/mongo_client.py`: Snapshot persistence
* `config.py`: Source list, slot times
* `Scraper_Refactor.md`: System principles, retry strategy, error logging format

---

## 📌 Final Notes

* This refactor enables cleaner analysis and avoids visual repetition.
* Frontend will automatically benefit — no duplication logic needed.
* The system remains stateless and modular — no persistence of CDX lists or claimed slots required.
* This implementation is designed to be resilient, observable, and horizontally scalable.

Once implemented, this closes the "snapshot collision" issue described in 2025-05 QA sessions and improves fidelity across NewsLens time-based views.

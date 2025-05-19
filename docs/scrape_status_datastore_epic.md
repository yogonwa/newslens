# EPIC: Implement Scrape Status Datastore for NewsLens

## Problem Statement

The current method of tracking scraping outcomes across the NewsLens pipeline is fragmented and incomplete. Log files and batch failure JSONs are:

* Difficult to query
* Inconsistent across main and rerun scripts
* Not authoritative or up-to-date

This makes it challenging to:

* Understand scrape coverage across the 5x5 grid
* Automate reruns intelligently
* Build monitoring and integrity checks into the pipeline

## Goal

Implement a **SQLite-based status datastore** that serves as the **single source of truth** for the scrape status of every `(date, slot, source)` combination.

---

## Requirements

* ✅ Track status for each `(date, slot, source)`
* ✅ Store UTC timestamps of last attempt and actual Wayback snapshot time
* ✅ Record errors and failure stages
* ✅ Support upserts for retries
* ✅ Provide simple queries for rerun targeting
* ✅ Integrate with both `main_scraper.py` and `rerun_failed_slots.py`
* ✅ Reside in `/data/` folder, not version-controlled
* ✅ Stay single-threaded for now

---

## Database Schema

**Table: `scrape_status`**

```sql
CREATE TABLE IF NOT EXISTS scrape_status (
    date TEXT NOT NULL,                    -- e.g., 2025-04-18
    slot TEXT NOT NULL,                    -- e.g., 06:00
    source TEXT NOT NULL,                  -- e.g., cnn.com
    status TEXT NOT NULL,                  -- "success" or "failed"
    last_attempt_time TEXT NOT NULL,       -- ISO 8601 UTC
    actual_capture_time TEXT,              -- ISO 8601 UTC
    error_message TEXT,
    attempt_count INTEGER DEFAULT 1,
    last_failed_stage TEXT,                -- e.g., "fetch", "screenshot"
    PRIMARY KEY (date, slot, source)
);
```

---

## Utilities

### Timezone Conversion (Already implemented)

Use `et_to_utc(datetime)` from `timezone.py` to normalize all time fields.

---

## Integration Plan

### `status_db.py` module (new)

* ✅ Implemented. Provides:
  * `init_db()`
  * `record_status(...)`
  * `get_failed_slots(date_range)`
  * `ensure_data_folder()`
  * Robust error handling, logging, and normalization of status values.

### In `main_scraper.py`

* ✅ Integrated. After processing each `(source, slot)`:
  * On **success**:
    * `status = "success"`
    * `record_status(...)`
  * On **failure**:
    * `status = "failed"`
    * Pass error message, failed stage

### In `rerun_failed_slots.py`

* ✅ Integrated. Now pulls failures directly from the SQLite DB using `status_db.get_failed_slots((start, end))`.
* Accepts `--start` and `--end` CLI arguments for date range.
* Converts slot from DB row to ET datetime, then to UTC for DB writes and snapshot assignment.
* No longer depends on external JSON files.

#### **How to rerun failures from the DB:**
```bash
PYTHONPATH=. python rerun_failed_slots.py --start 2025-04-01 --end 2025-04-20
```
*Add `--dry-run` to preview actions without writing to S3/DB.*

---

## CLI Helper: `status_report.py`

* ✅ Implemented. Allows querying the scrape status DB for summaries and details.
* Supports filtering by date, status, and source.
* Uses tabulate for pretty output if available.

#### **How to use the CLI:**
```bash
PYTHONPATH=. python scripts/status_report.py --date 2025-04-20 --summary
PYTHONPATH=. python scripts/status_report.py --date 2025-04-20 --status failed
PYTHONPATH=. python scripts/status_report.py --date 2025-04-20 --source cnn.com
```

---

## Migration Script (one-time)

* ✅ Implemented as `scripts/migrate_status_to_sqlite.py`.
* Migrates legacy batch failure JSONs and slot logs into the new SQLite DB.
* Supports dry-run and CLI root override.

#### **How to run migration:**
```bash
PYTHONPATH=. python scripts/migrate_status_to_sqlite.py --all
```

---

## Status

* [x] Finalized requirements
* [x] Chosen SQLite as backend, stored in `/data/`
* [x] Timezone logic confirmed
* [x] Schema designed
* [x] `status_db.py` module implemented
* [x] Integration in `main_scraper.py` and `rerun_failed_slots.py`
* [x] CLI and migration helpers implemented

---

## Notes

* No concurrency planned (single-threaded writes)
* No versioning or full history required
* Only latest result per `(date, slot, source)` is stored
* This enables visual integrity checks, rerun automation, and future monitoring support

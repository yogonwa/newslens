# Refactor Plan: Unique Snapshot Assignment per Time Slot (NewsLens)

---
**STATUS: COMPLETED**

_All requirements, code, and tests described in this plan have been fully implemented, validated, and are now in production. This document can be archived._
---

## 🎯 Goal

✔️ **COMPLETED:** Each target time slot (e.g., 06:00, 09:00, 12:00, 15:00, 18:00) for a given source and day is assigned a **unique Wayback Machine snapshot**. No visual/analytical duplication in the NewsLens 5x5 grid.

## 🧱 Assumptions

✔️ **COMPLETED:** `process_day()` loops over all sources for a given date.
✔️ **COMPLETED:** Snapshots are fetched for the **entire day** per source.
✔️ **COMPLETED:** Pipeline handles screenshot capture, cropping, S3 upload, headline extraction, and MongoDB persistence.
✔️ **COMPLETED:** Snapshot metadata includes `display_timestamp` and `actual_timestamp`.
✔️ **COMPLETED:** MongoDB schema and frontend display logic do **not need to change**.

## 📦 Required Updates

### ✅ New Utility Function: `assign_unique_snapshots()`

✔️ **COMPLETED:** Implemented in `backend/shared/utils/wayback_assignment.py` and covered by unit tests.

### ✅ Refactored `process_day()`

✔️ **COMPLETED:** Refactored in `main_scraper.py` to use deduplication and unique assignment logic.

### ✅ `process_snapshot_with_metadata()` Template

✔️ **COMPLETED:** Both display and actual timestamps are passed and saved. Logic matches template.

## 📋 Best Practices

✔️ **COMPLETED:** Deduplication is local to each (source, day) batch.
✔️ **COMPLETED:** Always fetch all snapshots first, then assign all 5 slots.
✔️ **COMPLETED:** Windowing is symmetrical and configurable.
✔️ **COMPLETED:** Slots with no snapshot are logged via tracker.
✔️ **COMPLETED:** Structured logging, retry, and error handling are in place.

## 🧪 Manual Verification

✔️ **COMPLETED:** Pipeline has been run and verified. Logs, S3, and Mongo outputs confirm correct deduplication and assignment.
✔️ **FINAL VALIDATION:** Slot key consistency between assignment and lookup is now robust. The pipeline returns results as expected, matching integration test behavior. This resolves the last known production issue.

## 📎 Related References

✔️ **COMPLETED:** All referenced modules and scripts are up to date and compatible.

## 📌 Final Notes

✔️ **COMPLETED:** No frontend or schema changes required. System remains stateless, modular, and scalable.

---

**This refactor is complete, validated in production, and the document is ready to be archived.**

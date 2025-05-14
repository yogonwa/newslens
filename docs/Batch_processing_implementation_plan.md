# Batch Processing Implementation Plan for NewsLens Pipeline

## 🚀 Motivation

Processing all (source, slot) pairs for large date ranges in serial is slow and fragile. Async batch processing:
- Dramatically increases throughput by running multiple jobs concurrently
- Improves resource utilization (CPU, network, browser, DB, S3)
- Isolates failures and makes recovery/resume easy
- Enables robust, scalable, and production-grade scraping

---

## ⚡️ Benefits

| Benefit             | Serial | Batched Async |
|--------------------|:------:|:-------------:|
| Speed/Throughput   |   ❌   |      ✅       |
| Resource Use       |   ❌   |      ✅       |
| Failure Isolation  |   ❌   |      ✅       |
| Monitoring         |   ❌   |      ✅       |
| Resumability       |   ❌   |      ✅       |

---

## 🏗️ Design Overview

- **Each (source, slot) pair is independent** and can be processed in parallel.
- **Concurrency is controlled** by a semaphore (e.g., 3–5 concurrent jobs).
- **Failures are isolated**; the batch continues even if some slots fail.
- **Batch summaries and logs** make monitoring and retry easy.

---

## 🧩 Code Structure

### 1. Batch Processing Function

```python
import asyncio
from datetime import datetime
from typing import List, Dict

async def process_batch(sources: List[Dict], slot_dts_et: List[datetime], times: List[str], wayback, screenshot, s3, db, dry_run, verbose, concurrency: int = 5):
    semaphore = asyncio.Semaphore(concurrency)
    failed_snapshots = []
    summary = {"total": 0, "success": 0, "fail": 0, "failures": []}

    async def safe_process(source, slot_dt_et):
        async with semaphore:
            slot_dt_utc = et_to_utc(slot_dt_et)
            snapshot_data = await wayback.fetch_snapshots_for_day(source["url"], slot_dt_et)
            if not snapshot_data:
                summary["fail"] += 1
                summary.setdefault("failures", []).append({"source": source['id'], "display_timestamp": str(slot_dt_et), "error": "No snapshots found"})
                return
            assignments = assign_unique_snapshots([slot_dt_utc], snapshot_data)
            slot_key = slot_dt_utc.strftime("%H:%M")
            result = assignments.get(slot_key)
            if not result:
                summary["fail"] += 1
                summary.setdefault("failures", []).append({"source": source['id'], "display_timestamp": str(slot_dt_et), "error": "No usable snapshot"})
                return
            wayback_ts, wayback_url = result
            try:
                await process_snapshot_with_metadata(source, slot_dt_et, wayback_url, wayback_ts, screenshot, s3, db, dry_run, verbose)
                summary["success"] += 1
            except Exception as e:
                summary["fail"] += 1
                summary.setdefault("failures", []).append({"source": source['id'], "display_timestamp": str(slot_dt_et), "error": str(e)})

    tasks = [
        safe_process(source, slot_dt_et)
        for source in sources
        for slot_dt_et in slot_dts_et
    ]
    summary["total"] = len(tasks)
    await asyncio.gather(*tasks)
    return summary
```

### 2. Integrate with Main Pipeline

Replace your nested loop in `run_pipeline` with a call to `process_batch`:

```python
async def run_pipeline(start_date, end_date, times, dry_run, verbose):
    times = times or DEFAULT_CAPTURE_TIMES
    end_date = end_date or start_date
    wayback = WaybackFetcher()
    screenshot = ScreenshotService()
    s3 = S3Service() if not dry_run else None
    db = db_ops if not dry_run else None
    try:
        current = start_date
        while current <= end_date:
            slot_dts_et = [datetime.combine(current.date(), datetime.strptime(t, "%H:%M").time()) for t in times]
            summary = await process_batch(
                SOURCES, slot_dts_et, times, wayback, screenshot, s3, db, dry_run, verbose, concurrency=5
            )
            logger.info(f"Batch summary for {current.date()}: {summary}")
            current += timedelta(days=1)
    finally:
        # Cleanup as before
        ...
```

---

## 🛡️ Error Handling & Monitoring

- **Each slot is isolated:** One failure does not stop the batch.
- **Failures are logged** with source, timestamp, and error.
- **Batch summary** is logged after each run.
- **Can easily retry failed slots** by rerunning the batch for those slots.

---

## ⚙️ Operational Recommendations

- **Start with a small date range and low concurrency** to confirm stability.
- **Monitor resource usage** (browser, DB, S3, CPU, RAM).
- **Scale up concurrency** as confidence grows.
- **Keep logs for each batch** for audit and troubleshooting.
- **Resume from last successful batch** if interrupted.

---

## 📝 Next Steps

1. Implement `process_batch` as above.
2. Integrate with your main pipeline.
3. Test with a small date range and low concurrency.
4. Monitor and tune as needed.
5. Document your process and results for future reproducibility.

---

**This plan will make your NewsLens pipeline faster, more robust, and easier to operate at scale.** 
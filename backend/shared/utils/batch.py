import asyncio
from backend.shared.utils.timezone import et_to_utc
from backend.shared.utils.wayback_assignment import assign_unique_snapshots

async def process_batch(sources, slot_dts_et, times, wayback, screenshot, s3, db, dry_run, verbose, process_snapshot_fn, concurrency=5):
    """
    Process all (source, slot) pairs for a given day in parallel with concurrency control.
    process_snapshot_fn: function to process a single (source, slot) pair.
    Returns a summary dict with total, success, fail, and failures.
    """
    semaphore = asyncio.Semaphore(concurrency)
    summary = {"total": 0, "success": 0, "fail": 0, "failures": []}

    async def safe_process(source, slot_dt_et):
        async with semaphore:
            slot_dt_utc = et_to_utc(slot_dt_et)
            try:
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
                await process_snapshot_fn(source, slot_dt_et, wayback_url, wayback_ts, screenshot, s3, db, dry_run, verbose)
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
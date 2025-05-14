import json
import asyncio
from datetime import datetime
from backend.config import SOURCES
from backend.scrapers.wayback.fetcher import WaybackFetcher
from backend.scrapers.screenshot_service import ScreenshotService
from backend.services.s3_service import S3Service
from backend.db.operations import db_ops
from main_scraper import process_snapshot_with_metadata
from backend.shared.utils.wayback_assignment import assign_unique_snapshots
from backend.shared.utils.timezone import et_to_utc

# Utility to look up a source config by its ID
def get_source_by_id(source_id):
    for s in SOURCES:
        if s["id"] == source_id:
            return s
    raise ValueError(f"Source {source_id} not found in SOURCES")

async def rerun_failures(failures_path, dry_run=False, verbose=True):
    """
    Rerun failed (source, slot) pairs from a batch failures JSON file.
    - failures_path: Path to the JSON file exported by the batch process.
    - dry_run: If True, do not write to S3/DB. If False, perform full pipeline.
    - verbose: Enable detailed logging.
    """
    # Load failures from file
    with open(failures_path) as f:
        failures = json.load(f)
    if not failures:
        print("No failures to rerun.")
        return

    # Initialize services (reuse for all reruns)
    wayback = WaybackFetcher()
    screenshot = ScreenshotService()
    s3 = S3Service() if not dry_run else None
    db = db_ops if not dry_run else None

    for fail in failures:
        source = get_source_by_id(fail["source"])
        slot_dt_et = datetime.fromisoformat(fail["display_timestamp"])
        print(f"\n--- Rerunning {source['id']} at {slot_dt_et} ---")
        # Fetch all snapshots for this slot
        slot_dt_utc = et_to_utc(slot_dt_et)
        snapshot_data = await wayback.fetch_snapshots_for_day(source["url"], slot_dt_et)
        if not snapshot_data:
            print(f"No snapshots found for {source['id']} at {slot_dt_et}")
            continue
        # Assign unique snapshot for this slot
        assignments = assign_unique_snapshots([slot_dt_utc], snapshot_data)
        slot_key = slot_dt_utc.strftime("%H:%M")
        result = assignments.get(slot_key)
        if not result:
            print(f"No usable snapshot for {source['id']} at {slot_dt_et}")
            continue
        wayback_ts, wayback_url = result
        try:
            await process_snapshot_with_metadata(
                source, slot_dt_et, wayback_url, wayback_ts, screenshot, s3, db, dry_run, verbose
            )
            print(f"[OK] {source['id']} {slot_dt_et} rerun complete.")
        except Exception as e:
            print(f"[FAIL] {source['id']} {slot_dt_et} rerun failed: {e}")

if __name__ == "__main__":
    # Path to the failures file (edit as needed)
    failures_file = "batch_failures_2025-04-21.json"
    # Run in full mode (not dry-run) by default
    asyncio.run(rerun_failures(failures_file, dry_run=False, verbose=True)) 
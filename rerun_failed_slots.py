import argparse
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
from backend.status import status_db
import sys

# Utility to look up a source config by its ID
def get_source_by_id(source_id):
    for s in SOURCES:
        if s["id"] == source_id:
            return s
    raise ValueError(f"Source {source_id} not found in SOURCES")

def parse_slot_to_et(row):
    dt = datetime.strptime(f"{row['date']} {row['slot']}", "%Y-%m-%d %H:%M")
    return dt  # Local ET input for your pipeline

async def rerun_failures(failures, dry_run=False, verbose=True):
    """
    Rerun failed (source, slot) pairs from the scrape_status DB.
    - failures: List of dicts from status_db.get_failed_slots
    - dry_run: If True, do not write to S3/DB. If False, perform full pipeline.
    - verbose: Enable detailed logging.
    """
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
        slot_dt_et = parse_slot_to_et(fail)
        slot_dt_utc = et_to_utc(slot_dt_et)
        print(f"\n--- Rerunning {source['id']} at {slot_dt_et} ---")
        try:
            snapshot_data = await wayback.fetch_snapshots_for_day(source["url"], slot_dt_et)
            if not snapshot_data:
                print(f"No snapshots found for {source['id']} at {slot_dt_et}")
                if not dry_run:
                    status_db.record_status(
                        date=slot_dt_utc.date().isoformat(),
                        slot=slot_dt_utc.strftime('%H:%M'),
                        source=source['id'],
                        status="failed",
                        last_attempt_time=datetime.utcnow().isoformat(),
                        actual_capture_time=None,
                        error_message="No snapshots found",
                        last_failed_stage="wayback_fetch"
                    )
                continue
            assignments = assign_unique_snapshots([slot_dt_utc], snapshot_data)
            slot_key = slot_dt_utc.strftime("%H:%M")
            result = assignments.get(slot_key)
            if not result:
                print(f"No usable snapshot for {source['id']} at {slot_dt_et}")
                if not dry_run:
                    status_db.record_status(
                        date=slot_dt_utc.date().isoformat(),
                        slot=slot_dt_utc.strftime('%H:%M'),
                        source=source['id'],
                        status="failed",
                        last_attempt_time=datetime.utcnow().isoformat(),
                        actual_capture_time=None,
                        error_message="No usable snapshot",
                        last_failed_stage="wayback_assign"
                    )
                continue
            wayback_ts, wayback_url = result
            try:
                await process_snapshot_with_metadata(
                    source, slot_dt_et, wayback_url, wayback_ts, screenshot, s3, db, dry_run, verbose
                )
                print(f"[OK] {source['id']} {slot_dt_et} rerun complete.")
                if not dry_run:
                    status_db.record_status(
                        date=slot_dt_utc.date().isoformat(),
                        slot=slot_dt_utc.strftime('%H:%M'),
                        source=source['id'],
                        status="success",
                        last_attempt_time=datetime.utcnow().isoformat(),
                        actual_capture_time=None,
                        error_message=None,
                        last_failed_stage=None
                    )
            except Exception as e:
                print(f"[FAIL] {source['id']} {slot_dt_et} rerun failed: {e}")
                if not dry_run:
                    status_db.record_status(
                        date=slot_dt_utc.date().isoformat(),
                        slot=slot_dt_utc.strftime('%H:%M'),
                        source=source['id'],
                        status="failed",
                        last_attempt_time=datetime.utcnow().isoformat(),
                        actual_capture_time=None,
                        error_message=str(e),
                        last_failed_stage="pipeline"
                    )
        except Exception as e:
            print(f"[FAIL] {source['id']} {slot_dt_et} rerun failed: {e}")
            if not dry_run:
                status_db.record_status(
                    date=slot_dt_utc.date().isoformat(),
                    slot=slot_dt_utc.strftime('%H:%M'),
                    source=source['id'],
                    status="failed",
                    last_attempt_time=datetime.utcnow().isoformat(),
                    actual_capture_time=None,
                    error_message=str(e),
                    last_failed_stage="wayback_fetch"
                )

def parse_args():
    parser = argparse.ArgumentParser(description="Rerun failed scrapes from scrape_status DB.")
    parser.add_argument("--start", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end", required=True, help="End date (YYYY-MM-DD)")
    parser.add_argument("--dry-run", action="store_true", help="Do not write to S3/DB")
    parser.add_argument("--verbose", action="store_true", help="Enable detailed logging")
    return parser.parse_args()

if __name__ == "__main__":
    args = parse_args()
    failures = status_db.get_failed_slots((args.start, args.end))
    try:
        asyncio.run(rerun_failures(failures, dry_run=args.dry_run, verbose=args.verbose))
    except Exception as e:
        print(f"[ERROR] {e}")
        sys.exit(1) 
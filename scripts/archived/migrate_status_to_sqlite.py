import os
import sys
import glob
import json
from datetime import datetime
from loguru import logger
from backend.status import status_db

import argparse

# CLI root override
def get_project_root(cli_root=None):
    if cli_root:
        return os.path.abspath(cli_root)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def migrate_batch_failures(project_root, dry_run=False):
    """Migrate all batch_failures_*.json files to the status DB."""
    pattern = os.path.join(project_root, 'batch_failures_*.json')
    files = glob.glob(pattern)
    logger.info(f"Found {len(files)} batch_failures_*.json files in {project_root}.")
    total, success_count, fail_count = 0, 0, 0
    for file in files:
        with open(file) as f:
            failures = json.load(f)
        file_success, file_fail = 0, 0
        for fail in failures:
            total += 1
            try:
                slot_dt = datetime.fromisoformat(fail["display_timestamp"])
                error_msg = fail.get("error", "")
                # Heuristic for failed stage
                stage = "wayback_fetch"
                if "screenshot" in error_msg:
                    stage = "screenshot"
                elif "crop" in error_msg:
                    stage = "crop"
                elif "extract" in error_msg:
                    stage = "extract"
                elif "upload" in error_msg:
                    stage = "upload"
                elif "MongoDB" in error_msg or "save" in error_msg:
                    stage = "save"
                # Default is wayback_fetch if not matched
                if not dry_run:
                    status_db.record_status(
                        date=slot_dt.date().isoformat(),
                        slot=slot_dt.strftime('%H:%M'),
                        source=fail["source"],
                        status="failed",
                        last_attempt_time=datetime.utcnow().isoformat(),
                        actual_capture_time=None,
                        error_message=error_msg,
                        last_failed_stage=stage
                    )
                    logger.info("Migrated batch failure", extra={
                        "source": fail["source"],
                        "slot": fail["display_timestamp"],
                        "status": "failed",
                        "stage": stage,
                        "origin": "batch_failures"
                    })
                else:
                    logger.debug(f"[DRY RUN] Would record: {fail['source']} at {fail['display_timestamp']} stage={stage}")
                file_success += 1
            except Exception as e:
                logger.error(f"Failed to migrate failure from {file}: {e}")
                file_fail += 1
        logger.success(f"Migrated {file_success}/{len(failures)} records from {file}")
        success_count += file_success
        fail_count += file_fail
    logger.success(f"Total migrated from batch_failures: {success_count} succeeded, {fail_count} failed, {total} total.")

def migrate_failures_batch(project_root, dry_run=False):
    """Migrate all failures_batch_*.json files to the status DB."""
    pattern = os.path.join(project_root, 'failures_batch_*.json')
    files = glob.glob(pattern)
    logger.info(f"Found {len(files)} failures_batch_*.json files in {project_root}.")
    total, success_count, fail_count = 0, 0, 0
    for file in files:
        with open(file) as f:
            failures = json.load(f)
        file_success, file_fail = 0, 0
        for fail in failures:
            total += 1
            try:
                slot_dt = datetime.fromisoformat(fail["display_timestamp"])
                status = fail.get("status", "failed")
                stage = fail.get("failed_stage", None)
                if not dry_run:
                    status_db.record_status(
                        date=slot_dt.date().isoformat(),
                        slot=slot_dt.strftime('%H:%M'),
                        source=fail["source"],
                        status=status,
                        last_attempt_time=datetime.utcnow().isoformat(),
                        actual_capture_time=None,
                        error_message=fail.get("error", None),
                        last_failed_stage=stage
                    )
                    logger.info("Migrated batch", extra={
                        "source": fail["source"],
                        "slot": fail["display_timestamp"],
                        "status": status,
                        "stage": stage,
                        "origin": "failures_batch"
                    })
                else:
                    logger.debug(f"[DRY RUN] Would record: {fail['source']} at {fail['display_timestamp']} stage={stage}")
                file_success += 1
            except Exception as e:
                logger.error(f"Failed to migrate batch from {file}: {e}")
                file_fail += 1
        logger.success(f"Migrated {file_success}/{len(failures)} records from {file}")
        success_count += file_success
        fail_count += file_fail
    logger.success(f"Total migrated from failures_batch: {success_count} succeeded, {fail_count} failed, {total} total.")

def migrate_slot_status_log(project_root, dry_run=False):
    """Migrate all entries from slot_status_log.json to the status DB."""
    log_path = os.path.join(project_root, 'slot_status_log.json')
    if not os.path.exists(log_path):
        logger.warning("slot_status_log.json not found, skipping.")
        return
    with open(log_path) as f:
        log = json.load(f)
    logger.info(f"Found {len(log)} entries in slot_status_log.json.")
    total, success_count, fail_count = 0, 0, 0
    for entry in log:
        try:
            slot_dt = datetime.fromisoformat(entry["slot_datetime"])
            status = entry.get("status", "failed")
            stage = entry.get("failed_stage", None)
            if not dry_run:
                status_db.record_status(
                    date=slot_dt.date().isoformat(),
                    slot=slot_dt.strftime('%H:%M'),
                    source=entry["source_id"],
                    status=status,
                    last_attempt_time=entry.get("timestamp", datetime.utcnow().isoformat()),
                    actual_capture_time=None,
                    error_message=entry.get("error_message", None),
                    last_failed_stage=stage
                )
                logger.info("Migrated slot log", extra={
                    "source": entry['source_id'],
                    "slot": entry['slot_datetime'],
                    "status": status,
                    "stage": stage,
                    "origin": "slot_status_log"
                })
            else:
                logger.debug(f"[DRY RUN] Would record: {entry['source_id']} at {entry['slot_datetime']} stage={stage}")
            success_count += 1
        except Exception as e:
            logger.error(f"Failed to migrate slot log entry: {e}")
            fail_count += 1
        total += 1
    logger.success(f"Migrated {success_count}/{total} records from slot_status_log.json ({fail_count} failed)")

def main():
    parser = argparse.ArgumentParser(description="Migrate scrape status data to SQLite status DB.")
    parser.add_argument('--batch-failures', action='store_true', help='Migrate batch_failures_*.json files')
    parser.add_argument('--failures-batch', action='store_true', help='Migrate failures_batch_*.json files')
    parser.add_argument('--slot-status-log', action='store_true', help='Migrate slot_status_log.json')
    parser.add_argument('--all', action='store_true', help='Migrate all sources (default)')
    parser.add_argument('--dry-run', action='store_true', help='Dry run (no DB writes)')
    parser.add_argument('--root', type=str, default=None, help='Override project root for input files')
    args = parser.parse_args()

    project_root = get_project_root(args.root)
    logger.info(f"Using PROJECT_ROOT: {project_root}")

    if not any([args.batch_failures, args.failures_batch, args.slot_status_log, args.all]):
        args.all = True

    if args.all or args.batch_failures:
        migrate_batch_failures(project_root, dry_run=args.dry_run)
    if args.all or args.failures_batch:
        migrate_failures_batch(project_root, dry_run=args.dry_run)
    if args.all or args.slot_status_log:
        migrate_slot_status_log(project_root, dry_run=args.dry_run)

if __name__ == "__main__":
    main() 
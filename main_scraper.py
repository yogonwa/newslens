"""
main_scraper.py

Orchestrates the full NewsLens scraping pipeline:
Wayback snapshot fetch → Screenshot → Crop → Headline Extraction → S3 Upload → MongoDB Save.

Run with CLI options for date range, times, and dry-run mode.
See README.md for usage and docs/Scraper_Refactor.md for architecture.
"""
import asyncio
import click
from datetime import datetime, timedelta
from backend.config import SOURCES, DEFAULT_CAPTURE_TIMES, get_config
from backend.scrapers.wayback.fetcher import WaybackFetcher
from backend.scrapers.screenshot_service import ScreenshotService
from backend.scrapers.extractors.headline_extractors import get_extractor
from backend.services.s3_service import S3Service
from backend.db.operations import db_ops
from backend.scrapers.crop_rules import get_cropper
from io import BytesIO
from PIL import Image
from loguru import logger
import sys
import os
from dotenv import load_dotenv
from pathlib import Path
from backend.db.connection import db_connection
from backend.shared.utils.timezone import et_to_utc
from backend.shared.utils.wayback_assignment import assign_unique_snapshots
import json
from backend.shared.utils.batch import process_batch
from backend.status import status_db

load_dotenv()
get_config()

@click.command()
@click.option('--start-date', type=click.DateTime(formats=["%Y-%m-%d"]), required=False, help="Start date (YYYY-MM-DD, defaults to 2025-04-18)")
@click.option('--end-date', type=click.DateTime(formats=["%Y-%m-%d"]), help="End date (YYYY-MM-DD, defaults to start-date)")
@click.option('--times', type=click.STRING, multiple=True, help="Times to capture (HH:MM, 24h format)")
@click.option('--dry-run', is_flag=True, help="Skip DB and S3 operations")
@click.option('--verbose', is_flag=True, help="Enable detailed logging")
def main(start_date, end_date, times, dry_run, verbose):
    """
    CLI entrypoint for the NewsLens scraping pipeline.
    Configures logging and runs the async pipeline.
    """
    # Default to 2025-04-18 if not specified
    if not start_date:
        start_date = datetime(2025, 4, 18)
    # Configure loguru logger
    logger.remove()
    logger.add(sys.stderr, level="DEBUG" if verbose else "INFO", format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}")
    asyncio.run(run_pipeline(start_date, end_date, times, dry_run, verbose))

async def run_pipeline(start_date, end_date, times, dry_run, verbose):
    """
    Main async pipeline runner. Iterates over all sources, dates, and timeslots using batch processing.
    Handles orchestration, error logging, and resource cleanup.
    """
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
                SOURCES, slot_dts_et, times, wayback, screenshot, s3, db, dry_run, verbose, process_snapshot_with_metadata, concurrency=5
            )
            logger.info(f"Batch summary for {current.date()}: {summary}")
            # Auto-export failures to JSON file
            failures_path = f"batch_failures_{current.date()}.json"
            try:
                with open(failures_path, "w") as f:
                    json.dump(summary["failures"], f, indent=2)
                logger.info(f"Exported batch failures to {failures_path}")
            except Exception as e:
                logger.error(f"Failed to export batch failures: {e}")
            current += timedelta(days=1)
    finally:
        try:
            await screenshot.cleanup()
            logger.info("ScreenshotService resources cleaned up.")
        except Exception as e:
            logger.error(f"Error during ScreenshotService cleanup: {e}")
        try:
            db_connection.close()
            logger.info("MongoDB connection closed.")
        except Exception as e:
            logger.error(f"Error during MongoDB connection cleanup: {e}")

async def process_snapshot_with_metadata(source, display_dt_et, wayback_url, wayback_ts, screenshot, s3, db, dry_run, verbose):
    """
    Runs the full pipeline for a single source and time slot, given explicit Wayback URL and timestamp.
    """
    context = {"source": source['id'], "display_timestamp": str(display_dt_et)}
    slot_dt_utc = et_to_utc(display_dt_et)
    attempt_type = "initial"
    status = "success"
    failed_stage = None
    error_message = None
    # 1. Load page and capture screenshot/HTML using ScreenshotService
    logger.info("Loading page and capturing screenshot/HTML", extra={**context, "stage": "screenshot"})
    image_bytesio, html = None, None
    banner_present = None
    try:
        if source['id'] == 'foxnews':
            image_html_result = await screenshot.capture(wayback_url, return_html=True, return_banner=True)
            if image_html_result is None or image_html_result[0] is None or image_html_result[1] is None:
                logger.warning("Screenshot or HTML capture failed", extra={**context, "stage": "screenshot", "status": "fail"})
                status = "failed"
                failed_stage = "screenshot"
                error_message = "Screenshot or HTML capture failed"
                return
            image_bytesio, html, banner_present = image_html_result
        else:
            image_html_result = await screenshot.capture(wayback_url, return_html=True)
            if image_html_result is None or image_html_result[0] is None or image_html_result[1] is None:
                logger.warning("Screenshot or HTML capture failed", extra={**context, "stage": "screenshot", "status": "fail"})
                status = "failed"
                failed_stage = "screenshot"
                error_message = "Screenshot or HTML capture failed"
                return
            image_bytesio, html = image_html_result
    except Exception as e:
        logger.error(f"ScreenshotService failed: {e}", extra={**context, "stage": "screenshot", "status": "error", "error_message": str(e)})
        status = "failed"
        failed_stage = "screenshot"
        error_message = str(e)
        return
    image_bytesio.seek(0)

    # 2. Crop image using modular factory
    logger.info("Cropping image", extra={**context, "stage": "crop"})
    cropper = get_cropper(source['id'])
    image = Image.open(image_bytesio)
    try:
        if source['id'] == 'foxnews':
            cropped_img, crop_meta = cropper.crop(image, banner_present=banner_present)
        else:
            cropped_img, crop_meta = cropper.crop(image)
    except Exception as e:
        logger.error(f"Cropping failed: {e}", extra={**context, "stage": "crop", "status": "error", "error_message": str(e)})
        status = "failed"
        failed_stage = "crop"
        error_message = str(e)
        if not dry_run:
            status_db.record_status(
                date=slot_dt_utc.date().isoformat(),
                slot=slot_dt_utc.strftime('%H:%M'),
                source=source['id'],
                status=status,
                last_attempt_time=datetime.utcnow().isoformat(),
                actual_capture_time=wayback_ts,
                error_message=error_message,
                last_failed_stage=failed_stage
            )
        return

    # 3. Extract headlines from HTML using BeautifulSoup-based extractor
    logger.info("Extracting headlines", extra={**context, "stage": "extract"})
    extractor = get_extractor(source['id'])
    headlines = []
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, "html.parser")
        base_url = source.get('url', '')
        if extractor:
            headlines = extractor.extract_headlines(soup, base_url=base_url)
            logger.info(f"Extracted {len(headlines)} headlines", extra={**context, "stage": "extract", "headlines_found": len(headlines)})
        else:
            logger.warning("No extractor found", extra={**context, "stage": "extract", "status": "no_extractor"})
    except Exception as e:
        logger.error(f"Headline extraction failed: {e}", extra={**context, "stage": "extract", "status": "error", "error_message": str(e)})
        status = "failed"
        failed_stage = "extract"
        error_message = str(e)
        if not dry_run:
            status_db.record_status(
                date=slot_dt_utc.date().isoformat(),
                slot=slot_dt_utc.strftime('%H:%M'),
                source=source['id'],
                status=status,
                last_attempt_time=datetime.utcnow().isoformat(),
                actual_capture_time=wayback_ts,
                error_message=error_message,
                last_failed_stage=failed_stage
            )
        return

    # 4. Upload cropped image to S3 (sync)
    logger.info("Uploading cropped image to S3", extra={**context, "stage": "upload"})
    s3_url = None
    if not dry_run and s3:
        output_bytes = BytesIO()
        cropped_img.save(output_bytes, format="JPEG", quality=95)
        output_bytes.seek(0)
        try:
            s3_url = s3.upload_bytes(output_bytes.getvalue(), f"{source['id']}_{display_dt_et.strftime('%Y%m%d%H%M')}.jpg", content_type="image/jpeg")
            logger.info("Image uploaded to S3", extra={**context, "stage": "upload", "status": "success", "s3_url": s3_url})
        except Exception as e:
            logger.error(f"S3 upload failed: {e}", extra={**context, "stage": "upload", "status": "error", "error_message": str(e)})
            status = "failed"
            failed_stage = "upload"
            error_message = str(e)
            status_db.record_status(
                date=slot_dt_utc.date().isoformat(),
                slot=slot_dt_utc.strftime('%H:%M'),
                source=source['id'],
                status=status,
                last_attempt_time=datetime.utcnow().isoformat(),
                actual_capture_time=wayback_ts,
                error_message=error_message,
                last_failed_stage=failed_stage
            )
            return

    # 5. Save snapshot document to MongoDB (sync)
    logger.info("Saving snapshot to MongoDB", extra={**context, "stage": "save"})
    if not dry_run and db:
        try:
            from backend.db.models import HeadlineDocument, Headline, Screenshot, DocumentHeadlineMetadata
            from bson import ObjectId
            # Convert extracted headline dicts to Headline objects
            headline_objs = [
                Headline(
                    text=h.get("headline", ""),
                    type="main",  # You may want to improve this if extractor provides type
                    position=i+1
                ) for i, h in enumerate(headlines)
            ]
            # Build Screenshot object
            screenshot_obj = Screenshot(
                url=s3_url or "",
                format="jpeg",
                size=output_bytes.getbuffer().nbytes if not dry_run and s3 else 0,
                dimensions={"width": cropped_img.width, "height": cropped_img.height},
                wayback_url=wayback_url
            )
            # Build DocumentHeadlineMetadata object
            metadata_obj = DocumentHeadlineMetadata(
                page_title=source.get("name", ""),
                url=wayback_url,
                user_agent="NewsLensBot/0.1",  # Or pull from config
                time_difference=0,  # Could be calculated if needed
                confidence="high",  # Placeholder
                collection_method="main_scraper",
                status="success"
            )
            doc = HeadlineDocument(
                short_id=source['short_id'],
                display_timestamp=display_dt_et,
                actual_timestamp=datetime.strptime(wayback_ts, "%Y%m%d%H%M%S"),
                headlines=headline_objs,
                screenshot=screenshot_obj,
                metadata=metadata_obj
            )
            db.add_headline(doc)
            logger.info("Snapshot saved to MongoDB", extra={**context, "stage": "save", "status": "success"})
        except Exception as e:
            logger.error(f"MongoDB save failed: {e}", extra={**context, "stage": "save", "status": "error", "error_message": str(e)})
            status = "failed"
            failed_stage = "save"
            error_message = str(e)
            status_db.record_status(
                date=slot_dt_utc.date().isoformat(),
                slot=slot_dt_utc.strftime('%H:%M'),
                source=source['id'],
                status=status,
                last_attempt_time=datetime.utcnow().isoformat(),
                actual_capture_time=wayback_ts,
                error_message=error_message,
                last_failed_stage=failed_stage
            )
            return

    print(f"[OK] {source['name']} {display_dt_et} processed.")
    if not dry_run:
        status_db.record_status(
            date=slot_dt_utc.date().isoformat(),
            slot=slot_dt_utc.strftime('%H:%M'),
            source=source['id'],
            status=status,
            last_attempt_time=datetime.utcnow().isoformat(),
            actual_capture_time=wayback_ts,
            error_message=error_message,
            last_failed_stage=failed_stage
        )

if __name__ == "__main__":
    main() 
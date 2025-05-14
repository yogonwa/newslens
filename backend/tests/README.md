# Backend Test Suite

This directory contains unit, integration, and end-to-end tests for the backend services of the NewsLens project.

## Structure

- `unit/`: Fast, isolated unit tests (pure logic, mocks, no I/O)
  - `test_screenshot_service_unit.py`: Unit test for ScreenshotService (uses mocks, no file output)
  - `test_headline_extractors.py`: Headline extraction logic
  - `test_fetcher.py`: Wayback fetcher unit test
- `integration/`: Integration tests (real images, real Playwright, DB, S3, etc.)
  - `test_crop_rules_integration.py`: Cropper logic and visual output integration test (uses real static images, outputs cropped images for inspection)
  - `test_screenshot_capture_integration.py`: Integration test for real Playwright screenshot capture (saves full-page screenshots from real URLs)
  - `test_fetcher_integration.py`: Wayback fetcher integration test
  - `test_mongodb_crud.py`: MongoDB CRUD and schema validation
  - `s3_service_test.py`, `s3_env_test.py`: S3 upload and environment tests
- `e2e/`: End-to-end tests (full pipeline, multi-service, outputs for manual/visual QA)
  - `test_screenshot_crop_pipeline.py`: Full E2E pipeline test—captures screenshot from URL, applies cropper, saves both uncropped and cropped images (no DB/S3 interaction). **Fox News cropper now uses banner detection to produce a 3000x2000 output, and this is checked in the test.**
  - `test_e2e_pipeline.py`: Full pipeline integration test (includes DB/S3, full workflow)
- `images/`: Test fixture images (do not delete)
- `crop_outputs/`: Cropped image outputs for visual inspection (from cropper integration test)
- `outputs/`: Uncropped and cropped outputs from full pipeline screenshot/crop test
- `fixtures/`: HTML and other test fixtures
- `archived/test_modern_croppers.py`: Modern cropper integration test for all 5 sources (see below)
- `../../scripts/generate_presigned_url.py`: Utility to generate S3 pre-signed URLs for test/e2e outputs
- **S3Service:** See `backend/services/s3_service.py` for robust, extensible S3 access methods, including metadata-aware listing for time-based filtering.

## Running Tests

Pytest will recursively discover tests in all subfolders by default.

1. **Install dependencies:**
   - Activate your virtual environment
   - `pip install -r requirements.txt`
   - `python -m playwright install`
2. **Set up environment:**
   - Copy `.env.example` to `.env` and fill in required values
3. **Run all tests:**
   - `pytest backend/tests`
4. **Run only unit tests:**
   - `pytest backend/tests/unit`
5. **Run only integration tests:**
   - `pytest backend/tests/integration`
6. **Run only e2e tests:**
   - `pytest backend/tests/e2e`
7. **Run a specific test:**
   - `pytest backend/tests/integration/test_crop_rules_integration.py`
   - `pytest backend/tests/e2e/test_screenshot_crop_pipeline.py`

## Fox News Cropper Banner Detection

- The Fox News cropper now uses banner detection from the screenshot service to determine cropping logic:
  - If a banner is detected, the cropper removes the banner region and stitches header and body to produce a 3000x2000 output.
  - If no banner is detected, the cropper outputs the top 2000px (header + body) as a single region.
- The E2E pipeline test for Fox News (`test_screenshot_crop_pipeline.py`) checks that the cropped output is always 3000x2000 pixels, regardless of banner presence.

## Archived/Modern Cropper Integration Test

- **Script:** `scripts/archived/test_modern_croppers.py`
- **Description:** Runs the modern screenshot and cropper pipeline for all 5 major sources (CNN, Fox News, NYT, USA Today, Washington Post) using Wayback URLs. Saves both the full screenshot and cropped output for each source in the `temp/` directory for visual inspection.
- **Run with:**
  ```bash
  PYTHONPATH=. python scripts/archived/test_modern_croppers.py
  ```
- **Outputs:**
  - `temp/{source}_modern.jpg` (full screenshot)
  - `temp/{source}_modern_cropped.jpg` (cropped image)

## S3 Pre-signed URL Utility

- **Script:** `scripts/generate_presigned_url.py`
- **Description:** Generates pre-signed S3 URLs for recent test/e2e JPEGs for browser-based visual inspection. Useful for sharing or reviewing outputs stored in S3 after E2E pipeline runs. Uses the new `S3Service.list_files_with_metadata` method for robust, time-based filtering.
- **Run with:**
  ```bash
  PYTHONPATH=. python scripts/generate_presigned_url.py [--minutes 60]
  ```
  - `--minutes`: Time window in minutes to look back for files (default: 60)
  - URLs are valid for 10 minutes by default.
- **Outputs:**
  - Prints pre-signed URLs for all recent test/e2e JPEGs to the console, including last modified time.

- **S3Service Extension:**
  - `list_files_with_metadata(prefix, suffix)`: Returns a list of dicts with S3 key and last modified time for all files under a given prefix and optional suffix. Enables time-based filtering and extensible S3 queries for E2E and other workflows.

## Headline Extraction Inspection Script

- **Script:** `scripts/inspect_headlines.py`
- **Description:** Fetches Wayback URLs for all 5 major sources and prints the extracted headlines using the standardized extractor interface. Useful for manual/visual validation of headline extraction logic.
- **Run with:**
  ```bash
  PYTHONPATH=. python scripts/inspect_headlines.py
  ```
- **Outputs:**
  - Prints extracted headlines for each source to the console for review.

## Outputs
- Screenshot/cropper integration tests save files as `outputs/uncropped_{source}.jpg` and `outputs/cropped_{source}.jpg` (full pipeline), or `crop_outputs/{cropper}_{image}.jpg` (cropper integration).

## Integration Tests
- **Integration tests** verify that the fetcher and deduplication logic assign unique Wayback snapshots to each time slot for a given day/source.

## E2E Tests
- **E2E tests** ensure the full pipeline (fetch, deduplicate, crop, upload) produces unique images per slot and that no two slots use the same snapshot.
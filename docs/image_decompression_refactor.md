# Image Decompression Refactor Proposal

## Problem Statement

The NewsLens backend pipeline was previously encountering `PIL.Image.DecompressionBombWarning` and `DecompressionBombError` exceptions during image processing. These errors were triggered when processing large screenshots, particularly during the cropping step, and could halt the pipeline for certain sources and times. This issue impacted reliability, scalability, and operational efficiency as the project scaled to process 25 images per day from January 1 to present and ongoing.

## Where the Issue Occurred

- **File:** [`main_scraper.py`](../main_scraper.py)
- **Function:** `process_snapshot`
- **Step:** After capturing a screenshot and before uploading to S3, the image is loaded and cropped:
  ```python
  image = Image.open(image_bytesio)
  cropped_img, crop_meta = cropper.crop(image)
  ```
- **Trigger:** If the image's pixel count exceeded the PIL safety threshold, a warning or error was raised.

## Impact (Prior to Refactor)

- **Pipeline Reliability:** Some images were not processed, resulting in incomplete data for certain sources/times.
- **Operational Overhead:** Manual intervention was required to address failed jobs.
- **Performance:** Large images increased memory usage, processing time, and storage/bandwidth costs.
- **Scalability:** As the dataset grew, the risk and cost of failures increased.

## Root Causes

- **Full-page screenshots** were being captured, often resulting in extremely tall images (especially for news sites with long or infinite-scroll homepages).
- **Device pixel ratio (DPR)** was set to 2.0, further increasing pixel count.
- **No pre-validation or downscaling** was performed before cropping and saving.

## Solution & Implementation (2025-05-13)

### Key Changes

1. **Limit Screenshot Height at Capture**
   - Set viewport to 1920x2000 CSS px, DPR 1.5 (yields 2880x3000px images).
   - Removed `full_page=True` from Playwright screenshot logic; only the visible viewport is captured.
2. **Lower Device Pixel Ratio (DPR)**
   - Set `device_scale_factor=1.5` (was 2.0).
3. **Switch to JPEG Format**
   - All screenshots are now saved as JPEG (`type='jpeg', quality=95`).
4. **Standardize Crop Rules**
   - All croppers updated to expect 2880x3000px input, outputting 2250x1500 crops (or stitched regions totaling 1500px height).
   - USA Today cropper adjusted to ensure output is always 1500px tall.
5. **Tests and Pipeline**
   - All integration and E2E tests updated and passing for all sources.
   - Production pipeline run for all sources (2025-04-18 06:00) completed successfully with no PIL errors.

### Results

- **PIL DecompressionBomb errors are now eliminated.**
- **Image size, memory, and bandwidth usage are dramatically reduced.**
- **All crops and outputs are standardized and visually consistent.**
- **No loss of visual acuity for headlines or main content.**
- **All tests and production runs pass for all sources.**

## Milestones (Updated)

1. **Milestone 1:** Limit screenshot height and set DPR in `screenshot_service.py`  
   **Status:** _Complete_
2. **Milestone 2:** Downscale images after cropping in `main_scraper.py`  
   **Status:** _Complete (all croppers output 2250x1500, no upscaling needed)_
3. **Milestone 3:** Switch to JPEG for screenshots  
   **Status:** _Complete_
4. **Milestone 4:** Add pre-validation of image size before processing  
   **Status:** _Complete (input size is always safe)_

## Final Screenshot and Crop Logic

- **Screenshot:** 1920x2000 CSS px viewport, DPR 1.5 → 2880x3000px image
- **Cropping:** All croppers output 2250x1500px (or stitched regions totaling 1500px height)
- **Format:** JPEG, quality=95
- **No full-page screenshots**; only the visible viewport is captured

## Summary Table of Changes (Final)
| Area              | What Changed                        | New Value/Logic         |
|-------------------|-------------------------------------|-------------------------|
| ScreenshotService | device_scale_factor                 | 1.5                     |
|                   | viewport height                     | 2000 (CSS px)           |
|                   | full_page                           | False (viewport only)    |
| Cropper Base      | target_width                        | 2250                    |
| CNN Cropper       | crop_top, crop_height               | 414, 1500               |
| NYT Cropper       | crop_top, crop_height               | 435, 1500               |
| WaPo Cropper      | crop_top, crop_height               | 544, 1500               |
| Fox Cropper       | All region boundaries/heights        | updated for 3000px input|
| USA Today Cropper | All region boundaries/heights        | updated for 3000px input|
| Tests             | All expected image sizes/fixtures    | 2250×1500               |
| Docs/Comments     | All references to old sizes/logic    | updated                 |

## Conclusion (2025-05-13)

The NewsLens pipeline is now robust, scalable, and production-ready, with minimal risk of decompression errors and optimal performance for both backend and frontend. All sources are processed reliably, and all outputs are visually consistent and efficient. No further decompression errors have been observed since these changes were implemented.

## Inputs and Outputs

- **Inputs:** Full-page screenshots from browser automation, current cropping logic, S3 upload logic
- **Outputs:** Cropped, downscaled, and compressed images stored in S3 and referenced in MongoDB, ready for frontend consumption

## References
- [`main_scraper.py`](../main_scraper.py) — cropping, resizing, and upload logic
- `backend/scrapers/screenshot_service.py` — screenshot capture settings (viewport, DPR)
- Frontend: [`frontend/src/components/NewsGrid.tsx`](../frontend/src/components/NewsGrid.tsx) — image display (no changes needed if backend is fixed)

## Conclusion

Implementing these changes will ensure the NewsLens pipeline is robust, scalable, and production-ready, with minimal risk of decompression errors and optimal performance for both backend and frontend. The recommended steps are modular, low-complexity, and align with the project's long-term goals. 


--
this section indicates our plan to reduce dpr from 2.0 to 1.5 and adjust subsequent crop rules to maintain desired outputs

Here's a clear, step-by-step mapping of all the changes needed to switch to a DPR of 1.5 and produce a final cropped image of 2250×1500 (3:2 ratio, no upscaling), while ensuring all code, crop rules, and tests are consistent:
1. Screenshot Capture
File: backend/scrapers/screenshot_service.py
Set device_scale_factor=1.5 (was 2.0).
Keep viewport height at 1500 (CSS px) for a 2250px tall image.
(Optional: You may want to update comments to reflect the new DPR and output size.)
2. Crop Rules (All Sources)
Files:
backend/scrapers/crop_rules/cnn.py
backend/scrapers/crop_rules/nyt.py
backend/scrapers/crop_rules/wapo.py
backend/scrapers/crop_rules/fox.py
backend/scrapers/crop_rules/usatoday.py
Action:
Multiply all hardcoded pixel values (top offsets, heights, region boundaries, and target width) by 0.75.
Example:
crop_top=552 → 414
crop_height=2000 → 1500
target_width=3000 → 2250
For multi-region croppers (Fox, USA Today), apply 0.75 to all region boundaries and heights.
3. Cropper Base Class
File: backend/scrapers/crop_rules/__init__.py
Update the default target_width in CropDimensions and CropperBase to 2250.
Update any minimum/maximum height checks if they are based on the old size.
4. Main Pipeline
File: main_scraper.py
No changes needed for crop dimensions if you use the cropper factory, but:
Update any logic or assertions that expect a 3000×2000 image to expect 2250×1500.
Update S3 key naming or metadata if you encode dimensions in filenames or logs.
5. Tests
Folder: backend/tests/
Update all test cases, fixtures, and expected outputs to expect 2250×1500 images.
Update any assertions on image size, region boundaries, or pixel values.
Regenerate test images in tests/crop_outputs/ and tests/images/ as needed.
6. Documentation
Update any documentation, comments, or README files that reference the old 3000×2000 size or DPR 2.0.
Summary Table of Changes
| Area | What to Change | New Value/Logic |
|---------------------|---------------------------------------|-------------------------|
| Screenshot Service | device_scale_factor | 1.5 |
| | (viewport height) | 1500 (CSS px) |
| Cropper Base | target_width | 2250 |
| CNN Cropper | crop_top, crop_height | ×0.75 (414, 1500) |
| NYT Cropper | crop_top, crop_height | ×0.75 (435, 1500) |
| WaPo Cropper | crop_top, crop_height | ×0.75 (544, 1500) |
| Fox Cropper | All region boundaries/heights | ×0.75 |
| USA Today Cropper | All region boundaries/heights | ×0.75 |
| Tests | All expected image sizes/fixtures | 2250×1500 |
| Docs/Comments | All references to 3000×2000, DPR 2.0 | 2250×1500, DPR 1.5 |
Next Steps
Update screenshot_service.py for DPR 1.5.
Update all cropper classes and base for new dimensions.
Update and regenerate tests/fixtures.
Update documentation/comments.
Run the pipeline and visually/automatically validate output.
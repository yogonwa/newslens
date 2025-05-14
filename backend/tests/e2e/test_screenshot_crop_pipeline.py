import pytest
from backend.scrapers.screenshot_service import ScreenshotService
from backend.scrapers.crop_rules import get_cropper
from datetime import datetime
from io import BytesIO
from PIL import Image
import os
import asyncio

#Full E2E pipeline test—captures screenshot from URL, applies cropper, 
# saves both uncropped and cropped images (no DB/S3 interaction). 


# Parameterized test data for each source
E2E_SOURCES = [
    {
        "source": "cnn",
        "wayback_url": "https://web.archive.org/web/20250418051928/https://www.cnn.com/",
    },
    {
        "source": "foxnews",
        "wayback_url": "https://web.archive.org/web/20250418105039/https://www.foxnews.com/",
    },
    {
        "source": "nytimes",
        "wayback_url": "https://web.archive.org/web/20250418073220/https://www.nytimes.com/",
    },
    {
        "source": "washingtonpost",
        "wayback_url": "https://web.archive.org/web/20250418080432/https://www.washingtonpost.com/",
    },
    {
        "source": "usatoday",
        "wayback_url": "https://web.archive.org/web/20250418123941/https://www.usatoday.com/",
    },
]

# Shared output directory
OUTPUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "outputs"))
os.makedirs(OUTPUT_DIR, exist_ok=True)

@pytest.mark.asyncio
@pytest.mark.parametrize("params", E2E_SOURCES)
async def test_screenshot_crop_pipeline(params):
    source = params["source"]
    wayback_url = params["wayback_url"]
    uncropped_path = os.path.join(OUTPUT_DIR, f"screenshot_e2e_uncropped_{source}.jpg")
    cropped_path = os.path.join(OUTPUT_DIR, f"screenshot_e2e_cropped_{source}.jpg")

    # 1. Capture screenshot
    service = ScreenshotService()
    await service._init_browser()
    # For foxnews, get banner_present from capture
    if source == "foxnews":
        image_bytesio, banner_present = await service.capture(wayback_url, return_banner=True)
    else:
        image_bytesio = await service.capture(wayback_url)
        banner_present = None
    assert image_bytesio is not None, f"Screenshot capture failed for {source}"
    image_bytesio.seek(0)
    # Save uncropped screenshot
    with open(uncropped_path, "wb") as f:
        f.write(image_bytesio.read())
    image_bytesio.seek(0)

    # 2. Crop
    image = Image.open(image_bytesio)
    cropper = get_cropper(source)
    # For foxnews, pass banner_present to cropper
    if source == "foxnews":
        cropped, crop_metadata = cropper.crop(image, banner_present=banner_present)
    else:
        cropped, crop_metadata = cropper.crop(image)
    # Save cropped image
    cropped.save(cropped_path, format="JPEG", quality=95)
    # Assert cropped image is 2250x1500
    assert cropped.width == 2250
    assert cropped.height == 1500
    assert os.path.exists(cropped_path), f"Cropped image not saved for {source}"
    await service.cleanup() 
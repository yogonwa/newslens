import pytest
from backend.scrapers.screenshot_service import ScreenshotService
from playwright.async_api import async_playwright
from backend.shared.utils.timezone import et_to_utc
import os

# List of sources and their Wayback URLs
SOURCES = [
    # ("cnn", "https://web.archive.org/web/20250205174455/https://www.cnn.com/"),
    ("foxnews", "https://web.archive.org/web/20250418105039/https://www.foxnews.com/"),
    # ("nytimes", "https://web.archive.org/web/20250205031942/https://www.nytimes.com/"),
    # ("washingtonpost", "https://web.archive.org/web/20250205185501/https://www.washingtonpost.com/"),
    # ("usatoday", "https://web.archive.org/web/20250205211503/https://www.usatoday.com/")
]

# Shared output directory
OUTPUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "outputs"))
os.makedirs(OUTPUT_DIR, exist_ok=True)

@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize("source, url", SOURCES)
async def test_capture_real_page(source, url):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        service = ScreenshotService()
        service.browser = browser
        image_bytesio, banner_present = await service.capture(url, return_banner=True)
        assert image_bytesio is not None
        # Save the screenshot for visual inspection
        filename = os.path.join(OUTPUT_DIR, f"screenshot_capture_{source}.jpg")
        with open(filename, "wb") as f:
            f.write(image_bytesio.read())
        image_bytesio.seek(0)  # Reset for any further use
        # Should be a BytesIO object with nonzero size
        assert hasattr(image_bytesio, 'read')
        data = image_bytesio.read()
        assert isinstance(data, bytes)
        assert len(data) > 10000  # Should be a real image, not empty
        # Print and record banner presence
        print(f"Banner present for {source}: {banner_present}")
        banner_txt = os.path.join(OUTPUT_DIR, f"screenshot_capture_{source}_banner.txt")
        with open(banner_txt, "w") as f:
            f.write(str(banner_present))
        # Assert banner_present is a boolean or None
        assert banner_present is None or isinstance(banner_present, bool)
        await service.cleanup()
        await browser.close() 
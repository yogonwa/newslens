"""
screenshot_service.py

Provides ScreenshotService for capturing high-resolution, full-page screenshots using Playwright.
Used in the NewsLens pipeline to capture Wayback Machine or live news homepages for further cropping and analysis.
"""
from datetime import datetime
import logging
import asyncio
import psutil
import os
from typing import Optional, Dict
from io import BytesIO
from playwright.async_api import async_playwright, Browser, Page
from urllib.parse import urlparse
from backend.scrapers.strip_utils import strip_noise_elements

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Add at the top, after imports
WAIT_SELECTORS = {
    "foxnews.com": [
        ".ad-container[class*='desktop'] .ad",
        ".ad-container.desktop .ad",
        ".ad-container.desktop-sm .ad",
        ".ad-container.desktop",
        ".ad.gam",
    ]
}

class ScreenshotService:
    """Service for capturing screenshots using Playwright"""
    
    def __init__(self):
        self.browser: Optional[Browser] = None
        self.viewport = {
            "width": 1920,
            "height": 2000,
            "device_scale_factor": 1.5
        }
        self.browser_args = [
            '--disable-gpu',
            '--disable-dev-shm-usage',
            '--disable-setuid-sandbox',
            '--no-sandbox'
        ]
        
    def _get_memory_usage(self) -> Dict[str, float]:
        """Get current memory usage"""
        process = psutil.Process(os.getpid())
        memory_info = process.memory_info()
        return {
            "rss_mb": memory_info.rss / 1024 / 1024,
            "vms_mb": memory_info.vms / 1024 / 1024
        }
        
    async def _init_browser(self) -> None:
        """Initialize browser if not already initialized"""
        if not self.browser:
            playwright = await async_playwright().start()
            self.browser = await playwright.chromium.launch(
                headless=True,
                args=self.browser_args
            )
            mem_usage = self._get_memory_usage()
            logger.info("Browser initialized", extra={
                "memory_usage": mem_usage,
                "timestamp": datetime.utcnow().isoformat()
            })
            
    async def capture(self, url: str, return_html: bool = False, return_banner: bool = False) -> Optional[BytesIO]:
        """
        Capture a full-page screenshot of the given URL
        Optionally also return the HTML content and/or banner presence.
        Args:
            url (str): URL to capture
            return_html (bool): If True, also return HTML content
            return_banner (bool): If True, also return banner presence (True/False/None)
        Returns:
            Optional[BytesIO] or Tuple[BytesIO, str] or Tuple[BytesIO, bool] or Tuple[BytesIO, str, bool]:
                Screenshot as bytes if successful, None otherwise. If return_html and/or return_banner is True, returns tuple(s) with those values.
        """
        start_time = datetime.utcnow()
        log_ctx = {
            "url": url,
            "start_time": start_time.isoformat(),
            "operation": "capture"
        }
        context = None
        try:
            await self._init_browser()
            context = await self.browser.new_context(
                viewport={"width": 1920, "height": 2000},
                device_scale_factor=1.5
            )
            page = await context.new_page()
            # Configure timeouts
            page.set_default_navigation_timeout(120000)  # 2 minutes
            page.set_default_timeout(120000)
            # Navigate and wait for basic content
            await page.goto(url, wait_until='domcontentloaded')
            await page.wait_for_selector('body')

            # Special wait rules for Fox News
            domain = urlparse(url).hostname.replace("www.", "") if urlparse(url).hostname else ""
            special_wait = False
            banner_present = None
            if domain in WAIT_SELECTORS:
                selectors = WAIT_SELECTORS[domain]
                found_selector = None
                for selector in selectors:
                    try:
                        await page.wait_for_selector(selector, timeout=10000, state='visible')
                        ad_element = await page.query_selector(selector)
                        if ad_element:
                            content = await ad_element.inner_html()
                            visible = await ad_element.is_visible()
                            box = await ad_element.bounding_box() if hasattr(ad_element, 'bounding_box') else None
                            print(f"[DEBUG] Selector '{selector}': visible={visible}, box={box}, content[:200]={content[:200]}")
                            if content.strip():
                                found_selector = selector
                                logger.info(f"Waited for selector '{selector}' on {domain} and found content")
                                break
                    except Exception as e:
                        print(f"[DEBUG] Exception for selector '{selector}': {e}")
                        continue
                if not found_selector:
                    logger.info(f"No ad/banner selector found for {domain}, falling back to 10s sleep")
                    await asyncio.sleep(10)
                special_wait = True
                # After waiting, check if banner is present
                banner_selector = ".ad-container[class*='desktop'] .ad"
                banner_elements = await page.query_selector_all(banner_selector)
                print(f"[DEBUG] Found {len(banner_elements)} elements for banner_selector '{banner_selector}'")
                banner_present = False
                for idx, banner_element in enumerate(banner_elements):
                    visible = await banner_element.is_visible()
                    content = await banner_element.inner_html()
                    box = await banner_element.bounding_box() if hasattr(banner_element, 'bounding_box') else None
                    print(f"[DEBUG] Banner element {idx}: visible={visible}, box={box}, content[:200]={content[:200]}")
                    if visible and content.strip():
                        banner_present = True
                if return_banner:
                    print(f"[DEBUG] Fox News banner present: {banner_present}")
                logger.info(f"Fox News banner present: {banner_present}")

            # Strip noisy DOM elements before screenshot
            try:
                domain_for_strip = urlparse(url).hostname.replace("www.", "") if urlparse(url).hostname else ""
                await strip_noise_elements(page, domain_for_strip)
            except Exception as e:
                logger.warning(f"DOM cleanup failed for {url}: {e}")
            # Capture screenshot (viewport only, not full page)
            screenshot_bytes = await page.screenshot(type='jpeg', quality=95)
            html = await page.content() if return_html else None
            # Log success with metrics
            end_time = datetime.utcnow()
            duration = (end_time - start_time).total_seconds()
            mem_usage = self._get_memory_usage()
            log_ctx.update({
                "status": "success",
                "duration_seconds": duration,
                "memory_usage": mem_usage,
                "screenshot_size_bytes": len(screenshot_bytes),
                "special_wait": special_wait,
                "banner_present": banner_present
            })
            logger.info("Screenshot captured successfully", extra=log_ctx)
            # Return values based on requested outputs
            if return_html and return_banner:
                return BytesIO(screenshot_bytes), html, banner_present
            elif return_html:
                return BytesIO(screenshot_bytes), html
            elif return_banner:
                return BytesIO(screenshot_bytes), banner_present
            return BytesIO(screenshot_bytes)
        except Exception as e:
            log_ctx.update({
                "status": "error",
                "error_type": type(e).__name__,
                "error_message": str(e)
            })
            logger.error("Screenshot capture failed", extra=log_ctx)
            if return_html and return_banner:
                return None, None, None
            elif return_html:
                return None, None
            elif return_banner:
                return None, None
            return None
        finally:
            # Clean up context
            if context is not None:
                try:
                    await context.close()
                except Exception:
                    pass
                
    async def cleanup(self):
        """Clean up browser resources"""
        if self.browser:
            try:
                await self.browser.close()
                self.browser = None
                logger.info("Browser resources cleaned up")
            except Exception as e:
                logger.error(f"Error cleaning up browser: {e}") 
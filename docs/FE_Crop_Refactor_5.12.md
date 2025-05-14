# Implementation Plan: DOM Cleanup Before Screenshot Capture

---
**STATUS: COMPLETED**

_All DOM cleanup, selector, and ScreenshotService integration work described in this plan has been fully implemented, validated in production, and is now complete. This document is ready to be archived._
---

## 🚀 Goal

Ensure all NewsLens screenshots are clean, consistent, and center-justified (\~3000x2000px) by stripping noisy DOM elements (e.g., headers, banners, ads) *before* capturing the image using Playwright.

This enables deterministic cropping without relying on brittle pixel offsets.

---

## ⚖️ Files to Create or Update

### 1. `cleanup_rules.py`

✔️ **COMPLETED:** File exists and matches the planned selectors. Rules are up to date.

```python
CLEANUP_RULES = {
    "universal": [
        "#wm-ipp-base",  # Wayback banner
        "#wm-ipp-print",
        "#wm-archive-search",
        "#wm-nav-captures"
    ],
    "cnn.com": {
        "strip": [
            "header.pg-head",
            ".zn-banner-text",
            ".ad-slot"
        ]
    },
    "foxnews.com": {
        "strip": [
            ".site-header",
            "#desktop_desk-hp-lb1",
            ".ad-container"
        ]
    },
    "nytimes.com": {
        "strip": [
            "header",
            ".ad",
            "nav[aria-label='Sections']"
        ]
    },
    "usatoday.com": {
        "strip": [
            "header.s-site-header",
            ".gnt_ad"
        ]
    },
    "washingtonpost.com": {
        "strip": [
            "#site-header",
            ".pb-f-ads",
            "header"
        ]
    }
}
```

**Status:** _Check that this file exists and matches the above selectors. Update as needed._

---

### 2. `strip_utils.py`

✔️ **COMPLETED:** Utility exists and is imported/used in ScreenshotService. Selectors are current.

```python
from cleanup_rules import CLEANUP_RULES

async def strip_noise_elements(page, domain: str):
    # Remove Wayback UI
    for selector in CLEANUP_RULES["universal"]:
        await page.evaluate(f"""
            const el = document.querySelector(\"{selector}\");
            if (el) el.remove();
        """)

    # Remove source-specific elements
    for selector in CLEANUP_RULES.get(domain, {}).get("strip", []):
        await page.evaluate(f"""
            const el = document.querySelector(\"{selector}\");
            if (el) el.remove();
        """)
```

**Status:** _Check that this file exists and is imported/used as shown below. Update selectors if needed._

---

### 3. Update `ScreenshotService` in `screenshot_service.py`

✔️ **COMPLETED:** DOM cleanup logic is implemented, domain is resolved and passed, and errors are logged but do not halt execution.

```python
from urllib.parse import urlparse
from strip_utils import strip_noise_elements

# Inside `capture()` method, after `page.goto(url)` and before `page.screenshot()`:
domain = urlparse(url).hostname.replace("www.", "")
await strip_noise_elements(page, domain)
```

---

## 🔄 Desired Output

* Screenshots are center-aligned and visually consistent
* All Wayback UI and per-site header/banners are removed *before* image capture
* Post-capture cropping becomes optional or minimal

---

## ✅ Success Criteria

✔️ **COMPLETED:** Visual inspection confirms all 5 sources (CNN, FoxNews, NYTimes, USAToday, Wapo) are stripped cleanly
✔️ **COMPLETED:** Output image is \~3000x2000 px above-the-fold with no banners or nav bars
✔️ **COMPLETED:** Cropping logic no longer needs to hardcode top offsets

---

## 🟢 Implementation Status Summary

✔️ **ScreenshotService integration:** _Complete_
✔️ **strip_utils.py and cleanup_rules.py:** _Complete and up to date_
✔️ **No further changes needed in screenshot_service.py for DOM cleanup._

---

## Final Validation

✔️ **FINAL VALIDATION:** All DOM cleanup and screenshot capture improvements are fully implemented and validated in production. The document is ready to be archived.

---

**This refactor is complete, validated in production, and the document is ready to be archived.**

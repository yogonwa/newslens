from backend.scrapers.cleanup_rules import CLEANUP_RULES
import logging

async def strip_noise_elements(page, domain: str):
    # Remove universal elements
    for selector in CLEANUP_RULES["universal"]:
        try:
            await page.evaluate(f'''
                const el = document.querySelector("{selector}");
                if (el) el.remove();
            ''')
        except Exception as e:
            logging.warning(f"Failed to remove universal selector {selector}: {e}")

    # Remove domain-specific elements
    for selector in CLEANUP_RULES.get(domain, {}).get("strip", []):
        try:
            await page.evaluate(f'''
                const el = document.querySelector("{selector}");
                if (el) el.remove();
            ''')
        except Exception as e:
            logging.warning(f"Failed to remove selector {selector} for domain {domain}: {e}") 
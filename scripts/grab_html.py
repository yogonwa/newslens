"""
grab_html.py

Utility script to download HTML from a Wayback Machine URL and save it locally.
Useful for manual inspection or generating test fixtures for scraping/cropping logic.

Usage:
    PYTHONPATH=. python scripts/grab_html.py
"""
import requests
import logging

URL = "https://web.archive.org/web/20250418105039/https://www.foxnews.com/"
OUTPUT_FILE = "foxnews_wayback.html"

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def grab_html(url: str, output_file: str):
    try:
        logger.info(f"Fetching HTML from {url}")
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(response.text)
        logger.info(f"HTML saved to {output_file}")
    except Exception as e:
        logger.error(f"Failed to fetch or save HTML: {e}")

if __name__ == "__main__":
    grab_html(URL, OUTPUT_FILE) 
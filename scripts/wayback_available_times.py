import argparse
from datetime import datetime
import asyncio
from backend.scrapers.wayback.fetcher import WaybackFetcher

def parse_args():
    parser = argparse.ArgumentParser(description="Query Wayback for available snapshot times for a given URL and date.")
    parser.add_argument('--url', required=True, help='Source URL (e.g., https://www.cnn.com)')
    parser.add_argument('--date', required=True, help='Date (YYYY-MM-DD)')
    return parser.parse_args()

async def main():
    args = parse_args()
    url = args.url
    date = datetime.strptime(args.date, "%Y-%m-%d")
    fetcher = WaybackFetcher()
    cdx = await fetcher.fetch_snapshots_for_day(url, date)
    if not cdx or len(cdx) <= 1:
        print(f"No snapshots found for {url} on {args.date}")
        return
    header = cdx[0]
    ts_idx = header.index("timestamp")
    print(f"Available snapshot times for {url} on {args.date} (UTC):")
    for row in cdx[1:]:
        ts_str = row[ts_idx]
        dt = datetime.strptime(ts_str, "%Y%m%d%H%M%S")
        print(dt.strftime("%Y-%m-%d %H:%M:%S"))

if __name__ == "__main__":
    asyncio.run(main()) 
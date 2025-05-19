import argparse
from backend.status import status_db
from datetime import datetime
from loguru import logger

try:
    from tabulate import tabulate
    USE_TABULATE = True
except ImportError:
    USE_TABULATE = False

def print_table(rows, headers):
    if not rows:
        print("No records found.")
        return
    if USE_TABULATE:
        print(tabulate(rows, headers=headers, tablefmt="github"))
    else:
        # Fallback: print as plain text
        print("\t".join(headers))
        for row in rows:
            print("\t".join(str(row.get(h, "")) for h in headers))

def run_summary(date: str):
    logger.info(f"Fetching scrape status summary for {date}...")
    try:
        rows = status_db.get_daily_summary(date)
        # Count by status and source
        summary = {}
        for row in rows:
            key = (row["source"], row["status"])
            summary[key] = summary.get(key, 0) + 1
        table_rows = [
            {"source": src, "status": status, "count": count}
            for (src, status), count in sorted(summary.items())
        ]
        print_table(table_rows, headers=["source", "status", "count"])
    except Exception as e:
        logger.error(f"Error fetching summary: {e}")

def run_detailed(date: str, status_filter: str = None, source_filter: str = None):
    logger.info(f"Fetching detailed status for {date}...")
    try:
        rows = status_db.get_daily_summary(date)
        filtered = []
        for row in rows:
            if status_filter and row["status"] != status_filter:
                continue
            if source_filter and row["source"] != source_filter:
                continue
            filtered.append(row)
        print_table(filtered, headers=["source", "slot", "status"])
    except Exception as e:
        logger.error(f"Error fetching detailed records: {e}")

def run_all():
    logger.info("Fetching all records from scrape_status DB...")
    try:
        # Direct query for all records
        import sqlite3
        from backend.status.status_db import DB_PATH, TABLE_NAME
        with sqlite3.connect(DB_PATH) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(f"SELECT * FROM {TABLE_NAME}")
            rows = [dict(row) for row in cursor.fetchall()]
        print_table(rows, headers=rows[0].keys() if rows else [])
    except Exception as e:
        logger.error(f"Error fetching all records: {e}")

def main():
    parser = argparse.ArgumentParser(description="Query scrape_status DB.")
    parser.add_argument("--date", help="Date in YYYY-MM-DD format")
    parser.add_argument("--status", choices=["success", "failed"], help="Filter by scrape status")
    parser.add_argument("--source", help="Filter by news source (e.g., cnn.com)")
    parser.add_argument("--summary", action="store_true", help="Show scrape summary instead of detailed rows")
    parser.add_argument("--all", action="store_true", help="Show all records in the DB")
    args = parser.parse_args()

    if args.all:
        run_all()
    elif args.summary and args.date:
        run_summary(args.date)
    elif args.date:
        run_detailed(date=args.date, status_filter=args.status, source_filter=args.source)
    else:
        parser.print_help()

if __name__ == "__main__":
    main() 
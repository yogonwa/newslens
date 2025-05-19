import json
from datetime import datetime, timedelta
from pathlib import Path
from backend.shared.utils.slot_status_tracker import record_attempt

# Configuration
FAILURE_DIR = Path(".")  # Directory containing batch_failures_YYYY-MM-DD.json files
BATCH_FILE_PATTERN = "batch_failures_2025-*.json"
EXPECTED_SOURCES = ["cnn", "foxnews", "nytimes", "washingtonpost", "usatoday"]
EXPECTED_TIMES = ["06:00", "09:00", "12:00", "15:00", "18:00"]
START_DATE = datetime(2025, 2, 1)
END_DATE = datetime(2025, 5, 13)


def parse_failures(failure_file):
    with open(failure_file) as f:
        return json.load(f)

def get_slots_for_date(date):
    # Returns all (source, slot_datetime) for a given date (datetime object)
    slots = []
    for source in EXPECTED_SOURCES:
        for t in EXPECTED_TIMES:
            slot_dt = datetime.combine(date.date(), datetime.strptime(t, "%H:%M").time())
            slots.append((source, slot_dt))
    return slots

def main():
    current = START_DATE
    while current <= END_DATE:
        date_str = current.strftime("%Y-%m-%d")
        failure_file = FAILURE_DIR / f"batch_failures_{date_str}.json"
        all_slots = get_slots_for_date(current)
        failed_set = set()
        failures = []
        if failure_file.exists():
            failures = parse_failures(failure_file)
            failed_set = set((f["source"], f["display_timestamp"]) for f in failures)
            # Log failures
            for fail in failures:
                slot_dt = datetime.fromisoformat(fail["display_timestamp"])
                record_attempt(
                    fail["source"],
                    slot_dt,
                    "initial",
                    "failure",
                    failed_stage="wayback_fetch",  # Could refine if needed
                    error_message=fail.get("error", "")
                )
        # Log successes
        for source, slot_dt in all_slots:
            key = (source, slot_dt.strftime("%Y-%m-%d %H:%M:%S"))
            if key not in failed_set:
                record_attempt(
                    source,
                    slot_dt,
                    "initial",
                    "success"
                )
        current += timedelta(days=1)

if __name__ == "__main__":
    main() 
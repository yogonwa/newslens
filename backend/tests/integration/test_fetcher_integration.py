import pytest
from datetime import datetime, timedelta, timezone
from backend.scrapers.wayback.fetcher import WaybackFetcher
from backend.shared.utils.timezone import et_to_utc
from backend.shared.utils.wayback_assignment import assign_unique_snapshots

@pytest.mark.integration
@pytest.mark.asyncio
async def test_fetch_snapshot_integration():
    fetcher = WaybackFetcher()
    test_url = "https://www.cnn.com"
    # Use the date/time from the provided Wayback URL (assume ET slot)
    test_dt_et = datetime(2025, 4, 18, 5, 19, 28)
    test_dt_utc = et_to_utc(test_dt_et)
    cdx = await fetcher.fetch_snapshots_for_day(test_url, test_dt_utc)
    print("CDX header:", cdx[0] if cdx else None)
    print("First 3 data rows:", cdx[1:4] if cdx else None)
    result = await fetcher.fetch_snapshot(test_url, test_dt_utc)
    assert result is not None
    assert "wayback_url" in result
    assert "timestamp" in result
    # Optionally, check that the wayback_url matches the expected prefix
    assert result["wayback_url"].startswith("https://web.archive.org/web/")

@pytest.mark.integration
@pytest.mark.asyncio
def test_fetch_snapshots_for_day_and_assign_unique(event_loop):
    fetcher = WaybackFetcher()
    test_url = "https://www.cnn.com"
    test_date = datetime(2025, 4, 18)
    # 5 slots for the day, all UTC-aware
    slots = [datetime(2025, 4, 18, h, 0, 0, tzinfo=timezone.utc) for h in [6, 9, 12, 15, 18]]
    # Fetch all snapshots for the day (real call)
    cdx = event_loop.run_until_complete(fetcher.fetch_snapshots_for_day(test_url, test_date))
    assert cdx is not None and len(cdx) > 1
    assignments = assign_unique_snapshots(slots, cdx, window_minutes=30)
    # All assigned snapshots should be unique (or None if not available)
    assigned_ts = [v[0] for v in assignments.values() if v]
    assert len(set(assigned_ts)) == len(assigned_ts) 
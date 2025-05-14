import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime
from backend.shared.utils.batch import process_batch

@pytest.mark.asyncio
async def test_process_batch_success_and_failure():
    # Arrange
    sources = [
        {"id": "source1", "url": "http://example.com/1"},
        {"id": "source2", "url": "http://example.com/2"}
    ]
    slot_dts_et = [datetime(2025, 4, 20, 9, 0), datetime(2025, 4, 20, 12, 0)]
    times = ["09:00", "12:00"]
    wayback = MagicMock()
    screenshot = MagicMock()
    s3 = MagicMock()
    db = MagicMock()
    dry_run = True
    verbose = False

    # Mock wayback.fetch_snapshots_for_day to return data for one source, fail for another
    wayback.fetch_snapshots_for_day = AsyncMock(side_effect=[
        # For source1, both slots: return valid snapshot data
        [{"timestamp": "20250420090000", "url": "snap1"}],
        [{"timestamp": "20250420120000", "url": "snap2"}],
        # For source2, both slots: return None (simulate failure)
        None,
        None
    ])

    # Mock assign_unique_snapshots to always assign the first snapshot for each slot
    import backend.shared.utils.wayback_assignment as wayback_assignment
    orig_assign_unique_snapshots = wayback_assignment.assign_unique_snapshots
    wayback_assignment.assign_unique_snapshots = lambda slots, data: {dt.strftime("%H:%M"): (data[0]["timestamp"], data[0]["url"]) for dt in slots} if data else {}

    # Mock process_snapshot_fn to just await and count calls
    call_log = []
    async def mock_process_snapshot_fn(source, slot_dt_et, wayback_url, wayback_ts, screenshot, s3, db, dry_run, verbose):
        call_log.append((source["id"], slot_dt_et, wayback_url, wayback_ts))
        await asyncio.sleep(0)  # Simulate async

    # Patch et_to_utc to be a no-op for this test
    import backend.shared.utils.timezone as timezone_utils
    orig_et_to_utc = timezone_utils.et_to_utc
    timezone_utils.et_to_utc = lambda dt: dt

    # Act
    summary = await process_batch(
        sources,
        slot_dts_et,
        times,
        wayback,
        screenshot,
        s3,
        db,
        dry_run,
        verbose,
        mock_process_snapshot_fn,
        concurrency=2
    )

    # Restore original
    wayback_assignment.assign_unique_snapshots = orig_assign_unique_snapshots
    timezone_utils.et_to_utc = orig_et_to_utc

    # Assert
    assert summary["total"] == 4
    assert summary["success"] == 2
    assert summary["fail"] == 2
    assert len(summary["failures"]) == 2
    assert all(f["source"] == "source2" for f in summary["failures"])  # Both failures are source2
    assert len(call_log) == 2  # Only two successful calls 
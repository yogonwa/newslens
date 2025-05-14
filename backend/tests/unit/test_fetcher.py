import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock
from backend.scrapers.wayback.fetcher import WaybackFetcher
from backend.shared.utils.timezone import et_to_utc
from backend.shared.utils.wayback_assignment import assign_unique_snapshots

@pytest.mark.asyncio
async def test_fetch_snapshot_success():
    fetcher = WaybackFetcher()
    test_url = "https://www.cnn.com"
    test_dt_et = datetime(2025, 2, 20, 9, 0)
    test_dt_utc = et_to_utc(test_dt_et)
    # Minimal valid CDX API response: header + one snapshot
    mock_json = [
        ["irrelevant", "timestamp", "original_url"],
        ["row0", "20250220090000", test_url]
    ]
    
    with patch("requests.get") as mock_get:
        mock_resp = MagicMock()
        mock_resp.json.return_value = mock_json
        mock_resp.status_code = 200
        mock_resp.raise_for_status.return_value = None
        mock_get.return_value = mock_resp
        
        result = await fetcher.fetch_snapshot(test_url, test_dt_utc)
        assert result is not None
        assert result["wayback_url"].startswith("https://web.archive.org/web/")
        assert result["timestamp"].year == 2025

@pytest.mark.asyncio
async def test_fetch_snapshot_no_result():
    fetcher = WaybackFetcher()
    test_url = "https://www.unknown.com"
    test_dt_et = datetime(2025, 2, 20, 9, 0)
    test_dt_utc = et_to_utc(test_dt_et)
    # Minimal valid header only (no snapshots)
    mock_json = [["irrelevant", "timestamp", "original_url"]]
    
    with patch("requests.get") as mock_get:
        mock_resp = MagicMock()
        mock_resp.json.return_value = mock_json
        mock_resp.status_code = 200
        mock_resp.raise_for_status.return_value = None
        mock_get.return_value = mock_resp
        
        result = await fetcher.fetch_snapshot(test_url, test_dt_utc)
        assert result is None

@pytest.mark.asyncio
async def test_fetch_snapshot_error():
    fetcher = WaybackFetcher()
    test_url = "https://www.error.com"
    test_dt_et = datetime(2025, 2, 20, 9, 0)
    test_dt_utc = et_to_utc(test_dt_et)
    
    with patch("requests.get") as mock_get:
        mock_get.side_effect = Exception("Network error")
        result = await fetcher.fetch_snapshot(test_url, test_dt_utc)
        assert result is None 

def make_cdx_response(timestamps, url_base="https://example.com"):  # Helper for mock CDX API response
    header = ["irrelevant", "timestamp", "original_url"]
    rows = [["row", ts, f"{url_base}/{ts}"] for ts in timestamps]
    return [header] + rows

def test_assign_unique_snapshots_basic():
    # 5 slots, 5 snapshots, all within window
    base = datetime(2025, 4, 18, 6, 0)
    slots = [base + timedelta(hours=i*3) for i in range(5)]
    timestamps = [(base + timedelta(hours=i*3)).strftime("%Y%m%d%H%M%S") for i in range(5)]
    cdx = make_cdx_response(timestamps)
    result = assign_unique_snapshots(slots, cdx, window_minutes=30)
    # All slots should be assigned, all unique
    assigned_ts = [v[0] for v in result.values() if v]
    assert len(assigned_ts) == 5
    assert len(set(assigned_ts)) == 5

def test_assign_unique_snapshots_missing():
    # 5 slots, only 2 snapshots in window
    base = datetime(2025, 4, 18, 6, 0)
    slots = [base + timedelta(hours=i*3) for i in range(5)]
    timestamps = [base.strftime("%Y%m%d%H%M%S"), (base + timedelta(hours=3)).strftime("%Y%m%d%H%M%S")]
    cdx = make_cdx_response(timestamps)
    result = assign_unique_snapshots(slots, cdx, window_minutes=30)
    assigned = [v for v in result.values() if v]
    missing = [k for k, v in result.items() if v is None]
    assert len(assigned) == 2
    assert len(missing) == 3

def test_assign_unique_snapshots_overlap():
    # 2 slots, 1 snapshot in window for both, only one gets it
    base = datetime(2025, 4, 18, 6, 0)
    slots = [base, base + timedelta(minutes=10)]
    ts = (base + timedelta(minutes=5)).strftime("%Y%m%d%H%M%S")
    cdx = make_cdx_response([ts])
    result = assign_unique_snapshots(slots, cdx, window_minutes=10)
    assigned = [v for v in result.values() if v]
    missing = [k for k, v in result.items() if v is None]
    assert len(assigned) == 1
    assert len(missing) == 1 
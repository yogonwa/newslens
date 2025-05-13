"""
generate_presigned_url.py

Generates pre-signed S3 URLs for recent test/e2e JPGs for browser-based visual inspection.
Useful for sharing or reviewing outputs stored in S3 after E2E pipeline runs.

Usage:
    python scripts/generate_presigned_url.py [--minutes 60]
    # --minutes: Time window in minutes to look back for files (default: 60)
    # URLs are valid for 10 minutes by default.

This script uses S3Service.list_files_with_metadata for robust, extensible S3 queries.
"""
from backend.services.s3_service import S3Service
from botocore.exceptions import NoCredentialsError, ClientError
from datetime import datetime, timezone, timedelta
import argparse

EXPIRATION = 600  # seconds (10 minutes)
PREFIX = "test/e2e/"
SUFFIX = ".jpg"

def main():
    parser = argparse.ArgumentParser(description="Generate pre-signed S3 URLs for recent E2E test images.")
    parser.add_argument('--minutes', type=int, default=60, help='Time window in minutes (default: 60)')
    args = parser.parse_args()
    time_window = timedelta(minutes=args.minutes)
    now = datetime.now(timezone.utc)

    s3 = S3Service()
    try:
        # List files with metadata for robust filtering
        files = s3.list_files_with_metadata(PREFIX, SUFFIX)
        # Filter for files modified within the time window
        recent_files = [f for f in files if (now - f['LastModified']) <= time_window]
        if not recent_files:
            print(f"No JPG files found in S3 under prefix '{PREFIX}' in the last {args.minutes} minutes.")
            return
        print(f"Found {len(recent_files)} JPG files in S3 under '{PREFIX}' in the last {args.minutes} minutes:\n")
        for f in recent_files:
            key = f['Key']
            try:
                url = s3.generate_presigned_url(key, expires_in=EXPIRATION)
                print(f"{key} (LastModified: {f['LastModified']}):\n{url}\n")
            except (NoCredentialsError, ClientError) as e:
                print(f"Failed to generate URL for {key}: {e}")
    except (NoCredentialsError, ClientError) as e:
        print(f"S3 error: {e}")

if __name__ == "__main__":
    main() 
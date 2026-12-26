"""Upload the 7 generated DinePulse AI CSV datasets to Amazon S3."""

from __future__ import annotations

import argparse
import logging
from datetime import datetime, timezone
from pathlib import Path

import boto3

from config.settings import get_settings

logger = logging.getLogger(__name__)

EXPECTED_FILES = [
    "cities.csv",
    "customers.csv",
    "restaurants.csv",
    "menu_items.csv",
    "delivery_partners.csv",
    "orders.csv",
    "reviews.csv",
]


def upload_directory_to_s3(
    input_dir: Path,
    bucket: str,
    prefix: str,
    load_date: str,
    region: str,
) -> list[str]:
    """Upload all 7 CSV datasets to s3://<bucket>/<prefix>/load_date=<date>/<table>/."""
    if not bucket:
        raise ValueError("S3_BUCKET_NAME must be configured before uploading.")

    s3 = boto3.client("s3", region_name=region)
    uploaded_uris: list[str] = []

    for filename in EXPECTED_FILES:
        local_path = input_dir / filename
        if not local_path.exists():
            raise FileNotFoundError(f"Missing expected dataset file: {local_path}")

        table_name = local_path.stem
        key = f"{prefix}/load_date={load_date}/{table_name}/{filename}"
        logger.info("Uploading %s -> s3://%s/%s", local_path, bucket, key)
        s3.upload_file(str(local_path), bucket, key)
        uploaded_uris.append(f"s3://{bucket}/{key}")

    return uploaded_uris


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = get_settings()
    parser = argparse.ArgumentParser(description="Upload DinePulse AI CSV files to Amazon S3.")
    parser.add_argument("--input-dir", type=Path, default=settings.data_dir)
    parser.add_argument(
        "--load-date",
        default=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        help="Partition date (YYYY-MM-DD).",
    )
    args = parser.parse_args()

    uris = upload_directory_to_s3(
        input_dir=args.input_dir,
        bucket=settings.aws.s3_bucket,
        prefix=settings.aws.s3_raw_prefix,
        load_date=args.load_date,
        region=settings.aws.region,
    )
    print(f"Uploaded {len(uris)} datasets to Amazon S3:")
    for uri in uris:
        print(f"  - {uri}")


if __name__ == "__main__":
    main()

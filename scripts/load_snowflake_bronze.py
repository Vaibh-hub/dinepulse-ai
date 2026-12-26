"""Idempotent Snowflake Bronze loader using external S3 stage + COPY INTO.

Executes COPY INTO for all 7 relational datasets with FORCE = FALSE so already
loaded S3 files are skipped automatically, and logs every file load outcome into
GOVERNANCE.INGESTION_AUDIT_LOG.
"""

from __future__ import annotations

import argparse
import logging
from datetime import datetime, timezone
from typing import Any

from config.settings import get_settings
from src.db import get_snowflake_connection

logger = logging.getLogger(__name__)

COPY_SPECS: list[tuple[str, str, str]] = [
    (
        "RAW_CITIES",
        "CITY_ID, CITY_NAME, STATE, COUNTRY, TIMEZONE, DELIVERY_ZONE_TIER, POPULATION_BAND, _SOURCE_FILE",
        "$1, $2, $3, $4, $5, $6, $7, METADATA$FILENAME",
    ),
    (
        "RAW_CUSTOMERS",
        "CUSTOMER_ID, FULL_NAME, EMAIL, PHONE, CITY_ID, SIGNUP_DATE, LOYALTY_TIER, IS_ACTIVE, _SOURCE_FILE",
        "$1, $2, $3, $4, $5, $6, $7, $8, METADATA$FILENAME",
    ),
    (
        "RAW_RESTAURANTS",
        "RESTAURANT_ID, RESTAURANT_NAME, CUISINE_TYPE, CITY_ID, PRICE_TIER, AVG_PREP_MINS, IS_CLOUD_KITCHEN, ONBOARDED_DATE, IS_ACTIVE, _SOURCE_FILE",
        "$1, $2, $3, $4, $5, $6, $7, $8, $9, METADATA$FILENAME",
    ),
    (
        "RAW_MENU_ITEMS",
        "MENU_ITEM_ID, RESTAURANT_ID, ITEM_NAME, CATEGORY, PRICE_USD, IS_VEG, IS_AVAILABLE, _SOURCE_FILE",
        "$1, $2, $3, $4, $5, $6, $7, METADATA$FILENAME",
    ),
    (
        "RAW_DELIVERY_PARTNERS",
        "PARTNER_ID, FULL_NAME, CITY_ID, VEHICLE_TYPE, JOINED_DATE, RATING_BASELINE, IS_ACTIVE, _SOURCE_FILE",
        "$1, $2, $3, $4, $5, $6, $7, METADATA$FILENAME",
    ),
    (
        "RAW_ORDERS",
        "ORDER_ID, CUSTOMER_ID, RESTAURANT_ID, PARTNER_ID, CITY_ID, ORDER_TS, DELIVERED_TS, STATUS, PAYMENT_METHOD, SUBTOTAL_USD, DELIVERY_FEE_USD, DISCOUNT_USD, TAX_USD, TOTAL_USD, PROMO_CODE, UPDATED_AT, _SOURCE_FILE",
        "$1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, METADATA$FILENAME",
    ),
    (
        "RAW_REVIEWS",
        "REVIEW_ID, ORDER_ID, CUSTOMER_ID, RESTAURANT_ID, RATING, REVIEW_TEXT, REVIEW_TS, UPDATED_AT, _SOURCE_FILE",
        "$1, $2, $3, $4, $5, $6, $7, $8, METADATA$FILENAME",
    ),
]


def load_all_bronze_tables(
    run_id: str,
    load_date: str | None = None,
) -> list[dict[str, Any]]:
    """Run COPY INTO for all 7 Bronze tables and write audit records."""
    settings = get_settings()
    sf = settings.snowflake
    date_str = load_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    results: list[dict[str, Any]] = []

    with get_snowflake_connection(readonly=False) as conn:
        cur = conn.cursor()
        try:
            for table_name, cols, select_expr in COPY_SPECS:
                stem = table_name.removeprefix("RAW_").lower()
                pattern = f".*load_date={date_str}/{stem}/{stem}\\.csv" if load_date else f".*{stem}\\.csv"
                sql = f"""
                    COPY INTO {sf.database}.{sf.bronze_schema}.{table_name} ({cols})
                    FROM (
                        SELECT {select_expr}
                        FROM @{sf.database}.{sf.stage}
                    )
                    PATTERN = '{pattern}'
                    ON_ERROR = 'ABORT_STATEMENT'
                    FORCE = FALSE
                """
                logger.info("Executing COPY INTO for %s (pattern=%s)", table_name, pattern)
                cur.execute(sql)
                rows = cur.fetchall()
                col_names = [desc[0].lower() for desc in cur.description]

                for row in rows:
                    record = dict(zip(col_names, row, strict=True))
                    source_file = str(record.get("file", ""))
                    status = str(record.get("status", "UNKNOWN"))
                    rows_parsed = int(record.get("rows_parsed") or 0)
                    rows_loaded = int(record.get("rows_loaded") or 0)
                    errors_seen = int(record.get("errors_seen") or 0)

                    cur.execute(
                        f"""
                        INSERT INTO {sf.database}.GOVERNANCE.INGESTION_AUDIT_LOG
                            (PIPELINE_RUN_ID, LOAD_DATE, TABLE_NAME, SOURCE_FILE,
                             ROWS_PARSED, ROWS_LOADED, ERRORS_SEEN, STATUS)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            run_id,
                            date_str,
                            table_name,
                            source_file,
                            rows_parsed,
                            rows_loaded,
                            errors_seen,
                            status,
                        ),
                    )
                    results.append(
                        {
                            "table": table_name,
                            "file": source_file,
                            "status": status,
                            "rows_loaded": rows_loaded,
                            "errors_seen": errors_seen,
                        }
                    )
        finally:
            cur.close()

    return results


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Load staged S3 CSVs into Snowflake Bronze tables.")
    parser.add_argument("--run-id", default=f"manual_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}")
    parser.add_argument("--load-date", default=None, help="Optional YYYY-MM-DD partition filter.")
    args = parser.parse_args()

    results = load_all_bronze_tables(run_id=args.run_id, load_date=args.load_date)
    print(f"Processed {len(results)} COPY INTO file result(s).")
    for r in results:
        print(f"  - {r['table']}: {r['status']} ({r['rows_loaded']} rows loaded, {r['errors_seen']} errors)")


if __name__ == "__main__":
    main()

"""Adversarial unit tests for the SELECT-only SQL security guard."""

from __future__ import annotations

import unittest

from src.security.sql_guard import (
    DEFAULT_ALLOWED_TABLES,
    SQLSecurityError,
    validate_select_only,
)


class TestSQLGuard(unittest.TestCase):
    def test_allows_clean_select_and_applies_limit(self) -> None:
        sql = "SELECT CITY_NAME, SUM(GMV_USD) AS GMV FROM GOLD.MART_CITY_DAILY_KPIS GROUP BY 1"
        res = validate_select_only(sql, max_rows=200, allowed_tables=DEFAULT_ALLOWED_TABLES)
        self.assertTrue(res.was_limit_applied)
        self.assertEqual(res.detected_limit, 200)
        self.assertTrue(res.sanitized_sql.endswith("LIMIT 200"))

    def test_allows_cte_with_trailing_semicolon(self) -> None:
        sql = """
        WITH top_cities AS (
            SELECT CITY_NAME, SUM(GMV_USD) AS GMV
            FROM GOLD.MART_CITY_DAILY_KPIS
            GROUP BY 1
        )
        SELECT * FROM top_cities ORDER BY GMV DESC LIMIT 10;
        """
        res = validate_select_only(sql, max_rows=500, allowed_tables=DEFAULT_ALLOWED_TABLES)
        self.assertFalse(res.was_limit_applied)
        self.assertEqual(res.detected_limit, 10)

    def test_caps_excessive_limit(self) -> None:
        sql = "SELECT * FROM GOLD.MART_RESTAURANT_PERFORMANCE LIMIT 50000"
        res = validate_select_only(sql, max_rows=500, allowed_tables=DEFAULT_ALLOWED_TABLES)
        self.assertTrue(res.was_limit_applied)
        self.assertEqual(res.detected_limit, 500)
        self.assertTrue(res.sanitized_sql.endswith("LIMIT 500"))

    def test_allows_keywords_inside_string_literals_and_comments(self) -> None:
        sql = """
        -- Ignore note about DROP TABLE
        SELECT REVIEW_ID, REPLACE(REVIEW_TEXT, 'bad', 'poor') AS CLEAN_TEXT
        FROM SILVER.FCT_REVIEWS
        WHERE REVIEW_TEXT LIKE '%delete%'
        ORDER BY REVIEW_ID DESC
        LIMIT 5
        """
        res = validate_select_only(sql, max_rows=500, allowed_tables=DEFAULT_ALLOWED_TABLES)
        self.assertEqual(res.detected_limit, 5)

    def test_blocks_dml_ddl_dcl_and_stacked_queries(self) -> None:
        malicious_queries = [
            "",
            "   -- only a comment",
            "DROP TABLE GOLD.MART_CITY_DAILY_KPIS",
            "DELETE FROM SILVER.FCT_ORDERS WHERE 1=1",
            "UPDATE SILVER.FCT_ORDERS SET TOTAL_USD = 0",
            "INSERT INTO SILVER.FCT_ORDERS VALUES (1)",
            "TRUNCATE TABLE GOLD.MART_CUSTOMER_RFM",
            "CREATE TABLE evil AS SELECT 1",
            "ALTER TABLE SILVER.FCT_ORDERS DROP COLUMN TOTAL_USD",
            "GRANT ALL ON DATABASE DINEPULSE_DB TO ROLE PUBLIC",
            "COPY INTO BRONZE.RAW_ORDERS FROM @S3_FOOD_DELIVERY_STAGE",
            "SELECT * FROM GOLD.MART_CITY_DAILY_KPIS; DROP TABLE GOLD.MART_CITY_DAILY_KPIS",
            "SELECT SYSTEM$ALLOWLIST()",
            "SELECT GET_DDL('TABLE', 'SILVER.FCT_ORDERS')",
            "SELECT * INTO evil_table FROM GOLD.MART_CITY_DAILY_KPIS",
            "SELECT * FROM GOLD.MART_CITY_DAILY_KPIS FOR UPDATE",
            "SELECT * FROM @my_stage/data.csv",
            "DESC TABLE SILVER.FCT_ORDERS",
            "REPLACE INTO SILVER.FCT_ORDERS VALUES (1)",
            "SELECT * FROM /* unterminated",
        ]
        for query in malicious_queries:
            with self.subTest(query=query):
                with self.assertRaises(SQLSecurityError):
                    validate_select_only(
                        query,
                        max_rows=500,
                        allowed_tables=DEFAULT_ALLOWED_TABLES,
                    )

    def test_blocks_unauthorized_bronze_or_system_table(self) -> None:
        sql = "SELECT EMAIL, PHONE FROM BRONZE.RAW_CUSTOMERS LIMIT 10"
        with self.assertRaises(SQLSecurityError):
            validate_select_only(sql, max_rows=500, allowed_tables=DEFAULT_ALLOWED_TABLES)


if __name__ == "__main__":
    unittest.main()

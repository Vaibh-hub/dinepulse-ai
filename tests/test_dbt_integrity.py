"""Structural integrity checks for dbt_dinepulse models, schema tests, and SQL/DAG files."""

from __future__ import annotations

import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DBT_ROOT = ROOT / "dbt_dinepulse"


def count_dbt_tests(dbt_root: Path) -> tuple[int, int, int]:
    """Return (schema_tests, singular_tests, total_tests) without requiring PyYAML."""
    schema_tests = 0
    test_names = ("not_null", "unique", "relationships", "accepted_values")
    for yml_path in (dbt_root / "models").rglob("*.yml"):
        if yml_path.name == "_sources.yml":
            continue
        text = yml_path.read_text(encoding="utf-8")
        for test_name in test_names:
            schema_tests += len(re.findall(rf"^\s*-\s+{test_name}\b", text, flags=re.MULTILINE))

    singular_tests = len(list((dbt_root / "tests").glob("*.sql")))
    return schema_tests, singular_tests, schema_tests + singular_tests


class TestProjectIntegrity(unittest.TestCase):
    def test_expected_dbt_models_exist(self) -> None:
        staging = list((DBT_ROOT / "models" / "staging").glob("stg_*.sql"))
        core_dims = list((DBT_ROOT / "models" / "marts" / "core").glob("dim_*.sql"))
        core_fcts = list((DBT_ROOT / "models" / "marts" / "core").glob("fct_*.sql"))
        marts = list((DBT_ROOT / "models" / "marts" / "analytics").glob("mart_*.sql"))

        self.assertEqual(len(staging), 7)
        self.assertEqual(len(core_dims), 5)
        self.assertEqual(len(core_fcts), 2)
        self.assertEqual(len(marts), 4)

    def test_incremental_models_use_merge_strategy(self) -> None:
        for rel in (
            "models/marts/core/fct_orders.sql",
            "models/marts/core/fct_reviews.sql",
            "models/marts/analytics/mart_city_daily_kpis.sql",
        ):
            sql = (DBT_ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("materialized='incremental'", sql)
            self.assertIn("incremental_strategy='merge'", sql)
            self.assertIn("is_incremental()", sql)

    def test_dbt_data_quality_tests_present(self) -> None:
        schema_tests, singular_tests, total_tests = count_dbt_tests(DBT_ROOT)
        self.assertGreaterEqual(schema_tests, 50)
        self.assertEqual(singular_tests, 3)
        self.assertEqual(total_tests, schema_tests + singular_tests)

    def test_all_python_files_parse_cleanly(self) -> None:
        for folder in ("config", "scripts", "src", "streamlit_app", "airflow", "tests"):
            for py_file in (ROOT / folder).rglob("*.py"):
                source = py_file.read_text(encoding="utf-8")
                ast.parse(source, filename=str(py_file))

    def test_snowflake_sql_scripts_exist(self) -> None:
        sql_files = sorted((ROOT / "snowflake").glob("*.sql"))
        self.assertEqual(len(sql_files), 5)


if __name__ == "__main__":
    unittest.main()

"""Tests for the 7 relational CSV data generator (1M records at scale=1.0)."""

from __future__ import annotations

import csv
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from scripts.generate_data import BASE_COUNTS, compute_counts, generate_all_datasets


class TestGenerateData(unittest.TestCase):
    def test_base_counts_total_one_million(self) -> None:
        self.assertEqual(len(BASE_COUNTS), 7)
        self.assertEqual(sum(BASE_COUNTS.values()), 1_000_000)

    def test_compute_counts_rejects_non_positive_scale(self) -> None:
        with self.assertRaises(ValueError):
            compute_counts(0)
        with self.assertRaises(ValueError):
            compute_counts(-0.5)

    def test_generated_files_foreign_keys_and_financial_math(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            counts = generate_all_datasets(out, scale=0.002, seed=7)
            self.assertEqual(len(counts), 7)

            # Verify every file exists and matches returned row counts
            data: dict[str, list[dict[str, str]]] = {}
            for table, expected in counts.items():
                path = out / f"{table}.csv"
                self.assertTrue(path.exists(), f"Missing {path}")
                with path.open(encoding="utf-8") as fh:
                    rows = list(csv.DictReader(fh))
                self.assertEqual(len(rows), expected)
                data[table] = rows

            city_ids = {r["city_id"] for r in data["cities"]}
            cust_ids = {r["customer_id"] for r in data["customers"]}
            rest_ids = {r["restaurant_id"] for r in data["restaurants"]}
            part_ids = {r["partner_id"] for r in data["delivery_partners"]}
            order_ids = {r["order_id"] for r in data["orders"]}

            # Referential integrity + order financial reconciliation
            for o in data["orders"]:
                self.assertIn(o["customer_id"], cust_ids)
                self.assertIn(o["restaurant_id"], rest_ids)
                self.assertIn(o["partner_id"], part_ids)
                self.assertIn(o["city_id"], city_ids)

                subtotal = float(o["subtotal_usd"])
                fee = float(o["delivery_fee_usd"])
                discount = float(o["discount_usd"])
                tax = float(o["tax_usd"])
                total = float(o["total_usd"])
                expected_total = round(max(0.0, subtotal + fee + tax - discount), 2)
                self.assertAlmostEqual(total, expected_total, places=2)
                self.assertGreaterEqual(total, 0.0)

                if o["delivered_ts"]:
                    order_dt = datetime.strptime(o["order_ts"], "%Y-%m-%d %H:%M:%S")
                    deliv_dt = datetime.strptime(o["delivered_ts"], "%Y-%m-%d %H:%M:%S")
                    self.assertGreaterEqual(deliv_dt, order_dt)

            seen_review_orders: set[str] = set()
            for rv in data["reviews"]:
                self.assertIn(rv["order_id"], order_ids)
                self.assertNotIn(rv["order_id"], seen_review_orders)
                seen_review_orders.add(rv["order_id"])
                self.assertIn(rv["customer_id"], cust_ids)
                self.assertIn(rv["restaurant_id"], rest_ids)
                self.assertIn(int(rv["rating"]), {1, 2, 3, 4, 5})

    def test_deterministic_seed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
            generate_all_datasets(Path(tmp1), scale=0.0005, seed=123)
            generate_all_datasets(Path(tmp2), scale=0.0005, seed=123)
            self.assertEqual(
                (Path(tmp1) / "orders.csv").read_text(encoding="utf-8"),
                (Path(tmp2) / "orders.csv").read_text(encoding="utf-8"),
            )


if __name__ == "__main__":
    unittest.main()

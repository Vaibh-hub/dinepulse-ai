"""Generate the 7 relational CSV datasets for DinePulse AI (1,000,000 records at scale=1.0).

Dataset row counts at scale=1.0:
    1. cities.csv             :     100
    2. customers.csv          : 120,000
    3. restaurants.csv        :   5,000
    4. menu_items.csv         :  74,900
    5. delivery_partners.csv  :  20,000
    6. orders.csv             : 500,000
    7. reviews.csv            : 280,000
    ------------------------------------
    TOTAL                     : 1,000,000

Pure Python standard library implementation so it runs everywhere with zero
extra dependencies. Deterministic via --seed.
"""

from __future__ import annotations

import argparse
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

BASE_COUNTS: dict[str, int] = {
    "cities": 100,
    "customers": 120_000,
    "restaurants": 5_000,
    "menu_items": 74_900,
    "delivery_partners": 20_000,
    "orders": 500_000,
    "reviews": 280_000,
}

STATES_AND_CITIES: list[tuple[str, str, str, str]] = [
    ("Bengaluru", "Karnataka", "India", "Asia/Kolkata"),
    ("Mumbai", "Maharashtra", "India", "Asia/Kolkata"),
    ("Delhi", "Delhi", "India", "Asia/Kolkata"),
    ("Hyderabad", "Telangana", "India", "Asia/Kolkata"),
    ("Chennai", "Tamil Nadu", "India", "Asia/Kolkata"),
    ("Pune", "Maharashtra", "India", "Asia/Kolkata"),
    ("Kolkata", "West Bengal", "India", "Asia/Kolkata"),
    ("Ahmedabad", "Gujarat", "India", "Asia/Kolkata"),
    ("Jaipur", "Rajasthan", "India", "Asia/Kolkata"),
    ("Lucknow", "Uttar Pradesh", "India", "Asia/Kolkata"),
    ("Noida", "Uttar Pradesh", "India", "Asia/Kolkata"),
    ("Gurugram", "Haryana", "India", "Asia/Kolkata"),
    ("Kochi", "Kerala", "India", "Asia/Kolkata"),
    ("Indore", "Madhya Pradesh", "India", "Asia/Kolkata"),
    ("Chandigarh", "Chandigarh", "India", "Asia/Kolkata"),
    ("Surat", "Gujarat", "India", "Asia/Kolkata"),
    ("Nagpur", "Maharashtra", "India", "Asia/Kolkata"),
    ("Coimbatore", "Tamil Nadu", "India", "Asia/Kolkata"),
    ("Bhopal", "Madhya Pradesh", "India", "Asia/Kolkata"),
    ("Visakhapatnam", "Andhra Pradesh", "India", "Asia/Kolkata"),
]

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Reyansh", "Ananya", "Diya",
    "Isha", "Kavya", "Meera", "Priya", "Rohan", "Siddharth", "Tanvi", "Varun",
    "Neha", "Karan", "Sneha", "Rahul", "Pooja", "Vikram", "Aditi", "Nikhil",
]

LAST_NAMES = [
    "Sharma", "Verma", "Mishra", "Gupta", "Patel", "Reddy", "Nair", "Iyer",
    "Singh", "Kumar", "Joshi", "Mehta", "Desai", "Bhat", "Kulkarni", "Rao",
]

CUISINES = [
    "North Indian", "South Indian", "Chinese", "Italian", "Biryani",
    "Fast Food", "Desserts", "Healthy Bowls", "Street Food", "Mexican",
]

RESTAURANT_PREFIXES = [
    "Spice", "Royal", "Urban", "Tandoor", "Golden", "Bistro", "Curry",
    "Fresh", "Zaika", "Flavors", "Kitchen", "Bombay", "Deccan", "Masala",
]

RESTAURANT_SUFFIXES = [
    "Hub", "Express", "House", "Corner", "Kitchen", "Lounge", "Republic",
    "Station", "Point", "Craft", "Eatery", "Diner",
]

MENU_CATEGORIES = ["Starters", "Mains", "Breads", "Rice & Biryani", "Beverages", "Desserts"]

ITEM_BASES = [
    "Paneer Tikka", "Butter Chicken", "Veg Biryani", "Chicken Biryani", "Masala Dosa",
    "Margherita Pizza", "Hakka Noodles", "Spring Rolls", "Chole Bhature", "Dal Makhani",
    "Garlic Naan", "Cold Coffee", "Gulab Jamun", "Brownie Sundae", "Quinoa Bowl",
    "Burrito Wrap", "Manchurian", "Tandoori Roti", "Lassi", "Cheesecake",
]

PROMO_CODES = ["", "", "", "WELCOME50", "FEAST20", "WEEKEND15", "PULSE10", "FREESHIP"]
PAYMENT_METHODS = ["upi", "credit_card", "debit_card", "wallet", "cash_on_delivery"]
VEHICLE_TYPES = ["bike", "scooter", "ev_scooter", "bicycle"]
LOYALTY_TIERS = ["bronze", "silver", "gold", "platinum"]

POSITIVE_REVIEWS = [
    "Food arrived piping hot and the packaging was spotless. Definitely ordering again!",
    "Super fast delivery and generous portions. The biryani tasted freshly made.",
    "Great value for money, accurate order, and polite delivery partner.",
    "Loved the flavors and quick prep time. Everything arrived right on schedule.",
    "Consistent quality every time we order. Packaging prevented any spills.",
]

NEUTRAL_REVIEWS = [
    "Taste was decent and delivery arrived close to the estimated window.",
    "Good food overall, though the portion size felt slightly smaller than expected.",
    "Order was accurate and warm enough. Nothing extraordinary, but reliable.",
    "Packaging was okay and delivery took around 40 minutes during peak dinner hours.",
]

NEGATIVE_REVIEWS = [
    "Order arrived 35 minutes late and the food was lukewarm. Very disappointing.",
    "Missing item in the bag and the gravy leaked all over the container.",
    "Customer support took too long to respond after a wrong item was delivered.",
    "Too expensive for the quality received. Fries were soggy on arrival.",
    "Delivery partner couldn't find the address and the meal arrived cold.",
]


def compute_counts(scale: float) -> dict[str, int]:
    """Scale dataset sizes while ensuring every table has at least 1 row."""
    if scale <= 0:
        raise ValueError("scale must be positive")
    return {name: max(1, round(count * scale)) for name, count in BASE_COUNTS.items()}


def _write_csv(path: Path, header: list[str], rows) -> int:
    count = 0
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        for row in rows:
            writer.writerow(row)
            count += 1
    return count


def generate_all_datasets(
    output_dir: Path,
    scale: float = 1.0,
    seed: int = 42,
    reference_end_date: datetime | None = None,
) -> dict[str, int]:
    """Generate all 7 relational CSV files and return exact row counts."""
    output_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    counts = compute_counts(scale)
    end_dt = reference_end_date or datetime(2026, 12, 26, 23, 59, 0)
    start_dt = end_dt - timedelta(days=365)

    n_cities = counts["cities"]
    n_customers = counts["customers"]
    n_restaurants = counts["restaurants"]
    n_menu_items = counts["menu_items"]
    n_partners = counts["delivery_partners"]
    n_orders = counts["orders"]
    n_reviews = min(counts["reviews"], n_orders)  # each review maps to a unique order

    written: dict[str, int] = {}

    # 1. cities.csv
    def city_rows():
        for i in range(1, n_cities + 1):
            base_city, state, country, tz = STATES_AND_CITIES[(i - 1) % len(STATES_AND_CITIES)]
            suffix = "" if i <= len(STATES_AND_CITIES) else f" Zone {i // len(STATES_AND_CITIES)}"
            tier = rng.choice(["tier_1", "tier_2", "tier_3"])
            pop_band = rng.choice(["mega", "large", "medium"])
            yield [f"CIT-{i:04d}", f"{base_city}{suffix}", state, country, tz, tier, pop_band]

    written["cities"] = _write_csv(
        output_dir / "cities.csv",
        ["city_id", "city_name", "state", "country", "timezone", "delivery_zone_tier", "population_band"],
        city_rows(),
    )

    # 2. customers.csv
    def customer_rows():
        for i in range(1, n_customers + 1):
            fname = rng.choice(FIRST_NAMES)
            lname = rng.choice(LAST_NAMES)
            cid = rng.randint(1, n_cities)
            signup = (start_dt - timedelta(days=rng.randint(0, 730))).strftime("%Y-%m-%d")
            loyalty = rng.choices(LOYALTY_TIERS, weights=[45, 30, 18, 7], k=1)[0]
            is_active = rng.random() > 0.08
            yield [
                f"CUST-{i:07d}",
                f"{fname} {lname}",
                f"{fname.lower()}.{lname.lower()}.{i}@example.com",
                f"+91-{rng.randint(6000000000, 9999999999)}",
                f"CIT-{cid:04d}",
                signup,
                loyalty,
                str(is_active).lower(),
            ]

    written["customers"] = _write_csv(
        output_dir / "customers.csv",
        ["customer_id", "full_name", "email", "phone", "city_id", "signup_date", "loyalty_tier", "is_active"],
        customer_rows(),
    )

    # 3. restaurants.csv (store city mapping so orders stay city-consistent)
    restaurant_city: list[int] = [0] * (n_restaurants + 1)

    def restaurant_rows():
        for i in range(1, n_restaurants + 1):
            cid = rng.randint(1, n_cities)
            restaurant_city[i] = cid
            name = f"{rng.choice(RESTAURANT_PREFIXES)} {rng.choice(RESTAURANT_SUFFIXES)} #{i}"
            cuisine = rng.choice(CUISINES)
            price_tier = rng.choices(["$", "$$", "$$$"], weights=[35, 50, 15], k=1)[0]
            avg_prep = round(rng.uniform(12.0, 42.0), 2)
            cloud = rng.random() < 0.28
            onboarded = (start_dt - timedelta(days=rng.randint(0, 900))).strftime("%Y-%m-%d")
            is_active = rng.random() > 0.05
            yield [
                f"RST-{i:05d}",
                name,
                cuisine,
                f"CIT-{cid:04d}",
                price_tier,
                avg_prep,
                str(cloud).lower(),
                onboarded,
                str(is_active).lower(),
            ]

    written["restaurants"] = _write_csv(
        output_dir / "restaurants.csv",
        [
            "restaurant_id", "restaurant_name", "cuisine_type", "city_id",
            "price_tier", "avg_prep_mins", "is_cloud_kitchen", "onboarded_date", "is_active",
        ],
        restaurant_rows(),
    )

    # 4. menu_items.csv
    def menu_item_rows():
        for i in range(1, n_menu_items + 1):
            rid = ((i - 1) % n_restaurants) + 1
            item = rng.choice(ITEM_BASES)
            category = rng.choice(MENU_CATEGORIES)
            price = round(rng.uniform(2.50, 24.99), 2)
            is_veg = rng.random() < 0.58
            is_avail = rng.random() > 0.07
            yield [
                f"MNU-{i:07d}",
                f"RST-{rid:05d}",
                f"{item}",
                category,
                f"{price:.2f}",
                str(is_veg).lower(),
                str(is_avail).lower(),
            ]

    written["menu_items"] = _write_csv(
        output_dir / "menu_items.csv",
        ["menu_item_id", "restaurant_id", "item_name", "category", "price_usd", "is_veg", "is_available"],
        menu_item_rows(),
    )

    # 5. delivery_partners.csv
    def partner_rows():
        for i in range(1, n_partners + 1):
            fname = rng.choice(FIRST_NAMES)
            lname = rng.choice(LAST_NAMES)
            cid = rng.randint(1, n_cities)
            vehicle = rng.choices(VEHICLE_TYPES, weights=[38, 35, 20, 7], k=1)[0]
            joined = (start_dt - timedelta(days=rng.randint(0, 600))).strftime("%Y-%m-%d")
            baseline = round(rng.uniform(3.6, 4.95), 2)
            is_active = rng.random() > 0.1
            yield [
                f"PRT-{i:06d}",
                f"{fname} {lname}",
                f"CIT-{cid:04d}",
                vehicle,
                joined,
                f"{baseline:.2f}",
                str(is_active).lower(),
            ]

    written["delivery_partners"] = _write_csv(
        output_dir / "delivery_partners.csv",
        ["partner_id", "full_name", "city_id", "vehicle_type", "joined_date", "rating_baseline", "is_active"],
        partner_rows(),
    )

    # 6. orders.csv & 7. reviews.csv (streamed simultaneously for low memory & exact FK integrity)
    total_window_secs = int((end_dt - start_dt).total_seconds())
    review_counter = 0
    order_statuses = ["delivered", "cancelled", "refunded", "in_transit"]
    status_weights = [86, 8, 4, 2]

    orders_path = output_dir / "orders.csv"
    reviews_path = output_dir / "reviews.csv"

    with (
        orders_path.open("w", newline="", encoding="utf-8") as ofh,
        reviews_path.open("w", newline="", encoding="utf-8") as rfh,
    ):
        ow = csv.writer(ofh)
        rw = csv.writer(rfh)
        ow.writerow([
            "order_id", "customer_id", "restaurant_id", "partner_id", "city_id",
            "order_ts", "delivered_ts", "status", "payment_method",
            "subtotal_usd", "delivery_fee_usd", "discount_usd", "tax_usd", "total_usd",
            "promo_code", "updated_at",
        ])
        rw.writerow([
            "review_id", "order_id", "customer_id", "restaurant_id",
            "rating", "review_text", "review_ts", "updated_at",
        ])

        for i in range(1, n_orders + 1):
            cust_id = rng.randint(1, n_customers)
            rest_id = rng.randint(1, n_restaurants)
            part_id = rng.randint(1, n_partners)
            city_id = restaurant_city[rest_id]

            order_dt = start_dt + timedelta(seconds=rng.randint(0, total_window_secs - 7200))
            status = rng.choices(order_statuses, weights=status_weights, k=1)[0]

            if status in ("delivered", "refunded"):
                delivery_mins = rng.randint(18, 72)
                delivered_dt = order_dt + timedelta(minutes=delivery_mins)
                delivered_str = delivered_dt.strftime("%Y-%m-%d %H:%M:%S")
                updated_dt = delivered_dt + timedelta(minutes=rng.randint(0, 60))
            else:
                delivered_dt = None
                delivered_str = ""
                updated_dt = order_dt + timedelta(minutes=rng.randint(5, 35))

            subtotal = round(rng.uniform(6.0, 85.0), 2)
            delivery_fee = 0.00 if subtotal >= 40.0 else round(rng.uniform(1.49, 4.99), 2)
            promo = rng.choice(PROMO_CODES)
            discount_pct = 0.15 if promo else 0.0
            discount = round(min(subtotal * discount_pct, 12.0), 2)
            taxable = max(0.0, subtotal - discount)
            tax = round(taxable * 0.05, 2)
            total = round(max(0.0, subtotal + delivery_fee + tax - discount), 2)
            payment = rng.choices(PAYMENT_METHODS, weights=[42, 22, 12, 14, 10], k=1)[0]

            order_key = f"ORD-{i:08d}"
            cust_key = f"CUST-{cust_id:07d}"
            rest_key = f"RST-{rest_id:05d}"

            ow.writerow([
                order_key,
                cust_key,
                rest_key,
                f"PRT-{part_id:06d}",
                f"CIT-{city_id:04d}",
                order_dt.strftime("%Y-%m-%d %H:%M:%S"),
                delivered_str,
                status,
                payment,
                f"{subtotal:.2f}",
                f"{delivery_fee:.2f}",
                f"{discount:.2f}",
                f"{tax:.2f}",
                f"{total:.2f}",
                promo,
                updated_dt.strftime("%Y-%m-%d %H:%M:%S"),
            ])

            # Emit reviews evenly so we hit exact target n_reviews
            remaining_orders = n_orders - i + 1
            remaining_reviews = n_reviews - review_counter
            if remaining_reviews > 0 and (
                remaining_reviews >= remaining_orders
                or rng.random() < (remaining_reviews / remaining_orders)
            ):
                review_counter += 1
                rating = rng.choices([1, 2, 3, 4, 5], weights=[8, 9, 15, 31, 37], k=1)[0]
                if rating >= 4:
                    text = rng.choice(POSITIVE_REVIEWS)
                elif rating == 3:
                    text = rng.choice(NEUTRAL_REVIEWS)
                else:
                    text = rng.choice(NEGATIVE_REVIEWS)
                base_review_dt = delivered_dt or updated_dt
                review_dt = base_review_dt + timedelta(minutes=rng.randint(10, 4320))
                rw.writerow([
                    f"REV-{review_counter:08d}",
                    order_key,
                    cust_key,
                    rest_key,
                    rating,
                    text,
                    review_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    review_dt.strftime("%Y-%m-%d %H:%M:%S"),
                ])

    written["orders"] = n_orders
    written["reviews"] = review_counter
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate DinePulse AI relational CSV datasets.")
    parser.add_argument(
        "--scale",
        type=float,
        default=1.0,
        help="Scale factor (1.0 = 1,000,000 total records; 0.001 = ~1,000 records for tests).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/raw"),
        help="Directory where the 7 CSV files will be written.",
    )
    parser.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed.")
    args = parser.parse_args()

    counts = generate_all_datasets(output_dir=args.output_dir, scale=args.scale, seed=args.seed)
    total = sum(counts.values())
    print(f"Generated {len(counts)} CSV datasets in '{args.output_dir}' ({total:,} total records):")
    for table, count in counts.items():
        print(f"  - {table}.csv: {count:,} rows")


if __name__ == "__main__":
    main()

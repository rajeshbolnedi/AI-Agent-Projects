"""Build data/sample_sales.sqlite from the sample CSV.

The SQLite file has two tables:
- sales: the same rows as sample_sales.csv
- products: a small lookup table for later SQL joins
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = PROJECT_ROOT / "data" / "sample_sales.csv"
DB_PATH = PROJECT_ROOT / "data" / "sample_sales.sqlite"

PRODUCTS = [
    ("Laptop", "Electronics", 900, 620),
    ("Phone", "Electronics", 400, 250),
    ("Tablet", "Electronics", 350, 210),
    ("Monitor", "Electronics", 220, 140),
    ("Keyboard", "Accessories", 40, 18),
]


def main() -> None:
    sales = pd.read_csv(CSV_PATH)
    if DB_PATH.exists():
        DB_PATH.unlink()
    with sqlite3.connect(DB_PATH) as connection:
        sales.to_sql("sales", connection, index=False)
        connection.execute(
            """
            CREATE TABLE products (
                product TEXT PRIMARY KEY,
                category TEXT NOT NULL,
                list_price INTEGER NOT NULL,
                unit_cost INTEGER NOT NULL
            )
            """
        )
        connection.executemany(
            "INSERT INTO products (product, category, list_price, unit_cost) VALUES (?, ?, ?, ?)",
            PRODUCTS,
        )
        connection.commit()
    print(f"Wrote {DB_PATH}")
    print(f"sales rows: {len(sales)}")
    print(f"products rows: {len(PRODUCTS)}")


if __name__ == "__main__":
    main()

"""Load all Olist CSVs into PostgreSQL.

Usage:
    python ingestion/load_olist.py                        # load all 8 tables
    python ingestion/load_olist.py --table orders         # load one table
    python ingestion/load_olist.py --table orders --csv path/to/orders.csv
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from config import settings
from ingestion.loader import ColumnDef, TableSchema, load_csv
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent.parent / "data"

# ── Schema registry ────────────────────────────────────────────────────────────

SCHEMAS: dict[str, TableSchema] = {
    "orders": TableSchema(
        table_name="orders",
        csv_path=DATA_DIR / "olist_orders_dataset.csv",
        columns=[
            ColumnDef("order_id", "TEXT", nullable=False, primary_key=True),
            ColumnDef("customer_id", "TEXT", nullable=False),
            ColumnDef("order_status", "TEXT", nullable=False),
            ColumnDef("order_purchase_timestamp", "TIMESTAMP"),
            ColumnDef("order_approved_at", "TIMESTAMP"),
            ColumnDef("order_delivered_carrier_date", "TIMESTAMP"),
            ColumnDef("order_delivered_customer_date", "TIMESTAMP"),
            ColumnDef("order_estimated_delivery_date", "TIMESTAMP"),
        ],
    ),
    "order_items": TableSchema(
        table_name="order_items",
        csv_path=DATA_DIR / "olist_order_items_dataset.csv",
        columns=[
            ColumnDef("order_id", "TEXT", nullable=False, primary_key=True),
            ColumnDef("order_item_id", "INTEGER", nullable=False, primary_key=True),
            ColumnDef("product_id", "TEXT", nullable=False),
            ColumnDef("seller_id", "TEXT", nullable=False),
            ColumnDef("shipping_limit_date", "TIMESTAMP"),
            ColumnDef("price", "NUMERIC"),
            ColumnDef("freight_value", "NUMERIC"),
        ],
    ),
    "customers": TableSchema(
        table_name="customers",
        csv_path=DATA_DIR / "olist_customers_dataset.csv",
        columns=[
            ColumnDef("customer_id", "TEXT", nullable=False, primary_key=True),
            ColumnDef("customer_unique_id", "TEXT", nullable=False),
            ColumnDef("customer_zip_code_prefix", "TEXT"),
            ColumnDef("customer_city", "TEXT"),
            ColumnDef("customer_state", "TEXT"),
        ],
    ),
    "products": TableSchema(
        table_name="products",
        csv_path=DATA_DIR / "olist_products_dataset.csv",
        columns=[
            ColumnDef("product_id", "TEXT", nullable=False, primary_key=True),
            ColumnDef("product_category_name", "TEXT"),
            ColumnDef("product_name_lenght", "INTEGER"),
            ColumnDef("product_description_lenght", "INTEGER"),
            ColumnDef("product_photos_qty", "INTEGER"),
            ColumnDef("product_weight_g", "NUMERIC"),
            ColumnDef("product_length_cm", "NUMERIC"),
            ColumnDef("product_height_cm", "NUMERIC"),
            ColumnDef("product_width_cm", "NUMERIC"),
        ],
    ),
    "sellers": TableSchema(
        table_name="sellers",
        csv_path=DATA_DIR / "olist_sellers_dataset.csv",
        columns=[
            ColumnDef("seller_id", "TEXT", nullable=False, primary_key=True),
            ColumnDef("seller_zip_code_prefix", "TEXT"),
            ColumnDef("seller_city", "TEXT"),
            ColumnDef("seller_state", "TEXT"),
        ],
    ),
    "order_reviews": TableSchema(
        table_name="order_reviews",
        csv_path=DATA_DIR / "olist_order_reviews_dataset.csv",
        columns=[
            ColumnDef("review_id", "TEXT"),  # dataset has 814 duplicate review_ids
            ColumnDef("order_id", "TEXT"),
            ColumnDef("review_score", "INTEGER"),
            ColumnDef("review_comment_title", "TEXT"),
            ColumnDef("review_comment_message", "TEXT"),
            ColumnDef("review_creation_date", "TIMESTAMP"),
            ColumnDef("review_answer_timestamp", "TIMESTAMP"),
        ],
    ),
    "order_payments": TableSchema(
        table_name="order_payments",
        csv_path=DATA_DIR / "olist_order_payments_dataset.csv",
        columns=[
            ColumnDef("order_id", "TEXT", nullable=False, primary_key=True),
            ColumnDef("payment_sequential", "INTEGER", nullable=False, primary_key=True),
            ColumnDef("payment_type", "TEXT"),
            ColumnDef("payment_installments", "INTEGER"),
            ColumnDef("payment_value", "NUMERIC"),
        ],
    ),
    "geolocation": TableSchema(
        table_name="geolocation",
        csv_path=DATA_DIR / "olist_geolocation_dataset.csv",
        columns=[
            ColumnDef("geolocation_zip_code_prefix", "TEXT"),
            ColumnDef("geolocation_lat", "NUMERIC"),
            ColumnDef("geolocation_lng", "NUMERIC"),
            ColumnDef("geolocation_city", "TEXT"),
            ColumnDef("geolocation_state", "TEXT"),
        ],
    ),
    "product_category_name_translation": TableSchema(
        table_name="product_category_name_translation",
        csv_path=DATA_DIR / "product_category_name_translation.csv",
        columns=[
            ColumnDef("product_category_name", "TEXT", nullable=False, primary_key=True),
            ColumnDef("product_category_name_english", "TEXT"),
        ],
    ),
}

# ── CLI ────────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Load Olist CSVs into PostgreSQL")
    parser.add_argument("--table", choices=list(SCHEMAS.keys()), help="Load a single table")
    parser.add_argument("--csv", type=Path, help="Override the default CSV path for --table")
    args = parser.parse_args()

    sync_url = settings.SYNC_DATABASE_URL

    targets: list[TableSchema] = []

    if args.table:
        schema = SCHEMAS[args.table]
        if args.csv:
            schema = TableSchema(
                table_name=schema.table_name,
                columns=schema.columns,
                csv_path=args.csv,
            )
        targets.append(schema)
    else:
        targets = list(SCHEMAS.values())

    total_rows = 0
    for schema in targets:
        if schema.csv_path is None:
            logger.error("No CSV path for table '%s' — skipping", schema.table_name)
            continue
        logger.info("Loading '%s' from %s ...", schema.table_name, schema.csv_path)
        try:
            rows = load_csv(csv_path=schema.csv_path, schema=schema, db_url=sync_url)
            total_rows += rows
        except RuntimeError as exc:
            logger.error("%s", exc)
            sys.exit(1)

    logger.info("Done. Total rows inserted: %d", total_rows)


if __name__ == "__main__":
    main()

"""Generic CSV → PostgreSQL loader."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pandas as pd
from sqlalchemy import create_engine, inspect, text

logger = logging.getLogger(__name__)

PgType = Literal["TEXT", "INTEGER", "BIGINT", "NUMERIC", "BOOLEAN", "TIMESTAMP", "DATE"]

_TIMESTAMP_TYPES: frozenset[str] = frozenset({"TIMESTAMP", "DATE"})


@dataclass
class ColumnDef:
    name: str
    pg_type: PgType
    nullable: bool = True
    primary_key: bool = False


@dataclass
class TableSchema:
    table_name: str
    columns: list[ColumnDef]
    csv_path: Path | None = None  # optional default path; overridable at call time


def _build_create_ddl(schema: TableSchema) -> str:
    col_defs = []
    pk_cols = [c.name for c in schema.columns if c.primary_key]

    for col in schema.columns:
        null_clause = "" if col.nullable else " NOT NULL"
        col_defs.append(f'    "{col.name}" {col.pg_type}{null_clause}')

    if pk_cols:
        quoted = ", ".join(f'"{c}"' for c in pk_cols)
        col_defs.append(f"    PRIMARY KEY ({quoted})")

    body = ",\n".join(col_defs)
    return f'CREATE TABLE "{schema.table_name}" (\n{body}\n);'


def _read_and_cast(csv_path: Path, schema: TableSchema) -> pd.DataFrame:
    schema_cols = {c.name for c in schema.columns}

    # Read everything as str, then cast per column below
    df = pd.read_csv(csv_path, dtype=str, keep_default_na=True, encoding="utf-8-sig")

    # Validate columns
    csv_cols = set(df.columns)
    missing = schema_cols - csv_cols
    extra = csv_cols - schema_cols
    if missing:
        raise ValueError(f"CSV is missing columns required by schema: {sorted(missing)}")
    if extra:
        logger.warning("CSV has extra columns not in schema (will be dropped): %s", sorted(extra))

    # Keep only schema columns in schema order
    df = df[[c.name for c in schema.columns]]

    # Type casting
    for col in schema.columns:
        series = df[col.name]
        pg = col.pg_type

        if pg in _TIMESTAMP_TYPES:
            df[col.name] = pd.to_datetime(series, errors="coerce")
        elif pg in ("INTEGER", "BIGINT"):
            df[col.name] = pd.to_numeric(series, errors="coerce").astype("Int64")
        elif pg == "NUMERIC":
            df[col.name] = pd.to_numeric(series, errors="coerce")
        elif pg == "BOOLEAN":
            df[col.name] = series.map({"true": True, "false": False, "1": True, "0": False})
        # TEXT stays as str (already read as str)

    return df


def load_csv(
    csv_path: Path,
    schema: TableSchema,
    db_url: str,
    chunk_size: int = 10_000,
) -> int:
    """
    Load a CSV into Postgres according to schema.

    Raises if the table already exists.
    Returns the number of rows inserted.
    """
    engine = create_engine(db_url)

    with engine.connect() as conn:
        inspector = inspect(engine)
        if inspector.has_table(schema.table_name):
            raise RuntimeError(
                f"Table '{schema.table_name}' already exists. "
                "Drop it manually before reloading."
            )

        ddl = _build_create_ddl(schema)
        logger.debug("Creating table:\n%s", ddl)
        conn.execute(text(ddl))
        conn.commit()

    df = _read_and_cast(csv_path, schema)

    df.to_sql(
        schema.table_name,
        engine,
        if_exists="append",  # table already created above with correct types
        index=False,
        chunksize=chunk_size,
        method="multi",
    )

    row_count = len(df)
    logger.info("Loaded %d rows into '%s'", row_count, schema.table_name)
    return row_count

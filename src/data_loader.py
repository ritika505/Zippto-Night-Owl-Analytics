"""Validated raw dataset loaders with existence, column, and schema checks."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import (
    RAW_COST_RIDER_PATH,
    RAW_COST_SHEET_PATH,
    RAW_CUSTOMERS_PATH,
    RAW_EXPERIMENT_PATH,
    RAW_ORDERS_PATH,
    RAW_RIDERS_PATH,
    RAW_STORES_PATH,
)
from src.logger import get_logger

logger = get_logger("zippto.data_loader")

EXPECTED_COLUMNS: dict[str, set[str]] = {
    "orders": {
        "order_id", "customer_id", "store_id", "rider_id", "city",
        "created_at", "source_system", "status", "gmv", "discount",
        "delivery_fee", "promo_code", "promised_minutes",
        "delivered_minutes", "is_test",
    },
    "customers": {"customer_id", "city", "signup_date"},
    "stores": {"store_id", "city", "night_enabled"},
    "riders": {"rider_id", "city"},
    "experiment_assignment": {"customer_id", "experiment_group", "assigned_at"},
    "cost_rider_by_hour": {"hour", "rider_cost_per_order"},
}

EXPECTED_COST_SHEET_KEYS: set[str] = {
    "gross_margin_on_goods",
    "packaging_cost_per_order",
    "night_store_cost_per_store_per_night_inr",
}


@dataclass(frozen=True)
class RawBundle:
    """Container holding all validated read-only raw datasets."""

    orders: pd.DataFrame
    customers: pd.DataFrame
    stores: pd.DataFrame
    riders: pd.DataFrame
    experiment_assignment: pd.DataFrame
    cost_rider_by_hour: pd.DataFrame
    cost_sheet: dict[str, Any]


def _check_file_exists(path: Path) -> None:
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(
            f"Required input file not found: {path}. "
            "Verify the raw dataset folder exists and has not been moved."
        )


def _validate_columns(df: pd.DataFrame, table_name: str) -> None:
    expected = EXPECTED_COLUMNS[table_name]
    actual = set(df.columns)
    missing = expected - actual
    if missing:
        raise ValueError(
            f"Missing required columns in '{table_name}': {sorted(missing)}. "
            f"Found columns: {sorted(actual)}"
        )


def _read_csv_validated(
    path: Path, table_name: str, dtype: dict[str, Any] | None = None
) -> pd.DataFrame:
    _check_file_exists(path)
    df = pd.read_csv(path, dtype=dtype)
    _validate_columns(df, table_name)
    logger.info("Loaded %-22s rows=%7d cols=%2d from %s", table_name, len(df), len(df.columns), path.name)
    return df


def load_cost_sheet(path: Path = RAW_COST_SHEET_PATH) -> dict[str, Any]:
    """Load and validate cost_sheet.json financial parameters."""
    _check_file_exists(path)
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    missing = EXPECTED_COST_SHEET_KEYS - set(data.keys())
    if missing:
        raise ValueError(f"Missing keys in cost_sheet.json: {sorted(missing)}")
    for key in EXPECTED_COST_SHEET_KEYS:
        if not isinstance(data[key], (int, float)) or data[key] < 0:
            raise ValueError(f"Invalid cost parameter '{key}': {data[key]!r}")
    logger.info("Loaded cost_sheet.json: %s", {k: data[k] for k in sorted(EXPECTED_COST_SHEET_KEYS)})
    return data


def load_all_raw() -> RawBundle:
    """Load all raw datasets read-only with schema validation."""
    orders = _read_csv_validated(
        RAW_ORDERS_PATH,
        "orders",
        dtype={
            "order_id": "string",
            "customer_id": "string",
            "store_id": "string",
            "rider_id": "string",
            "city": "string",
            "created_at": "string",
            "source_system": "string",
            "status": "string",
            "promo_code": "string",
            "gmv": "float64",
            "discount": "float64",
            "delivery_fee": "float64",
            "promised_minutes": "int64",
            "delivered_minutes": "float64",
            "is_test": "bool",
        },
    )
    customers = _read_csv_validated(
        RAW_CUSTOMERS_PATH,
        "customers",
        dtype={"customer_id": "string", "city": "string", "signup_date": "string"},
    )
    stores = _read_csv_validated(
        RAW_STORES_PATH,
        "stores",
        dtype={"store_id": "string", "city": "string", "night_enabled": "bool"},
    )
    riders = _read_csv_validated(
        RAW_RIDERS_PATH,
        "riders",
        dtype={"rider_id": "string", "city": "string"},
    )
    experiment_assignment = _read_csv_validated(
        RAW_EXPERIMENT_PATH,
        "experiment_assignment",
        dtype={"customer_id": "string", "experiment_group": "string", "assigned_at": "string"},
    )
    cost_rider_by_hour = _read_csv_validated(
        RAW_COST_RIDER_PATH,
        "cost_rider_by_hour",
        dtype={"hour": "int64", "rider_cost_per_order": "float64"},
    )
    cost_sheet = load_cost_sheet(RAW_COST_SHEET_PATH)

    # Validate hourly rider cost table covers all 24 hours cleanly
    expected_hours = set(range(24))
    if set(cost_rider_by_hour["hour"].tolist()) != expected_hours or len(cost_rider_by_hour) != 24:
        raise ValueError("cost_rider_by_hour.csv must contain exactly hours 0..23.")

    return RawBundle(
        orders=orders,
        customers=customers,
        stores=stores,
        riders=riders,
        experiment_assignment=experiment_assignment,
        cost_rider_by_hour=cost_rider_by_hour,
        cost_sheet=cost_sheet,
    )

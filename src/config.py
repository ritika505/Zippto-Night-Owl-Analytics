"""Central configuration for paths, constants, timezone, and tolerances."""

from pathlib import Path
import pandas as pd

# Project root resolved dynamically from this file location
ROOT_DIR: Path = Path(__file__).resolve().parent.parent

# Read-only raw source directory (existing workspace folder)
RAW_DATA_DIR: Path = ROOT_DIR / "Datasets"

# Generated artifact directories
DATA_DIR: Path = ROOT_DIR / "data"
PROCESSED_DIR: Path = DATA_DIR / "processed"
OUTPUTS_DIR: Path = DATA_DIR / "outputs"
LOGS_DIR: Path = ROOT_DIR / "logs"
REPORTS_DIR: Path = ROOT_DIR / "reports"
SQL_DIR: Path = ROOT_DIR / "sql"
NOTEBOOKS_DIR: Path = ROOT_DIR / "notebooks"

# Database & log file paths
DUCKDB_PATH: Path = PROCESSED_DIR / "zippto.duckdb"
LOG_FILE: Path = LOGS_DIR / "pipeline.log"

# Raw input file paths
RAW_ORDERS_PATH: Path = RAW_DATA_DIR / "orders.csv"
RAW_CUSTOMERS_PATH: Path = RAW_DATA_DIR / "customers.csv"
RAW_STORES_PATH: Path = RAW_DATA_DIR / "stores.csv"
RAW_RIDERS_PATH: Path = RAW_DATA_DIR / "riders.csv"
RAW_EXPERIMENT_PATH: Path = RAW_DATA_DIR / "experiment_assignment.csv"
RAW_COST_RIDER_PATH: Path = RAW_DATA_DIR / "cost_rider_by_hour.csv"
RAW_COST_SHEET_PATH: Path = RAW_DATA_DIR / "cost_sheet.json"

# Processed parquet paths
CLEAN_ORDERS_PATH: Path = PROCESSED_DIR / "orders_clean.parquet"
CLEAN_REFUNDS_PATH: Path = PROCESSED_DIR / "refunds_clean.parquet"
CLEAN_CANCELLED_PATH: Path = PROCESSED_DIR / "cancelled_clean.parquet"
CLEAN_ORDERS_DEDUP_ALL_PATH: Path = PROCESSED_DIR / "orders_dedup_all.parquet"
STORE_NIGHTS_PATH: Path = PROCESSED_DIR / "store_nights.parquet"
CUSTOMER_MARTS_PATH: Path = PROCESSED_DIR / "customer_metrics.parquet"
STORE_MARTS_PATH: Path = PROCESSED_DIR / "store_metrics.parquet"

# Output report paths
M1_AUDIT_MD_PATH: Path = OUTPUTS_DIR / "m1_data_quality_audit.md"
M1_WATERFALL_CSV_PATH: Path = OUTPUTS_DIR / "m1_row_waterfall.csv"
M3_ANSWER_MD_PATH: Path = OUTPUTS_DIR / "m3_answer_table.md"
M3_ANSWER_CSV_PATH: Path = OUTPUTS_DIR / "m3_answer_table.csv"
VALIDATION_REPORT_MD_PATH: Path = OUTPUTS_DIR / "python_sql_validation_report.md"
VALIDATION_REPORT_CSV_PATH: Path = OUTPUTS_DIR / "python_sql_validation_report.csv"

# Core business constants (verified against Datasets/questions.md)
TIMEZONE: str = "Asia/Kolkata"
DATASET_START_DATE: str = "2026-08-03"
LAUNCH_DATE_STR: str = "2026-09-28"
LAUNCH_TS_IST: pd.Timestamp = pd.Timestamp("2026-09-28 00:00:00", tz=TIMEZONE)
DATASET_START_TS_IST: pd.Timestamp = pd.Timestamp("2026-08-03 00:00:00", tz=TIMEZONE)
NIGHT_HOUR_START: int = 0
NIGHT_HOUR_END_EXCL: int = 4

# Canonical city mapping (verified across all 13 raw spellings)
CITY_NORMALIZATION_MAP: dict[str, str] = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}
CANONICAL_CITIES: tuple[str, ...] = ("Bengaluru", "Mumbai", "Gurugram", "Hyderabad")

# Reproducibility & validation tolerances
RANDOM_SEED: int = 42
FLOAT_TOLERANCE: float = 1e-4
INT_TOLERANCE: int = 0


def ensure_directories() -> None:
    """Create all output directories if they do not exist."""
    for directory in (PROCESSED_DIR, OUTPUTS_DIR, LOGS_DIR, REPORTS_DIR):
        directory.mkdir(parents=True, exist_ok=True)

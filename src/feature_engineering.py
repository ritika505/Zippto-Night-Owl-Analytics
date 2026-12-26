"""Phase 3: DuckDB analytical database creation and grain-safe feature marts."""

import duckdb
import numpy as np
import pandas as pd

from src.config import (
    CLEAN_CANCELLED_PATH,
    CLEAN_ORDERS_PATH,
    CLEAN_REFUNDS_PATH,
    CUSTOMER_MARTS_PATH,
    DUCKDB_PATH,
    STORE_MARTS_PATH,
    STORE_NIGHTS_PATH,
    ensure_directories,
)
from src.data_loader import RawBundle, load_all_raw
from src.logger import get_logger
from src.unit_economics import (
    build_store_night_spine,
    enrich_orders_with_unit_economics,
    load_cost_parameters,
)

logger = get_logger("zippto.feature_engineering")


def build_customer_mart(
    orders_ue: pd.DataFrame,
    bundle: RawBundle,
) -> pd.DataFrame:
    """Build 1-row-per-customer mart covering ALL 42,000 assigned users (ITT safe)."""
    base = bundle.customers.merge(
        bundle.experiment_assignment, on="customer_id", how="inner"
    )
    if len(base) != len(bundle.experiment_assignment):
        raise AssertionError("Customer-experiment assignment join mismatch!")

    base["signup_dt"] = pd.to_datetime(base["signup_date"])
    launch_dt = pd.Timestamp("2026-09-28")
    base["tenure_days_at_launch"] = (launch_dt - base["signup_dt"]).dt.days.astype("int64")

    def _agg_slice(df: pd.DataFrame, prefix: str) -> pd.DataFrame:
        return (
            df.groupby("customer_id", as_index=False)
            .agg(
                **{
                    f"{prefix}_orders": ("order_id", "count"),
                    f"{prefix}_gmv": ("gmv", "sum"),
                    f"{prefix}_discount": ("discount", "sum"),
                    f"{prefix}_refunds": ("refund_amount", "sum"),
                    f"{prefix}_delivery_fee": ("delivery_fee", "sum"),
                    f"{prefix}_net_revenue": ("net_revenue", "sum"),
                    f"{prefix}_rider_cost": ("rider_cost", "sum"),
                    f"{prefix}_packaging_cost": ("packaging_cost", "sum"),
                    f"{prefix}_alloc_store_cost": ("allocated_night_store_cost", "sum"),
                    f"{prefix}_cm": ("contribution_margin", "sum"),
                    f"{prefix}_cm_before_store": ("contribution_margin_before_store", "sum"),
                    f"{prefix}_on_time_orders": ("is_on_time", "sum"),
                }
            )
        )

    pre_day = orders_ue.loc[~orders_ue["is_since_launch"] & ~orders_ue["is_night"]]
    post_day = orders_ue.loc[orders_ue["is_since_launch"] & ~orders_ue["is_night"]]
    post_night = orders_ue.loc[orders_ue["is_since_launch"] & orders_ue["is_night"]]
    post_all = orders_ue.loc[orders_ue["is_since_launch"]]

    mart = base
    for df_slice, pfx in [
        (pre_day, "pre_day"),
        (post_day, "post_day"),
        (post_night, "post_night"),
        (post_all, "post_total"),
    ]:
        mart = mart.merge(_agg_slice(df_slice, pfx), on="customer_id", how="left")

    num_cols = [c for c in mart.columns if c.startswith(("pre_", "post_"))]
    for col in num_cols:
        mart[col] = mart[col].fillna(0.0)
        if col.endswith(("_orders", "_on_time_orders")):
            mart[col] = mart[col].astype("int64")

    # Derived behavioral flags
    mart["has_pre_order"] = mart["pre_day_orders"] > 0
    mart["has_post_night_order"] = mart["post_night_orders"] >= 1
    mart["is_post_night_repeat"] = mart["post_night_orders"] >= 2
    mart["has_post_day_order"] = mart["post_day_orders"] >= 1
    mart["is_post_day_repeat"] = mart["post_day_orders"] >= 2
    mart["post_night_net_gmv"] = mart["post_night_gmv"] - mart["post_night_refunds"]
    mart["post_total_net_gmv"] = mart["post_total_gmv"] - mart["post_total_refunds"]
    mart["post_night_aov"] = np.where(
        mart["post_night_orders"] > 0, mart["post_night_gmv"] / mart["post_night_orders"], np.nan
    )
    mart["tenure_bucket"] = pd.cut(
        mart["tenure_days_at_launch"],
        bins=[-1, 90, 180, 300, 10000],
        labels=["0-90d", "91-180d", "181-300d", "300+d"],
    ).astype("string")

    if len(mart) != 42000:
        logger.warning("Customer mart row count is %d (expected 42,000).", len(mart))
    return mart


def build_store_mart(
    orders_ue: pd.DataFrame,
    store_nights: pd.DataFrame,
    stores: pd.DataFrame,
) -> pd.DataFrame:
    """Build 1-row-per-store analytical mart split cleanly by day vs night."""
    post = orders_ue.loc[orders_ue["is_since_launch"]]
    day_agg = (
        post.loc[~post["is_night"]]
        .groupby("store_id", as_index=False)
        .agg(
            day_orders=("order_id", "count"),
            day_gmv=("gmv", "sum"),
            day_refunds=("refund_amount", "sum"),
            day_net_revenue=("net_revenue", "sum"),
            day_cm=("contribution_margin", "sum"),
            day_on_time_orders=("is_on_time", "sum"),
        )
    )
    sn_agg = (
        store_nights.groupby("store_id", as_index=False)
        .agg(
            total_store_nights=("night_date_ist", "count"),
            zero_order_store_nights=("is_zero_order_night", "sum"),
            night_orders=("night_orders", "sum"),
            night_gmv=("gmv", "sum"),
            night_refunds=("refund_amount", "sum"),
            night_net_revenue=("net_revenue", "sum"),
            night_rider_cost=("rider_cost", "sum"),
            night_packaging_cost=("packaging_cost", "sum"),
            night_fixed_cost=("fixed_store_night_cost", "sum"),
            night_cm_before_store=("contribution_margin_before_store", "sum"),
            night_cm=("contribution_margin", "sum"),
            night_on_time_orders=("on_time_orders", "sum"),
            profitable_nights=("is_profitable_night", "sum"),
        )
    )
    mart = stores.merge(day_agg, on="store_id", how="left").merge(sn_agg, on="store_id", how="left").fillna(0)
    int_cols = [
        "day_orders", "day_on_time_orders", "total_store_nights", "zero_order_store_nights",
        "night_orders", "night_on_time_orders", "profitable_nights",
    ]
    for col in int_cols:
        mart[col] = mart[col].astype("int64")
    mart["avg_night_orders_per_night"] = np.where(
        mart["total_store_nights"] > 0, mart["night_orders"] / mart["total_store_nights"], 0.0
    )
    mart["night_cm_per_order"] = np.where(
        mart["night_orders"] > 0, mart["night_cm"] / mart["night_orders"], 0.0
    )
    mart["day_cm_per_order"] = np.where(
        mart["day_orders"] > 0, mart["day_cm"] / mart["day_orders"], 0.0
    )
    mart["night_on_time_pct"] = np.where(
        mart["night_orders"] > 0, 100.0 * mart["night_on_time_orders"] / mart["night_orders"], 0.0
    )
    mart["day_on_time_pct"] = np.where(
        mart["day_orders"] > 0, 100.0 * mart["day_on_time_orders"] / mart["day_orders"], 0.0
    )
    return mart.sort_values(["city", "store_id"]).reset_index(drop=True)


def build_duckdb(
    bundle: RawBundle,
    orders_ue: pd.DataFrame,
    refunds_clean: pd.DataFrame,
    cancelled_clean: pd.DataFrame,
    store_nights: pd.DataFrame,
    customer_mart: pd.DataFrame,
    store_mart: pd.DataFrame,
) -> None:
    """Create and populate data/processed/zippto.duckdb with clean typed tables and views."""
    ensure_directories()
    if DUCKDB_PATH.exists():
        DUCKDB_PATH.unlink()

    con = duckdb.connect(str(DUCKDB_PATH))
    try:
        # Store IST timestamps as naive IST wall-clock TIMESTAMP in DuckDB so SQL
        # EXTRACT(HOUR ...) and DATE comparisons are deterministic and timezone-safe across machines.
        orders_db = orders_ue.copy()
        orders_db["order_ts_ist_str"] = orders_db["order_ts_ist"].dt.strftime("%Y-%m-%d %H:%M:%S")
        orders_db["order_date_ist"] = orders_db["order_date_ist"].astype(str)
        orders_db["refund_ts_ist_str"] = orders_db["refund_ts_ist"].dt.strftime("%Y-%m-%d %H:%M:%S").fillna("")
        orders_db = orders_db.drop(columns=["order_ts_ist", "refund_ts_ist"])

        refunds_db = refunds_clean.copy()
        refunds_db["refund_ts_ist_str"] = refunds_db["refund_ts_ist"].dt.strftime("%Y-%m-%d %H:%M:%S")
        refunds_db["parent_order_ts_ist_str"] = refunds_db["parent_order_ts_ist"].dt.strftime("%Y-%m-%d %H:%M:%S")
        refunds_db["order_date_ist"] = refunds_db["order_date_ist"].astype(str)
        refunds_db["parent_order_date_ist"] = refunds_db["parent_order_date_ist"].astype(str)
        refunds_db = refunds_db.drop(columns=["order_ts_ist", "refund_ts_ist", "parent_order_ts_ist"])

        cancelled_db = cancelled_clean.copy()
        cancelled_db["order_ts_ist_str"] = cancelled_db["order_ts_ist"].dt.strftime("%Y-%m-%d %H:%M:%S")
        cancelled_db["order_date_ist"] = cancelled_db["order_date_ist"].astype(str)
        cancelled_db = cancelled_db.drop(columns=["order_ts_ist"])

        sn_db = store_nights.copy()
        sn_db["night_date_ist"] = sn_db["night_date_ist"].astype(str)

        con.register("_orders_df", orders_db)
        con.register("_refunds_df", refunds_db)
        con.register("_cancelled_df", cancelled_db)
        con.register("_sn_df", sn_db)
        con.register("_cust_df", bundle.customers)
        con.register("_stores_df", bundle.stores)
        con.register("_riders_df", bundle.riders)
        con.register("_exp_df", bundle.experiment_assignment)
        con.register("_cost_rider_df", bundle.cost_rider_by_hour)
        con.register("_cust_mart_df", customer_mart)
        con.register("_store_mart_df", store_mart)

        con.execute("CREATE TABLE dim_customers AS SELECT * FROM _cust_df")
        con.execute("CREATE TABLE dim_stores AS SELECT * FROM _stores_df")
        con.execute("CREATE TABLE dim_riders AS SELECT * FROM _riders_df")
        con.execute("CREATE TABLE dim_experiment_assignment AS SELECT * FROM _exp_df")
        con.execute("CREATE TABLE dim_cost_rider_by_hour AS SELECT * FROM _cost_rider_df")
        con.execute(
            """
            CREATE TABLE dim_cost_sheet AS
            SELECT
                CAST(? AS DOUBLE) AS gross_margin_on_goods,
                CAST(? AS DOUBLE) AS packaging_cost_per_order,
                CAST(? AS DOUBLE) AS night_store_cost_per_store_night
            """,
            [
                load_cost_parameters().gross_margin_on_goods,
                load_cost_parameters().packaging_cost_per_order,
                load_cost_parameters().night_store_cost_per_store_night,
            ],
        )

        con.execute(
            """
            CREATE TABLE fct_orders_clean AS
            SELECT
                * EXCLUDE (order_ts_ist_str, order_date_ist, refund_ts_ist_str),
                CAST(order_ts_ist_str AS TIMESTAMP) AS order_ts_ist,
                CAST(order_date_ist AS DATE) AS order_date_ist,
                CASE WHEN refund_ts_ist_str = '' THEN NULL ELSE CAST(refund_ts_ist_str AS TIMESTAMP) END AS refund_ts_ist
            FROM _orders_df
            """
        )
        con.execute(
            """
            CREATE TABLE fct_refunds AS
            SELECT
                * EXCLUDE (refund_ts_ist_str, parent_order_ts_ist_str, order_date_ist, parent_order_date_ist),
                CAST(refund_ts_ist_str AS TIMESTAMP) AS refund_ts_ist,
                CAST(parent_order_ts_ist_str AS TIMESTAMP) AS parent_order_ts_ist,
                CAST(order_date_ist AS DATE) AS order_date_ist,
                CAST(parent_order_date_ist AS DATE) AS parent_order_date_ist
            FROM _refunds_df
            """
        )
        con.execute(
            """
            CREATE TABLE fct_cancelled_orders AS
            SELECT
                * EXCLUDE (order_ts_ist_str, order_date_ist),
                CAST(order_ts_ist_str AS TIMESTAMP) AS order_ts_ist,
                CAST(order_date_ist AS DATE) AS order_date_ist
            FROM _cancelled_df
            """
        )
        con.execute(
            """
            CREATE TABLE fct_store_nights AS
            SELECT
                * EXCLUDE (night_date_ist),
                CAST(night_date_ist AS DATE) AS night_date_ist
            FROM _sn_df
            """
        )
        con.execute("CREATE TABLE mart_customer_metrics AS SELECT * FROM _cust_mart_df")
        con.execute("CREATE TABLE mart_store_metrics AS SELECT * FROM _store_mart_df")

        # Also create helpful convenience views for BI / Ask-the-Data
        con.execute(
            """
            CREATE VIEW vw_orders_since_launch AS
            SELECT * FROM fct_orders_clean WHERE is_since_launch = TRUE
            """
        )
        con.execute(
            """
            CREATE VIEW vw_night_orders_since_launch AS
            SELECT * FROM fct_orders_clean WHERE is_since_launch = TRUE AND is_night = TRUE
            """
        )
        con.execute(
            """
            CREATE VIEW vw_day_orders_since_launch AS
            SELECT * FROM fct_orders_clean WHERE is_since_launch = TRUE AND is_night = FALSE
            """
        )

        # Log table row counts
        tables = con.execute("SHOW TABLES").fetchdf()["name"].tolist()
        for t in tables:
            cnt = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            logger.info("DuckDB table/view %-32s rows=%7d", t, cnt)
    finally:
        con.close()

    logger.info("DuckDB database created successfully at %s", DUCKDB_PATH)


def run_phase3() -> dict[str, pd.DataFrame]:
    """Execute Phase 3: enrich cleaned orders, build marts, and create zippto.duckdb."""
    logger.info("=== PHASE 3: Database Creation & Feature Engineering ===")
    ensure_directories()
    bundle = load_all_raw()
    orders_clean = pd.read_parquet(CLEAN_ORDERS_PATH)
    refunds_clean = pd.read_parquet(CLEAN_REFUNDS_PATH)
    cancelled_clean = pd.read_parquet(CLEAN_CANCELLED_PATH)

    params = load_cost_parameters()
    store_nights = build_store_night_spine(orders_clean, bundle.stores, params)
    orders_ue = enrich_orders_with_unit_economics(orders_clean, store_nights, params)
    customer_mart = build_customer_mart(orders_ue, bundle)
    store_mart = build_store_mart(orders_ue, store_nights, bundle.stores)

    # Persist enriched parquet tables
    orders_ue.to_parquet(CLEAN_ORDERS_PATH, index=False)
    store_nights.to_parquet(STORE_NIGHTS_PATH, index=False)
    customer_mart.to_parquet(CUSTOMER_MARTS_PATH, index=False)
    store_mart.to_parquet(STORE_MARTS_PATH, index=False)

    build_duckdb(
        bundle=bundle,
        orders_ue=orders_ue,
        refunds_clean=refunds_clean,
        cancelled_clean=cancelled_clean,
        store_nights=store_nights,
        customer_mart=customer_mart,
        store_mart=store_mart,
    )
    return {
        "orders_ue": orders_ue,
        "store_nights": store_nights,
        "customer_mart": customer_mart,
        "store_mart": store_mart,
    }


if __name__ == "__main__":
    run_phase3()

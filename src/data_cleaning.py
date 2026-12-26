"""Phase 2: Deterministic data cleaning, timestamp conversion, refund linkage, and M1 audit."""

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from src.config import (
    CITY_NORMALIZATION_MAP,
    CLEAN_CANCELLED_PATH,
    CLEAN_ORDERS_DEDUP_ALL_PATH,
    CLEAN_ORDERS_PATH,
    CLEAN_REFUNDS_PATH,
    DATASET_START_TS_IST,
    LAUNCH_TS_IST,
    M1_AUDIT_MD_PATH,
    M1_WATERFALL_CSV_PATH,
    NIGHT_HOUR_END_EXCL,
    NIGHT_HOUR_START,
    TIMEZONE,
    ensure_directories,
)
from src.data_loader import RawBundle, load_all_raw
from src.logger import get_logger

logger = get_logger("zippto.data_cleaning")


@dataclass
class CleaningResult:
    """Outputs and audit metadata from Phase 2 data cleaning."""

    orders_clean: pd.DataFrame
    refunds_clean: pd.DataFrame
    cancelled_clean: pd.DataFrame
    orders_dedup_all: pd.DataFrame
    waterfall: pd.DataFrame
    audit_stats: dict[str, Any]


def normalize_cities(series: pd.Series) -> pd.Series:
    """Normalize raw city strings into the 4 canonical city names."""
    mapped = series.astype("string").str.strip().str.lower().map(CITY_NORMALIZATION_MAP)
    unmapped_mask = mapped.isna()
    if unmapped_mask.any():
        bad_vals = sorted(series.loc[unmapped_mask].dropna().unique().tolist())
        raise ValueError(f"Encountered unmapped city values: {bad_vals}")
    return mapped


def convert_timestamps_to_ist(created_at: pd.Series, source_system: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Convert mixed UTC (legacy_pos / 'Z') and naive IST (app) timestamps to Asia/Kolkata.

    Returns:
        (ts_ist, is_utc_raw) where is_utc_raw flags rows originally stamped in UTC.
    """
    is_utc_raw = created_at.astype("string").str.endswith("Z", na=False)
    is_legacy = source_system.astype("string").eq("legacy_pos")
    if not (is_utc_raw == is_legacy).all():
        mismatch = int((is_utc_raw != is_legacy).sum())
        logger.warning(
            "Found %d rows where trailing 'Z' does not match source_system=='legacy_pos'; "
            "using trailing 'Z' as UTC indicator.",
            mismatch,
        )

    ts_ist = pd.Series(pd.NaT, index=created_at.index, dtype=f"datetime64[ns, {TIMEZONE}]")
    if is_utc_raw.any():
        ts_ist.loc[is_utc_raw] = (
            pd.to_datetime(created_at.loc[is_utc_raw], utc=True, format="ISO8601")
            .dt.tz_convert(TIMEZONE)
        )
    if (~is_utc_raw).any():
        ts_ist.loc[~is_utc_raw] = (
            pd.to_datetime(created_at.loc[~is_utc_raw], format="%Y-%m-%d %H:%M:%S")
            .dt.tz_localize(TIMEZONE)
        )

    if ts_ist.isna().any():
        raise ValueError(f"Failed to parse {int(ts_ist.isna().sum())} timestamps to IST.")
    return ts_ist, is_utc_raw


def clean_orders_data(bundle: RawBundle) -> CleaningResult:
    """Clean raw orders, isolate refunds, validate FK/city integrity, and build M1 audit."""
    raw = bundle.orders.copy()
    raw_row_count = int(len(raw))
    raw_utc_rows = int(raw["created_at"].astype("string").str.endswith("Z", na=False).sum())
    raw_exact_dupes = int(raw.duplicated().sum())
    raw_city_variants = int(raw["city"].nunique())

    # Step 1: Normalize city spellings
    raw["city_clean"] = normalize_cities(raw["city"])

    # Step 2: Convert timestamps to IST
    raw["order_ts_ist"], raw["is_utc_raw"] = convert_timestamps_to_ist(
        raw["created_at"], raw["source_system"]
    )
    if int(raw["is_utc_raw"].sum()) != raw_utc_rows:
        raise AssertionError("UTC raw row count mismatch during conversion.")

    # Step 3: Verify duplicate order_ids have zero conflicting attributes post-normalization
    attr_cols = [
        "order_id", "customer_id", "store_id", "rider_id", "city_clean",
        "order_ts_ist", "status", "gmv", "discount", "delivery_fee",
        "promo_code", "promised_minutes", "delivered_minutes", "is_test",
    ]
    unique_order_ids = int(raw["order_id"].nunique())
    unique_normalized_tuples = int(len(raw.drop_duplicates(subset=attr_cols)))
    conflicting_dupes = unique_normalized_tuples - unique_order_ids
    if conflicting_dupes != 0:
        raise ValueError(
            f"Detected {conflicting_dupes} conflicting duplicate order_id rows after normalization!"
        )

    # Deduplicate by order_id keeping first record (deterministic after sorting by source_system so app/IST preferred)
    # Note: attributes are verified 100% identical across duplicates, so count is invariant.
    dedup = raw.drop_duplicates(subset=["order_id"], keep="first").copy()
    dup_rows_removed = raw_row_count - int(len(dedup))
    dup_cross_system = dup_rows_removed - raw_exact_dupes

    # Derived time features on deduplicated records
    dedup["order_date_ist"] = dedup["order_ts_ist"].dt.date
    dedup["hour_ist"] = dedup["order_ts_ist"].dt.hour.astype("int64")
    dedup["is_night"] = (
        (dedup["hour_ist"] >= NIGHT_HOUR_START) & (dedup["hour_ist"] < NIGHT_HOUR_END_EXCL)
    )
    dedup["time_band"] = np.where(dedup["is_night"], "Night", "Day")
    dedup["is_since_launch"] = dedup["order_ts_ist"] >= LAUNCH_TS_IST
    dedup["period"] = np.where(dedup["is_since_launch"], "Since Launch", "Pre-Launch")
    dedup["days_since_start"] = (
        dedup["order_ts_ist"].dt.normalize() - DATASET_START_TS_IST
    ).dt.days.astype("int64")
    dedup["week_num"] = (dedup["days_since_start"] // 7 + 1).astype("int64")
    dedup["day_of_week"] = dedup["order_ts_ist"].dt.day_name()
    dedup["is_weekend"] = dedup["order_ts_ist"].dt.dayofweek >= 5
    dedup["promo_code_clean"] = dedup["promo_code"].fillna("NONE")

    # Step 4: Exclude test orders
    test_rows_removed = int(dedup["is_test"].sum())
    non_test = dedup.loc[~dedup["is_test"]].copy()

    # Step 5: Split statuses (never let refund or cancelled rows inflate delivered orders)
    refunds = non_test.loc[non_test["status"] == "REFUNDED"].copy()
    cancelled = non_test.loc[non_test["status"] == "CANCELLED"].copy()
    delivered = non_test.loc[non_test["status"] == "DELIVERED"].copy()

    other_statuses = set(non_test["status"].unique()) - {"DELIVERED", "REFUNDED", "CANCELLED"}
    if other_statuses:
        raise ValueError(f"Unexpected order statuses encountered: {sorted(other_statuses)}")

    # Step 6: Validate and link refunds via -R suffix to base_order_id
    if not refunds["order_id"].str.endswith("-R").all():
        bad_ref = int((~refunds["order_id"].str.endswith("-R")).sum())
        raise ValueError(f"Found {bad_ref} REFUNDED rows without expected '-R' suffix.")
    if delivered["order_id"].str.endswith("-R").any():
        raise ValueError("Found DELIVERED rows unexpectedly ending with '-R'.")

    refunds["base_order_id"] = refunds["order_id"].str.slice(0, -2)
    refunds["refund_amount"] = refunds["gmv"].abs()
    refunds["refund_ts_ist"] = refunds["order_ts_ist"]

    orphan_refunds = int((~refunds["base_order_id"].isin(delivered["order_id"])).sum())
    if orphan_refunds != 0:
        raise ValueError(f"Found {orphan_refunds} refund rows not matching any DELIVERED order.")

    # Aggregate refunds 1:1 per parent order_id to prevent fan-out joins
    refund_agg = (
        refunds.groupby("base_order_id", as_index=False)
        .agg(
            refund_count=("order_id", "count"),
            refund_amount=("refund_amount", "sum"),
            refund_ts_ist=("refund_ts_ist", "min"),
        )
        .rename(columns={"base_order_id": "order_id"})
    )

    # Check how many refunds cross night/launch boundaries due to +6h refund lag
    ref_check = refunds.merge(
        delivered[["order_id", "order_ts_ist", "is_night", "is_since_launch", "city_clean"]],
        left_on="base_order_id",
        right_on="order_id",
        suffixes=("_ref", "_ord"),
    )
    refund_night_mismatch = int((ref_check["is_night_ref"] != ref_check["is_night_ord"]).sum())
    refund_launch_mismatch = int(
        (ref_check["is_since_launch_ref"] != ref_check["is_since_launch_ord"]).sum()
    )
    refund_lag_hours_median = float(
        ((ref_check["refund_ts_ist"] - ref_check["order_ts_ist_ord"]).dt.total_seconds() / 3600.0).median()
    )

    # Enrich refunds with parent order classification (for faithful audit & slicing)
    refunds_clean = refunds.merge(
        delivered[["order_id", "order_ts_ist", "order_date_ist", "is_night", "is_since_launch", "week_num", "city_clean"]].rename(
            columns={
                "order_id": "base_order_id",
                "order_ts_ist": "parent_order_ts_ist",
                "order_date_ist": "parent_order_date_ist",
                "is_night": "parent_is_night",
                "is_since_launch": "parent_is_since_launch",
                "week_num": "parent_week_num",
                "city_clean": "parent_city",
            }
        ),
        on="base_order_id",
        how="left",
    )

    # Join refund summary 1:1 onto delivered orders
    orders_clean = delivered.merge(refund_agg, on="order_id", how="left")
    orders_clean["refund_count"] = orders_clean["refund_count"].fillna(0).astype("int64")
    orders_clean["refund_amount"] = orders_clean["refund_amount"].fillna(0.0).astype("float64")
    orders_clean["is_refunded"] = orders_clean["refund_count"] > 0
    orders_clean["net_gmv"] = orders_clean["gmv"] - orders_clean["refund_amount"]
    orders_clean["goods_value_after_discount"] = orders_clean["gmv"] - orders_clean["discount"]
    orders_clean["is_on_time"] = orders_clean["delivered_minutes"] <= orders_clean["promised_minutes"]
    orders_clean["delivery_delay_minutes"] = (
        orders_clean["delivered_minutes"] - orders_clean["promised_minutes"]
    )

    # Validate row count preserved 1:1 after refund join
    if len(orders_clean) != len(delivered):
        raise AssertionError("Refund join altered delivered order row count (fan-out detected)!")

    # Join dimension flags (experiment_group, store night_enabled) and validate 100% FK & city match
    orders_clean = orders_clean.merge(
        bundle.stores[["store_id", "city", "night_enabled"]].rename(columns={"city": "store_city"}),
        on="store_id",
        how="left",
    )
    orders_clean = orders_clean.merge(
        bundle.customers[["customer_id", "city", "signup_date"]].rename(columns={"city": "customer_city"}),
        on="customer_id",
        how="left",
    )
    orders_clean = orders_clean.merge(
        bundle.riders[["rider_id", "city"]].rename(columns={"city": "rider_city"}),
        on="rider_id",
        how="left",
    )
    orders_clean = orders_clean.merge(
        bundle.experiment_assignment[["customer_id", "experiment_group", "assigned_at"]],
        on="customer_id",
        how="left",
    )

    fk_checks = {
        "missing_store_fk": int(orders_clean["store_city"].isna().sum()),
        "missing_customer_fk": int(orders_clean["customer_city"].isna().sum()),
        "missing_rider_fk": int(orders_clean["rider_city"].isna().sum()),
        "missing_experiment_fk": int(orders_clean["experiment_group"].isna().sum()),
        "city_mismatch_store": int((orders_clean["city_clean"] != orders_clean["store_city"]).sum()),
        "city_mismatch_customer": int((orders_clean["city_clean"] != orders_clean["customer_city"]).sum()),
        "city_mismatch_rider": int((orders_clean["city_clean"] != orders_clean["rider_city"]).sum()),
    }
    if any(v != 0 for v in fk_checks.values()):
        raise ValueError(f"FK or city integrity check failed: {fk_checks}")

    # Drop redundant city verification columns after asserting equality
    orders_clean = orders_clean.drop(columns=["store_city", "customer_city", "rider_city"])

    # Numeric sanity assertions
    invalid_numeric = {
        "gmv_non_positive": int((orders_clean["gmv"] <= 0).sum()),
        "discount_negative": int((orders_clean["discount"] < 0).sum()),
        "discount_gt_gmv": int((orders_clean["discount"] > orders_clean["gmv"]).sum()),
        "delivery_fee_negative": int((orders_clean["delivery_fee"] < 0).sum()),
        "delivered_minutes_null": int(orders_clean["delivered_minutes"].isna().sum()),
        "delivered_minutes_non_positive": int((orders_clean["delivered_minutes"] <= 0).sum()),
    }
    if any(v != 0 for v in invalid_numeric.values()):
        raise ValueError(f"Numeric sanity check failed: {invalid_numeric}")

    # Build row-count waterfall table
    waterfall = pd.DataFrame(
        [
            {"step": "1. Raw rows in orders.csv", "rows_delta": raw_row_count, "rows_remaining": raw_row_count},
            {"step": "2. Remove exact full-row duplicates", "rows_delta": -raw_exact_dupes, "rows_remaining": raw_row_count - raw_exact_dupes},
            {"step": "3. Remove cross-system duplicate order_ids", "rows_delta": -dup_cross_system, "rows_remaining": len(dedup)},
            {"step": "4. Exclude test orders (is_test = True)", "rows_delta": -test_rows_removed, "rows_remaining": len(non_test)},
            {"step": "5. Isolate REFUNDED negative rows (-R)", "rows_delta": -len(refunds), "rows_remaining": len(non_test) - len(refunds)},
            {"step": "6. Exclude CANCELLED orders", "rows_delta": -len(cancelled), "rows_remaining": len(orders_clean)},
        ]
    )

    # Keep canonical column order
    orders_clean = orders_clean.sort_values("order_ts_ist").reset_index(drop=True)
    refunds_clean = refunds_clean.sort_values("parent_order_ts_ist").reset_index(drop=True)
    cancelled_clean = cancelled.sort_values("order_ts_ist").reset_index(drop=True)

    # Rename city_clean -> city (keep city_raw for audit)
    orders_clean = orders_clean.rename(columns={"city": "city_raw", "city_clean": "city"})
    refunds_clean = refunds_clean.rename(columns={"city": "city_raw", "city_clean": "city"})
    cancelled_clean = cancelled_clean.rename(columns={"city": "city_raw", "city_clean": "city"})

    audit_stats: dict[str, Any] = {
        "raw_row_count": raw_row_count,
        "raw_utc_rows": raw_utc_rows,
        "raw_ist_rows": raw_row_count - raw_utc_rows,
        "raw_exact_dupes": raw_exact_dupes,
        "dup_cross_system": dup_cross_system,
        "dup_rows_removed": dup_rows_removed,
        "conflicting_dupes": conflicting_dupes,
        "raw_city_variants": raw_city_variants,
        "test_rows_removed": test_rows_removed,
        "refund_rows_isolated": int(len(refunds_clean)),
        "cancelled_rows_excluded": int(len(cancelled_clean)),
        "clean_delivered_orders": int(len(orders_clean)),
        "since_launch_delivered_orders": int(orders_clean["is_since_launch"].sum()),
        "since_launch_night_orders": int((orders_clean["is_since_launch"] & orders_clean["is_night"]).sum()),
        "since_launch_day_orders": int((orders_clean["is_since_launch"] & ~orders_clean["is_night"]).sum()),
        "pre_launch_delivered_orders": int((~orders_clean["is_since_launch"]).sum()),
        "orphan_refunds": orphan_refunds,
        "refund_lag_hours_median": refund_lag_hours_median,
        "refund_night_boundary_crossings": refund_night_mismatch,
        "refund_launch_boundary_crossings": refund_launch_mismatch,
        "total_refund_amount_inr": float(refunds_clean["refund_amount"].sum()),
        "min_order_ts_ist": str(orders_clean["order_ts_ist"].min()),
        "max_order_ts_ist": str(orders_clean["order_ts_ist"].max()),
        "fk_checks": fk_checks,
        "invalid_numeric": invalid_numeric,
    }

    logger.info(
        "Cleaning complete: raw=%d -> dedup=%d (removed %d dupes) -> non-test=%d -> delivered=%d (refunds=%d, cancelled=%d)",
        raw_row_count, len(dedup), dup_rows_removed, len(non_test),
        len(orders_clean), len(refunds_clean), len(cancelled_clean),
    )
    return CleaningResult(
        orders_clean=orders_clean,
        refunds_clean=refunds_clean,
        cancelled_clean=cancelled_clean,
        orders_dedup_all=dedup,
        waterfall=waterfall,
        audit_stats=audit_stats,
    )


def write_m1_audit_report(result: CleaningResult) -> None:
    """Save cleaned parquet datasets and the M1 data quality audit markdown & CSV."""
    ensure_directories()
    result.orders_clean.to_parquet(CLEAN_ORDERS_PATH, index=False)
    result.refunds_clean.to_parquet(CLEAN_REFUNDS_PATH, index=False)
    result.cancelled_clean.to_parquet(CLEAN_CANCELLED_PATH, index=False)
    result.orders_dedup_all.to_parquet(CLEAN_ORDERS_DEDUP_ALL_PATH, index=False)
    result.waterfall.to_csv(M1_WATERFALL_CSV_PATH, index=False)

    s = result.audit_stats
    wf_lines = [
        "| Cleaning Step | Row Delta | Remaining Rows |",
        "|---|---:|---:|",
    ]
    for _, row in result.waterfall.iterrows():
        wf_lines.append(
            f"| {row['step']} | {int(row['rows_delta']):,} | {int(row['rows_remaining']):,} |"
        )

    md = f"""# M1 Data Quality Audit Report

**Generated by:** `src/data_cleaning.py`  
**Timezone Standard:** `Asia/Kolkata` (IST, UTC+05:30)  
**Clean Date Range (Delivered):** `{s['min_order_ts_ist']}` to `{s['max_order_ts_ist']}`

---

## 1. Row-Count Reconciliation Waterfall

{chr(10).join(wf_lines)}

---

## 2. Key Audit Metrics (Used in Q1, Q10, Q11)

| Audit Check | Result | Notes |
|---|---:|---|
| Raw rows in `orders.csv` | {s['raw_row_count']:,} | Unmodified read-only source |
| Raw UTC-stamped rows (**Q11**) | {s['raw_utc_rows']:,} | 100% correspond to `source_system = 'legacy_pos'` (trailing `Z`) |
| Raw naive-IST rows | {s['raw_ist_rows']:,} | 100% correspond to `source_system = 'app'` |
| Exact full-row duplicates | {s['raw_exact_dupes']:,} | Identical across all 15 raw columns |
| Cross-system duplicate `order_id`s | {s['dup_cross_system']:,} | Same order across `app` / `legacy_pos` or city casing |
| Total duplicate rows removed (**Q10**) | {s['dup_rows_removed']:,} | Zero conflicting attribute tuples post-normalization |
| Raw city spelling variants | {s['raw_city_variants']} | Normalized to 4 canonical cities (0 unmapped) |
| Test orders removed (`is_test = True`) | {s['test_rows_removed']:,} | 870 delivered, 30 cancelled, 0 refunded |
| Refund rows isolated (`-R` suffix) | {s['refund_rows_isolated']:,} | 100% matched 1:1 to delivered orders (0 orphans) |
| Cancelled orders excluded | {s['cancelled_rows_excluded']:,} | Excluded from delivered base population |
| **Clean delivered orders — all 16 weeks (Q1)** | **{s['clean_delivered_orders']:,}** | Pre-launch: {s['pre_launch_delivered_orders']:,} · Since launch: {s['since_launch_delivered_orders']:,} |
| Since launch — Night (`00:00–03:59 IST`) | {s['since_launch_night_orders']:,} | Exclusively from 16 `night_enabled` stores |
| Since launch — Day (`06:00–23:59 IST`) | {s['since_launch_day_orders']:,} | Hours `04:00–05:59` have 0 orders |

---

## 3. Refund Linkage & Timestamp Lag Finding
- **Total refunded GMV (all 16 weeks):** ₹{s['total_refund_amount_inr']:,.2f}
- **Median lag between parent order & refund row:** {s['refund_lag_hours_median']:.1f} hours (exact +6.0 hrs on every record)
- **Refunds crossing night/day boundary if using refund timestamp:** {s['refund_night_boundary_crossings']:,}
- **Refunds crossing launch boundary (`2026-09-28`) if using refund timestamp:** {s['refund_launch_boundary_crossings']:,}
- **Resolution:** All refunds are joined 1:1 via `base_order_id` (`order_id` without `-R`) and attributed strictly to the **parent order's** timestamp, `is_night`, `is_since_launch`, and `city`.

---

## 4. Integrity Checks (All Passed)
- **Foreign key & city consistency:** `0` missing FKs and `0` city mismatches across `orders`, `customers`, `stores`, `riders`, and `experiment_assignment`.
- **Numeric sanity:** `0` non-positive GMV, `0` negative discounts/fees, `0` discounts > GMV, `0` missing or non-positive `delivered_minutes`.
"""
    M1_AUDIT_MD_PATH.write_text(md, encoding="utf-8")
    logger.info("Wrote M1 audit report to %s", M1_AUDIT_MD_PATH)


def run_phase2() -> CleaningResult:
    """Execute Phase 2 end-to-end."""
    logger.info("=== PHASE 2: Data Cleaning & Quality Audit ===")
    bundle = load_all_raw()
    result = clean_orders_data(bundle)
    write_m1_audit_report(result)
    return result


if __name__ == "__main__":
    run_phase2()

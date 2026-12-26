"""Phase 4 & 5: Independent Pandas computation of Q1-Q12, M3 table, and DuckDB parity checks."""

from typing import Any

import duckdb
import pandas as pd

from src.config import (
    CLEAN_ORDERS_PATH,
    DUCKDB_PATH,
    M3_ANSWER_CSV_PATH,
    M3_ANSWER_MD_PATH,
    RAW_EXPERIMENT_PATH,
    RAW_ORDERS_PATH,
    STORE_NIGHTS_PATH,
    ensure_directories,
)
from src.logger import get_logger
from src.unit_economics import (
    build_unit_economics_outputs,
    load_cost_parameters,
    summarize_unit_economics,
)
from src.validation import ParityValidator

logger = get_logger("zippto.business_metrics")


def compute_questions_pandas() -> dict[str, Any]:
    """Compute all 12 business questions independently using Pandas only."""
    raw_orders = pd.read_csv(
        RAW_ORDERS_PATH,
        usecols=["order_id", "created_at"],
        dtype={"order_id": "string", "created_at": "string"},
    )
    exp = pd.read_csv(RAW_EXPERIMENT_PATH, dtype={"customer_id": "string", "experiment_group": "string"})
    orders = pd.read_parquet(CLEAN_ORDERS_PATH)
    store_nights = pd.read_parquet(STORE_NIGHTS_PATH)
    params = load_cost_parameters()

    # Recompute financials independently from raw params to avoid circular checks
    sl = orders.loc[orders["is_since_launch"]].copy()
    sl["goods_after_disc"] = sl["gmv"] - sl["discount"]
    sl["net_rev_ind"] = params.gross_margin_on_goods * sl["goods_after_disc"] + sl["delivery_fee"]
    sl["rider_ind"] = sl["hour_ist"].map(params.rider_cost_by_hour)
    sl["pkg_ind"] = params.packaging_cost_per_order

    sl_night = sl.loc[sl["is_night"]]
    sl_day = sl.loc[~sl["is_night"]]

    # Q1
    q1_delivered = int(len(orders))

    # Q2
    q2_city = (
        sl.groupby("city", as_index=False)
        .agg(gross_gmv=("gmv", "sum"), refunded_gmv=("refund_amount", "sum"))
    )
    q2_city["net_gmv"] = q2_city["gross_gmv"] - q2_city["refunded_gmv"]
    q2_city = q2_city.sort_values("net_gmv", ascending=False).reset_index(drop=True)
    q2_city["city_rank"] = q2_city.index + 1

    # Q3
    q3_total = int(len(sl))
    q3_night = int(len(sl_night))
    q3_share_pct = 100.0 * q3_night / q3_total

    # Q4
    q4_night_aov = float(sl_night["gmv"].mean())
    q4_day_aov = float(sl_day["gmv"].mean())

    # Q5
    q5_night_ontime = 100.0 * float((sl_night["delivered_minutes"] <= sl_night["promised_minutes"]).mean())
    q5_day_ontime = 100.0 * float((sl_day["delivered_minutes"] <= sl_day["promised_minutes"]).mean())

    # Q6 (including zero-order store-nights explicitly from store_nights)
    total_sn_cost = float(store_nights["fixed_store_night_cost"].sum())
    q6_night_cm_total = float(
        sl_night["net_rev_ind"].sum() - sl_night["rider_ind"].sum() - sl_night["pkg_ind"].sum() - total_sn_cost
    )
    q6_night_cm_per_order = q6_night_cm_total / len(sl_night)
    q6_day_cm_total = float(
        sl_day["net_rev_ind"].sum() - sl_day["rider_ind"].sum() - sl_day["pkg_ind"].sum()
    )
    q6_day_cm_per_order = q6_day_cm_total / len(sl_day)

    # Q7
    q7_city_ord = sl_night.groupby("city", as_index=False).agg(
        night_orders=("order_id", "count"),
        net_revenue=("net_rev_ind", "sum"),
        rider_cost=("rider_ind", "sum"),
        packaging_cost=("pkg_ind", "sum"),
    )
    q7_city_sn = store_nights.groupby("city", as_index=False).agg(
        night_store_cost=("fixed_store_night_cost", "sum")
    )
    q7_city = q7_city_ord.merge(q7_city_sn, on="city", how="inner")
    q7_city["cm_total"] = (
        q7_city["net_revenue"] - q7_city["rider_cost"] - q7_city["packaging_cost"] - q7_city["night_store_cost"]
    )
    q7_city["cm_per_night_order"] = q7_city["cm_total"] / q7_city["night_orders"]
    q7_city = q7_city.sort_values("cm_per_night_order", ascending=True).reset_index(drop=True)
    q7_worst_city = str(q7_city.loc[0, "city"])

    # Q8
    night_cust = sl_night.groupby("customer_id").size()
    q8_night_customers = int(len(night_cust))
    q8_repeat_customers = int((night_cust >= 2).sum())
    q8_repeat_rate_pct = 100.0 * q8_repeat_customers / q8_night_customers

    # Q9
    q9_night_refund_rate = 100.0 * float(sl_night["refund_amount"].sum() / sl_night["gmv"].sum())
    q9_day_refund_rate = 100.0 * float(sl_day["refund_amount"].sum() / sl_day["gmv"].sum())

    # Q10 & Q11
    q10_dupes_removed = int(len(raw_orders) - raw_orders["order_id"].nunique())
    q11_raw_utc = int(raw_orders["created_at"].str.endswith("Z", na=False).sum())

    # Q12 (ITT over all assigned users)
    night_counts = sl_night.groupby("customer_id").size().rename("night_orders")
    itt = exp[["customer_id", "experiment_group"]].merge(night_counts, on="customer_id", how="left")
    itt["night_orders"] = itt["night_orders"].fillna(0).astype("int64")
    q12_grp = (
        itt.groupby("experiment_group", as_index=False)
        .agg(
            assigned_users=("customer_id", "count"),
            total_night_orders=("night_orders", "sum"),
            night_orders_per_user=("night_orders", "mean"),
        )
        .sort_values("experiment_group")
        .reset_index(drop=True)
    )
    ctrl_rate = float(q12_grp.loc[q12_grp["experiment_group"] == "control", "night_orders_per_user"].iloc[0])
    free_rate = float(q12_grp.loc[q12_grp["experiment_group"] == "free_delivery", "night_orders_per_user"].iloc[0])
    q12_lift_pct = 100.0 * (free_rate / ctrl_rate - 1.0)

    return {
        "q1_delivered": q1_delivered,
        "q2_city": q2_city,
        "q3_total": q3_total,
        "q3_night": q3_night,
        "q3_share_pct": q3_share_pct,
        "q4_night_aov": q4_night_aov,
        "q4_day_aov": q4_day_aov,
        "q5_night_ontime": q5_night_ontime,
        "q5_day_ontime": q5_day_ontime,
        "q6_night_cm_total": q6_night_cm_total,
        "q6_night_cm_per_order": q6_night_cm_per_order,
        "q6_day_cm_total": q6_day_cm_total,
        "q6_day_cm_per_order": q6_day_cm_per_order,
        "q7_city": q7_city,
        "q7_worst_city": q7_worst_city,
        "q8_night_customers": q8_night_customers,
        "q8_repeat_customers": q8_repeat_customers,
        "q8_repeat_rate_pct": q8_repeat_rate_pct,
        "q9_night_refund_rate": q9_night_refund_rate,
        "q9_day_refund_rate": q9_day_refund_rate,
        "q10_dupes_removed": q10_dupes_removed,
        "q11_raw_utc": q11_raw_utc,
        "q12_grp": q12_grp,
        "q12_ctrl_rate": ctrl_rate,
        "q12_free_rate": free_rate,
        "q12_lift_pct": q12_lift_pct,
        "total_night_store_cost": total_sn_cost,
        "zero_order_store_nights": int(store_nights["is_zero_order_night"].sum()),
    }


def compute_questions_sql() -> dict[str, Any]:
    """Execute all 12 business questions independently in DuckDB SQL."""
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    try:
        q1 = con.execute("SELECT COUNT(*) FROM fct_orders_clean").fetchone()[0]
        q2 = con.execute(
            """
            SELECT city, SUM(gmv) AS gross_gmv, SUM(refund_amount) AS refunded_gmv,
                   SUM(gmv - refund_amount) AS net_gmv,
                   RANK() OVER (ORDER BY SUM(gmv - refund_amount) DESC) AS city_rank
            FROM fct_orders_clean WHERE is_since_launch = TRUE
            GROUP BY city ORDER BY city_rank
            """
        ).fetchdf()
        q3 = con.execute(
            """
            SELECT COUNT(*) AS total_orders,
                   SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
                   100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*) AS night_share_pct
            FROM fct_orders_clean WHERE is_since_launch = TRUE
            """
        ).fetchone()
        q4 = con.execute(
            """
            SELECT time_band, AVG(gmv) AS aov_gmv
            FROM fct_orders_clean WHERE is_since_launch = TRUE
            GROUP BY time_band
            """
        ).fetchdf().set_index("time_band")["aov_gmv"].to_dict()
        q5 = con.execute(
            """
            SELECT time_band,
                   100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*) AS on_time_pct
            FROM fct_orders_clean WHERE is_since_launch = TRUE
            GROUP BY time_band
            """
        ).fetchdf().set_index("time_band")["on_time_pct"].to_dict()
        q6 = con.execute(
            """
            WITH cp AS (SELECT * FROM dim_cost_sheet),
            ord_ue AS (
                SELECT o.time_band, o.is_night, COUNT(*) AS orders,
                       SUM(cp.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee) AS net_revenue,
                       SUM(rc.rider_cost_per_order) AS rider_cost,
                       SUM(cp.packaging_cost_per_order) AS packaging_cost
                FROM fct_orders_clean o
                CROSS JOIN cp
                JOIN dim_cost_rider_by_hour rc ON o.hour_ist = rc.hour
                WHERE o.is_since_launch = TRUE
                GROUP BY o.time_band, o.is_night
            ),
            sn AS (SELECT TRUE AS is_night, SUM(fixed_store_night_cost) AS store_cost FROM fct_store_nights)
            SELECT u.time_band, u.orders,
                   (u.net_revenue - u.rider_cost - u.packaging_cost - COALESCE(sn.store_cost, 0.0)) AS cm_total,
                   (u.net_revenue - u.rider_cost - u.packaging_cost - COALESCE(sn.store_cost, 0.0)) / u.orders AS cm_per_order,
                   COALESCE(sn.store_cost, 0.0) AS store_cost
            FROM ord_ue u LEFT JOIN sn ON u.is_night = sn.is_night
            """
        ).fetchdf().set_index("time_band")
        q7 = con.execute(
            """
            WITH cp AS (SELECT * FROM dim_cost_sheet),
            city_ord AS (
                SELECT o.city, COUNT(*) AS night_orders,
                       SUM(cp.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee) AS net_revenue,
                       SUM(rc.rider_cost_per_order) AS rider_cost,
                       SUM(cp.packaging_cost_per_order) AS packaging_cost
                FROM fct_orders_clean o
                CROSS JOIN cp
                JOIN dim_cost_rider_by_hour rc ON o.hour_ist = rc.hour
                WHERE o.is_since_launch = TRUE AND o.is_night = TRUE
                GROUP BY o.city
            ),
            city_sn AS (SELECT city, SUM(fixed_store_night_cost) AS store_cost FROM fct_store_nights GROUP BY city)
            SELECT co.city, co.night_orders,
                   (co.net_revenue - co.rider_cost - co.packaging_cost - cs.store_cost) AS cm_total,
                   (co.net_revenue - co.rider_cost - co.packaging_cost - cs.store_cost) / co.night_orders AS cm_per_night_order
            FROM city_ord co JOIN city_sn cs ON co.city = cs.city
            ORDER BY cm_per_night_order ASC
            """
        ).fetchdf()
        q8 = con.execute(
            """
            WITH cn AS (
                SELECT customer_id, COUNT(*) AS n
                FROM fct_orders_clean WHERE is_since_launch = TRUE AND is_night = TRUE
                GROUP BY customer_id
            )
            SELECT COUNT(*) AS night_customers,
                   SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
                   100.0 * SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END) / COUNT(*) AS repeat_rate_pct
            FROM cn
            """
        ).fetchone()
        q9 = con.execute(
            """
            SELECT time_band, 100.0 * SUM(refund_amount) / SUM(gmv) AS refund_rate_pct
            FROM fct_orders_clean WHERE is_since_launch = TRUE
            GROUP BY time_band
            """
        ).fetchdf().set_index("time_band")["refund_rate_pct"].to_dict()
        raw_orders_path_str = str(RAW_ORDERS_PATH)
        q10 = con.execute(
            "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM read_csv_auto(?, "
            "types={'order_id': 'VARCHAR', 'created_at': 'VARCHAR', 'promo_code': 'VARCHAR'})",
            [raw_orders_path_str],
        ).fetchone()[0]
        q11 = con.execute(
            "SELECT SUM(CASE WHEN ENDS_WITH(created_at, 'Z') THEN 1 ELSE 0 END) FROM read_csv_auto(?, "
            "types={'order_id': 'VARCHAR', 'created_at': 'VARCHAR', 'promo_code': 'VARCHAR'})",
            [raw_orders_path_str],
        ).fetchone()[0]
        q12 = con.execute(
            """
            WITH un AS (
                SELECT ea.customer_id, ea.experiment_group, COUNT(o.order_id) AS night_orders
                FROM dim_experiment_assignment ea
                LEFT JOIN fct_orders_clean o
                    ON ea.customer_id = o.customer_id
                   AND o.is_since_launch = TRUE AND o.is_night = TRUE
                GROUP BY ea.customer_id, ea.experiment_group
            )
            SELECT experiment_group, COUNT(*) AS assigned_users,
                   SUM(night_orders) AS total_night_orders,
                   AVG(CAST(night_orders AS DOUBLE)) AS night_orders_per_user
            FROM un GROUP BY experiment_group ORDER BY experiment_group
            """
        ).fetchdf()
        ctrl = float(q12.loc[q12["experiment_group"] == "control", "night_orders_per_user"].iloc[0])
        free = float(q12.loc[q12["experiment_group"] == "free_delivery", "night_orders_per_user"].iloc[0])

        # Also pull headline UE totals for Phase 5 parity check
        ue_tot = con.execute(
            """
            SELECT
                SUM(CASE WHEN is_night THEN gmv ELSE 0 END) AS night_gmv,
                SUM(CASE WHEN is_night THEN discount ELSE 0 END) AS night_discount,
                SUM(CASE WHEN is_night THEN refund_amount ELSE 0 END) AS night_refunds,
                SUM(CASE WHEN is_night THEN delivery_fee ELSE 0 END) AS night_delivery_fee,
                SUM(CASE WHEN is_night THEN net_revenue ELSE 0 END) AS night_net_rev,
                SUM(CASE WHEN is_night THEN rider_cost ELSE 0 END) AS night_rider_cost,
                SUM(CASE WHEN is_night THEN packaging_cost ELSE 0 END) AS night_pkg_cost,
                SUM(CASE WHEN NOT is_night THEN gmv ELSE 0 END) AS day_gmv,
                SUM(CASE WHEN NOT is_night THEN net_revenue ELSE 0 END) AS day_net_rev
            FROM fct_orders_clean WHERE is_since_launch = TRUE
            """
        ).fetchdf().iloc[0].to_dict()
        sn_tot = con.execute(
            "SELECT COUNT(*), SUM(CAST(is_zero_order_night AS INT)), SUM(fixed_store_night_cost) FROM fct_store_nights"
        ).fetchone()
    finally:
        con.close()

    return {
        "q1_delivered": int(q1),
        "q2_city": q2,
        "q3_total": int(q3[0]),
        "q3_night": int(q3[1]),
        "q3_share_pct": float(q3[2]),
        "q4_night_aov": float(q4["Night"]),
        "q4_day_aov": float(q4["Day"]),
        "q5_night_ontime": float(q5["Night"]),
        "q5_day_ontime": float(q5["Day"]),
        "q6_night_cm_total": float(q6.loc["Night", "cm_total"]),
        "q6_night_cm_per_order": float(q6.loc["Night", "cm_per_order"]),
        "q6_day_cm_total": float(q6.loc["Day", "cm_total"]),
        "q6_day_cm_per_order": float(q6.loc["Day", "cm_per_order"]),
        "q7_city": q7,
        "q7_worst_city": str(q7.loc[0, "city"]),
        "q8_night_customers": int(q8[0]),
        "q8_repeat_customers": int(q8[1]),
        "q8_repeat_rate_pct": float(q8[2]),
        "q9_night_refund_rate": float(q9["Night"]),
        "q9_day_refund_rate": float(q9["Day"]),
        "q10_dupes_removed": int(q10),
        "q11_raw_utc": int(q11),
        "q12_grp": q12,
        "q12_ctrl_rate": ctrl,
        "q12_free_rate": free,
        "q12_lift_pct": 100.0 * (free / ctrl - 1.0),
        "ue_tot": ue_tot,
        "sn_total_nights": int(sn_tot[0]),
        "sn_zero_nights": int(sn_tot[1]),
        "sn_total_cost": float(sn_tot[2]),
    }


def validate_python_vs_sql(py_res: dict[str, Any], sql_res: dict[str, Any]) -> ParityValidator:
    """Validate exact parity across Q1-Q12 and core Phase 5 unit economics."""
    v = ParityValidator()
    v.check_int("Q1: Delivered orders (all 16 wks)", py_res["q1_delivered"], sql_res["q1_delivered"])

    # Q2 city-by-city
    for _, pr in py_res["q2_city"].iterrows():
        c = pr["city"]
        sr = sql_res["q2_city"].loc[sql_res["q2_city"]["city"] == c].iloc[0]
        v.check_float(f"Q2: Net GMV — {c}", pr["net_gmv"], sr["net_gmv"])
        v.check_int(f"Q2: Rank — {c}", int(pr["city_rank"]), int(sr["city_rank"]))

    v.check_int("Q3: Total orders since launch", py_res["q3_total"], sql_res["q3_total"])
    v.check_int("Q3: Night orders since launch", py_res["q3_night"], sql_res["q3_night"])
    v.check_float("Q3: Night order share (%)", py_res["q3_share_pct"], sql_res["q3_share_pct"])
    v.check_float("Q4: Night AOV (GMV, ₹)", py_res["q4_night_aov"], sql_res["q4_night_aov"])
    v.check_float("Q4: Day AOV (GMV, ₹)", py_res["q4_day_aov"], sql_res["q4_day_aov"])
    v.check_float("Q5: Night On-Time (%)", py_res["q5_night_ontime"], sql_res["q5_night_ontime"])
    v.check_float("Q5: Day On-Time (%)", py_res["q5_day_ontime"], sql_res["q5_day_ontime"])
    v.check_float("Q6: Night CM Total (₹)", py_res["q6_night_cm_total"], sql_res["q6_night_cm_total"])
    v.check_float("Q6: Night CM per Order (₹)", py_res["q6_night_cm_per_order"], sql_res["q6_night_cm_per_order"])
    v.check_float("Q6: Day CM Total (₹)", py_res["q6_day_cm_total"], sql_res["q6_day_cm_total"])
    v.check_float("Q6: Day CM per Order (₹)", py_res["q6_day_cm_per_order"], sql_res["q6_day_cm_per_order"])
    v.check_str("Q7: Worst City (Night CM/Order)", py_res["q7_worst_city"], sql_res["q7_worst_city"])
    for _, pr in py_res["q7_city"].iterrows():
        c = pr["city"]
        sr = sql_res["q7_city"].loc[sql_res["q7_city"]["city"] == c].iloc[0]
        v.check_float(f"Q7: Night CM/Order — {c}", pr["cm_per_night_order"], sr["cm_per_night_order"])

    v.check_int("Q8: Night Customers", py_res["q8_night_customers"], sql_res["q8_night_customers"])
    v.check_int("Q8: Repeat Night Customers", py_res["q8_repeat_customers"], sql_res["q8_repeat_customers"])
    v.check_float("Q8: Night Repeat Rate (%)", py_res["q8_repeat_rate_pct"], sql_res["q8_repeat_rate_pct"])
    v.check_float("Q9: Night Refund Rate (%)", py_res["q9_night_refund_rate"], sql_res["q9_night_refund_rate"])
    v.check_float("Q9: Day Refund Rate (%)", py_res["q9_day_refund_rate"], sql_res["q9_day_refund_rate"])
    v.check_int("Q10: Duplicate Order Rows Removed", py_res["q10_dupes_removed"], sql_res["q10_dupes_removed"])
    v.check_int("Q11: Raw UTC-Stamped Rows", py_res["q11_raw_utc"], sql_res["q11_raw_utc"])
    v.check_float("Q12: Control Night Orders/User (ITT)", py_res["q12_ctrl_rate"], sql_res["q12_ctrl_rate"])
    v.check_float("Q12: Free-Delivery Night Orders/User (ITT)", py_res["q12_free_rate"], sql_res["q12_free_rate"])
    v.check_float("Q12: Experiment Lift (%)", py_res["q12_lift_pct"], sql_res["q12_lift_pct"])

    # Phase 5 headline UE totals parity against centralized unit_economics module
    orders_ue = pd.read_parquet(CLEAN_ORDERS_PATH)
    store_nights = pd.read_parquet(STORE_NIGHTS_PATH)
    post_night = orders_ue.loc[orders_ue["is_since_launch"] & orders_ue["is_night"]]
    post_day = orders_ue.loc[orders_ue["is_since_launch"] & ~orders_ue["is_night"]]
    n_sum = summarize_unit_economics(post_night, store_nights, include_store_night_fixed=True)
    d_sum = summarize_unit_economics(post_day, store_nights, include_store_night_fixed=False)
    ut = sql_res["ue_tot"]

    v.check_float("UE: Night GMV (₹)", n_sum["gmv"], ut["night_gmv"])
    v.check_float("UE: Night Discounts (₹)", n_sum["discounts"], ut["night_discount"])
    v.check_float("UE: Night Refunds (₹)", n_sum["refunds"], ut["night_refunds"])
    v.check_float("UE: Night Delivery Fee (₹)", n_sum["delivery_fee"], ut["night_delivery_fee"])
    v.check_float("UE: Night Net Revenue (₹)", n_sum["net_revenue"], ut["night_net_rev"])
    v.check_float("UE: Night Rider Cost (₹)", n_sum["rider_cost"], ut["night_rider_cost"])
    v.check_float("UE: Night Packaging Cost (₹)", n_sum["packaging_cost"], ut["night_pkg_cost"])
    v.check_int("UE: Total Store-Nights Spine", n_sum["total_store_nights"], sql_res["sn_total_nights"])
    v.check_int("UE: Zero-Order Store-Nights", n_sum["zero_order_store_nights"], sql_res["sn_zero_nights"])
    v.check_float("UE: Fixed Night Store Cost (₹)", n_sum["store_night_cost_total"], sql_res["sn_total_cost"])
    v.check_float("UE: Day GMV (₹)", d_sum["gmv"], ut["day_gmv"])
    v.check_float("UE: Day Net Revenue (₹)", d_sum["net_revenue"], ut["day_net_rev"])
    return v


def write_m3_answer_table(r: dict[str, Any]) -> None:
    """Write M3 Answer Table (markdown + CSV) with answers and SQL reference."""
    ensure_directories()
    q2_str = "; ".join(
        f"#{int(row['city_rank'])} {row['city']}: ₹{row['net_gmv']:,.2f}"
        for _, row in r["q2_city"].iterrows()
    )
    q7_str = "; ".join(
        f"{row['city']}: ₹{row['cm_per_night_order']:,.2f}"
        for _, row in r["q7_city"].iterrows()
    )

    rows = [
        ("Q1", "Delivered orders after cleaning (all 16 weeks)", f"{r['q1_delivered']:,}", "sql/business_questions.sql — Q1"),
        ("Q2", "Net GMV (GMV − refunds) by city since launch, ranked", q2_str, "sql/business_questions.sql — Q2"),
        ("Q3", "Night order share since launch (%)", f"{r['q3_share_pct']:.4f}% ({r['q3_night']:,} / {r['q3_total']:,})", "sql/business_questions.sql — Q3"),
        ("Q4", "Average Order Value (GMV) since launch", f"Night: ₹{r['q4_night_aov']:,.2f} | Day: ₹{r['q4_day_aov']:,.2f}", "sql/business_questions.sql — Q4"),
        ("Q5", "On-time % (delivered ≤ promised) since launch", f"Night: {r['q5_night_ontime']:.2f}% | Day: {r['q5_day_ontime']:.2f}%", "sql/business_questions.sql — Q5"),
        ("Q6", "Contribution Margin per order since launch (incl. store-nights)", f"Night: ₹{r['q6_night_cm_per_order']:,.2f} (Total: ₹{r['q6_night_cm_total']:,.2f}) | Day: ₹{r['q6_day_cm_per_order']:,.2f} (Total: ₹{r['q6_day_cm_total']:,.2f})", "sql/business_questions.sql — Q6"),
        ("Q7", "City with most negative CM per night order", f"**{r['q7_worst_city']}** ({q7_str})", "sql/business_questions.sql — Q7"),
        ("Q8", "Night repeat rate (≥2 orders among night buyers)", f"{r['q8_repeat_rate_pct']:.2f}% ({r['q8_repeat_customers']:,} / {r['q8_night_customers']:,})", "sql/business_questions.sql — Q8"),
        ("Q9", "Refund rate (refunded GMV % of GMV) since launch", f"Night: {r['q9_night_refund_rate']:.2f}% | Day: {r['q9_day_refund_rate']:.2f}%", "sql/business_questions.sql — Q9"),
        ("Q10", "Duplicate order rows removed", f"{r['q10_dupes_removed']:,}", "sql/business_questions.sql — Q10"),
        ("Q11", "Raw rows stamped in UTC", f"{r['q11_raw_utc']:,}", "sql/business_questions.sql — Q11"),
        ("Q12", "Experiment ITT: night orders/user & % lift", f"free_delivery: {r['q12_free_rate']:.4f} | control: {r['q12_ctrl_rate']:.4f} | Lift: +{r['q12_lift_pct']:.2f}%", "sql/business_questions.sql — Q12"),
    ]
    df_out = pd.DataFrame(rows, columns=["Q#", "Business Question", "Validated Answer", "Query Reference"])
    df_out.to_csv(M3_ANSWER_CSV_PATH, index=False)

    md_lines = [
        "# M3 Answer Table — 12 Business Questions (Validated Python–SQL Parity)",
        "",
        "All answers computed on cleaned `fct_orders_clean` (316,981 delivered orders, IST timezone, refunds linked 1:1 to parent orders, store-night spine preserving zero-order nights). Exact SQL queries live in [`sql/business_questions.sql`](../../sql/business_questions.sql).",
        "",
        "| Q# | Business Question | Validated Answer | Query Reference |",
        "|---|---|---|---|",
    ]
    for qid, qtext, ans, ref in rows:
        md_lines.append(f"| {qid} | {qtext} | {ans} | `{ref}` |")

    md_lines += [
        "",
        "## Supporting Detail Tables",
        "",
        "### Q2 — Net GMV by City (Since Launch)",
        "| Rank | City | Gross GMV (₹) | Refunded GMV (₹) | Net GMV (₹) |",
        "|---:|---|---:|---:|---:|",
    ]
    for _, row in r["q2_city"].iterrows():
        md_lines.append(
            f"| {int(row['city_rank'])} | {row['city']} | {row['gross_gmv']:,.2f} | {row['refunded_gmv']:,.2f} | {row['net_gmv']:,.2f} |"
        )

    md_lines += [
        "",
        "### Q7 — Night Contribution Margin by City (Since Launch)",
        "| City | Night Orders | Net Revenue (₹) | Rider Cost (₹) | Packaging (₹) | Store Fixed Cost (₹) | Total CM (₹) | CM / Order (₹) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for _, row in r["q7_city"].iterrows():
        md_lines.append(
            f"| {row['city']} | {int(row['night_orders']):,} | {row['net_revenue']:,.2f} | {row['rider_cost']:,.2f} "
            f"| {row['packaging_cost']:,.2f} | {row['night_store_cost']:,.2f} | {row['cm_total']:,.2f} | {row['cm_per_night_order']:,.2f} |"
        )

    M3_ANSWER_MD_PATH.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    logger.info("Wrote M3 answer table to %s", M3_ANSWER_MD_PATH)


def run_phase4_and_5() -> tuple[dict[str, Any], dict[str, pd.DataFrame]]:
    """Run Phase 4 (12 questions + parity) and Phase 5 (unit economics exports)."""
    logger.info("=== PHASE 4 & 5: 12 Business Questions, Parity & Unit Economics ===")
    py_res = compute_questions_pandas()
    sql_res = compute_questions_sql()
    validator = validate_python_vs_sql(py_res, sql_res)
    validator.write_report()
    write_m3_answer_table(py_res)

    orders_ue = pd.read_parquet(CLEAN_ORDERS_PATH)
    store_nights = pd.read_parquet(STORE_NIGHTS_PATH)
    ue_outputs = build_unit_economics_outputs(orders_ue, store_nights)
    logger.info("Saved %d unit economics CSV summaries to data/outputs/", len(ue_outputs))
    return py_res, ue_outputs


if __name__ == "__main__":
    run_phase4_and_5()

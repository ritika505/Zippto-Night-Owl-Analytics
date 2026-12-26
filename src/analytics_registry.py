"""Validated, parameterized business-metric registry across all 5 analytical domains.

Every metric returned by this module is computed directly from `zippto.duckdb`
(parameterized read-only SQL) and validated `data/outputs/*.csv` artifacts using
the exact same definitions as the FastAPI dashboard endpoints.

Zero hardcoded business numbers. Zero PII exposed.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

import duckdb
import numpy as np
import pandas as pd

from src.config import CANONICAL_CITIES, DUCKDB_PATH, OUTPUTS_DIR
from src.security.pii import sanitize_dataframe
from src.statistical_tests import srm_chi_square_test, two_proportion_z_test, welch_and_nonparametric_test
from src.unit_economics import load_cost_parameters


def _run_sql(sql: str, params: list[Any] | None = None) -> pd.DataFrame:
    if not DUCKDB_PATH.exists():
        raise FileNotFoundError("Analytical database missing. Run `python run.py` first.")
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    try:
        df = con.execute(sql, params or []).fetchdf()
        return sanitize_dataframe(df, mode="drop")
    finally:
        con.close()


def _city_clause(city: str | None, *, prefix: str = " AND ") -> tuple[str, list[Any]]:
    if not city:
        return "", []
    if city not in CANONICAL_CITIES:
        raise ValueError(f"Unsupported city filter: {city!r}")
    return f"{prefix}city = ?", [city]


def _clean_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for row in df.to_dict(orient="records"):
        clean_row: dict[str, Any] = {}
        for k, v in row.items():
            if pd.isna(v):
                clean_row[str(k)] = None
            elif isinstance(v, (np.integer,)):
                clean_row[str(k)] = int(v)
            elif isinstance(v, (np.floating, float)):
                clean_row[str(k)] = None if (np.isnan(v) or np.isinf(v)) else round(float(v), 4)
            elif isinstance(v, (np.bool_,)):
                clean_row[str(k)] = bool(v)
            elif hasattr(v, "isoformat"):
                clean_row[str(k)] = v.isoformat()
            else:
                clean_row[str(k)] = v
        records.append(clean_row)
    return records


# ------------------------------------------------------------------------------
# Domain 1: Business Performance
# ------------------------------------------------------------------------------

@lru_cache(maxsize=8)
def get_business_performance_summary(city: str | None = None) -> dict[str, Any]:
    """Return validated post-launch & 16-week order, GMV, AOV, SLA, and refund metrics."""
    clause, params = _city_clause(city)
    sql = f"""
    SELECT
        time_band,
        COUNT(*) AS orders,
        ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS order_share_pct,
        ROUND(SUM(gmv), 2) AS gross_gmv,
        ROUND(SUM(discount), 2) AS discounts,
        ROUND(SUM(refund_amount), 2) AS refunded_gmv,
        ROUND(SUM(gmv - refund_amount), 2) AS net_gmv,
        ROUND(SUM(net_revenue), 2) AS net_revenue,
        ROUND(AVG(gmv), 2) AS aov_gmv,
        ROUND(100.0 * AVG(CAST(is_on_time AS INT)), 2) AS on_time_pct,
        ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
        ROUND(AVG(promised_minutes), 2) AS avg_promised_min,
        ROUND(100.0 * SUM(refund_amount) / NULLIF(SUM(gmv), 0), 2) AS refund_rate_pct
    FROM fct_orders_clean
    WHERE is_since_launch = TRUE{clause}
    GROUP BY time_band
    ORDER BY time_band DESC;
    """.strip()
    by_band = _run_sql(sql, params)

    tot_sql = f"""
    SELECT
        COUNT(*) AS all_16w_orders,
        SUM(CASE WHEN is_since_launch THEN 1 ELSE 0 END) AS since_launch_orders,
        SUM(CASE WHEN is_since_launch AND is_night THEN 1 ELSE 0 END) AS night_orders,
        SUM(CASE WHEN is_since_launch AND NOT is_night THEN 1 ELSE 0 END) AS day_orders,
        ROUND(SUM(CASE WHEN is_since_launch THEN gmv - refund_amount ELSE 0 END), 2) AS net_gmv,
        ROUND(100.0 * AVG(CASE WHEN is_since_launch THEN CAST(is_on_time AS INT) END), 2) AS overall_on_time_pct,
        ROUND(100.0 * SUM(CASE WHEN is_since_launch THEN refund_amount ELSE 0 END) / NULLIF(SUM(CASE WHEN is_since_launch THEN gmv ELSE 0 END), 0), 2) AS overall_refund_rate_pct
    FROM fct_orders_clean
    WHERE 1=1{clause};
    """.strip()
    totals = _clean_records(_run_sql(tot_sql, params))[0]
    return {
        "sql": sql,
        "params": params,
        "df": by_band,
        "by_band": _clean_records(by_band),
        "totals": totals,
    }


@lru_cache(maxsize=8)
def get_city_performance_ranking(city: str | None = None) -> dict[str, Any]:
    """Return city-level post-launch Business Performance (Net GMV, volume, AOV, SLA, refund rate)."""
    clause, params = _city_clause(city)
    sql = f"""
    SELECT
        city,
        COUNT(*) AS total_orders,
        SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
        ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct,
        ROUND(SUM(gmv), 2) AS gross_gmv,
        ROUND(SUM(refund_amount), 2) AS refunded_gmv,
        ROUND(SUM(gmv - refund_amount), 2) AS net_gmv,
        ROUND(AVG(CASE WHEN is_night THEN gmv END), 2) AS night_aov,
        ROUND(AVG(CASE WHEN NOT is_night THEN gmv END), 2) AS day_aov,
        ROUND(100.0 * AVG(CAST(is_on_time AS INT)), 2) AS on_time_pct,
        ROUND(100.0 * SUM(refund_amount) / NULLIF(SUM(gmv), 0), 2) AS refund_rate_pct
    FROM fct_orders_clean
    WHERE is_since_launch = TRUE{clause}
    GROUP BY city
    ORDER BY net_gmv DESC;
    """.strip()
    df = _run_sql(sql, params)
    return {"sql": sql, "params": params, "df": df, "rows": _clean_records(df)}


@lru_cache(maxsize=8)
def get_hourly_performance(city: str | None = None) -> dict[str, Any]:
    """Return hourly demand, AOV, SLA, and variable cost curve."""
    clause, params = _city_clause(city)
    sql = f"""
    SELECT
        hour_ist,
        time_band,
        COUNT(*) AS orders,
        ROUND(AVG(gmv), 2) AS aov_gmv,
        ROUND(100.0 * AVG(CAST(is_on_time AS INT)), 2) AS on_time_pct,
        ROUND(AVG(rider_cost), 2) AS rider_cost_per_order_inr,
        ROUND(SUM(rider_cost + packaging_cost), 2) AS total_variable_cost_inr
    FROM fct_orders_clean
    WHERE is_since_launch = TRUE{clause}
    GROUP BY hour_ist, time_band
    ORDER BY hour_ist;
    """.strip()
    df = _run_sql(sql, params)
    return {"sql": sql, "params": params, "df": df, "rows": _clean_records(df)}


# ------------------------------------------------------------------------------
# Domain 2: Unit Economics
# ------------------------------------------------------------------------------

@lru_cache(maxsize=8)
def get_night_unit_economics(city: str | None = None) -> dict[str, Any]:
    """Return exact night contribution margin waterfall and city-level profitability."""
    clause, params = _city_clause(city)
    dual_params = params + params

    city_sql = f"""
    WITH co AS (
        SELECT
            city,
            COUNT(*) AS night_orders,
            SUM(gmv) AS gmv,
            SUM(discount) AS discounts,
            SUM(refund_amount) AS refunds,
            SUM(gross_margin_on_goods) AS gross_margin_goods,
            SUM(delivery_fee) AS delivery_fee,
            SUM(net_revenue) AS net_revenue,
            SUM(rider_cost) AS rider_cost,
            SUM(packaging_cost) AS packaging_cost
        FROM fct_orders_clean
        WHERE is_since_launch = TRUE AND is_night = TRUE{clause}
        GROUP BY city
    ),
    sn AS (
        SELECT
            city,
            COUNT(*) AS store_nights,
            SUM(CAST(is_zero_order_night AS INT)) AS zero_order_nights,
            SUM(unallocated_zero_order_cost) AS zero_order_cost,
            SUM(fixed_store_night_cost) AS fixed_store_cost
        FROM fct_store_nights
        WHERE 1=1{clause}
        GROUP BY city
    )
    SELECT
        co.city,
        co.night_orders,
        sn.store_nights,
        sn.zero_order_nights,
        ROUND(CAST(co.night_orders AS DOUBLE) / NULLIF(sn.store_nights, 0), 2) AS orders_per_store_night,
        ROUND(co.gross_margin_goods, 2) AS gross_margin_goods,
        ROUND(co.delivery_fee, 2) AS delivery_fee,
        ROUND(co.net_revenue, 2) AS net_revenue,
        ROUND(co.rider_cost, 2) AS rider_cost,
        ROUND(co.packaging_cost, 2) AS packaging_cost,
        ROUND(co.net_revenue - co.rider_cost - co.packaging_cost, 2) AS cm_before_store,
        ROUND((co.net_revenue - co.rider_cost - co.packaging_cost) / co.night_orders, 2) AS cm_before_store_per_order,
        ROUND(sn.fixed_store_cost, 2) AS fixed_store_cost,
        ROUND(sn.zero_order_cost, 2) AS zero_order_cost,
        ROUND(co.net_revenue - co.rider_cost - co.packaging_cost - sn.fixed_store_cost, 2) AS cm_total_inr,
        ROUND((co.net_revenue - co.rider_cost - co.packaging_cost - sn.fixed_store_cost) / co.night_orders, 2) AS cm_per_order_inr
    FROM co
    JOIN sn ON co.city = sn.city
    ORDER BY cm_per_order_inr ASC;
    """.strip()

    city_df = _run_sql(city_sql, dual_params)
    cost_params = load_cost_parameters()

    night_orders = int(city_df["night_orders"].sum())
    gm_goods = float(city_df["gross_margin_goods"].sum())
    deliv_fee = float(city_df["delivery_fee"].sum())
    net_rev = float(city_df["net_revenue"].sum())
    rider_c = float(city_df["rider_cost"].sum())
    pkg_c = float(city_df["packaging_cost"].sum())
    cm_pre = float(city_df["cm_before_store"].sum())
    fixed_c = float(city_df["fixed_store_cost"].sum())
    cm_tot = float(city_df["cm_total_inr"].sum())
    sn_tot = int(city_df["store_nights"].sum())
    zero_sn = int(city_df["zero_order_nights"].sum())
    zero_cost = float(city_df["zero_order_cost"].sum())

    n_safe = max(1, night_orders)
    waterfall = [
        {"line_item": "Goods Margin (22%)", "per_order_inr": round(gm_goods / n_safe, 2), "total_inr": round(gm_goods, 2), "kind": "positive"},
        {"line_item": "Delivery Fee", "per_order_inr": round(deliv_fee / n_safe, 2), "total_inr": round(deliv_fee, 2), "kind": "positive"},
        {"line_item": "Net Revenue", "per_order_inr": round(net_rev / n_safe, 2), "total_inr": round(net_rev, 2), "kind": "subtotal"},
        {"line_item": "Rider Cost", "per_order_inr": round(-rider_c / n_safe, 2), "total_inr": round(-rider_c, 2), "kind": "negative"},
        {"line_item": "Packaging Cost", "per_order_inr": round(-pkg_c / n_safe, 2), "total_inr": round(-pkg_c, 2), "kind": "negative"},
        {"line_item": "CM Before Store", "per_order_inr": round(cm_pre / n_safe, 2), "total_inr": round(cm_pre, 2), "kind": "subtotal"},
        {"line_item": "Store Fixed Cost", "per_order_inr": round(-fixed_c / n_safe, 2), "total_inr": round(-fixed_c, 2), "kind": "negative"},
        {"line_item": "Contribution Margin", "per_order_inr": round(cm_tot / n_safe, 2), "total_inr": round(cm_tot, 2), "kind": "total"},
    ]

    # Store-level breakdown for root-cause diagnostics
    store_sql = f"""
    SELECT
        store_id, city, night_orders, total_store_nights, zero_order_store_nights,
        ROUND(avg_night_orders_per_night, 2) AS avg_orders_per_night,
        ROUND(night_cm, 2) AS night_cm_inr,
        ROUND(night_cm_per_order, 2) AS night_cm_per_order_inr,
        ROUND(night_on_time_pct, 1) AS night_on_time_pct
    FROM mart_store_metrics
    WHERE night_enabled = TRUE{clause}
    ORDER BY night_cm_per_order_inr ASC;
    """.strip()
    store_df = _run_sql(store_sql, params)

    # Breakeven calculation
    cm_pre_po = cm_pre / n_safe
    breakeven_orders_per_sn = (
        round(cost_params.night_store_cost_per_store_night / cm_pre_po, 2) if cm_pre_po > 0 else None
    )

    return {
        "sql": city_sql,
        "params": dual_params,
        "city_df": city_df,
        "city_rows": _clean_records(city_df),
        "store_df": store_df,
        "store_rows": _clean_records(store_df),
        "waterfall": waterfall,
        "summary": {
            "night_orders": night_orders,
            "net_revenue": round(net_rev, 2),
            "rider_cost": round(rider_c, 2),
            "packaging_cost": round(pkg_c, 2),
            "cm_before_store": round(cm_pre, 2),
            "cm_before_store_per_order": round(cm_pre / n_safe, 2),
            "fixed_store_cost": round(fixed_c, 2),
            "cm_total": round(cm_tot, 2),
            "cm_per_order": round(cm_tot / n_safe, 2),
            "store_nights": sn_tot,
            "zero_order_nights": zero_sn,
            "zero_order_cost": round(zero_cost, 2),
            "orders_per_store_night": round(night_orders / max(1, sn_tot), 2),
            "breakeven_orders_per_store_night": breakeven_orders_per_sn,
            "fixed_cost_per_store_night": cost_params.night_store_cost_per_store_night,
        },
    }


# ------------------------------------------------------------------------------
# Domain 3: Experiment Analysis (Strict ITT Denominator)
# ------------------------------------------------------------------------------

@lru_cache(maxsize=8)
def get_experiment_summary(city: str | None = None) -> dict[str, Any]:
    """Return exact ITT experiment metrics, p-values, 95% CIs, and weekly novelty trajectory."""
    clause, params = _city_clause(city, prefix=" WHERE ")
    sql = f"""
    SELECT * FROM mart_customer_metrics{clause};
    """.strip()
    cust = _run_sql(sql, params)

    treat = cust[cust["experiment_group"] == "free_delivery"]
    ctrl = cust[cust["experiment_group"] == "control"]
    n_t, n_c = len(treat), len(ctrl)
    srm = srm_chi_square_test(n_t, n_c, expected_treat_share=0.5)

    specs = [
        ("post_night_orders", "Night Orders / User (ITT)", "Causal"),
        ("post_night_gmv", "Night GMV / User (INR)", "Causal"),
        ("post_night_net_revenue", "Night Net Revenue / User (INR)", "Causal"),
        ("post_night_cm_before_store", "Night Variable CM / User (INR, pre-store)", "Causal"),
        ("post_day_orders", "Day Orders / User (Halo Check)", "Exploratory"),
    ]
    metric_rows: list[dict[str, Any]] = []
    for col, label, status in specs:
        res = welch_and_nonparametric_test(treat[col].to_numpy(), ctrl[col].to_numpy(), n_boot=300)
        metric_rows.append({
            "column": col,
            "metric": label,
            "causal_status": status,
            "free_delivery": round(float(res["treat_mean"]), 4),
            "control": round(float(res["ctrl_mean"]), 4),
            "diff": round(float(res["abs_diff"]), 4),
            "lift_pct": round(float(res["rel_lift_pct"]), 2),
            "ci_low": round(float(res["welch_ci_low"]), 4),
            "ci_high": round(float(res["welch_ci_high"]), 4),
            "p_value": round(float(res["welch_p_value"]), 6),
            "mwu_p_value": round(float(res["mwu_p_value"]), 6),
            "significant": bool(res["significant_alpha_005"]),
        })

    conv = two_proportion_z_test(int(treat["has_post_night_order"].sum()), n_t, int(ctrl["has_post_night_order"].sum()), n_c)
    rep_itt = two_proportion_z_test(int(treat["is_post_night_repeat"].sum()), n_t, int(ctrl["is_post_night_repeat"].sum()), n_c)

    # Weekly lift for novelty-effect inspection
    ord_clause, ord_params = _city_clause(city)
    wk_sql = f"""
    SELECT week_num, experiment_group, COUNT(*) AS orders
    FROM fct_orders_clean
    WHERE is_since_launch = TRUE AND is_night = TRUE{ord_clause}
    GROUP BY week_num, experiment_group
    ORDER BY week_num, experiment_group;
    """.strip()
    wk_raw = _run_sql(wk_sql, ord_params)
    wk_raw["assigned_users"] = np.where(wk_raw["experiment_group"] == "free_delivery", n_t, n_c)
    wk_raw["orders_per_user"] = wk_raw["orders"] / wk_raw["assigned_users"]
    wk_piv = wk_raw.pivot(index="week_num", columns="experiment_group", values="orders_per_user").reset_index()
    wk_piv["lift_pct"] = 100.0 * (wk_piv["free_delivery"] / wk_piv["control"] - 1.0)

    # Keep a clean SQL representation matching mart_customer_metrics aggregation
    summary_sql = f"""
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(post_night_orders) AS total_night_orders,
        ROUND(AVG(CAST(post_night_orders AS DOUBLE)), 4) AS night_orders_per_user,
        ROUND(AVG(post_night_cm_before_store), 2) AS night_var_cm_per_user_inr,
        ROUND(100.0 * AVG(CAST(has_post_night_order AS INT)), 2) AS activation_pct
    FROM mart_customer_metrics
    WHERE 1=1{ord_clause}
    GROUP BY experiment_group
    ORDER BY experiment_group;
    """.strip()

    return {
        "sql": summary_sql,
        "params": ord_params,
        "assigned_users": {"free_delivery": n_t, "control": n_c, "total": n_t + n_c},
        "srm": srm,
        "metrics": metric_rows,
        "conversion": {
            "free_delivery_pct": round(100.0 * conv["treat_rate"], 2),
            "control_pct": round(100.0 * conv["ctrl_rate"], 2),
            "diff_pp": round(100.0 * conv["abs_diff"], 2),
            "p_value": round(float(conv["p_value"]), 6),
            "significant": bool(conv["significant"]),
        },
        "repeat_itt": {
            "free_delivery_pct": round(100.0 * rep_itt["treat_rate"], 2),
            "control_pct": round(100.0 * rep_itt["ctrl_rate"], 2),
            "diff_pp": round(100.0 * rep_itt["abs_diff"], 2),
            "p_value": round(float(rep_itt["p_value"]), 6),
            "significant": bool(rep_itt["significant"]),
        },
        "weekly_lift": _clean_records(wk_piv),
    }


# ------------------------------------------------------------------------------
# Domain 4: Customer Insights
# ------------------------------------------------------------------------------

@lru_cache(maxsize=8)
def get_customer_insights(city: str | None = None) -> dict[str, Any]:
    """Return night repeat rate, daytime behavior overlap, and ordering frequency."""
    clause, params = _city_clause(city)
    rep_sql = f"""
    WITH cn AS (
        SELECT customer_id, COUNT(*) AS n
        FROM fct_orders_clean
        WHERE is_since_launch = TRUE AND is_night = TRUE{clause}
        GROUP BY customer_id
    )
    SELECT
        COUNT(*) AS night_customers,
        SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
        ROUND(100.0 * SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_rate_pct
    FROM cn;
    """.strip()
    rep_df = _run_sql(rep_sql, params)

    day_sql = f"""
    SELECT
        CASE WHEN has_post_night_order THEN 'Night Buyers (>=1 night order)' ELSE 'Non-Night Users (0 night orders)' END AS cohort,
        COUNT(*) AS customers,
        ROUND(AVG(CAST(post_day_orders AS DOUBLE)), 3) AS avg_day_orders,
        ROUND(AVG(post_day_gmv), 2) AS avg_day_gmv_inr,
        ROUND(100.0 * AVG(CAST(has_post_day_order AS INT)), 2) AS day_active_pct
    FROM mart_customer_metrics
    WHERE 1=1{clause}
    GROUP BY 1
    ORDER BY 1;
    """.strip()
    day_df = _run_sql(day_sql, params)

    freq_sql = f"""
    SELECT
        CASE
            WHEN post_night_orders = 1 THEN '1 order'
            WHEN post_night_orders = 2 THEN '2 orders'
            WHEN post_night_orders = 3 THEN '3 orders'
            WHEN post_night_orders = 4 THEN '4 orders'
            WHEN post_night_orders = 5 THEN '5 orders'
            ELSE '6+ orders'
        END AS bucket,
        COUNT(*) AS customers
    FROM mart_customer_metrics
    WHERE post_night_orders >= 1{clause}
    GROUP BY 1
    ORDER BY MIN(post_night_orders);
    """.strip()
    freq_df = _run_sql(freq_sql, params)

    return {
        "rep_sql": rep_sql,
        "day_sql": day_sql,
        "params": params,
        "repeat": _clean_records(rep_df)[0],
        "repeat_df": rep_df,
        "daytime_df": day_df,
        "daytime_rows": _clean_records(day_df),
        "freq_rows": _clean_records(freq_df),
    }


# ------------------------------------------------------------------------------
# Domain 5: Demand Forecasting
# ------------------------------------------------------------------------------

@lru_cache(maxsize=2)
def get_demand_forecast(horizon_weeks: int = 4) -> dict[str, Any]:
    """Return historical night demand, N-week forecast (4W or 8W), CI bounds, and backtest."""
    daily_path = OUTPUTS_DIR / "forecast_daily_night.csv"
    backtest_path = OUTPUTS_DIR / "forecast_backtest.csv"
    scen_path = OUTPUTS_DIR / "forecast_scenarios_8w.csv"
    if not daily_path.exists() or not backtest_path.exists():
        raise FileNotFoundError("Forecast outputs missing. Run `python run.py` first.")

    daily = pd.read_csv(daily_path)
    backtest = pd.read_csv(backtest_path)
    scenarios = pd.read_csv(scen_path) if scen_path.exists() else pd.DataFrame()

    actual = daily[daily["series_type"] == "Actual"].copy()
    forecast_all = daily[daily["series_type"] == "Forecast"].copy()
    horizon_days = max(7, min(56, horizon_weeks * 7))
    forecast_sub = forecast_all.head(horizon_days).copy()

    winner = backtest.iloc[0].to_dict()
    recent_actual = actual.tail(horizon_days)

    return {
        "horizon_weeks": horizon_weeks,
        "horizon_days": horizon_days,
        "winning_model": {
            "model": str(winner["model"]),
            "mae": round(float(winner["mae"]), 2),
            "rmse": round(float(winner["rmse"]), 2),
            "mape_pct": round(float(winner["mape_pct"]), 2),
        },
        "forecast_summary": {
            "projected_orders": int(round(forecast_sub["orders"].sum())),
            "avg_daily_orders": round(float(forecast_sub["orders"].mean()), 1),
            "ci_low_total": int(round(forecast_sub["ci_low_95"].sum())),
            "ci_high_total": int(round(forecast_sub["ci_high_95"].sum())),
            "prior_period_actual_orders": int(round(recent_actual["orders"].sum())),
            "prior_period_avg_daily": round(float(recent_actual["orders"].mean()), 1),
            "start_date": str(forecast_sub["date"].iloc[0]),
            "end_date": str(forecast_sub["date"].iloc[-1]),
        },
        "daily_series": _clean_records(
            pd.concat([actual.tail(28), forecast_sub], ignore_index=True)
        ),
        "backtest_rows": _clean_records(backtest),
        "scenario_rows": _clean_records(scenarios),
    }

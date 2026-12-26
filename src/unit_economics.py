"""Centralized financial calculation engine (single source of truth).

All unit economics definitions come strictly from Datasets/cost_sheet.json and
Datasets/cost_rider_by_hour.csv. Never hardcode cost parameters elsewhere.
"""

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from src.config import RAW_COST_RIDER_PATH, RAW_COST_SHEET_PATH
from src.data_loader import load_cost_sheet


@dataclass(frozen=True)
class CostParameters:
    """Validated financial parameters from cost_sheet.json and cost_rider_by_hour.csv."""

    gross_margin_on_goods: float
    packaging_cost_per_order: float
    night_store_cost_per_store_night: float
    rider_cost_by_hour: dict[int, float]


def load_cost_parameters() -> CostParameters:
    """Load validated financial cost parameters from read-only source files."""
    sheet = load_cost_sheet(RAW_COST_SHEET_PATH)
    rider_df = pd.read_csv(RAW_COST_RIDER_PATH)
    rider_map = {int(r["hour"]): float(r["rider_cost_per_order"]) for _, r in rider_df.iterrows()}
    return CostParameters(
        gross_margin_on_goods=float(sheet["gross_margin_on_goods"]),
        packaging_cost_per_order=float(sheet["packaging_cost_per_order"]),
        night_store_cost_per_store_night=float(sheet["night_store_cost_per_store_per_night_inr"]),
        rider_cost_by_hour=rider_map,
    )


def enrich_orders_with_unit_economics(
    orders_clean: pd.DataFrame,
    store_nights: pd.DataFrame,
    params: CostParameters | None = None,
) -> pd.DataFrame:
    """Attach canonical order-level revenue, cost, and contribution margin columns.

    For night orders since launch, night_store_cost_per_store_night is divided equally
    across that (store_id, order_date_ist) night's delivered orders.
    Aggregate summaries MUST separately account for zero-order store-nights from
    `store_nights` so unallocated fixed store costs are never lost.
    """
    p = params or load_cost_parameters()
    df = orders_clean.copy()

    df["goods_value_after_discount"] = df["gmv"] - df["discount"]
    df["gross_margin_on_goods"] = p.gross_margin_on_goods * df["goods_value_after_discount"]
    df["net_revenue"] = df["gross_margin_on_goods"] + df["delivery_fee"]
    df["rider_cost"] = df["hour_ist"].map(p.rider_cost_by_hour).astype("float64")
    if df["rider_cost"].isna().any():
        raise ValueError("Missing hourly rider cost mapping for one or more orders.")
    df["packaging_cost"] = p.packaging_cost_per_order

    # Join allocated night store cost per order strictly on (store_id, order_date_ist) for night orders since launch
    sn_lookup = store_nights[["store_id", "night_date_ist", "allocated_cost_per_order"]].rename(
        columns={"night_date_ist": "order_date_ist", "allocated_cost_per_order": "sn_alloc_cost"}
    )
    df = df.merge(sn_lookup, on=["store_id", "order_date_ist"], how="left")
    is_post_night = df["is_since_launch"] & df["is_night"]
    df["allocated_night_store_cost"] = np.where(
        is_post_night, df["sn_alloc_cost"].fillna(0.0), 0.0
    )
    df = df.drop(columns=["sn_alloc_cost"])

    # Sanity check: every post-launch night order must receive a positive allocated store cost
    if (is_post_night & (df["allocated_night_store_cost"] <= 0)).any():
        raise AssertionError("Post-launch night order missing allocated night store cost!")

    df["total_variable_cost"] = df["rider_cost"] + df["packaging_cost"]
    df["total_cost"] = df["total_variable_cost"] + df["allocated_night_store_cost"]
    df["contribution_margin_before_store"] = df["net_revenue"] - df["total_variable_cost"]
    df["contribution_margin"] = df["net_revenue"] - df["total_cost"]

    # Refund-adjusted sensitivity columns (clearly secondary; base follows cost_sheet.json)
    df["cm_refund_margin_adj"] = df["contribution_margin"] - p.gross_margin_on_goods * df["refund_amount"]
    df["cm_refund_full_adj"] = df["contribution_margin"] - df["refund_amount"]
    return df


def build_store_night_spine(
    orders_clean: pd.DataFrame,
    stores: pd.DataFrame,
    params: CostParameters | None = None,
) -> pd.DataFrame:
    """Build complete Cartesian spine of night_enabled stores x every launch night.

    Preserves zero-order store-nights with full fixed cost so fixed night store burn
    is never understated.
    """
    p = params or load_cost_parameters()
    night_stores = stores.loc[stores["night_enabled"], ["store_id", "city"]].copy()

    post_orders = orders_clean.loc[orders_clean["is_since_launch"]]
    min_date = post_orders["order_date_ist"].min()
    max_date = post_orders["order_date_ist"].max()
    all_dates = pd.date_range(start=min_date, end=max_date, freq="D").date
    dates_df = pd.DataFrame({"night_date_ist": all_dates})

    # Cartesian product: night_enabled stores x all nights since launch
    spine = night_stores.assign(_key=1).merge(dates_df.assign(_key=1), on="_key").drop(columns="_key")

    night_orders = orders_clean.loc[orders_clean["is_since_launch"] & orders_clean["is_night"]].copy()
    night_orders["goods_val"] = night_orders["gmv"] - night_orders["discount"]
    night_orders["net_rev"] = p.gross_margin_on_goods * night_orders["goods_val"] + night_orders["delivery_fee"]
    night_orders["rider_c"] = night_orders["hour_ist"].map(p.rider_cost_by_hour).astype("float64")
    night_orders["pkg_c"] = p.packaging_cost_per_order

    agg = (
        night_orders.groupby(["store_id", "order_date_ist"], as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            discount=("discount", "sum"),
            refund_amount=("refund_amount", "sum"),
            delivery_fee=("delivery_fee", "sum"),
            net_revenue=("net_rev", "sum"),
            rider_cost=("rider_c", "sum"),
            packaging_cost=("pkg_c", "sum"),
            on_time_orders=("is_on_time", "sum"),
        )
        .rename(columns={"order_date_ist": "night_date_ist"})
    )

    sn = spine.merge(agg, on=["store_id", "night_date_ist"], how="left")
    fill_zero_cols = [
        "night_orders", "gmv", "discount", "refund_amount", "delivery_fee",
        "net_revenue", "rider_cost", "packaging_cost", "on_time_orders",
    ]
    for col in fill_zero_cols:
        sn[col] = sn[col].fillna(0.0)
    sn["night_orders"] = sn["night_orders"].astype("int64")
    sn["on_time_orders"] = sn["on_time_orders"].astype("int64")

    sn["is_zero_order_night"] = sn["night_orders"] == 0
    sn["fixed_store_night_cost"] = p.night_store_cost_per_store_night
    sn["allocated_cost_per_order"] = np.where(
        sn["night_orders"] > 0,
        sn["fixed_store_night_cost"] / sn["night_orders"],
        np.nan,
    )
    sn["unallocated_zero_order_cost"] = np.where(
        sn["is_zero_order_night"], sn["fixed_store_night_cost"], 0.0
    )
    sn["net_gmv"] = sn["gmv"] - sn["refund_amount"]
    sn["contribution_margin_before_store"] = (
        sn["net_revenue"] - sn["rider_cost"] - sn["packaging_cost"]
    )
    sn["contribution_margin"] = (
        sn["contribution_margin_before_store"] - sn["fixed_store_night_cost"]
    )
    sn["is_profitable_night"] = sn["contribution_margin"] > 0
    sn = sn.sort_values(["night_date_ist", "store_id"]).reset_index(drop=True)
    return sn


def summarize_unit_economics(
    orders_ue: pd.DataFrame,
    store_nights: pd.DataFrame,
    group_cols: list[str] | None = None,
    include_store_night_fixed: bool = True,
) -> dict[str, Any] | pd.DataFrame:
    """Compute exact aggregate & per-order unit economics reconciling zero-order store-nights.

    When `group_cols` is None, returns a flat dict over the supplied `orders_ue` slice
    (and matching `store_nights` slice if `include_store_night_fixed=True`).
    """
    if group_cols is None:
        n_orders = int(len(orders_ue))
        gmv = float(orders_ue["gmv"].sum())
        discounts = float(orders_ue["discount"].sum())
        refunds = float(orders_ue["refund_amount"].sum())
        delivery_fee = float(orders_ue["delivery_fee"].sum())
        gross_margin_goods = float(orders_ue["gross_margin_on_goods"].sum())
        net_revenue = float(orders_ue["net_revenue"].sum())
        rider_cost = float(orders_ue["rider_cost"].sum())
        packaging_cost = float(orders_ue["packaging_cost"].sum())

        if include_store_night_fixed:
            store_night_cost_total = float(store_nights["fixed_store_night_cost"].sum())
            zero_order_nights = int(store_nights["is_zero_order_night"].sum())
            zero_order_cost = float(store_nights["unallocated_zero_order_cost"].sum())
            total_store_nights = int(len(store_nights))
        else:
            store_night_cost_total = 0.0
            zero_order_nights = 0
            zero_order_cost = 0.0
            total_store_nights = 0

        cm_before_store = net_revenue - rider_cost - packaging_cost
        cm_total = cm_before_store - store_night_cost_total

        return {
            "orders": n_orders,
            "gmv": gmv,
            "discounts": discounts,
            "refunds": refunds,
            "net_gmv": gmv - refunds,
            "refund_rate_pct": (100.0 * refunds / gmv) if gmv else 0.0,
            "goods_value_after_discount": gmv - discounts,
            "gross_margin_on_goods": gross_margin_goods,
            "delivery_fee": delivery_fee,
            "net_revenue": net_revenue,
            "rider_cost": rider_cost,
            "packaging_cost": packaging_cost,
            "store_night_cost_total": store_night_cost_total,
            "total_store_nights": total_store_nights,
            "zero_order_store_nights": zero_order_nights,
            "zero_order_store_night_cost": zero_order_cost,
            "cm_before_store": cm_before_store,
            "contribution_margin": cm_total,
            "cm_refund_margin_adj": cm_total - 0.22 * refunds,
            "cm_refund_full_adj": cm_total - refunds,
            "aov": (gmv / n_orders) if n_orders else 0.0,
            "net_revenue_per_order": (net_revenue / n_orders) if n_orders else 0.0,
            "rider_cost_per_order": (rider_cost / n_orders) if n_orders else 0.0,
            "packaging_cost_per_order": (packaging_cost / n_orders) if n_orders else 0.0,
            "store_night_cost_per_order": (store_night_cost_total / n_orders) if n_orders else 0.0,
            "cm_before_store_per_order": (cm_before_store / n_orders) if n_orders else 0.0,
            "cm_per_order": (cm_total / n_orders) if n_orders else 0.0,
            "on_time_pct": (100.0 * float(orders_ue["is_on_time"].mean())) if n_orders else 0.0,
        }

    # Grouped aggregation (for city / store / week slices)
    ord_agg = (
        orders_ue.groupby(group_cols, as_index=False)
        .agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            discounts=("discount", "sum"),
            refunds=("refund_amount", "sum"),
            gross_margin_on_goods=("gross_margin_on_goods", "sum"),
            delivery_fee=("delivery_fee", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            allocated_store_cost_from_orders=("allocated_night_store_cost", "sum"),
            on_time_orders=("is_on_time", "sum"),
        )
    )
    if include_store_night_fixed and set(group_cols).issubset(set(store_nights.columns)):
        sn_agg = (
            store_nights.groupby(group_cols, as_index=False)
            .agg(
                store_night_cost_total=("fixed_store_night_cost", "sum"),
                total_store_nights=("night_date_ist", "count"),
                zero_order_store_nights=("is_zero_order_night", "sum"),
                zero_order_store_night_cost=("unallocated_zero_order_cost", "sum"),
            )
        )
        res = ord_agg.merge(sn_agg, on=group_cols, how="outer").fillna(0)
    else:
        res = ord_agg.copy()
        res["store_night_cost_total"] = (
            res["allocated_store_cost_from_orders"] if include_store_night_fixed else 0.0
        )
        res["total_store_nights"] = 0
        res["zero_order_store_nights"] = 0
        res["zero_order_store_night_cost"] = 0.0

    res["net_gmv"] = res["gmv"] - res["refunds"]
    res["refund_rate_pct"] = np.where(res["gmv"] > 0, 100.0 * res["refunds"] / res["gmv"], 0.0)
    res["cm_before_store"] = res["net_revenue"] - res["rider_cost"] - res["packaging_cost"]
    res["contribution_margin"] = res["cm_before_store"] - res["store_night_cost_total"]
    res["aov"] = np.where(res["orders"] > 0, res["gmv"] / res["orders"], 0.0)
    res["net_revenue_per_order"] = np.where(res["orders"] > 0, res["net_revenue"] / res["orders"], 0.0)
    res["rider_cost_per_order"] = np.where(res["orders"] > 0, res["rider_cost"] / res["orders"], 0.0)
    res["store_cost_per_order"] = np.where(res["orders"] > 0, res["store_night_cost_total"] / res["orders"], 0.0)
    res["cm_per_order"] = np.where(res["orders"] > 0, res["contribution_margin"] / res["orders"], 0.0)
    res["on_time_pct"] = np.where(res["orders"] > 0, 100.0 * res["on_time_orders"] / res["orders"], 0.0)
    return res


def compute_breakeven_orders_per_store_night(
    orders_night_ue: pd.DataFrame,
    params: CostParameters | None = None,
    group_cols: list[str] | None = None,
) -> pd.DataFrame:
    """Compute required night orders per store-night to break even on ₹2,300 fixed cost."""
    p = params or load_cost_parameters()
    fixed = p.night_store_cost_per_store_night
    cols = group_cols or []

    if not cols:
        n = len(orders_night_ue)
        cm_before_store = float(orders_night_ue["contribution_margin_before_store"].mean()) if n else 0.0
        cur_per_sn = n / (orders_night_ue[["store_id", "order_date_ist"]].drop_duplicates().shape[0] or 1)
        breakeven = (fixed / cm_before_store) if cm_before_store > 0 else np.inf
        return pd.DataFrame([{
            "segment": "Overall Night",
            "orders": n,
            "avg_cm_before_store_per_order": cm_before_store,
            "fixed_cost_per_store_night": fixed,
            "current_orders_per_store_night": cur_per_sn,
            "breakeven_orders_per_store_night": breakeven,
            "gap_orders_per_store_night": breakeven - cur_per_sn,
            "pct_increase_needed": (100.0 * (breakeven - cur_per_sn) / cur_per_sn) if cur_per_sn > 0 else np.inf,
        }])

    rows = []
    for keys, grp in orders_night_ue.groupby(cols):
        key_tuple = keys if isinstance(keys, tuple) else (keys,)
        cm_bs = float(grp["contribution_margin_before_store"].mean())
        active_sn = max(1, grp[["store_id", "order_date_ist"]].drop_duplicates().shape[0])
        cur_osn = len(grp) / active_sn
        be = (fixed / cm_bs) if cm_bs > 0 else np.inf
        row = dict(zip(cols, key_tuple))
        row.update({
            "orders": int(len(grp)),
            "avg_cm_before_store_per_order": cm_bs,
            "fixed_cost_per_store_night": fixed,
            "current_orders_per_store_night": cur_osn,
            "breakeven_orders_per_store_night": be,
            "gap_orders_per_store_night": be - cur_osn,
            "pct_increase_needed": (100.0 * (be - cur_osn) / cur_osn) if cur_osn > 0 else np.inf,
        })
        rows.append(row)
    return pd.DataFrame(rows)


def compute_margin_waterfall(
    orders_night_ue: pd.DataFrame,
    store_nights: pd.DataFrame,
) -> pd.DataFrame:
    """Build per-order and total night contribution margin waterfall table."""
    s = summarize_unit_economics(orders_night_ue, store_nights, include_store_night_fixed=True)
    n = s["orders"] or 1
    steps = [
        ("GMV (Delivered)", s["gmv"], s["gmv"] / n, "info"),
        ("Less: Promo Discounts", -s["discounts"], -s["discounts"] / n, "relative"),
        ("Goods Value After Discount", s["goods_value_after_discount"], s["goods_value_after_discount"] / n, "subtotal"),
        ("Gross Margin on Goods (22%)", s["gross_margin_on_goods"], s["gross_margin_on_goods"] / n, "absolute"),
        ("Plus: Delivery Fee Revenue", s["delivery_fee"], s["delivery_fee"] / n, "relative"),
        ("Net Revenue", s["net_revenue"], s["net_revenue"] / n, "total"),
        ("Less: Rider Cost", -s["rider_cost"], -s["rider_cost"] / n, "relative"),
        ("Less: Packaging Cost", -s["packaging_cost"], -s["packaging_cost"] / n, "relative"),
        ("CM Before Store Fixed Cost", s["cm_before_store"], s["cm_before_store"] / n, "total"),
        ("Less: Night Store Fixed Cost", -s["store_night_cost_total"], -s["store_night_cost_total"] / n, "relative"),
        ("Contribution Margin", s["contribution_margin"], s["contribution_margin"] / n, "total"),
    ]
    return pd.DataFrame(
        [{"line_item": label, "total_inr": tot, "per_order_inr": po, "kind": kind} for label, tot, po, kind in steps]
    )


def build_unit_economics_outputs(orders_ue: pd.DataFrame, store_nights: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Generate and persist all Phase 5 unit economics CSV summaries."""
    from src.config import OUTPUTS_DIR, ensure_directories

    ensure_directories()
    post = orders_ue.loc[orders_ue["is_since_launch"]]
    post_night = post.loc[post["is_night"]]
    post_day = post.loc[~post["is_night"]]

    waterfall = compute_margin_waterfall(post_night, store_nights)
    city_night = summarize_unit_economics(post_night, store_nights, ["city"], include_store_night_fixed=True)
    city_day = summarize_unit_economics(post_day, store_nights, ["city"], include_store_night_fixed=False)
    store_night_perf = summarize_unit_economics(post_night, store_nights, ["store_id", "city"], include_store_night_fixed=True)
    hour_perf = summarize_unit_economics(post, store_nights, ["hour_ist", "time_band"], include_store_night_fixed=False)
    week_night = summarize_unit_economics(post_night, store_nights, ["week_num"], include_store_night_fixed=False)
    # Add exact store-night fixed cost per week (16 stores * 7 nights * 2300 = 257,600)
    sn_with_week = store_nights.copy()
    sn_with_week["week_num"] = (
        (pd.to_datetime(sn_with_week["night_date_ist"]) - pd.Timestamp("2026-08-03")).dt.days // 7 + 1
    )
    week_sn = sn_with_week.groupby("week_num", as_index=False).agg(
        week_fixed_cost=("fixed_store_night_cost", "sum"),
        week_store_nights=("night_date_ist", "count"),
        zero_nights=("is_zero_order_night", "sum"),
    )
    week_night = week_night.merge(week_sn, on="week_num", how="left")
    week_night["store_night_cost_total"] = week_night["week_fixed_cost"]
    week_night["total_store_nights"] = week_night["week_store_nights"]
    week_night["zero_order_store_nights"] = week_night["zero_nights"]
    week_night["store_cost_per_order"] = week_night["store_night_cost_total"] / week_night["orders"]
    week_night["contribution_margin"] = week_night["cm_before_store"] - week_night["store_night_cost_total"]
    week_night["cm_per_order"] = week_night["contribution_margin"] / week_night["orders"]
    week_night = week_night.drop(columns=["week_fixed_cost", "week_store_nights", "zero_nights"])

    breakeven_city = compute_breakeven_orders_per_store_night(post_night, group_cols=["city"])
    breakeven_overall = compute_breakeven_orders_per_store_night(post_night)

    # Refund sensitivity summary
    base_night = summarize_unit_economics(post_night, store_nights, include_store_night_fixed=True)
    sensitivity = pd.DataFrame([
        {
            "scenario": "Base (cost_sheet.json: no refund deduction from Net Revenue)",
            "total_cm_inr": base_night["contribution_margin"],
            "cm_per_order_inr": base_night["cm_per_order"],
        },
        {
            "scenario": "Refund Margin-Adjusted (CM - 22% of Refunded GMV)",
            "total_cm_inr": base_night["cm_refund_margin_adj"],
            "cm_per_order_inr": base_night["cm_refund_margin_adj"] / base_night["orders"],
        },
        {
            "scenario": "Refund Full-Cost Absorbed (CM - 100% of Refunded GMV)",
            "total_cm_inr": base_night["cm_refund_full_adj"],
            "cm_per_order_inr": base_night["cm_refund_full_adj"] / base_night["orders"],
        },
    ])

    outputs = {
        "ue_night_waterfall": waterfall,
        "ue_city_night": city_night.sort_values("cm_per_order"),
        "ue_city_day": city_day.sort_values("cm_per_order", ascending=False),
        "ue_store_night": store_night_perf.sort_values("cm_per_order"),
        "ue_hourly": hour_perf.sort_values("hour_ist"),
        "ue_weekly_night": week_night.sort_values("week_num"),
        "ue_breakeven_city": breakeven_city.sort_values("gap_orders_per_store_night", ascending=False),
        "ue_breakeven_overall": breakeven_overall,
        "ue_refund_sensitivity": sensitivity,
    }
    for name, df in outputs.items():
        df.to_csv(OUTPUTS_DIR / f"{name}.csv", index=False)
    return outputs

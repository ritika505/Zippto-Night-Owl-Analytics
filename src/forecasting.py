"""Phase 8: Demand & unit-economics forecasting with out-of-sample backtesting."""

from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error

from src.config import CLEAN_ORDERS_PATH, OUTPUTS_DIR, STORE_NIGHTS_PATH, ensure_directories
from src.logger import get_logger
from src.unit_economics import load_cost_parameters

logger = get_logger("zippto.forecasting")


def _mape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    mask = y_true != 0
    return float(100.0 * np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])))


def build_daily_city_night_series(orders: pd.DataFrame) -> pd.DataFrame:
    """Aggregate daily post-launch night orders, GMV, and CM-before-store by city."""
    night = orders.loc[orders["is_since_launch"] & orders["is_night"]].copy()
    daily = (
        night.groupby(["order_date_ist", "city"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            discount=("discount", "sum"),
            delivery_fee=("delivery_fee", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            cm_before_store=("contribution_margin_before_store", "sum"),
        )
        .rename(columns={"order_date_ist": "date"})
    )
    daily["date"] = pd.to_datetime(daily["date"])
    daily = daily.sort_values(["city", "date"]).reset_index(drop=True)
    return daily


def _backtest_total_daily(daily_total: pd.DataFrame, horizon: int = 14) -> tuple[pd.DataFrame, str]:
    """Compare 3 forecasting models on a 14-day out-of-sample holdout."""
    df = daily_total.copy().sort_values("date").reset_index(drop=True)
    df["t"] = np.arange(len(df), dtype="float64")
    df["dow"] = df["date"].dt.dayofweek
    for d in range(1, 7):
        df[f"dow_{d}"] = (df["dow"] == d).astype("float64")

    train = df.iloc[:-horizon].copy()
    test = df.iloc[-horizon:].copy()
    y_test = test["orders"].to_numpy(dtype="float64")

    # Model 1: Rolling 7-day Mean baseline
    p_ma7 = np.full(horizon, train["orders"].tail(7).mean())

    # Model 2: Seasonal Naive (same day-of-week last week)
    dow_last = train.tail(7).set_index("dow")["orders"].to_dict()
    p_snaive = np.array([dow_last.get(d, train["orders"].mean()) for d in test["dow"]], dtype="float64")

    # Model 3: Ridge Regression (trend + day-of-week dummies)
    feat_cols = ["t"] + [f"dow_{d}" for d in range(1, 7)]
    model = Ridge(alpha=5.0)
    model.fit(train[feat_cols].to_numpy(), train["orders"].to_numpy(dtype="float64"))
    p_ridge = np.maximum(0.0, model.predict(test[feat_cols].to_numpy()))

    results = []
    for name, preds in [
        ("7-Day Moving Average", p_ma7),
        ("Seasonal Naive (DOW)", p_snaive),
        ("Ridge (Trend + DOW)", p_ridge),
    ]:
        results.append({
            "model": name,
            "holdout_days": horizon,
            "mae": float(mean_absolute_error(y_test, preds)),
            "rmse": float(np.sqrt(mean_squared_error(y_test, preds))),
            "mape_pct": _mape(y_test, preds),
        })
    metrics_df = pd.DataFrame(results).sort_values("mae").reset_index(drop=True)
    best_model = str(metrics_df.loc[0, "model"])
    return metrics_df, best_model


def forecast_night_demand_and_scenarios(
    forecast_days: int = 56,
) -> dict[str, pd.DataFrame]:
    """Forecast next 8 weeks (56 days) of night demand and scenario unit economics."""
    ensure_directories()
    orders = pd.read_parquet(CLEAN_ORDERS_PATH)
    store_nights = pd.read_parquet(STORE_NIGHTS_PATH)
    params = load_cost_parameters()

    daily_city = build_daily_city_night_series(orders)
    daily_total = (
        daily_city.groupby("date", as_index=False)
        .agg(
            orders=("orders", "sum"),
            gmv=("gmv", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            cm_before_store=("cm_before_store", "sum"),
        )
        .sort_values("date")
        .reset_index(drop=True)
    )

    backtest_df, best_model_name = _backtest_total_daily(daily_total, horizon=14)
    logger.info("Forecast backtest winner: %s (MAE=%.2f)", best_model_name, backtest_df.loc[0, "mae"])

    # Fit winning trend+DOW model (or fallback to Ridge for interpretable projection)
    df = daily_total.copy()
    df["t"] = np.arange(len(df), dtype="float64")
    df["dow"] = df["date"].dt.dayofweek
    for d in range(1, 7):
        df[f"dow_{d}"] = (df["dow"] == d).astype("float64")
    feat_cols = ["t"] + [f"dow_{d}" for d in range(1, 7)]

    model = Ridge(alpha=5.0)
    model.fit(df[feat_cols].to_numpy(), df["orders"].to_numpy(dtype="float64"))
    resid_std = float(np.std(df["orders"].to_numpy() - model.predict(df[feat_cols].to_numpy()), ddof=1))

    # Build future 56-day (8-week) forecast horizon
    last_date = df["date"].max()
    last_t = float(df["t"].max())
    future_dates = pd.date_range(start=last_date + pd.Timedelta(days=1), periods=forecast_days, freq="D")
    fut = pd.DataFrame({"date": future_dates})
    fut["t"] = last_t + 1.0 + np.arange(forecast_days, dtype="float64")
    fut["dow"] = fut["date"].dt.dayofweek
    for d in range(1, 7):
        fut[f"dow_{d}"] = (fut["dow"] == d).astype("float64")

    if best_model_name == "7-Day Moving Average":
        base_pred = np.full(forecast_days, df["orders"].tail(7).mean())
        resid_std = float(df["orders"].tail(14).std(ddof=1))
    elif best_model_name == "Seasonal Naive (DOW)":
        dow_last = df.tail(7).set_index("dow")["orders"].to_dict()
        base_pred = np.array([dow_last.get(d, df["orders"].mean()) for d in fut["dow"]], dtype="float64")
        resid_std = float(backtest_df.loc[0, "rmse"])
    else:
        base_pred = np.maximum(0.0, model.predict(fut[feat_cols].to_numpy()))

    avg_cm_before_store = float(df["cm_before_store"].sum() / df["orders"].sum())
    fixed_daily_16 = 16 * params.night_store_cost_per_store_night

    fut["forecast_orders"] = base_pred
    fut["ci_low_95"] = np.maximum(0.0, base_pred - 1.96 * resid_std)
    fut["ci_high_95"] = base_pred + 1.96 * resid_std
    fut["selected_model"] = best_model_name
    fut["forecast_cm_before_store"] = fut["forecast_orders"] * avg_cm_before_store
    fut["forecast_fixed_store_cost"] = fixed_daily_16
    fut["forecast_cm_total"] = fut["forecast_cm_before_store"] - fut["forecast_fixed_store_cost"]

    # Historical + Forecast combined series for dashboard/reports
    hist_out = daily_total[["date", "orders", "cm_before_store"]].copy()
    hist_out["fixed_store_cost"] = fixed_daily_16
    hist_out["cm_total"] = hist_out["cm_before_store"] - hist_out["fixed_store_cost"]
    hist_out["series_type"] = "Actual"

    fut_out = fut[["date", "forecast_orders", "forecast_cm_before_store", "forecast_fixed_store_cost", "forecast_cm_total", "ci_low_95", "ci_high_95"]].rename(
        columns={
            "forecast_orders": "orders",
            "forecast_cm_before_store": "cm_before_store",
            "forecast_fixed_store_cost": "fixed_store_cost",
            "forecast_cm_total": "cm_total",
        }
    )
    fut_out["series_type"] = "Forecast"
    combined = pd.concat([hist_out, fut_out], ignore_index=True)

    # Strategic Intervention Scenarios (Next 8 weeks / 56 nights, parameterized transparently)
    night_orders_8w = float(fut["forecast_orders"].sum())
    # Share of orders from Gurugram + Hyderabad (to quantify hub consolidation accurately)
    city_share = daily_city.groupby("city")["orders"].sum() / daily_city["orders"].sum()
    ggn_hyd_share = float(city_share.get("Gurugram", 0.0) + city_share.get("Hyderabad", 0.0))

    # Average CM/order before store cost in current mixed vs 100% paid ₹25 fee
    night_raw = orders.loc[orders["is_since_launch"] & orders["is_night"]]
    ctrl_orders = night_raw.loc[night_raw["experiment_group"] == "control"]
    free_orders = night_raw.loc[night_raw["experiment_group"] == "free_delivery"]
    cm_bs_ctrl = float(ctrl_orders["contribution_margin_before_store"].mean())
    cm_bs_free = float(free_orders["contribution_margin_before_store"].mean())

    # Scenario definitions (explicit assumptions labeled clearly)
    scenarios = [
        {
            "scenario": "1. Status Quo (16 stores, 50/50 free/₹25 fee)",
            "active_stores": 16,
            "projected_orders_8w": night_orders_8w,
            "avg_cm_before_store": avg_cm_before_store,
            "fixed_cost_8w": 16 * 56 * params.night_store_cost_per_store_night,
            "key_assumption": "Forecast baseline continues unchanged",
        },
        {
            "scenario": "2. End Free Delivery (16 stores, all pay ₹25)",
            "active_stores": 16,
            # Re-scale treatment arm (~53.7% of orders) back by 1/(1+lift) using control rate
            "projected_orders_8w": night_orders_8w * (2.0 * float(len(ctrl_orders)) / float(len(night_raw))),
            "avg_cm_before_store": cm_bs_ctrl,
            "fixed_cost_8w": 16 * 56 * params.night_store_cost_per_store_night,
            "key_assumption": "All users pay ₹25 fee; volume reverts to causal control rate",
        },
        {
            "scenario": "3. Hub Consolidation (12 stores: cut 2 GGN + 2 HYD, 90% retained)",
            "active_stores": 12,
            "projected_orders_8w": night_orders_8w * (1.0 - 0.10 * ggn_hyd_share),
            "avg_cm_before_store": avg_cm_before_store,
            "fixed_cost_8w": 12 * 56 * params.night_store_cost_per_store_night,
            "key_assumption": "Assumes 90% of GGN/HYD demand retained via 2 hub stores/city",
        },
        {
            "scenario": "4. Combined: 12 Hubs + End Free Delivery (90% GGN/HYD retained)",
            "active_stores": 12,
            "projected_orders_8w": (
                night_orders_8w
                * (2.0 * float(len(ctrl_orders)) / float(len(night_raw)))
                * (1.0 - 0.10 * ggn_hyd_share)
            ),
            "avg_cm_before_store": cm_bs_ctrl,
            "fixed_cost_8w": 12 * 56 * params.night_store_cost_per_store_night,
            "key_assumption": "12 night hubs + ₹25 fee + 90% GGN/HYD demand retention",
        },
        {
            "scenario": "5. Scale Free Delivery 100% (16 stores, ₹0 fee)",
            "active_stores": 16,
            "projected_orders_8w": night_orders_8w * (2.0 * float(len(free_orders)) / float(len(night_raw))),
            "avg_cm_before_store": cm_bs_free,
            "fixed_cost_8w": 16 * 56 * params.night_store_cost_per_store_night,
            "key_assumption": "All users get ₹0 fee; volume matches causal treatment rate",
        },
    ]
    scen_df = pd.DataFrame(scenarios)
    scen_df["projected_cm_before_store_8w"] = scen_df["projected_orders_8w"] * scen_df["avg_cm_before_store"]
    scen_df["projected_cm_total_8w"] = scen_df["projected_cm_before_store_8w"] - scen_df["fixed_cost_8w"]
    scen_df["projected_cm_per_order"] = scen_df["projected_cm_total_8w"] / scen_df["projected_orders_8w"]

    backtest_df.to_csv(OUTPUTS_DIR / "forecast_backtest.csv", index=False)
    combined.to_csv(OUTPUTS_DIR / "forecast_daily_night.csv", index=False)
    scen_df.to_csv(OUTPUTS_DIR / "forecast_scenarios_8w.csv", index=False)
    logger.info("Saved Phase 8 forecasting CSVs to %s", OUTPUTS_DIR)
    return {
        "backtest": backtest_df,
        "daily_forecast": combined,
        "scenarios": scen_df,
    }


if __name__ == "__main__":
    forecast_night_demand_and_scenarios()

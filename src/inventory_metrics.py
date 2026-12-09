"""
Inventory KPIs & Business Metrics Module.

Computes executive-level supply chain KPIs:
- Total Inventory Value
- Total Distinct Products
- Out-of-Stock Products (Red)
- Low-Stock Products (Orange)
- Healthy-Stock Products (Green)
- Average Stock Cover Days
- Inventory Turnover Ratio (Annualized COGS / Average Inventory Value)
- Fast-Moving vs. Slow-Moving vs. Zero-Demand Product Classification
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd


def classify_velocity(status_df: pd.DataFrame) -> pd.DataFrame:
    """
    Classify products into Fast-Moving, Medium-Moving, Slow-Moving, and Zero-Demand
    based on average daily demand quantiles and operational thresholds.
    """
    df = status_df.copy()
    active = df.loc[df["avg_daily_demand"] > 0, "avg_daily_demand"]
    fast_thresh = float(active.quantile(0.70)) if not active.empty else 20.0
    slow_thresh = float(active.quantile(0.30)) if not active.empty else 5.0

    def _velocity_label(d: float) -> str:
        if d <= 0:
            return "Zero-Demand (Dead Stock)"
        if d >= fast_thresh:
            return "Fast-Moving"
        if d <= slow_thresh:
            return "Slow-Moving"
        return "Medium-Moving"

    df["velocity_tier"] = df["avg_daily_demand"].apply(_velocity_label)
    return df


def compute_inventory_kpis(
    status_df: pd.DataFrame,
    cleaned_history_df: pd.DataFrame | None = None,
) -> dict[str, Any]:
    """
    Compute all core inventory and stock-out KPIs from the enriched product status dataframe.
    """
    if status_df.empty:
        return {
            "total_inventory_value": 0.0,
            "total_products": 0,
            "out_of_stock_products": 0,
            "low_stock_products": 0,
            "healthy_stock_products": 0,
            "at_risk_products": 0,
            "avg_stock_cover_days": 0.0,
            "inventory_turnover_ratio": 0.0,
            "fast_moving_count": 0,
            "slow_moving_count": 0,
            "zero_demand_count": 0,
            "total_recommended_replenishment_cost": 0.0,
        }

    df = classify_velocity(status_df) if "velocity_tier" not in status_df.columns else status_df

    total_inventory_value = float((df["current_stock"] * df["unit_price"]).sum())
    total_products = int(df["product_id"].nunique())
    out_of_stock = int((df["stock_status"] == "Out of Stock").sum())
    low_stock = int((df["stock_status"] == "Low Stock").sum())
    healthy_stock = int((df["stock_status"] == "Healthy Stock").sum())
    at_risk = int(df["at_risk_of_stockout"].sum()) if "at_risk_of_stockout" in df.columns else (out_of_stock + low_stock)

    valid_cover = df["stock_cover_days"].dropna()
    avg_cover = float(valid_cover.mean()) if not valid_cover.empty else 0.0

    # Annualized Inventory Turnover Ratio = Annualized Demand Value / Average Inventory Value
    annualized_sales_value = float((df["avg_daily_demand"] * 365.0 * df["unit_price"]).sum())
    if cleaned_history_df is not None and not cleaned_history_df.empty:
        hist = cleaned_history_df.copy()
        hist["inv_val"] = hist["current_stock"] * hist["unit_price"]
        avg_inv_val = float(hist.groupby("record_date")["inv_val"].sum().mean()) if "record_date" in hist.columns else total_inventory_value
    else:
        avg_inv_val = total_inventory_value

    turnover_ratio = (annualized_sales_value / avg_inv_val) if avg_inv_val > 0 else 0.0

    fast_count = int((df["velocity_tier"] == "Fast-Moving").sum())
    slow_count = int((df["velocity_tier"] == "Slow-Moving").sum())
    zero_count = int((df["velocity_tier"] == "Zero-Demand (Dead Stock)").sum())

    repl_cost = (
        float(df["estimated_replenishment_cost"].sum())
        if "estimated_replenishment_cost" in df.columns
        else 0.0
    )

    return {
        "total_inventory_value": round(total_inventory_value, 2),
        "total_products": total_products,
        "out_of_stock_products": out_of_stock,
        "low_stock_products": low_stock,
        "healthy_stock_products": healthy_stock,
        "at_risk_products": at_risk,
        "avg_stock_cover_days": round(avg_cover, 2),
        "inventory_turnover_ratio": round(turnover_ratio, 2),
        "fast_moving_count": fast_count,
        "slow_moving_count": slow_count,
        "zero_demand_count": zero_count,
        "total_recommended_replenishment_cost": round(repl_cost, 2),
    }


def export_powerbi_dataset(
    status_df: pd.DataFrame,
    output_path: Path,
) -> pd.DataFrame:
    """Export enriched product-level KPI table compatible with Power BI."""
    df = classify_velocity(status_df)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    return df

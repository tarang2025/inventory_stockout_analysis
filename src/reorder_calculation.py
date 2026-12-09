"""
Reorder Point & Safety Stock Calculation Module.

Implements the exact industry-standard formulas required by the specification:
    Safety Stock = (Maximum Daily Demand * Maximum Lead Time)
                 - (Average Daily Demand * Average Lead Time)
    Reorder Point = (Average Daily Demand * Average Lead Time) + Safety Stock
    Stock Cover Days = Current Stock / Average Daily Demand
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd


def _get_latest_snapshot(df: pd.DataFrame) -> pd.DataFrame:
    """Select the latest operational snapshot per product_id."""
    work = df.copy()
    sort_col = "record_date" if "record_date" in work.columns else "last_restock_date"
    work["_sort_dt"] = pd.to_datetime(work[sort_col], errors="coerce")
    work = work.sort_values(["product_id", "_sort_dt"], ascending=[True, True])
    latest = work.groupby("product_id", as_index=False).last()
    return latest.drop(columns=["_sort_dt"], errors="ignore")


def calculate_reorder_points(
    df_cleaned: pd.DataFrame,
    round_decimals: int = 2,
) -> pd.DataFrame:
    """
    Calculate demand stats, lead time stats, Safety Stock, Reorder Point, and
    Stock Cover Days for every product_id.

    Parameters
    ----------
    df_cleaned : pd.DataFrame
        Cleaned inventory & sales dataframe containing at least:
        product_id, product_name, category, supplier_id, current_stock,
        reorder_level, daily_sales, lead_time_days, unit_price, order_quantity,
        warehouse_location.
    round_decimals : int
        Decimal precision for reported metrics (default 2).

    Returns
    -------
    pd.DataFrame
        One row per product_id with full intermediate and final ROP metrics.
    """
    if df_cleaned.empty:
        return pd.DataFrame()

    agg_df = (
        df_cleaned.groupby("product_id", as_index=False)
        .agg(
            observation_count=("daily_sales", "count"),
            avg_daily_demand=("daily_sales", "mean"),
            max_daily_demand=("daily_sales", "max"),
            avg_lead_time=("lead_time_days", "mean"),
            max_lead_time=("lead_time_days", "max"),
            min_lead_time=("lead_time_days", "min"),
            total_period_sales=("daily_sales", "sum"),
        )
    )

    latest = _get_latest_snapshot(df_cleaned)
    keep_cols = [
        c
        for c in [
            "product_id",
            "product_name",
            "category",
            "supplier_id",
            "supplier_name",
            "warehouse_location",
            "current_stock",
            "raw_current_stock",
            "is_negative_stock",
            "reorder_level",
            "unit_price",
            "order_quantity",
            "last_restock_date",
            "record_date",
        ]
        if c in latest.columns
    ]

    result = latest[keep_cols].merge(agg_df, on="product_id", how="left")

    # Core formulas (unrounded intermediate precision, then clean rounded output)
    avg_demand_lt = result["avg_daily_demand"] * result["avg_lead_time"]
    max_demand_lt = result["max_daily_demand"] * result["max_lead_time"]

    result["safety_stock"] = (max_demand_lt - avg_demand_lt).clip(lower=0.0)
    result["reorder_point"] = avg_demand_lt + result["safety_stock"]
    result["reorder_point_units"] = np.ceil(result["reorder_point"]).astype(int)

    # Stock Cover Days: Current Stock / Average Daily Demand
    # When avg_daily_demand == 0, stock cover is undefined / infinite (set NaN and label clearly)
    result["stock_cover_days"] = np.where(
        result["avg_daily_demand"] > 0,
        result["current_stock"] / result["avg_daily_demand"],
        np.nan,
    )

    result["inventory_value"] = result["current_stock"] * result["unit_price"]
    result["rop_gap_vs_legacy"] = result["reorder_point"] - result["reorder_level"]

    # Round numeric columns cleanly
    for col in [
        "avg_daily_demand",
        "max_daily_demand",
        "avg_lead_time",
        "max_lead_time",
        "min_lead_time",
        "total_period_sales",
        "safety_stock",
        "reorder_point",
        "stock_cover_days",
        "inventory_value",
        "rop_gap_vs_legacy",
    ]:
        if col in result.columns:
            result[col] = result[col].round(round_decimals)

    return result.sort_values("product_id").reset_index(drop=True)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    cleaned = pd.read_csv(root / "data" / "processed" / "cleaned_inventory.csv")
    rop_df = calculate_reorder_points(cleaned)
    rop_df.to_csv(root / "data" / "processed" / "reorder_points.csv", index=False)
    print(f"Computed reorder points for {len(rop_df)} products.")

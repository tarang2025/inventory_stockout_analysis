"""
Stock-Out Detection & Alert Generation Module.

Classifies every product into operational stock statuses:
- Out of Stock (Red): current_stock <= 0 (including normalized negative stock)
- Low Stock (Orange): 0 < current_stock <= reorder_point (or at immediate risk)
- Healthy Stock (Green): current_stock > reorder_point

Also identifies products at imminent risk of stock-out (stock_cover_days <= avg_lead_time)
and generates actionable replenishment alerts with recommended order quantities.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import numpy as np
import pandas as pd


STATUS_OUT_OF_STOCK = "Out of Stock"
STATUS_LOW_STOCK = "Low Stock"
STATUS_HEALTHY = "Healthy Stock"

STATUS_COLOR_MAP = {
    STATUS_OUT_OF_STOCK: "Red",
    STATUS_LOW_STOCK: "Orange",
    STATUS_HEALTHY: "Green",
}


def detect_stockouts(
    rop_df: pd.DataFrame,
    alerts_output_path: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Evaluate stock-out risk and generate structured stock alerts.

    Parameters
    ----------
    rop_df : pd.DataFrame
        Product-level dataframe produced by `calculate_reorder_points`.
    alerts_output_path : Path | None
        Optional CSV path to persist generated alerts.

    Returns
    -------
    tuple[pd.DataFrame, pd.DataFrame]
        (enriched_inventory_status_df, alerts_df)
    """
    if rop_df.empty:
        return rop_df.copy(), pd.DataFrame()

    df = rop_df.copy()

    # Operational stock status classification
    conditions = [
        df["current_stock"] <= 0,
        df["current_stock"] <= df["reorder_point"],
    ]
    choices = [STATUS_OUT_OF_STOCK, STATUS_LOW_STOCK]
    df["stock_status"] = np.select(conditions, choices, default=STATUS_HEALTHY)
    df["status_color"] = df["stock_status"].map(STATUS_COLOR_MAP)

    # Risk-of-stockout flag: either below ROP or stock cover <= average lead time
    df["at_risk_of_stockout"] = (
        (df["current_stock"] <= 0)
        | (df["current_stock"] <= df["reorder_point"])
        | (
            df["stock_cover_days"].notna()
            & (df["stock_cover_days"] <= df["avg_lead_time"])
            & (df["avg_daily_demand"] > 0)
        )
    )

    # Severity & Alert Type
    def _classify_alert(row: pd.Series) -> tuple[str, str]:
        if row.get("is_negative_stock", False):
            return ("CRITICAL_NEGATIVE_STOCK", "CRITICAL")
        if row["current_stock"] <= 0:
            return ("OUT_OF_STOCK", "CRITICAL")
        if row["current_stock"] <= row["safety_stock"] and row["safety_stock"] > 0:
            return ("BELOW_SAFETY_STOCK", "HIGH")
        if row["current_stock"] <= row["reorder_point"]:
            return ("LOW_STOCK_REORDER", "MEDIUM")
        if (
            pd.notna(row["stock_cover_days"])
            and row["stock_cover_days"] <= row["avg_lead_time"]
            and row["avg_daily_demand"] > 0
        ):
            return ("LEAD_TIME_RISK", "MEDIUM")
        return ("NONE", "NONE")

    alert_meta = df.apply(_classify_alert, axis=1)
    df["alert_type"] = [m[0] for m in alert_meta]
    df["alert_severity"] = [m[1] for m in alert_meta]

    # Recommended replenishment quantity to bring stock back to ROP + 14 days demand
    target_stock = df["reorder_point"] + (df["avg_daily_demand"] * 14.0)
    raw_shortfall = (target_stock - df["current_stock"]).clip(lower=0.0)
    df["recommended_order_qty"] = np.where(
        df["at_risk_of_stockout"],
        np.maximum(df["order_quantity"], np.ceil(raw_shortfall)).astype(int),
        0,
    )
    df["estimated_replenishment_cost"] = (
        df["recommended_order_qty"] * df["unit_price"]
    ).round(2)

    # Build alerts table for items needing attention
    alerts_df = df[df["alert_type"] != "NONE"].copy()
    alerts_df = alerts_df.sort_values(
        by=["alert_severity", "current_stock", "avg_daily_demand"],
        key=lambda s: (
            s.map({"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2}).fillna(3)
            if s.name == "alert_severity"
            else s
        ),
        ascending=[True, True, False],
    ).reset_index(drop=True)

    alerts_df.insert(
        0,
        "alert_id",
        [f"ALT-{i+1:04d}" for i in range(len(alerts_df))],
    )
    alerts_df["alert_status"] = "ACTIVE"
    alerts_df["generated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    alert_cols = [
        "alert_id",
        "product_id",
        "product_name",
        "category",
        "supplier_id",
        "warehouse_location",
        "current_stock",
        "reorder_point",
        "safety_stock",
        "stock_cover_days",
        "stock_status",
        "alert_type",
        "alert_severity",
        "recommended_order_qty",
        "estimated_replenishment_cost",
        "alert_status",
        "generated_at",
    ]
    alerts_df = alerts_df[[c for c in alert_cols if c in alerts_df.columns]]

    if alerts_output_path is not None:
        alerts_output_path.parent.mkdir(parents=True, exist_ok=True)
        alerts_df.to_csv(alerts_output_path, index=False)

    return df, alerts_df


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    rop_df = pd.read_csv(root / "data" / "processed" / "reorder_points.csv")
    status_df, alerts = detect_stockouts(
        rop_df,
        alerts_output_path=root / "data" / "processed" / "stock_alerts.csv",
    )
    status_df.to_csv(root / "data" / "processed" / "inventory_status.csv", index=False)
    print(f"Status breakdown:\n{status_df['stock_status'].value_counts()}")
    print(f"Generated {len(alerts)} active alerts.")

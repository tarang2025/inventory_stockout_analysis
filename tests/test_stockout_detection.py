"""
Pytest Suite for Data Cleaning, Stock-Out Detection, Alert Generation, and KPIs.

Covers required edge cases:
- Zero sales items
- Negative stock records
- Zero stock items
- Missing lead time
- Lead-time variations
- Exact and key-level duplicate records
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.data_cleaning import clean_inventory_data
from src.reorder_calculation import calculate_reorder_points
from src.stockout_detection import detect_stockouts
from src.inventory_metrics import compute_inventory_kpis
from tests.test_reorder_point import build_manual_10_product_dataset


def test_stockout_detection_statuses_and_colors() -> None:
    """Check Out of Stock (Red), Low Stock (Orange), and Healthy Stock (Green)."""
    raw_df = build_manual_10_product_dataset()
    cleaned_df, _ = clean_inventory_data(raw_df)
    rop_df = calculate_reorder_points(cleaned_df)
    status_df, alerts_df = detect_stockouts(rop_df)

    status_map = dict(zip(status_df["product_id"], status_df["stock_status"]))
    color_map = dict(zip(status_df["product_id"], status_df["status_color"]))

    # Zero stock & negative stock -> Out of Stock (Red)
    assert status_map["MAN-03"] == "Out of Stock"
    assert color_map["MAN-03"] == "Red"
    assert status_map["MAN-04"] == "Out of Stock"
    assert color_map["MAN-04"] == "Red"

    # Below or at ROP -> Low Stock (Orange)
    assert status_map["MAN-01"] == "Low Stock"
    assert color_map["MAN-01"] == "Orange"
    assert status_map["MAN-06"] == "Low Stock"
    assert status_map["MAN-07"] == "Low Stock"
    assert status_map["MAN-09"] == "Low Stock"

    # Above ROP -> Healthy Stock (Green)
    assert status_map["MAN-02"] == "Healthy Stock"
    assert color_map["MAN-02"] == "Green"
    assert status_map["MAN-05"] == "Healthy Stock"
    assert status_map["MAN-08"] == "Healthy Stock"
    assert status_map["MAN-10"] == "Healthy Stock"

    # Alerts generated for exactly the 6 at-risk/out-of-stock SKUs, no duplicates
    assert len(alerts_df) == 6
    assert alerts_df["product_id"].is_unique
    assert (alerts_df["alert_status"] == "ACTIVE").all()


def test_negative_stock_flagged_not_silently_deleted() -> None:
    """Ensure negative stock is flagged, preserved in raw_current_stock, and clamped to 0."""
    raw_df = build_manual_10_product_dataset()
    cleaned_df, report = clean_inventory_data(raw_df)

    assert report.negative_stock_count == 1
    neg_rows = cleaned_df[cleaned_df["is_negative_stock"]]
    assert len(neg_rows) == 1
    assert neg_rows.iloc[0]["product_id"] == "MAN-04"
    assert neg_rows.iloc[0]["raw_current_stock"] == -7.0
    assert neg_rows.iloc[0]["current_stock"] == 0.0
    assert "NEGATIVE_STOCK" in report.anomaly_records["anomaly_type"].values


def test_missing_lead_time_imputation_fallback() -> None:
    """Verify missing lead time falls back cleanly: product -> supplier -> global median."""
    df = pd.DataFrame(
        [
            {
                "product_id": "P1", "product_name": "Item 1", "category": "CatA",
                "supplier_id": "SUP-A", "current_stock": 50, "reorder_level": 10,
                "daily_sales": 5, "lead_time_days": np.nan, "unit_price": 20,
                "order_quantity": 25, "last_restock_date": "2026-11-01",
                "record_date": "2026-11-01", "warehouse_location": "WH-1",
            },
            {
                "product_id": "P2", "product_name": "Item 2", "category": "CatA",
                "supplier_id": "SUP-A", "current_stock": 50, "reorder_level": 10,
                "daily_sales": 5, "lead_time_days": 9.0, "unit_price": 20,
                "order_quantity": 25, "last_restock_date": "2026-11-01",
                "record_date": "2026-11-01", "warehouse_location": "WH-1",
            },
        ]
    )
    cleaned, report = clean_inventory_data(df)
    assert report.imputation_summary["lead_time_days"] == 1
    p1_lt = cleaned.loc[cleaned["product_id"] == "P1", "lead_time_days"].iloc[0]
    assert p1_lt == 9.0


def test_key_duplicate_resolution_keeps_latest_and_logs() -> None:
    """Conflicting records on same (product_id, warehouse_location, record_date) are resolved and logged."""
    df = pd.DataFrame(
        [
            {
                "product_id": "D1", "product_name": "Dup Item", "category": "Cat",
                "supplier_id": "SUP-1", "current_stock": 20, "reorder_level": 10,
                "daily_sales": 4, "lead_time_days": 3, "unit_price": 10,
                "order_quantity": 10, "last_restock_date": "2026-11-01",
                "record_date": "2026-11-05", "warehouse_location": "WH-1",
            },
            {
                "product_id": "D1", "product_name": "Dup Item", "category": "Cat",
                "supplier_id": "SUP-1", "current_stock": 25, "reorder_level": 10,
                "daily_sales": 6, "lead_time_days": 3, "unit_price": 10,
                "order_quantity": 10, "last_restock_date": "2026-11-01",
                "record_date": "2026-11-05", "warehouse_location": "WH-1",
            },
        ]
    )
    cleaned, report = clean_inventory_data(df)
    assert report.key_duplicates_resolved == 1
    assert len(cleaned) == 1
    assert cleaned.iloc[0]["current_stock"] == 25.0
    assert "KEY_CONFLICT_DUPLICATE" in report.anomaly_records["anomaly_type"].values


def test_kpis_calculation() -> None:
    """Verify aggregate KPIs on the 10-product benchmark dataset."""
    raw_df = build_manual_10_product_dataset()
    cleaned_df, _ = clean_inventory_data(raw_df)
    rop_df = calculate_reorder_points(cleaned_df)
    status_df, _ = detect_stockouts(rop_df)
    kpis = compute_inventory_kpis(status_df, cleaned_df)

    assert kpis["total_products"] == 10
    assert kpis["out_of_stock_products"] == 2  # MAN-03, MAN-04
    assert kpis["low_stock_products"] == 4     # MAN-01, MAN-06, MAN-07, MAN-09
    assert kpis["healthy_stock_products"] == 4 # MAN-02, MAN-05, MAN-08, MAN-10
    assert kpis["zero_demand_count"] == 1      # MAN-05
    assert kpis["total_inventory_value"] > 0

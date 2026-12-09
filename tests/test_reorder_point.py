"""
Pytest Suite & 10-Product Manual Validation for Reorder Point Calculations.

Every one of the 10 benchmark products (MAN-01 through MAN-10) has been
hand-calculated in `docs/manual_validation_report.md` and verified against the
Python pipeline (`clean_inventory_data` -> `calculate_reorder_points`).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.data_cleaning import clean_inventory_data
from src.reorder_calculation import calculate_reorder_points


def build_manual_10_product_dataset() -> pd.DataFrame:
    """Construct the 10-product manually verified benchmark dataset."""
    specs = [
        # (pid, name, cat, sup, price, sales_list, lt_list, final_stock)
        ("MAN-01", "Manual Test Item 01 (Fast Steady)", "IT Hardware", "SUP-001", 50.0, [20.0, 24.0, 22.0, 30.0], [4.0, 5.0, 4.0, 7.0], 180.0),
        ("MAN-02", "Manual Test Item 02 (High Variance)", "Networking", "SUP-002", 80.0, [10.0, 12.0, 18.0, 20.0], [3.0, 4.0, 3.0, 6.0], 240.0),
        ("MAN-03", "Manual Test Item 03 (Zero Stock)", "Safety Gear", "SUP-003", 25.0, [8.0, 10.0, 12.0, 10.0], [5.0, 5.0, 6.0, 8.0], 0.0),
        ("MAN-04", "Manual Test Item 04 (Negative Stock)", "MRO Parts", "SUP-001", 40.0, [6.0, 8.0, 10.0, 8.0], [2.0, 3.0, 3.0, 4.0], -7.0),
        ("MAN-05", "Manual Test Item 05 (Zero Sales)", "Storage", "SUP-005", 100.0, [0.0, 0.0, 0.0, 0.0], [5.0, 6.0, 5.0, 8.0], 50.0),
        ("MAN-06", "Manual Test Item 06 (Missing LT)", "Packaging", "SUP-006", 15.0, [12.0, 16.0, 14.0, 18.0], [4.0, 6.0, np.nan, 6.0], 75.0),
        ("MAN-07", "Manual Test Item 07 (Decimal LT)", "Electrical", "SUP-004", 60.0, [5.5, 6.5, 7.0, 9.0], [3.0, 4.0, 5.0, 5.0], 35.0),
        ("MAN-08", "Manual Test Item 08 (Slow Long LT)", "MRO Parts", "SUP-005", 120.0, [1.5, 2.0, 2.5, 4.0], [10.0, 12.0, 14.0, 16.0], 100.0),
        ("MAN-09", "Manual Test Item 09 (ROP Boundary)", "Office Supplies", "SUP-003", 20.0, [10.0, 14.0, 12.0, 16.0], [4.0, 4.0, 4.0, 4.0], 64.0),
        ("MAN-10", "Manual Test Item 10 (With Duplicate)", "IT Hardware", "SUP-002", 75.0, [20.0, 30.0, 40.0, 30.0], [2.0, 3.0, 5.0, 2.0], 250.0),
    ]

    dates = ["2026-11-01", "2026-11-10", "2026-11-20", "2026-11-30"]
    rows = []
    for pid, name, cat, sup, price, sales_l, lt_l, final_stock in specs:
        for i in range(4):
            rows.append(
                {
                    "product_id": pid,
                    "product_name": name,
                    "category": cat,
                    "supplier_id": sup,
                    "current_stock": final_stock if i == 3 else 300.0,
                    "reorder_level": 50.0,
                    "daily_sales": sales_l[i],
                    "lead_time_days": lt_l[i],
                    "unit_price": price,
                    "order_quantity": 50.0,
                    "last_restock_date": "2026-10-28",
                    "record_date": dates[i],
                    "warehouse_location": "WH-NORTH-DEL",
                }
            )
        # Deliberate exact duplicate for MAN-10 on index 2 (2026-11-20)
        if pid == "MAN-10":
            rows.append(rows[-2].copy())

    return pd.DataFrame(rows)


EXPECTED_MANUAL_RESULTS = {
    "MAN-01": {"avg_d": 24.0, "max_d": 30.0, "avg_lt": 5.0, "max_lt": 7.0, "ss": 90.0, "rop": 210.0, "cover": 7.5},
    "MAN-02": {"avg_d": 15.0, "max_d": 20.0, "avg_lt": 4.0, "max_lt": 6.0, "ss": 60.0, "rop": 120.0, "cover": 16.0},
    "MAN-03": {"avg_d": 10.0, "max_d": 12.0, "avg_lt": 6.0, "max_lt": 8.0, "ss": 36.0, "rop": 96.0, "cover": 0.0},
    "MAN-04": {"avg_d": 8.0, "max_d": 10.0, "avg_lt": 3.0, "max_lt": 4.0, "ss": 16.0, "rop": 40.0, "cover": 0.0},
    "MAN-05": {"avg_d": 0.0, "max_d": 0.0, "avg_lt": 6.0, "max_lt": 8.0, "ss": 0.0, "rop": 0.0, "cover": np.nan},
    "MAN-06": {"avg_d": 15.0, "max_d": 18.0, "avg_lt": 5.5, "max_lt": 6.0, "ss": 25.5, "rop": 108.0, "cover": 5.0},
    "MAN-07": {"avg_d": 7.0, "max_d": 9.0, "avg_lt": 4.25, "max_lt": 5.0, "ss": 15.25, "rop": 45.0, "cover": 5.0},
    "MAN-08": {"avg_d": 2.5, "max_d": 4.0, "avg_lt": 13.0, "max_lt": 16.0, "ss": 31.5, "rop": 64.0, "cover": 40.0},
    "MAN-09": {"avg_d": 13.0, "max_d": 16.0, "avg_lt": 4.0, "max_lt": 4.0, "ss": 12.0, "rop": 64.0, "cover": 4.92},
    "MAN-10": {"avg_d": 30.0, "max_d": 40.0, "avg_lt": 3.0, "max_lt": 5.0, "ss": 110.0, "rop": 200.0, "cover": 8.33},
}


@pytest.mark.parametrize("pid", list(EXPECTED_MANUAL_RESULTS.keys()))
def test_manual_10_products_exact_match(pid: str) -> None:
    """Validate Python ROP, Safety Stock, and Cover Days match manual calculations."""
    raw_df = build_manual_10_product_dataset()
    cleaned_df, report = clean_inventory_data(raw_df)
    rop_df = calculate_reorder_points(cleaned_df)

    assert report.exact_duplicates_removed == 1
    assert report.negative_stock_count == 1
    assert report.imputation_summary["lead_time_days"] == 1

    row = rop_df.loc[rop_df["product_id"] == pid].iloc[0]
    exp = EXPECTED_MANUAL_RESULTS[pid]

    assert row["avg_daily_demand"] == pytest.approx(exp["avg_d"], abs=1e-2)
    assert row["max_daily_demand"] == pytest.approx(exp["max_d"], abs=1e-2)
    assert row["avg_lead_time"] == pytest.approx(exp["avg_lt"], abs=1e-2)
    assert row["max_lead_time"] == pytest.approx(exp["max_lt"], abs=1e-2)
    assert row["safety_stock"] == pytest.approx(exp["ss"], abs=1e-2)
    assert row["reorder_point"] == pytest.approx(exp["rop"], abs=1e-2)

    if np.isnan(exp["cover"]):
        assert pd.isna(row["stock_cover_days"])
    else:
        assert row["stock_cover_days"] == pytest.approx(exp["cover"], abs=1e-2)


def test_lead_time_variation_increases_safety_stock() -> None:
    """Verify higher lead-time variability increases safety stock and ROP."""
    df_base = pd.DataFrame(
        [
            {
                "product_id": "VAR-1", "product_name": "Stable LT", "category": "IT",
                "supplier_id": "SUP-1", "current_stock": 100, "reorder_level": 20,
                "daily_sales": 10, "lead_time_days": lt, "unit_price": 10,
                "order_quantity": 20, "last_restock_date": "2026-11-01",
                "record_date": f"2026-11-0{i+1}", "warehouse_location": "WH-1",
            }
            for i, lt in enumerate([4, 4, 4, 4])
        ]
        + [
            {
                "product_id": "VAR-2", "product_name": "Volatile LT", "category": "IT",
                "supplier_id": "SUP-2", "current_stock": 100, "reorder_level": 20,
                "daily_sales": 10, "lead_time_days": lt, "unit_price": 10,
                "order_quantity": 20, "last_restock_date": "2026-11-01",
                "record_date": f"2026-11-0{i+1}", "warehouse_location": "WH-1",
            }
            for i, lt in enumerate([2, 2, 4, 8])
        ]
    )
    cleaned, _ = clean_inventory_data(df_base)
    rop = calculate_reorder_points(cleaned)
    ss_stable = rop.loc[rop["product_id"] == "VAR-1", "safety_stock"].iloc[0]
    ss_volatile = rop.loc[rop["product_id"] == "VAR-2", "safety_stock"].iloc[0]
    assert ss_stable == 0.0
    assert ss_volatile == 40.0
    assert ss_volatile > ss_stable

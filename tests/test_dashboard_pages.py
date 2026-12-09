"""
Automated Verification of All 7 Streamlit Dashboard Pages & Local SQLite Views.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest


PROJECT_ROOT = Path(__file__).resolve().parent.parent
APP_PATH = PROJECT_ROOT / "dashboard" / "app.py"

PAGES = [
    "Executive Overview",
    "Inventory Monitoring",
    "Stock-Out Analysis",
    "Reorder Point Analysis",
    "Sales and Demand Trends",
    "Supplier Performance",
    "Data Quality Report",
]


@pytest.mark.parametrize("page_name", PAGES)
def test_streamlit_page_renders_without_errors(page_name: str) -> None:
    """Verify each of the 7 dashboard pages loads and renders cleanly."""
    at = AppTest.from_file(str(APP_PATH), default_timeout=30)
    at.query_params["page"] = page_name
    at.run()
    assert not at.exception, f"Page '{page_name}' raised exception: {at.exception}"
    assert len(at.title) >= 1
    assert any(page_name.split()[0] in sub.value for sub in at.subheader)


def test_sqlite_views_and_queries() -> None:
    """Verify the local SQLite database views return expected KPI & supplier rows."""
    db_path = PROJECT_ROOT / "data" / "processed" / "inventory_local.db"
    assert db_path.exists(), "Local SQLite database was not generated."

    conn = sqlite3.connect(db_path)
    try:
        kpi_row = conn.execute("SELECT * FROM VW_EXECUTIVE_INVENTORY_KPI").fetchone()
        assert kpi_row is not None
        assert kpi_row[0] == 60  # TOTAL_PRODUCTS
        assert kpi_row[1] > 0    # TOTAL_INVENTORY_VALUE
        assert kpi_row[2] == 10  # OUT_OF_STOCK_PRODUCTS

        sup_rows = conn.execute("SELECT * FROM VW_SUPPLIER_PERFORMANCE").fetchall()
        assert len(sup_rows) == 6
    finally:
        conn.close()

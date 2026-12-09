"""
Local SQLite Development & SQL Verification Runner.

Provides an executable local relational database mirror of the Oracle schema
(SUPPLIERS, PRODUCTS, INVENTORY, SALES, PURCHASE_ORDERS, STOCK_ALERTS) when an
Oracle Database instance is unavailable, and generates Oracle-compatible
`02_insert_data.sql` scripts from the cleaned dataset.
"""

from __future__ import annotations

from pathlib import Path
import sqlite3
import pandas as pd


SUPPLIER_META = {
    "SUP-001": ("Apex Industrial Supply", "orders@apexindustrial.com", "+91-11-41002200", "North India", 3, 96.5),
    "SUP-002": ("GlobalTech Components", "supply@globaltech.io", "+91-80-42008811", "South India", 5, 94.0),
    "SUP-003": ("SwiftLogistics Distributors", "dispatch@swiftlog.in", "+91-22-48009933", "West India", 2, 98.2),
    "SUP-004": ("PrimeSource Manufacturing", "sales@primesource.co", "+91-44-45007744", "South India", 8, 90.5),
    "SUP-005": ("Continental Freight & Goods", "ops@contifreight.com", "+91-33-46005522", "East India", 12, 85.0),
    "SUP-006": ("Vertex Packaging & Hardware", "desk@vertexpack.in", "+91-40-49001166", "Central India", 4, 95.8),
}


def generate_oracle_insert_sql(
    df_cleaned: pd.DataFrame,
    status_df: pd.DataFrame,
    output_sql_path: Path,
) -> None:
    """
    Generate Oracle SQL `02_insert_data.sql` containing normalized INSERT and
    UPDATE statements for SUPPLIERS, PRODUCTS, INVENTORY, SALES, and PURCHASE_ORDERS.
    """
    lines: list[str] = [
        "-- =============================================================================",
        "-- File: 02_insert_data.sql",
        "-- Project: Inventory and Stock-Out Analysis System",
        "-- Description: Normalized Oracle SQL data loading & sample UPDATE script",
        "--              Generated from cleaned inventory & sales dataset.",
        "-- =============================================================================",
        "",
        "SET DEFINE OFF;",
        "",
        "-- -----------------------------------------------------------------------------",
        "-- 1. Insert SUPPLIERS",
        "-- -----------------------------------------------------------------------------",
    ]

    for sid, (sname, email, phone, region, def_lt, rel) in SUPPLIER_META.items():
        safe_name = sname.replace("'", "''")
        lines.append(
            f"INSERT INTO SUPPLIERS (SUPPLIER_ID, SUPPLIER_NAME, CONTACT_EMAIL, CONTACT_PHONE, "
            f"REGION, DEFAULT_LEAD_DAYS, RELIABILITY_SCORE) VALUES "
            f"('{sid}', '{safe_name}', '{email}', '{phone}', '{region}', {def_lt}, {rel});"
        )

    lines.extend([
        "",
        "-- -----------------------------------------------------------------------------",
        "-- 2. Insert PRODUCTS",
        "-- -----------------------------------------------------------------------------",
    ])

    for _, r in status_df.sort_values("product_id").iterrows():
        pname = str(r["product_name"]).replace("'", "''")
        cat = str(r["category"]).replace("'", "''")
        lines.append(
            f"INSERT INTO PRODUCTS (PRODUCT_ID, PRODUCT_NAME, CATEGORY, SUPPLIER_ID, UNIT_PRICE, "
            f"STANDARD_ORDER_QTY, LEGACY_REORDER_LVL, IS_ACTIVE) VALUES "
            f"('{r['product_id']}', '{pname}', '{cat}', '{r['supplier_id']}', "
            f"{float(r['unit_price']):.2f}, {int(max(1, round(float(r['order_quantity']))))}, "
            f"{float(r['reorder_level']):.2f}, 'Y');"
        )

    lines.extend([
        "",
        "-- -----------------------------------------------------------------------------",
        "-- 3. Insert INVENTORY (Current Snapshot per Product)",
        "-- -----------------------------------------------------------------------------",
    ])

    for _, r in status_df.sort_values("product_id").iterrows():
        lines.append(
            f"INSERT INTO INVENTORY (PRODUCT_ID, WAREHOUSE_LOCATION, CURRENT_STOCK, "
            f"SAFETY_STOCK, REORDER_POINT, LAST_RESTOCK_DATE) VALUES "
            f"('{r['product_id']}', '{r['warehouse_location']}', {float(r['current_stock']):.2f}, "
            f"{float(r['safety_stock']):.2f}, {float(r['reorder_point']):.2f}, "
            f"TO_DATE('{r['last_restock_date']}', 'YYYY-MM-DD'));"
        )

    lines.extend([
        "",
        "-- -----------------------------------------------------------------------------",
        "-- 4. Insert SALES (Historical Demand Observations)",
        "-- -----------------------------------------------------------------------------",
    ])

    seen_sales_keys: set[tuple[str, str, str]] = set()
    for _, r in df_cleaned.iterrows():
        sale_dt = str(r["record_date"] if "record_date" in df_cleaned.columns else r["last_restock_date"])
        key = (str(r["product_id"]), str(r["warehouse_location"]), sale_dt)
        if key in seen_sales_keys:
            continue
        seen_sales_keys.add(key)
        lines.append(
            f"INSERT INTO SALES (PRODUCT_ID, WAREHOUSE_LOCATION, SALE_DATE, DAILY_SALES_QTY, UNIT_PRICE_AT_SALE) "
            f"VALUES ('{r['product_id']}', '{r['warehouse_location']}', TO_DATE('{sale_dt}', 'YYYY-MM-DD'), "
            f"{float(r['daily_sales']):.2f}, {float(r['unit_price']):.2f});"
        )

    lines.extend([
        "",
        "-- -----------------------------------------------------------------------------",
        "-- 5. Insert PURCHASE_ORDERS (Supplier Lead-Time History)",
        "-- -----------------------------------------------------------------------------",
    ])

    po_seq = 1
    for _, r in df_cleaned.iterrows():
        restock_dt = pd.to_datetime(r["last_restock_date"])
        lt = int(max(1, round(float(r["lead_time_days"]))))
        order_dt = (restock_dt - pd.Timedelta(days=lt)).strftime("%Y-%m-%d")
        sup_def_lt = SUPPLIER_META.get(str(r["supplier_id"]), ("", "", "", "", 5, 95))[4]
        expected_dt = (restock_dt - pd.Timedelta(days=lt) + pd.Timedelta(days=sup_def_lt)).strftime("%Y-%m-%d")
        lines.append(
            f"INSERT INTO PURCHASE_ORDERS (PO_ID, PRODUCT_ID, SUPPLIER_ID, WAREHOUSE_LOCATION, "
            f"ORDER_QUANTITY, ORDER_DATE, EXPECTED_DATE, RECEIVED_DATE, ACTUAL_LEAD_DAYS, PO_STATUS) VALUES "
            f"('PO-{po_seq:05d}', '{r['product_id']}', '{r['supplier_id']}', '{r['warehouse_location']}', "
            f"{int(max(1, round(float(r['order_quantity']))))}, TO_DATE('{order_dt}', 'YYYY-MM-DD'), "
            f"TO_DATE('{expected_dt}', 'YYYY-MM-DD'), TO_DATE('{r['last_restock_date']}', 'YYYY-MM-DD'), "
            f"{lt}, 'RECEIVED');"
        )
        po_seq += 1

    lines.extend([
        "",
        "-- -----------------------------------------------------------------------------",
        "-- 6. Sample UPDATE Operations (Inventory Adjustment & Alert Acknowledgment)",
        "-- -----------------------------------------------------------------------------",
        "-- Example: Record emergency stock replenishment for PRD-1002",
        "-- UPDATE INVENTORY SET CURRENT_STOCK = CURRENT_STOCK + 200, LAST_RESTOCK_DATE = SYSDATE WHERE PRODUCT_ID = 'PRD-1002';",
        "-- Example: Update supplier reliability score after quarterly review",
        "-- UPDATE SUPPLIERS SET RELIABILITY_SCORE = 97.50 WHERE SUPPLIER_ID = 'SUP-001';",
        "",
        "COMMIT;",
        "",
    ])

    output_sql_path.parent.mkdir(parents=True, exist_ok=True)
    output_sql_path.write_text("\n".join(lines), encoding="utf-8")


def build_and_verify_sqlite_db(
    df_cleaned: pd.DataFrame,
    status_df: pd.DataFrame,
    alerts_df: pd.DataFrame,
    db_path: Path,
) -> dict[str, int]:
    """
    Create local SQLite database mirroring the 6 Oracle tables + analytical views,
    populate with cleaned data, and run verification queries.
    """
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        cur.executescript(
            """
            PRAGMA foreign_keys = ON;

            CREATE TABLE SUPPLIERS (
                SUPPLIER_ID TEXT PRIMARY KEY,
                SUPPLIER_NAME TEXT NOT NULL,
                CONTACT_EMAIL TEXT,
                CONTACT_PHONE TEXT,
                REGION TEXT,
                DEFAULT_LEAD_DAYS INTEGER NOT NULL CHECK (DEFAULT_LEAD_DAYS >= 1),
                RELIABILITY_SCORE REAL NOT NULL
            );

            CREATE TABLE PRODUCTS (
                PRODUCT_ID TEXT PRIMARY KEY,
                PRODUCT_NAME TEXT NOT NULL,
                CATEGORY TEXT NOT NULL,
                SUPPLIER_ID TEXT NOT NULL REFERENCES SUPPLIERS(SUPPLIER_ID),
                UNIT_PRICE REAL NOT NULL CHECK (UNIT_PRICE > 0),
                STANDARD_ORDER_QTY INTEGER NOT NULL,
                LEGACY_REORDER_LVL REAL NOT NULL
            );

            CREATE TABLE INVENTORY (
                INVENTORY_ID INTEGER PRIMARY KEY AUTOINCREMENT,
                PRODUCT_ID TEXT NOT NULL REFERENCES PRODUCTS(PRODUCT_ID),
                WAREHOUSE_LOCATION TEXT NOT NULL,
                CURRENT_STOCK REAL NOT NULL CHECK (CURRENT_STOCK >= 0),
                SAFETY_STOCK REAL NOT NULL,
                REORDER_POINT REAL NOT NULL,
                LAST_RESTOCK_DATE TEXT NOT NULL,
                UNIQUE(PRODUCT_ID, WAREHOUSE_LOCATION)
            );

            CREATE TABLE SALES (
                SALE_ID INTEGER PRIMARY KEY AUTOINCREMENT,
                PRODUCT_ID TEXT NOT NULL REFERENCES PRODUCTS(PRODUCT_ID),
                WAREHOUSE_LOCATION TEXT NOT NULL,
                SALE_DATE TEXT NOT NULL,
                DAILY_SALES_QTY REAL NOT NULL CHECK (DAILY_SALES_QTY >= 0),
                UNIT_PRICE_AT_SALE REAL NOT NULL
            );

            CREATE TABLE PURCHASE_ORDERS (
                PO_ID TEXT PRIMARY KEY,
                PRODUCT_ID TEXT NOT NULL REFERENCES PRODUCTS(PRODUCT_ID),
                SUPPLIER_ID TEXT NOT NULL REFERENCES SUPPLIERS(SUPPLIER_ID),
                WAREHOUSE_LOCATION TEXT NOT NULL,
                ORDER_QUANTITY INTEGER NOT NULL,
                ORDER_DATE TEXT NOT NULL,
                EXPECTED_DATE TEXT NOT NULL,
                RECEIVED_DATE TEXT,
                ACTUAL_LEAD_DAYS INTEGER,
                PO_STATUS TEXT NOT NULL
            );

            CREATE TABLE STOCK_ALERTS (
                ALERT_ID TEXT PRIMARY KEY,
                PRODUCT_ID TEXT NOT NULL REFERENCES PRODUCTS(PRODUCT_ID),
                WAREHOUSE_LOCATION TEXT NOT NULL,
                CURRENT_STOCK REAL NOT NULL,
                REORDER_POINT REAL NOT NULL,
                SHORTFALL_QTY REAL NOT NULL,
                ALERT_TYPE TEXT NOT NULL,
                ALERT_SEVERITY TEXT NOT NULL,
                ALERT_STATUS TEXT NOT NULL,
                GENERATED_AT TEXT NOT NULL
            );
            """
        )

        # Populate SUPPLIERS
        sup_rows = [
            (sid, sname, email, phone, region, def_lt, rel)
            for sid, (sname, email, phone, region, def_lt, rel) in SUPPLIER_META.items()
        ]
        cur.executemany(
            "INSERT INTO SUPPLIERS VALUES (?, ?, ?, ?, ?, ?, ?)", sup_rows
        )

        # Populate PRODUCTS & INVENTORY
        prod_rows = []
        inv_rows = []
        for _, r in status_df.iterrows():
            prod_rows.append(
                (
                    r["product_id"],
                    r["product_name"],
                    r["category"],
                    r["supplier_id"],
                    float(r["unit_price"]),
                    int(max(1, round(float(r["order_quantity"])))),
                    float(r["reorder_level"]),
                )
            )
            inv_rows.append(
                (
                    r["product_id"],
                    r["warehouse_location"],
                    float(r["current_stock"]),
                    float(r["safety_stock"]),
                    float(r["reorder_point"]),
                    str(r["last_restock_date"]),
                )
            )
        cur.executemany(
            "INSERT INTO PRODUCTS VALUES (?, ?, ?, ?, ?, ?, ?)", prod_rows
        )
        cur.executemany(
            "INSERT INTO INVENTORY (PRODUCT_ID, WAREHOUSE_LOCATION, CURRENT_STOCK, SAFETY_STOCK, REORDER_POINT, LAST_RESTOCK_DATE) VALUES (?, ?, ?, ?, ?, ?)",
            inv_rows,
        )

        # Populate SALES & PURCHASE_ORDERS
        sales_rows = []
        po_rows = []
        for i, (_, r) in enumerate(df_cleaned.iterrows(), start=1):
            sale_dt = str(r["record_date"] if "record_date" in df_cleaned.columns else r["last_restock_date"])
            sales_rows.append(
                (
                    r["product_id"],
                    r["warehouse_location"],
                    sale_dt,
                    float(r["daily_sales"]),
                    float(r["unit_price"]),
                )
            )
            restock_dt = pd.to_datetime(r["last_restock_date"])
            lt = int(max(1, round(float(r["lead_time_days"]))))
            order_dt = (restock_dt - pd.Timedelta(days=lt)).strftime("%Y-%m-%d")
            sup_def_lt = SUPPLIER_META.get(str(r["supplier_id"]), ("", "", "", "", 5, 95))[4]
            expected_dt = (restock_dt - pd.Timedelta(days=lt) + pd.Timedelta(days=sup_def_lt)).strftime("%Y-%m-%d")
            po_rows.append(
                (
                    f"PO-{i:05d}",
                    r["product_id"],
                    r["supplier_id"],
                    r["warehouse_location"],
                    int(max(1, round(float(r["order_quantity"])))),
                    order_dt,
                    expected_dt,
                    str(r["last_restock_date"]),
                    lt,
                    "RECEIVED",
                )
            )
        cur.executemany(
            "INSERT INTO SALES (PRODUCT_ID, WAREHOUSE_LOCATION, SALE_DATE, DAILY_SALES_QTY, UNIT_PRICE_AT_SALE) VALUES (?, ?, ?, ?, ?)",
            sales_rows,
        )
        cur.executemany(
            "INSERT INTO PURCHASE_ORDERS VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            po_rows,
        )

        # Populate STOCK_ALERTS
        if not alerts_df.empty:
            alert_rows = [
                (
                    r["alert_id"],
                    r["product_id"],
                    r["warehouse_location"],
                    float(r["current_stock"]),
                    float(r["reorder_point"]),
                    float(max(0.0, float(r["reorder_point"]) - float(r["current_stock"]))),
                    r["alert_type"],
                    r["alert_severity"],
                    r["alert_status"],
                    r["generated_at"],
                )
                for _, r in alerts_df.iterrows()
            ]
            cur.executemany(
                "INSERT INTO STOCK_ALERTS VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                alert_rows,
            )

        # Create SQLite analytical views
        cur.executescript(
            """
            CREATE VIEW VW_EXECUTIVE_INVENTORY_KPI AS
            SELECT
                COUNT(DISTINCT p.PRODUCT_ID) AS TOTAL_PRODUCTS,
                ROUND(SUM(i.CURRENT_STOCK * p.UNIT_PRICE), 2) AS TOTAL_INVENTORY_VALUE,
                SUM(CASE WHEN i.CURRENT_STOCK <= 0 THEN 1 ELSE 0 END) AS OUT_OF_STOCK_PRODUCTS,
                SUM(CASE WHEN i.CURRENT_STOCK > 0 AND i.CURRENT_STOCK <= i.REORDER_POINT THEN 1 ELSE 0 END) AS LOW_STOCK_PRODUCTS,
                SUM(CASE WHEN i.CURRENT_STOCK > i.REORDER_POINT THEN 1 ELSE 0 END) AS HEALTHY_STOCK_PRODUCTS
            FROM INVENTORY i
            JOIN PRODUCTS p ON i.PRODUCT_ID = p.PRODUCT_ID;

            CREATE VIEW VW_SUPPLIER_PERFORMANCE AS
            SELECT
                s.SUPPLIER_ID,
                s.SUPPLIER_NAME,
                s.DEFAULT_LEAD_DAYS,
                COUNT(po.PO_ID) AS TOTAL_POS,
                ROUND(AVG(po.ACTUAL_LEAD_DAYS), 2) AS AVG_LEAD_TIME_DAYS,
                MAX(po.ACTUAL_LEAD_DAYS) AS MAX_LEAD_TIME_DAYS,
                ROUND(100.0 * SUM(CASE WHEN po.ACTUAL_LEAD_DAYS <= s.DEFAULT_LEAD_DAYS THEN 1 ELSE 0 END) / COUNT(po.PO_ID), 2) AS ON_TIME_RATE_PCT
            FROM SUPPLIERS s
            JOIN PURCHASE_ORDERS po ON s.SUPPLIER_ID = po.SUPPLIER_ID
            GROUP BY s.SUPPLIER_ID, s.SUPPLIER_NAME, s.DEFAULT_LEAD_DAYS;
            """
        )
        conn.commit()

        counts = {}
        for tbl in ["SUPPLIERS", "PRODUCTS", "INVENTORY", "SALES", "PURCHASE_ORDERS", "STOCK_ALERTS"]:
            counts[tbl] = cur.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        return counts
    finally:
        conn.close()

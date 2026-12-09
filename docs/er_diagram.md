# Database Architecture, ER Diagram & Star Schema

## 1. Relational Entity-Relationship (ER) Diagram (Oracle 3NF Schema)

Defined in [`database/01_create_tables.sql`](../database/01_create_tables.sql).

```mermaid
erDiagram
    SUPPLIERS ||--o{ PRODUCTS : "supplies"
    SUPPLIERS ||--o{ PURCHASE_ORDERS : "fulfills"
    PRODUCTS ||--o{ INVENTORY : "stocked_in"
    PRODUCTS ||--o{ SALES : "records_demand"
    PRODUCTS ||--o{ PURCHASE_ORDERS : "ordered_via"
    PRODUCTS ||--o{ STOCK_ALERTS : "triggers"

    SUPPLIERS {
        varchar2 SUPPLIER_ID PK
        varchar2 SUPPLIER_NAME
        varchar2 CONTACT_EMAIL
        varchar2 CONTACT_PHONE
        varchar2 REGION
        number DEFAULT_LEAD_DAYS
        number RELIABILITY_SCORE
        timestamp CREATED_AT
    }

    PRODUCTS {
        varchar2 PRODUCT_ID PK
        varchar2 PRODUCT_NAME
        varchar2 CATEGORY
        varchar2 SUPPLIER_ID FK
        number UNIT_PRICE
        number STANDARD_ORDER_QTY
        number LEGACY_REORDER_LVL
        char IS_ACTIVE
        timestamp CREATED_AT
    }

    INVENTORY {
        number INVENTORY_ID PK
        varchar2 PRODUCT_ID FK
        varchar2 WAREHOUSE_LOCATION
        number CURRENT_STOCK
        number SAFETY_STOCK
        number REORDER_POINT
        date LAST_RESTOCK_DATE
        timestamp UPDATED_AT
    }

    SALES {
        number SALE_ID PK
        varchar2 PRODUCT_ID FK
        varchar2 WAREHOUSE_LOCATION
        date SALE_DATE
        number DAILY_SALES_QTY
        number UNIT_PRICE_AT_SALE
        timestamp CREATED_AT
    }

    PURCHASE_ORDERS {
        varchar2 PO_ID PK
        varchar2 PRODUCT_ID FK
        varchar2 SUPPLIER_ID FK
        varchar2 WAREHOUSE_LOCATION
        number ORDER_QUANTITY
        date ORDER_DATE
        date EXPECTED_DATE
        date RECEIVED_DATE
        number ACTUAL_LEAD_DAYS
        varchar2 PO_STATUS
    }

    STOCK_ALERTS {
        number ALERT_ID PK
        varchar2 PRODUCT_ID FK
        varchar2 WAREHOUSE_LOCATION
        number CURRENT_STOCK
        number REORDER_POINT
        number SHORTFALL_QTY
        varchar2 ALERT_TYPE
        varchar2 ALERT_SEVERITY
        varchar2 ALERT_STATUS
        varchar2 ALERT_MESSAGE
        timestamp CREATED_AT
        timestamp RESOLVED_AT
    }
```

---

## 2. Analytical Star Schema (Power BI Reporting Model)

Used by `powerbi/inventory_kpi_data.csv`, `powerbi/inventory_sales_timeseries.csv`, and `powerbi/stock_alerts_export.csv`:

```mermaid
flowchart LR
    DIM_PROD["Dim_Product (product_id, product_name, category, unit_price, velocity_tier)"]
    DIM_SUP["Dim_Supplier (supplier_id, supplier_name)"]
    DIM_WH["Dim_Warehouse (warehouse_location)"]
    DIM_DATE["Dim_Date (record_date, Year, Month, Week)"]

    FACT_INV["Fact_Inventory_Snapshot (current_stock, safety_stock, reorder_point, stock_cover_days, inventory_value, stock_status)"]
    FACT_SALES["Fact_Daily_Sales (daily_sales, lead_time_days, current_stock, record_date)"]
    FACT_ALERTS["Fact_Stock_Alerts (alert_id, alert_type, alert_severity, recommended_order_qty, estimated_replenishment_cost)"]

    DIM_PROD --> FACT_INV
    DIM_SUP --> FACT_INV
    DIM_WH --> FACT_INV

    DIM_PROD --> FACT_SALES
    DIM_SUP --> FACT_SALES
    DIM_WH --> FACT_SALES
    DIM_DATE --> FACT_SALES

    DIM_PROD --> FACT_ALERTS
    DIM_SUP --> FACT_ALERTS
    DIM_WH --> FACT_ALERTS
```

---

## 3. Oracle SQL & PL/SQL Implementation Summary

| Script | Purpose | Key Objects |
|---|---|---|
| `database/01_create_tables.sql` | 3NF DDL with PK, FK, UNIQUE, CHECK constraints & indexes | `SUPPLIERS`, `PRODUCTS`, `INVENTORY`, `SALES`, `PURCHASE_ORDERS`, `STOCK_ALERTS` |
| `database/02_insert_data.sql` | Normalized INSERT script generated from cleaned dataset + sample `UPDATE` statements | Loads 6 suppliers, 60 products, 60 inventory snapshots, 600 sales, 600 POs |
| `database/03_inventory_queries.sql` | Operational & analytical SQL queries | Executive summary, low-stock detection, product velocity, supplier lead-time, category value |
| `database/04_create_views.sql` | BI-ready reporting views | `VW_PRODUCT_ROP_STATUS`, `VW_EXECUTIVE_INVENTORY_KPI`, `VW_LOW_STOCK_ALERTS_SUMMARY`, `VW_SUPPLIER_PERFORMANCE` |
| `database/05_stock_alert_procedure.sql` | PL/SQL stored procedure `GENERATE_STOCK_ALERTS` | Evaluates ROP, updates `INVENTORY`, inserts deduplicated `ACTIVE` alerts, auto-resolves recovered SKUs, handles `e_invalid_warehouse`, `NO_DATA_FOUND`, `DUP_VAL_ON_INDEX`, and `OTHERS` |

> **Local Development Mirror:** Because Oracle Database is not running locally in this environment, `src/sqlite_runner.py` creates an equivalent SQLite database at `data/processed/inventory_local.db` and verifies all relational tables, foreign keys, and views (`VW_EXECUTIVE_INVENTORY_KPI`, `VW_SUPPLIER_PERFORMANCE`).

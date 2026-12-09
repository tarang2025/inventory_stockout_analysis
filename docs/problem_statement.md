# Problem Statement, Objectives & System Requirements

## 1. Problem Statement

Modern operations, IT hardware provisioning, and supply chain organizations manage hundreds of active SKUs across distributed regional warehouses and multi-tier suppliers. Without automated inventory monitoring and scientifically calibrated replenishment thresholds, organizations routinely suffer from two costly extremes:

1. **Stock-Outs & Service Disruptions:** Static or ad-hoc reorder thresholds fail to account for demand spikes and supplier lead-time variability, resulting in critical stock-outs, missed SLAs, emergency air-freight costs, and idle operations.
2. **Excess & Dead Stock Capital Lock-Up:** Over-buffering slow-moving or zero-demand SKUs ties up working capital, inflates warehouse carrying costs, and obscures fast-moving replenishment priorities.
3. **Dirty Operational Data:** Real-world ERP and warehouse exports frequently contain duplicate snapshots, negative stock discrepancies (unrecorded receipts/shrinkage), and missing lead-time or pricing attributes that distort KPIs if left uncleaned or silently deleted.

The **Inventory and Stock-Out Analysis System** solves these challenges end-to-end by combining automated data-quality auditing, statistical safety stock and reorder-point optimization, Oracle SQL/PL-SQL alerting, an interactive 7-page Streamlit control tower, and Power BI-ready analytics exports.

---

## 2. Business Objectives

- **Eliminate Unmonitored Stock-Outs:** Continuously classify SKUs into **Out of Stock (Red)**, **Low Stock (Orange)**, and **Healthy Stock (Green)** and trigger deduplicated replenishment alerts.
- **Optimize Reorder Points Scientifically:** Replace heuristic static reorder levels with variability-aware Safety Stock and Reorder Point formulas driven by historical demand and supplier lead-time extremes.
- **Enforce Data Governance:** Audit, log, and remediate missing values, negative inventory records, and duplicate entries without silent record deletion.
- **Improve Supplier Accountability:** Track actual vs. contracted supplier lead times, lead-time variance, and on-time delivery performance.
- **Deliver Decision-Ready BI:** Provide self-service filtering, CSV exports, interactive Plotly visualizations, and Power BI star-schema datasets for executive and operations teams.

---

## 3. Functional Requirements

| ID | Requirement | Module / Component |
|---|---|---|
| **FR-01** | Ingest >= 500 inventory and sales records with 12 core supply chain attributes | `src/generate_data.py`, `data/sample_inventory.csv` |
| **FR-02** | Validate schema, detect exact & key-conflict duplicates, flag negative stock, and impute missing values with full audit trail | `src/data_cleaning.py`, `reports/data_quality_report.md` |
| **FR-03** | Compute Average/Max Daily Demand, Average/Max Lead Time, Safety Stock, Reorder Point, and Stock Cover Days | `src/reorder_calculation.py` |
| **FR-04** | Detect Out-of-Stock, Below-Safety-Stock, Low-Stock, and Lead-Time-Risk SKUs and generate deduplicated active alerts | `src/stockout_detection.py` |
| **FR-05** | Compute executive KPIs (Inventory Value, Turnover Ratio, Cover Days, Fast/Slow/Zero-Demand velocity tiers) | `src/inventory_metrics.py` |
| **FR-06** | Provide 3NF Oracle SQL schema (6 tables), analytical queries, reporting views, and `GENERATE_STOCK_ALERTS` PL/SQL procedure (plus SQLite local mirror) | `database/*.sql`, `src/sqlite_runner.py` |
| **FR-07** | Provide a 7-page interactive Streamlit dashboard with global search/category/warehouse/supplier/date filters and CSV downloads | `dashboard/app.py` |
| **FR-08** | Export Power BI-compatible datasets and document complete DAX/visual build specifications | `powerbi/inventory_kpi_data.csv`, `powerbi/dashboard_design.md` |
| **FR-09** | Validate reorder-point math against 10 hand-calculated benchmark products and edge cases using Pytest | `tests/test_reorder_point.py`, `tests/test_stockout_detection.py` |

---

## 4. Non-Functional Requirements

- **Auditability & Transparency:** Zero silent deletions during data cleaning; every modified or deduplicated row is recorded in `data/processed/data_quality_audit.csv`.
- **Reproducibility:** Deterministic dataset generation (`seed=42`) and automated end-to-end execution via `python -m src.run_pipeline`.
- **Modularity & Maintainability:** Clean separation between ingestion/cleaning, mathematical modeling, database persistence, and presentation layers.
- **Portability:** Full Oracle 19c+/21c+ SQL & PL/SQL compatibility alongside an out-of-the-box SQLite local execution environment.
- **Accuracy:** All core replenishment calculations verified to <= 0.01 rounding tolerance against manual hand calculations.

---

## 5. Python Methodology Overview

1. **Data Cleaning (`src/data_cleaning.py`):** Loads raw CSV, validates required columns, coerces numeric types, logs & deduplicates exact duplicates, resolves key conflicts on `(product_id, warehouse_location, record_date)` keeping latest, preserves `raw_current_stock` while clamping negative stock to `0.0`, and hierarchically imputes missing `lead_time_days`, `daily_sales`, `unit_price`, `warehouse_location`, and `last_restock_date`.
2. **Reorder Optimization (`src/reorder_calculation.py`):** Aggregates historical daily demand (`mean`, `max`) and supplier lead time (`mean`, `max`) per `product_id`, merges the latest inventory snapshot, and computes Safety Stock, Reorder Point, and Stock Cover Days.
3. **Stock-Out & Alert Engine (`src/stockout_detection.py`):** Evaluates `current_stock` against `0`, `safety_stock`, and `reorder_point`, assigns Red/Orange/Green indicators, computes recommended PO quantities, and emits deduplicated `ACTIVE` alerts.
4. **KPI Aggregation (`src/inventory_metrics.py`):** Computes portfolio value, annualized turnover ratio, cover days, and quantile-based demand velocity tiers (`Fast-Moving`, `Medium-Moving`, `Slow-Moving`, `Zero-Demand`).

# Inventory and Stock-Out Analysis System

**Domain:** Operations, IT, and Supply Chain Management  
**Tech Stack:** Python 3.12 · Pandas · NumPy · Streamlit · Plotly · Oracle SQL & PL/SQL · SQLite · Power BI · Pytest · Jupyter

An industry-grade, end-to-end **Inventory and Stock-Out Analysis System** designed to monitor multi-warehouse inventory health, detect and prevent stock-outs, scientifically optimize Safety Stock and Reorder Points, audit dirty operational data without silent deletions, and deliver executive intelligence via **Streamlit**, **Oracle SQL/PL-SQL**, and **Power BI**.

---

## 1. Key Capabilities

- **Transparent Data Cleaning & Auditing (`src/data_cleaning.py`):** Detects exact duplicates, resolves key-level conflicts, flags & normalizes negative stock anomalies (preserving `raw_current_stock`), and hierarchically imputes missing lead times, sales, prices, and warehouses—logging every anomaly to `data/processed/data_quality_audit.csv` and `reports/data_quality_report.md`.
- **Scientific Reorder Point & Safety Stock Engine (`src/reorder_calculation.py`):**
  - $\text{Safety Stock} = (\text{Max Daily Demand} \times \text{Max Lead Time}) - (\text{Avg Daily Demand} \times \text{Avg Lead Time})$
  - $\text{Reorder Point} = (\text{Avg Daily Demand} \times \text{Avg Lead Time}) + \text{Safety Stock}$
  - $\text{Stock Cover Days} = \text{Current Stock} / \text{Avg Daily Demand}$
- **Automated Stock-Out Detection & Alerting (`src/stockout_detection.py`):** Classifies SKUs into **🔴 Out of Stock**, **🟠 Low Stock**, and **🟢 Healthy Stock**, flags lead-time risks, and computes optimal Purchase Order quantities & budgets.
- **Oracle SQL & PL/SQL Backend (`database/`):** 3NF relational schema (`SUPPLIERS`, `PRODUCTS`, `INVENTORY`, `SALES`, `PURCHASE_ORDERS`, `STOCK_ALERTS`), analytical queries, reporting views, and the `GENERATE_STOCK_ALERTS` PL/SQL stored procedure with duplicate-alert prevention and structured exception handling—plus a local SQLite mirror (`data/processed/inventory_local.db`) for out-of-the-box execution.
- **7-Page Enterprise Streamlit Dashboard (`dashboard/app.py`):** Interactive Plotly visuals, KPI cards, global search/category/warehouse/supplier/date-range filters, and CSV downloads.
- **Power BI Integration (`powerbi/`):** Ready-to-import star-schema CSV exports, DAX measures, slicers, and Category-to-Product drill-down build instructions (`powerbi/dashboard_design.md`).
- **100% Verified Accuracy (`tests/`):** 10 hand-calculated benchmark products (`MAN-01` through `MAN-10`) plus edge-case and dashboard-page tests verified via Pytest (**24/24 passing**).

---

## 2. Project Structure

```text
inventory-stockout-analysis/
├── data/
│   ├── raw/
│   │   └── raw_inventory_sales.csv
│   ├── processed/
│   │   ├── cleaned_inventory.csv
│   │   ├── data_quality_audit.csv
│   │   ├── reorder_points.csv
│   │   ├── inventory_status.csv
│   │   ├── stock_alerts.csv
│   │   ├── kpi_summary.json
│   │   └── inventory_local.db
│   └── sample_inventory.csv
├── notebooks/
│   └── inventory_analysis.ipynb
├── src/
│   ├── data_cleaning.py
│   ├── reorder_calculation.py
│   ├── stockout_detection.py
│   ├── inventory_metrics.py
│   ├── generate_data.py
│   ├── sqlite_runner.py
│   ├── run_pipeline.py
│   └── capture_screenshots.py
├── database/
│   ├── 01_create_tables.sql
│   ├── 02_insert_data.sql
│   ├── 03_inventory_queries.sql
│   ├── 04_create_views.sql
│   └── 05_stock_alert_procedure.sql
├── dashboard/
│   ├── app.py
│   └── components/
│       ├── charts.py
│       ├── filters.py
│       └── kpi_cards.py
├── powerbi/
│   ├── dashboard_design.md
│   ├── inventory_kpi_data.csv
│   ├── inventory_sales_timeseries.csv
│   └── stock_alerts_export.csv
├── reports/
│   ├── data_quality_report.md
│   ├── insights_summary.md
│   └── screenshots/
├── tests/
│   ├── test_reorder_point.py
│   ├── test_stockout_detection.py
│   └── test_dashboard_pages.py
├── docs/
│   ├── problem_statement.md
│   ├── kpi_definitions.md
│   ├── er_diagram.md
│   └── manual_validation_report.md
├── requirements.txt
├── README.md
└── .gitignore
```

---

## 3. Observed Results Snapshot

- **Dataset Volume:** `615` raw records $\rightarrow$ `600` cleaned observations across `60` products, `6` suppliers, and `5` warehouses (`10` exact duplicates + `5` key-conflict duplicates logged & resolved; `8` negative stock records flagged & clamped; `22` missing attributes imputed).
- **Total Inventory Value:** `$427,845.80`
- **Health Breakdown:** `10` 🔴 Out of Stock · `17` 🟠 Low Stock · `33` 🟢 Healthy Stock (`27` active alerts)
- **Average Stock Cover Days:** `15.85` days | **Annualized Inventory Turnover:** `20.11x`
- **Velocity Segmentation:** `17` Fast-Moving · `21` Medium-Moving · `17` Slow-Moving · `5` Zero-Demand (Dead Stock)

---

## 4. Installation & Execution Instructions

### Prerequisites
- Python 3.11+ (tested on Python 3.12.14)
- Optional: Oracle Database 19c+ / SQL*Plus / SQLcl (for Oracle script deployment) & Power BI Desktop (Windows)

### Setup & Run Pipeline
```bash
# 1. Create and activate virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the end-to-end analytics pipeline (data gen, cleaning, ROP, alerts, Power BI CSV, SQLite)
python -m src.run_pipeline
python -m src.generate_insights

# 4. Run all automated tests (10 manual cases + edge cases + all 7 Streamlit pages)
pytest -v

# 5. Launch the interactive Streamlit Dashboard
streamlit run dashboard/app.py
```

### Oracle Database Deployment (Optional / Production)
Execute the scripts in `database/` sequentially using SQL*Plus or Oracle SQL Developer:
1. `@database/01_create_tables.sql`
2. `@database/02_insert_data.sql`
3. `@database/04_create_views.sql`
4. `@database/05_stock_alert_procedure.sql`
5. Run `EXEC GENERATE_STOCK_ALERTS(NULL, :v_created, :v_resolved);` and explore `@database/03_inventory_queries.sql`.

> **Limitation Note:** Oracle Database and Power BI Desktop are not installed in the automated CLI execution environment. All Oracle SQL/PL-SQL scripts have been prepared to Oracle 19c+ standards and mirrored locally in `data/processed/inventory_local.db` (SQLite) where views and queries are tested via Pytest. Power BI Desktop receives ready-to-load CSVs and full build instructions in [`powerbi/dashboard_design.md`](powerbi/dashboard_design.md).

---

## 5. Dashboard Pages & Screenshots

The Streamlit dashboard (`dashboard/app.py`) includes 7 interactive pages:
1. **Executive Overview** (`reports/screenshots/01_executive_overview.png`)
2. **Inventory Monitoring** (`reports/screenshots/02_inventory_monitoring.png`)
3. **Stock-Out Analysis** (`reports/screenshots/03_stockout_analysis.png`)
4. **Reorder Point Analysis** (`reports/screenshots/04_reorder_point_analysis.png`)
5. **Sales and Demand Trends** (`reports/screenshots/05_sales_demand_trends.png`)
6. **Supplier Performance** (`reports/screenshots/06_supplier_performance.png`)
7. **Data Quality Report** (`reports/screenshots/07_data_quality_report.png`)

---

## 6. HCL Project Demo Video Recording Instructions

1. **Terminal Walkthrough (1 min):** Run `python -m src.run_pipeline` and `pytest -v` in split screen to demonstrate reproducible data processing and all 24 passing tests (highlighting the 10 manually verified benchmark SKUs).
2. **Database & Documentation Walkthrough (1 min):** Show `docs/er_diagram.md`, `database/01_create_tables.sql`, and `database/05_stock_alert_procedure.sql` (`GENERATE_STOCK_ALERTS`).
3. **Live Dashboard Demo (2-3 min):** Launch `streamlit run dashboard/app.py` and step through:
   - *Executive Overview*: Explain Red/Orange/Green KPIs and Category Inventory Value.
   - *Reorder Point Analysis*: Compare Legacy Reorder Level vs. Optimized ROP + Safety Stock.
   - *Stock-Out Analysis*: Filter by Warehouse/Category, inspect active alerts, and click **Download Active Alerts CSV**.
   - *Supplier Performance* & *Data Quality Report*: Highlight lead-time variability and zero silent deletions in the audit table.
4. **Insights & Power BI Wrap-Up (30 sec):** Present `reports/insights_summary.md` and `powerbi/dashboard_design.md`.

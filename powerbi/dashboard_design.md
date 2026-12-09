# Power BI Dashboard Design & Build Guide

> **Platform Note:** Power BI Desktop (`.pbix`) is a proprietary Windows GUI desktop format without a headless CLI compiler in this environment. Accordingly, no fabricated `.pbix` file has been created. Instead, this project provides **verified Power BI-ready CSV exports** and the exact **Star-Schema, DAX Measures, Visual Layout, Slicers, and Drill-Down Specifications** required to build the report in Power BI Desktop in under 15 minutes.

---

## 1. Power BI Data Sources (`powerbi/` Exports)

| File | Role in Semantic Model | Grain |
|---|---|---|
| `powerbi/inventory_kpi_data.csv` | Primary Fact & SKU Dimension (`Fact_Inventory_Status`) | 1 row per `product_id` (60 SKUs) |
| `powerbi/inventory_sales_timeseries.csv` | Historical Demand & Lead Time (`Fact_Sales_History`) | 600 cleaned daily/periodic observations |
| `powerbi/stock_alerts_export.csv` | Active Replenishment Queue (`Fact_Stock_Alerts`) | 27 active stock-out/low-stock alerts |

### Relationship Configuration (Model View)
- `Fact_Inventory_Status[product_id]` (`1`) $\rightarrow$ `Fact_Sales_History[product_id]` (`*`) (Cross-filter: Single)
- `Fact_Inventory_Status[product_id]` (`1`) $\rightarrow$ `Fact_Stock_Alerts[product_id]` (`*`) (Cross-filter: Single)
- Create a `Dim_Calendar` calculated table:
  ```dax
  Dim_Calendar = CALENDAR(MIN(Fact_Sales_History[record_date]), MAX(Fact_Sales_History[record_date]))
  ```
  Relate `Dim_Calendar[Date]` (`1`) $\rightarrow$ `Fact_Sales_History[record_date]` (`*`).

---

## 2. Core DAX Measures

```dax
Total Inventory Value =
SUMX(
    Fact_Inventory_Status,
    Fact_Inventory_Status[current_stock] * Fact_Inventory_Status[unit_price]
)

Total Products =
DISTINCTCOUNT(Fact_Inventory_Status[product_id])

Out of Stock Count =
CALCULATE(
    [Total Products],
    Fact_Inventory_Status[stock_status] = "Out of Stock"
)

Low Stock Count =
CALCULATE(
    [Total Products],
    Fact_Inventory_Status[stock_status] = "Low Stock"
)

Healthy Stock Count =
CALCULATE(
    [Total Products],
    Fact_Inventory_Status[stock_status] = "Healthy Stock"
)

Stock-Out Rate % =
DIVIDE([Out of Stock Count], [Total Products], 0)

Avg Stock Cover Days =
AVERAGE(Fact_Inventory_Status[stock_cover_days])

Annualized Demand Value =
SUMX(
    Fact_Inventory_Status,
    Fact_Inventory_Status[avg_daily_demand] * 365 * Fact_Inventory_Status[unit_price]
)

Inventory Turnover Ratio =
DIVIDE([Annualized Demand Value], [Total Inventory Value], 0)

Replenishment Budget Needed =
SUM(Fact_Inventory_Status[estimated_replenishment_cost])

Avg Supplier Lead Time =
AVERAGE(Fact_Sales_History[lead_time_days])
```

---

## 3. Report Pages & Visual Layout

### Page 1: Executive Inventory & Stock-Out Overview
- **Top Row (KPI Cards):** `Total Inventory Value`, `Total Products`, `Out of Stock Count` (Red conditional formatting), `Low Stock Count` (Orange), `Avg Stock Cover Days`, `Inventory Turnover Ratio`.
- **Left Visual (Donut Chart):** Legend = `stock_status` (`Out of Stock` = `#DC2626`, `Low Stock` = `#F97316`, `Healthy Stock` = `#16A34A`), Values = `[Total Products]`.
- **Center Visual (Stacked Column Chart with Drill-Down):**
  - Axis Hierarchy: `category` $\rightarrow$ `product_name` (Enables **Category-to-Product Drill-Down**).
  - Legend: `stock_status`.
  - Values: `[Total Inventory Value]`.
- **Bottom Visual (Line Chart - Stock-Out & Demand Trend):**
  - X-Axis: `Dim_Calendar[Date]`.
  - Y-Axis: `SUM(Fact_Sales_History[daily_sales])` and secondary axis `COUNTROWS` of zero-stock snapshots.

### Page 2: Reorder Point & Replenishment Control
- **Clustered Bar / Combo Chart:** X-Axis = `product_id`, Bars = `current_stock`, Line = `reorder_point` & `safety_stock`.
- **Action Table:** `product_id`, `product_name`, `warehouse_location`, `stock_status`, `current_stock`, `reorder_point`, `recommended_order_qty`, `estimated_replenishment_cost`. Apply conditional background icons (Red/Orange/Green) on `stock_status`.

### Page 3: Supplier Performance & Lead-Time Risk
- **Clustered Bar Chart:** `supplier_name` vs. `Avg Supplier Lead Time` & `MAX(lead_time_days)`.
- **Scatter Plot:** X = `Avg Supplier Lead Time`, Y = `Out of Stock Count + Low Stock Count`, Size = `[Total Inventory Value]`.

---

## 4. Global Slicers (Synced Across All Pages)
1. **Category** (`Fact_Inventory_Status[category]`) — Dropdown with Select All
2. **Warehouse Location** (`Fact_Inventory_Status[warehouse_location]`) — Tile / List slicer
3. **Supplier** (`Fact_Inventory_Status[supplier_name]`) — Searchable dropdown
4. **Observation Date** (`Dim_Calendar[Date]`) — Between date slider

---

## 5. Step-by-Step Instructions to Build in Power BI Desktop
1. Open **Power BI Desktop** $\rightarrow$ **Get Data** $\rightarrow$ **Text/CSV**.
2. Import `powerbi/inventory_kpi_data.csv`, `powerbi/inventory_sales_timeseries.csv`, and `powerbi/stock_alerts_export.csv`.
3. In **Power Query Editor**, verify `record_date` and `last_restock_date` are typed as `Date`, and `current_stock`, `reorder_point`, `unit_price`, and `daily_sales` are `Decimal Number`. Click **Close & Apply**.
4. Configure the Star-Schema relationships in **Model View** (Section 1).
5. Create the DAX measures listed in Section 2 under a dedicated `_Measures` table.
6. Drag visuals onto the canvas per Section 3, add the `category` $\rightarrow$ `product_name` hierarchy for drill-down, and sync the 4 slicers across pages via **View $\rightarrow$ Sync Slicers**.
7. Save as `powerbi/Inventory_StockOut_Dashboard.pbix`.

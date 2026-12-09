# Data Quality & Cleaning Audit Report

**Generated:** 2026-12-09 16:03:14  
**System:** Inventory and Stock-Out Analysis System  
**Policy:** *Zero silent deletions.* Every anomalous, duplicate, negative, or imputed record is logged to `data/processed/data_quality_audit.csv`.

---

## 1. Dataset Volume Summary

| Metric | Count |
|---|---:|
| Raw Records Loaded | 615 |
| Exact Duplicate Rows Removed (Logged) | 10 |
| Key-Conflict Duplicates Resolved (Logged) | 5 |
| Final Cleaned Records | 600 |
| Distinct Products (`product_id`) | 60 |
| Distinct Suppliers (`supplier_id`) | 6 |
| Distinct Warehouses (`warehouse_location`) | 5 |

---

## 2. Anomaly Audit Breakdown

| Anomaly Category | Records Flagged |
|---|---:|
| `EXACT_DUPLICATE` | 10 |
| `NEGATIVE_STOCK` | 8 |
| `MISSING_OR_INVALID_LEAD_TIME` | 8 |
| `KEY_CONFLICT_DUPLICATE` | 5 |
| `MISSING_OR_NEGATIVE_SALES` | 5 |
| `MISSING_WAREHOUSE` | 4 |
| `MISSING_OR_INVALID_PRICE` | 3 |
| `MISSING_RESTOCK_DATE` | 2 |

### Operational Edge Cases Observed
- **Negative Stock Records Detected:** 8 (preserved in `raw_current_stock`, flagged via `is_negative_stock = True`, clamped to `0` for replenishment and stock-out risk calculations).
- **Zero Stock Observations:** 14 record snapshots with `current_stock == 0`.
- **Zero Sales Observations:** 51 record snapshots with `daily_sales == 0`.
- **Zero-Demand (Dead Stock) SKUs:** 5 products (`PRD-1031, PRD-1032, PRD-1033, PRD-1034, PRD-1055`).

---

## 3. Missing Value & Imputation Audit

| Column | Missing Before | Missing After |
|---|---:|---:|
| `product_id` | 0 | 0 |
| `product_name` | 0 | 0 |
| `category` | 0 | 0 |
| `supplier_id` | 0 | 0 |
| `supplier_name` | 0 | 0 |
| `current_stock` | 0 | 0 |
| `reorder_level` | 0 | 0 |
| `daily_sales` | 5 | 0 |
| `lead_time_days` | 8 | 0 |
| `unit_price` | 3 | 0 |
| `order_quantity` | 0 | 0 |
| `last_restock_date` | 2 | 0 |
| `record_date` | 0 | 0 |
| `warehouse_location` | 4 | 0 |

---

## 4. Documented Cleaning Rules & Justification

1. **Exact Duplicate Removal:** Rows identical across all columns are flagged as `EXACT_DUPLICATE` in the audit CSV and deduplicated keeping the first occurrence so demand averages are not artificially weighted.
2. **Key-Conflict Resolution:** Multiple snapshots sharing `(product_id, record_date, warehouse_location)` are logged as `KEY_CONFLICT_DUPLICATE` and resolved by retaining the last reported snapshot (`keep="last"`).
3. **Negative Stock Handling:** Negative `current_stock` values indicate unrecorded warehouse receipts, timing lags, or cycle-count errors. Deleting them would hide critical stock-out discrepancies; instead, `raw_current_stock` retains the original figure while `current_stock` is clamped to `0.0` so downstream KPIs and reorder alerts treat the SKU as Out of Stock requiring immediate audit.
4. **Lead Time Imputation:** Missing or `<= 0` `lead_time_days` values are imputed hierarchically using `product median -> supplier median -> global median` (rounded to integer days, minimum 1 day).
5. **Sales Imputation:** Missing `daily_sales` values are imputed with the product's historical median daily sales (or `0.0` if no prior sales exist).
6. **Unit Price & Warehouse Imputation:** Missing `unit_price` uses `product median -> category median -> global median`; missing `warehouse_location` uses the product's primary warehouse mode.
7. **Zero-Sales Preservation:** Products with `daily_sales = 0` are intentionally preserved because identifying non-moving / dead stock is a core inventory optimization objective.

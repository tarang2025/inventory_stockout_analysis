# Manual Validation Report (10 Benchmark Products)

This document records the **hand-calculated** verification of all 10 benchmark test products (`MAN-01` through `MAN-10`) defined in `tests/test_reorder_point.py`, comparing manual arithmetic directly against Python pipeline outputs (`clean_inventory_data` $\rightarrow$ `calculate_reorder_points` $\rightarrow$ `detect_stockouts`).

## Formulas Verified

- $\bar{D} = \text{Average Daily Demand}$
- $D_{\max} = \text{Maximum Daily Demand}$
- $\bar{L} = \text{Average Lead Time}$
- $L_{\max} = \text{Maximum Lead Time}$
- $\text{Safety Stock} = (D_{\max} \times L_{\max}) - (\bar{D} \times \bar{L})$
- $\text{Reorder Point} = (\bar{D} \times \bar{L}) + \text{Safety Stock}$
- $\text{Stock Cover Days} = \text{Current Stock} / \bar{D}$

---

## Hand Calculation vs. Python Output Comparison

| Product ID | Scenario Tested | Daily Sales Obs | Lead Time Obs (Days) | Hand $\bar{D}$ | Hand $D_{\max}$ | Hand $\bar{L}$ | Hand $L_{\max}$ | Hand Safety Stock | Python Safety Stock | Hand ROP | Python ROP | Curr Stock | Hand Cover Days | Python Cover Days | Match? |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| **MAN-01** | Fast-Moving Steady | `20, 24, 22, 30` | `4, 5, 4, 7` | 24.00 | 30.00 | 5.00 | 7.00 | 90.00 | 90.00 | 210.00 | 210.00 | 180 | 7.50 | 7.50 | ✅ Exact |
| **MAN-02** | High Variance Healthy | `10, 12, 18, 20` | `3, 4, 3, 6` | 15.00 | 20.00 | 4.00 | 6.00 | 60.00 | 60.00 | 120.00 | 120.00 | 240 | 16.00 | 16.00 | ✅ Exact |
| **MAN-03** | Zero Stock (Out of Stock) | `8, 10, 12, 10` | `5, 5, 6, 8` | 10.00 | 12.00 | 6.00 | 8.00 | 36.00 | 36.00 | 96.00 | 96.00 | 0 | 0.00 | 0.00 | ✅ Exact |
| **MAN-04** | Negative Stock (`-7` $\rightarrow$ `0`) | `6, 8, 10, 8` | `2, 3, 3, 4` | 8.00 | 10.00 | 3.00 | 4.00 | 16.00 | 16.00 | 40.00 | 40.00 | 0 (raw -7) | 0.00 | 0.00 | ✅ Exact |
| **MAN-05** | Zero Sales (Dead Stock) | `0, 0, 0, 0` | `5, 6, 5, 8` | 0.00 | 0.00 | 6.00 | 8.00 | 0.00 | 0.00 | 0.00 | 0.00 | 50 | N/A | `NaN` | ✅ Exact |
| **MAN-06** | Missing Lead Time (`NaN` $\rightarrow$ `6`) | `12, 16, 14, 18` | `4, 6, NaN, 6` | 15.00 | 18.00 | 5.50 | 6.00 | 25.50 | 25.50 | 108.00 | 108.00 | 75 | 5.00 | 5.00 | ✅ Exact |
| **MAN-07** | Fractional Demand & LT | `5.5, 6.5, 7, 9` | `3, 4, 5, 5` | 7.00 | 9.00 | 4.25 | 5.00 | 15.25 | 15.25 | 45.00 | 45.00 | 35 | 5.00 | 5.00 | ✅ Exact |
| **MAN-08** | Slow-Moving Long LT | `1.5, 2, 2.5, 4` | `10, 12, 14, 16` | 2.50 | 4.00 | 13.00 | 16.00 | 31.50 | 31.50 | 64.00 | 64.00 | 100 | 40.00 | 40.00 | ✅ Exact |
| **MAN-09** | Boundary (`Stock == ROP`) | `10, 14, 12, 16` | `4, 4, 4, 4` | 13.00 | 16.00 | 4.00 | 4.00 | 12.00 | 12.00 | 64.00 | 64.00 | 64 | 4.9231 | 4.92 | ✅ 2-dp rounded |
| **MAN-10** | Duplicate Row Removed | `20, 30, 40, 30` (+dup) | `2, 3, 5, 2` (+dup) | 30.00 | 40.00 | 3.00 | 5.00 | 110.00 | 110.00 | 200.00 | 200.00 | 250 | 8.3333 | 8.33 | ✅ 2-dp rounded |

---

## Verification Command & Outcome

All 10 manual products plus 6 additional edge-case & integration tests (`test_lead_time_variation_increases_safety_stock`, `test_stockout_detection_statuses_and_colors`, `test_negative_stock_flagged_not_silently_deleted`, `test_missing_lead_time_imputation_fallback`, `test_key_duplicate_resolution_keeps_latest_and_logs`, `test_kpis_calculation`) are executed automatically via:

```bash
pytest -v
```
Result: **16 passed in 5.78s** (all 10 manual cases matched exact values within 2-decimal rounding for non-terminating cover-day divisions on `MAN-09` and `MAN-10`).

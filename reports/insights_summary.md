# Executive Business Insights Summary

**System:** Inventory and Stock-Out Analysis System  
**Scope:** 60 Active SKUs | 600 Cleaned Operational Observations | 5 Regional Warehouses | 6 Suppliers

---

## 1. Key Portfolio Findings

- **Total Capital in Inventory:** **$427,845.80** across 60 SKUs, achieving an annualized **Inventory Turnover Ratio of 20.11x** and an average **Stock Cover of 15.8 days**.
- **Critical Stock-Out Exposure:** **10 SKUs (16.7%)** are currently **Out of Stock (Red)** and **17 SKUs (28.3%)** are in **Low Stock (Orange)**, triggering **27 active replenishment alerts**.
- **Legacy vs. Scientific ROP Gap:** **55 out of 60 SKUs** had legacy ERP reorder levels lower than the variability-adjusted Reorder Point, explaining why unexpected demand spikes and supplier delays caused stock-outs.
- **Dead-Stock Capital Lock-Up:** **5 Zero-Demand SKUs** (`PRD-1031, PRD-1032, PRD-1033, PRD-1034, PRD-1055`) tie up **$19,270.00** in non-moving stock and should be evaluated for clearance, supplier return, or obsolescence write-off.
- **Immediate Replenishment Budget Required:** Issuing purchase orders for all 27 at-risk SKUs requires an estimated **$871,073.50** to restore stock to ROP + 14-day cycle coverage.

---

## 2. Top 5 Immediate Action Alerts

| Product ID | Product Name | Warehouse | Current Stock | Reorder Point | Rec. Order Qty | Est. PO Cost | Alert Type |
|---|---|---|---:|---:|---:|---:|---|
| `PRD-1017` | Corrugated Shipping Box 16x12x10 | WH-WEST-MUM | 0 | 853.6 | 2199 | $5,277.60 | `OUT_OF_STOCK` |
| `PRD-1011` | Safety Nitrile Gloves (Box 100) | WH-CENTRAL-HYD | 0 | 252.8 | 1161 | $19,504.80 | `OUT_OF_STOCK` |
| `PRD-1002` | Wireless Ergonomic Mouse | WH-WEST-MUM | 0 | 171.6 | 815 | $26,487.50 | `OUT_OF_STOCK` |
| `PRD-1005` | NVMe M.2 SSD 1TB Enterprise | WH-CENTRAL-HYD | 0 | 326.5 | 801 | $89,712.00 | `CRITICAL_NEGATIVE_STOCK` |
| `PRD-1030` | 3M Particulate Respirator N95 (20) | WH-CENTRAL-HYD | 0 | 119.9 | 564 | $15,510.00 | `OUT_OF_STOCK` |

---

## 3. Category Inventory Value & Risk Breakdown

| Category | SKU Count | Total Inventory Value | At-Risk SKUs |
|---|---:|---:|---:|
| Networking | 8 | $123,264.00 | 3 |
| IT Hardware | 8 | $53,350.00 | 6 |
| Packaging | 7 | $42,445.00 | 4 |
| Power & Cooling | 5 | $42,115.00 | 2 |
| Storage | 4 | $35,633.00 | 1 |
| Electrical | 3 | $35,268.00 | 0 |
| Safety Gear | 7 | $31,516.50 | 3 |
| MRO Parts | 7 | $28,292.00 | 1 |
| Warehouse Supplies | 7 | $24,601.50 | 4 |
| Office Supplies | 4 | $11,360.80 | 3 |

---

## 4. Supplier Lead-Time Risk Profile

| Supplier | Avg Lead Time | Max Observed Lead Time |
|---|---:|---:|
| Continental Freight & Goods | 14.49 days | 18 days |
| PrimeSource Manufacturing | 9.55 days | 12 days |
| GlobalTech Components | 5.91 days | 8 days |
| Vertex Packaging & Hardware | 4.47 days | 6 days |
| Apex Industrial Supply | 3.39 days | 5 days |
| SwiftLogistics Distributors | 2.01 days | 3 days |

---

## 5. Strategic Recommendations

1. **Immediate Emergency POs:** Prioritize the 10 Out-of-Stock SKUs (especially fast-moving items such as `PRD-1002`, `PRD-1011`, `PRD-1017`, `PRD-1030`, `PRD-1052`) and audit the negative-stock SKUs (`PRD-1005`, `PRD-1014`, `PRD-1023`, `PRD-1045`) via physical cycle counting.
2. **Adopt Dynamic ROP in ERP:** Replace static legacy reorder levels with the formula-driven `reorder_point` and `safety_stock` values via Oracle `GENERATE_STOCK_ALERTS` scheduled nightly.
3. **Renegotiate High-Variance Suppliers:** Suppliers with longer/volatile lead times (e.g., *Continental Freight & Goods* and *PrimeSource Manufacturing*) drive disproportionately high safety-stock requirements; dual-sourcing fast-moving SKUs with *SwiftLogistics Distributors* will lower required buffer capital.
4. **Liquidate Zero-Demand SKUs:** Reclaim **$19,270.00** in working capital by liquidating or reallocating the 5 zero-demand items.

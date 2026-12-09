# KPI Definitions, Formulas & Methodology

This document defines all supply chain, replenishment, and data-quality Key Performance Indicators (KPIs) implemented across the Python analytics engine, Oracle SQL views, Streamlit dashboard, and Power BI semantic model.

---

## 1. Replenishment & Safety Stock Formulas

### 1.1 Average & Maximum Daily Demand
$$\text{Average Daily Demand } (\bar{D}) = \frac{1}{N} \sum_{i=1}^{N} \text{daily\_sales}_i$$
$$\text{Maximum Daily Demand } (D_{\max}) = \max_{i=1..N}(\text{daily\_sales}_i)$$

### 1.2 Average & Maximum Lead Time
$$\text{Average Lead Time } (\bar{L}) = \frac{1}{N} \sum_{i=1}^{N} \text{lead\_time\_days}_i$$
$$\text{Maximum Lead Time } (L_{\max}) = \max_{i=1..N}(\text{lead\_time\_days}_i)$$

### 1.3 Safety Stock (SS)
Buffers against simultaneous demand spikes and supplier delivery delays:
$$\text{Safety Stock} = \max\Big(0,\; (D_{\max} \times L_{\max}) - (\bar{D} \times \bar{L})\Big)$$

### 1.4 Reorder Point (ROP)
The inventory threshold that triggers a new purchase order:
$$\text{Reorder Point} = (\bar{D} \times \bar{L}) + \text{Safety Stock}$$

---

## 2. Executive Inventory KPIs

| KPI Name | Formula | Business Interpretation |
|---|---|---|
| **Total Inventory Value** | $\sum (\text{Current Stock}_p \times \text{Unit Price}_p)$ | Total capital currently held in physical inventory across warehouses. |
| **Total Products (SKUs)** | $\text{COUNT DISTINCT}(\text{product\_id})$ | Total active SKU assortment under management. |
| **Out-of-Stock Products (Red)** | $\text{COUNT}(\text{Current Stock} \le 0)$ | SKUs unavailable for immediate fulfillment (includes clamped negative stock anomalies). |
| **Low-Stock Products (Orange)** | $\text{COUNT}(0 < \text{Current Stock} \le \text{ROP})$ | SKUs below reorder threshold requiring immediate Purchase Order issuance. |
| **Healthy-Stock Products (Green)** | $\text{COUNT}(\text{Current Stock} > \text{ROP})$ | SKUs adequately buffered above reorder point. |
| **Stock Cover Days** | $\frac{\text{Current Stock}}{\bar{D}} \quad (\text{Undefined if } \bar{D}=0)$ | Estimated days remaining before stock depletion at average demand rate. |
| **Average Stock Cover Days** | $\text{MEAN}(\text{Stock Cover Days for } \bar{D} > 0)$ | Portfolio-wide average days of supply on hand. |
| **Inventory Turnover Ratio** | $\frac{\sum (\bar{D}_p \times 365 \times \text{Unit Price}_p)}{\text{Average Period Inventory Value}}$ | Annualized rate at which inventory is sold and replaced; higher indicates stronger capital efficiency. |
| **Recommended Order Quantity** | $\max(\text{Standard Order Qty},\; \lceil \text{ROP} + 14\bar{D} - \text{Current Stock} \rceil)$ | Suggested replenishment units for at-risk SKUs to restore ROP + 14-day cycle buffer. |

---

## 3. Demand Velocity Segmentation

Products are segmented dynamically using non-zero demand quantiles:
- **Zero-Demand (Dead Stock):** $\bar{D} = 0$
- **Fast-Moving:** $\bar{D} \ge P_{70}(\text{active } \bar{D})$ (top 30% demand velocity)
- **Slow-Moving:** $0 < \bar{D} \le P_{30}(\text{active } \bar{D})$ (bottom 30% active demand)
- **Medium-Moving:** $P_{30} < \bar{D} < P_{70}$

---

## 4. Stock Health Status Rules & Color Coding

| Status | Visual Badge | Trigger Condition | Alert Severity |
|---|---|---|---|
| **Out of Stock** | 🔴 Red (`#DC2626`) | `current_stock <= 0` (or `is_negative_stock = True`) | `CRITICAL` |
| **Low Stock** | 🟠 Orange (`#F97316`) | `0 < current_stock <= safety_stock` | `HIGH` (`BELOW_SAFETY_STOCK`) |
| **Low Stock** | 🟠 Orange (`#F97316`) | `safety_stock < current_stock <= reorder_point` | `MEDIUM` (`LOW_STOCK_REORDER`) |
| **Healthy Stock** | 🟢 Green (`#16A34A`) | `current_stock > reorder_point` | `NONE` (Auto-resolves active alerts in PL/SQL) |

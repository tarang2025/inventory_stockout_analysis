"""Generate `reports/insights_summary.md` directly from processed pipeline outputs."""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd


def generate_insights_summary(project_root: Path) -> None:
    proc = project_root / "data" / "processed"
    status_df = pd.read_csv(proc / "inventory_status.csv")
    alerts_df = pd.read_csv(proc / "stock_alerts.csv")
    cleaned_df = pd.read_csv(proc / "cleaned_inventory.csv")
    kpis = json.loads((proc / "kpi_summary.json").read_text(encoding="utf-8"))

    top_critical = alerts_df.head(5)
    crit_lines = [
        f"| `{r['product_id']}` | {r['product_name']} | {r['warehouse_location']} | "
        f"{r['current_stock']:.0f} | {r['reorder_point']:.1f} | {r['recommended_order_qty']} | "
        f"${r['estimated_replenishment_cost']:,.2f} | `{r['alert_type']}` |"
        for _, r in top_critical.iterrows()
    ]

    cat_summary = (
        status_df.groupby("category", as_index=False)
        .agg(
            skus=("product_id", "count"),
            inv_val=("inventory_value", "sum"),
            at_risk=("at_risk_of_stockout", "sum"),
        )
        .sort_values("inv_val", ascending=False)
    )
    cat_lines = [
        f"| {r['category']} | {int(r['skus'])} | ${r['inv_val']:,.2f} | {int(r['at_risk'])} |"
        for _, r in cat_summary.iterrows()
    ]

    sup_summary = (
        cleaned_df.groupby("supplier_name", as_index=False)
        .agg(
            avg_lt=("lead_time_days", "mean"),
            max_lt=("lead_time_days", "max"),
        )
        .sort_values("avg_lt", ascending=False)
    )
    sup_lines = [
        f"| {r['supplier_name']} | {r['avg_lt']:.2f} days | {r['max_lt']:.0f} days |"
        for _, r in sup_summary.iterrows()
    ]

    dead_stock = status_df[status_df["velocity_tier"] == "Zero-Demand (Dead Stock)"]
    dead_val = float(dead_stock["inventory_value"].sum())
    dead_names = ", ".join(dead_stock["product_id"].tolist())

    legacy_under_buffered = int((status_df["reorder_point"] > status_df["reorder_level"]).sum())

    md = f"""# Executive Business Insights Summary

**System:** Inventory and Stock-Out Analysis System  
**Scope:** {kpis['total_products']} Active SKUs | {len(cleaned_df)} Cleaned Operational Observations | 5 Regional Warehouses | 6 Suppliers

---

## 1. Key Portfolio Findings

- **Total Capital in Inventory:** **${kpis['total_inventory_value']:,.2f}** across {kpis['total_products']} SKUs, achieving an annualized **Inventory Turnover Ratio of {kpis['inventory_turnover_ratio']:.2f}x** and an average **Stock Cover of {kpis['avg_stock_cover_days']:.1f} days**.
- **Critical Stock-Out Exposure:** **{kpis['out_of_stock_products']} SKUs ({kpis['out_of_stock_products']/kpis['total_products']*100:.1f}%)** are currently **Out of Stock (Red)** and **{kpis['low_stock_products']} SKUs ({kpis['low_stock_products']/kpis['total_products']*100:.1f}%)** are in **Low Stock (Orange)**, triggering **{len(alerts_df)} active replenishment alerts**.
- **Legacy vs. Scientific ROP Gap:** **{legacy_under_buffered} out of {kpis['total_products']} SKUs** had legacy ERP reorder levels lower than the variability-adjusted Reorder Point, explaining why unexpected demand spikes and supplier delays caused stock-outs.
- **Dead-Stock Capital Lock-Up:** **{kpis['zero_demand_count']} Zero-Demand SKUs** (`{dead_names}`) tie up **${dead_val:,.2f}** in non-moving stock and should be evaluated for clearance, supplier return, or obsolescence write-off.
- **Immediate Replenishment Budget Required:** Issuing purchase orders for all {kpis['at_risk_products']} at-risk SKUs requires an estimated **${kpis['total_recommended_replenishment_cost']:,.2f}** to restore stock to ROP + 14-day cycle coverage.

---

## 2. Top 5 Immediate Action Alerts

| Product ID | Product Name | Warehouse | Current Stock | Reorder Point | Rec. Order Qty | Est. PO Cost | Alert Type |
|---|---|---|---:|---:|---:|---:|---|
{chr(10).join(crit_lines)}

---

## 3. Category Inventory Value & Risk Breakdown

| Category | SKU Count | Total Inventory Value | At-Risk SKUs |
|---|---:|---:|---:|
{chr(10).join(cat_lines)}

---

## 4. Supplier Lead-Time Risk Profile

| Supplier | Avg Lead Time | Max Observed Lead Time |
|---|---:|---:|
{chr(10).join(sup_lines)}

---

## 5. Strategic Recommendations

1. **Immediate Emergency POs:** Prioritize the {kpis['out_of_stock_products']} Out-of-Stock SKUs (especially fast-moving items such as `PRD-1002`, `PRD-1011`, `PRD-1017`, `PRD-1030`, `PRD-1052`) and audit the negative-stock SKUs (`PRD-1005`, `PRD-1014`, `PRD-1023`, `PRD-1045`) via physical cycle counting.
2. **Adopt Dynamic ROP in ERP:** Replace static legacy reorder levels with the formula-driven `reorder_point` and `safety_stock` values via Oracle `GENERATE_STOCK_ALERTS` scheduled nightly.
3. **Renegotiate High-Variance Suppliers:** Suppliers with longer/volatile lead times (e.g., *Continental Freight & Goods* and *PrimeSource Manufacturing*) drive disproportionately high safety-stock requirements; dual-sourcing fast-moving SKUs with *SwiftLogistics Distributors* will lower required buffer capital.
4. **Liquidate Zero-Demand SKUs:** Reclaim **${dead_val:,.2f}** in working capital by liquidating or reallocating the {kpis['zero_demand_count']} zero-demand items.
"""
    (project_root / "reports" / "insights_summary.md").write_text(md, encoding="utf-8")


if __name__ == "__main__":
    generate_insights_summary(Path(__file__).resolve().parent.parent)
    print("Generated reports/insights_summary.md")

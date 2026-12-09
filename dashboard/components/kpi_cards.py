"""Enterprise KPI cards and stock status visual indicators."""

from __future__ import annotations

import streamlit as st


STATUS_BADGE_HTML = {
    "Out of Stock": '<span style="background:#FEE2E2;color:#B91C1C;padding:3px 10px;border-radius:12px;font-weight:600;font-size:0.8rem;">🔴 Out of Stock</span>',
    "Low Stock": '<span style="background:#FFEDD5;color:#C2410C;padding:3px 10px;border-radius:12px;font-weight:600;font-size:0.8rem;">🟠 Low Stock</span>',
    "Healthy Stock": '<span style="background:#DCFCE7;color:#15803D;padding:3px 10px;border-radius:12px;font-weight:600;font-size:0.8rem;">🟢 Healthy Stock</span>',
}


def render_kpi_row(kpis: dict) -> None:
    """Render top-level executive KPI cards in two clean rows."""
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(
        "Total Inventory Value",
        f"${kpis['total_inventory_value']:,.2f}",
        help="Sum of Current Stock * Unit Price across active filtered SKUs.",
    )
    c2.metric(
        "Total Products (SKUs)",
        f"{kpis['total_products']}",
        help="Distinct active product_id count in selection.",
    )
    c3.metric(
        "Out-of-Stock (Red)",
        f"{kpis['out_of_stock_products']}",
        delta=f"{kpis['out_of_stock_products']} critical",
        delta_color="inverse",
    )
    c4.metric(
        "Low-Stock (Orange)",
        f"{kpis['low_stock_products']}",
        delta=f"{kpis['at_risk_products']} total at-risk",
        delta_color="inverse",
    )

    c5, c6, c7, c8 = st.columns(4)
    c5.metric(
        "Avg Stock Cover Days",
        f"{kpis['avg_stock_cover_days']:.1f} days",
        help="Average days of inventory remaining at current daily demand.",
    )
    c6.metric(
        "Inventory Turnover Ratio",
        f"{kpis['inventory_turnover_ratio']:.2f}x",
        help="Annualized Demand Value / Average Inventory Value.",
    )
    c7.metric(
        "Fast / Slow / Dead SKUs",
        f"{kpis['fast_moving_count']} / {kpis['slow_moving_count']} / {kpis['zero_demand_count']}",
        help="Velocity breakdown: Fast-Moving / Slow-Moving / Zero-Demand.",
    )
    c8.metric(
        "Est. Replenishment Cost",
        f"${kpis['total_recommended_replenishment_cost']:,.2f}",
        help="Projected PO spend to restore all at-risk SKUs above ROP + 14d buffer.",
    )


def format_status_indicator(status: str) -> str:
    """Plain-text visual indicator for dataframe tables."""
    if status == "Out of Stock":
        return "🔴 Out of Stock (Red)"
    if status == "Low Stock":
        return "🟠 Low Stock (Orange)"
    return "🟢 Healthy Stock (Green)"

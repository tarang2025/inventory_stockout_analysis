"""Interactive Plotly visualizations for the Inventory & Stock-Out Dashboard."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


STATUS_COLORS = {
    "Out of Stock": "#DC2626",
    "Low Stock": "#F97316",
    "Healthy Stock": "#16A34A",
}

VELOCITY_COLORS = {
    "Fast-Moving": "#2563EB",
    "Medium-Moving": "#0D9488",
    "Slow-Moving": "#D97706",
    "Zero-Demand (Dead Stock)": "#64748B",
}


def chart_stock_status_donut(df: pd.DataFrame) -> go.Figure:
    counts = df["stock_status"].value_counts().reset_index()
    counts.columns = ["stock_status", "count"]
    fig = px.pie(
        counts,
        names="stock_status",
        values="count",
        hole=0.55,
        color="stock_status",
        color_discrete_map=STATUS_COLORS,
        title="SKU Health Distribution (Red / Orange / Green)",
    )
    fig.update_traces(textposition="inside", textinfo="percent+value")
    fig.update_layout(margin=dict(t=50, b=20, l=20, r=20), height=360)
    return fig


def chart_inventory_value_by_category(df: pd.DataFrame) -> go.Figure:
    cat_df = (
        df.groupby(["category", "stock_status"], as_index=False)["inventory_value"]
        .sum()
        .sort_values("inventory_value", ascending=False)
    )
    fig = px.bar(
        cat_df,
        x="category",
        y="inventory_value",
        color="stock_status",
        color_discrete_map=STATUS_COLORS,
        title="Inventory Value ($) by Category & Health Status",
        labels={"inventory_value": "Inventory Value ($)", "category": "Category"},
        barmode="stack",
    )
    fig.update_layout(margin=dict(t=50, b=30, l=20, r=20), height=360)
    return fig


def chart_rop_vs_current_stock(df: pd.DataFrame, top_n: int = 20) -> go.Figure:
    sub = (
        df.sort_values(["at_risk_of_stockout", "reorder_point"], ascending=[False, False])
        .head(top_n)
        .copy()
    )
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Current Stock",
            x=sub["product_id"],
            y=sub["current_stock"],
            marker_color=[STATUS_COLORS.get(s, "#3B82F6") for s in sub["stock_status"]],
            text=sub["product_name"],
            hovertemplate="<b>%{x}</b> (%{text})<br>Current Stock: %{y:.1f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            name="Reorder Point (ROP)",
            x=sub["product_id"],
            y=sub["reorder_point"],
            mode="lines+markers",
            line=dict(color="#0F172A", width=2.5),
            marker=dict(size=7, symbol="diamond"),
        )
    )
    fig.add_trace(
        go.Scatter(
            name="Safety Stock",
            x=sub["product_id"],
            y=sub["safety_stock"],
            mode="lines+markers",
            line=dict(color="#6366F1", width=1.8, dash="dot"),
        )
    )
    fig.update_layout(
        title=f"Current Stock vs. Reorder Point & Safety Stock (Top {len(sub)} Priority SKUs)",
        xaxis_title="Product ID",
        yaxis_title="Units",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(t=70, b=30, l=20, r=20),
        height=420,
    )
    return fig


def chart_demand_trends(history_df: pd.DataFrame) -> go.Figure:
    dt_col = "record_date" if "record_date" in history_df.columns else "last_restock_date"
    trend = (
        history_df.groupby([dt_col, "category"], as_index=False)["daily_sales"]
        .sum()
        .sort_values(dt_col)
    )
    fig = px.line(
        trend,
        x=dt_col,
        y="daily_sales",
        color="category",
        markers=True,
        title="Daily Demand Trend Over Time by Category",
        labels={dt_col: "Observation Date", "daily_sales": "Total Daily Units Sold"},
    )
    fig.update_layout(margin=dict(t=50, b=30, l=20, r=20), height=390)
    return fig


def chart_velocity_scatter(df: pd.DataFrame) -> go.Figure:
    plot_df = df.copy()
    plot_df["cover_plot"] = plot_df["stock_cover_days"].fillna(90).clip(upper=90)
    fig = px.scatter(
        plot_df,
        x="avg_daily_demand",
        y="cover_plot",
        size="inventory_value",
        color="stock_status",
        color_discrete_map=STATUS_COLORS,
        hover_data=["product_id", "product_name", "reorder_point", "current_stock"],
        title="Demand Velocity vs. Stock Cover Days (Bubble Size = Inventory Value)",
        labels={
            "avg_daily_demand": "Average Daily Demand (Units/Day)",
            "cover_plot": "Stock Cover Days (Capped at 90d)",
        },
    )
    fig.update_layout(margin=dict(t=50, b=30, l=20, r=20), height=400)
    return fig


def chart_supplier_lead_times(history_df: pd.DataFrame) -> go.Figure:
    sup_df = (
        history_df.groupby("supplier_name", as_index=False)
        .agg(
            avg_lead_time=("lead_time_days", "mean"),
            max_lead_time=("lead_time_days", "max"),
            min_lead_time=("lead_time_days", "min"),
        )
        .sort_values("avg_lead_time", ascending=True)
    )
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Avg Lead Time (Days)",
            y=sup_df["supplier_name"],
            x=sup_df["avg_lead_time"].round(2),
            orientation="h",
            marker_color="#2563EB",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Max Lead Time (Days)",
            y=sup_df["supplier_name"],
            x=sup_df["max_lead_time"].round(2),
            orientation="h",
            marker_color="#F97316",
        )
    )
    fig.update_layout(
        title="Supplier Average vs. Maximum Lead Time (Days)",
        barmode="group",
        xaxis_title="Lead Time (Days)",
        margin=dict(t=50, b=30, l=20, r=20),
        height=380,
    )
    return fig


def chart_warehouse_exposure(df: pd.DataFrame) -> go.Figure:
    wh = (
        df.groupby(["warehouse_location", "stock_status"], as_index=False)["product_id"]
        .count()
        .rename(columns={"product_id": "sku_count"})
    )
    fig = px.bar(
        wh,
        x="warehouse_location",
        y="sku_count",
        color="stock_status",
        color_discrete_map=STATUS_COLORS,
        barmode="group",
        title="Stock Health Count by Warehouse Location",
        labels={"sku_count": "Number of SKUs", "warehouse_location": "Warehouse"},
    )
    fig.update_layout(margin=dict(t=50, b=30, l=20, r=20), height=360)
    return fig

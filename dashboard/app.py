"""
Inventory and Stock-Out Analysis System - Enterprise Streamlit Dashboard.

Pages:
1. Executive Overview
2. Inventory Monitoring
3. Stock-Out Analysis
4. Reorder Point Analysis
5. Sales and Demand Trends
6. Supplier Performance
7. Data Quality Report
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

import pandas as pd
import plotly.express as px
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.data_cleaning import clean_inventory_data
from src.reorder_calculation import calculate_reorder_points
from src.stockout_detection import detect_stockouts
from src.inventory_metrics import compute_inventory_kpis, classify_velocity
from dashboard.components.filters import render_sidebar_filters
from dashboard.components.kpi_cards import render_kpi_row, format_status_indicator
from dashboard.components.charts import (
    chart_stock_status_donut,
    chart_inventory_value_by_category,
    chart_rop_vs_current_stock,
    chart_demand_trends,
    chart_velocity_scatter,
    chart_supplier_lead_times,
    chart_warehouse_exposure,
    STATUS_COLORS,
    VELOCITY_COLORS,
)


st.set_page_config(
    page_title="Inventory & Stock-Out Analysis System",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Modern enterprise styling
st.markdown(
    """
    <style>
        .block-container { padding-top: 1.4rem; padding-bottom: 2rem; }
        div[data-testid="stMetric"] {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 12px 16px;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
        }
        div[data-testid="stMetric"] label,
        div[data-testid="stMetric"] [data-testid="stMetricLabel"] p {
            color: #475569 !important;
            font-weight: 600;
        }
        div[data-testid="stMetric"] [data-testid="stMetricValue"] {
            color: #0F172A !important;
        }
        .status-pill-red {
            background-color: #FEE2E2; color: #B91C1C;
            padding: 2px 10px; border-radius: 999px; font-weight: 600;
        }
        .status-pill-orange {
            background-color: #FFEDD5; color: #C2410C;
            padding: 2px 10px; border-radius: 999px; font-weight: 600;
        }
        .status-pill-green {
            background-color: #DCFCE7; color: #15803D;
            padding: 2px 10px; border-radius: 999px; font-weight: 600;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


PAGES = [
    "Executive Overview",
    "Inventory Monitoring",
    "Stock-Out Analysis",
    "Reorder Point Analysis",
    "Sales and Demand Trends",
    "Supplier Performance",
    "Data Quality Report",
]


@st.cache_data(show_spinner=False)
def load_analytics_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    """Load cleaned & enriched datasets (running pipeline on-demand if missing)."""
    sample_csv = PROJECT_ROOT / "data" / "sample_inventory.csv"
    cleaned_csv = PROJECT_ROOT / "data" / "processed" / "cleaned_inventory.csv"
    status_csv = PROJECT_ROOT / "data" / "processed" / "inventory_status.csv"
    alerts_csv = PROJECT_ROOT / "data" / "processed" / "stock_alerts.csv"
    audit_csv = PROJECT_ROOT / "data" / "processed" / "data_quality_audit.csv"

    raw_df = pd.read_csv(sample_csv)
    if not (cleaned_csv.exists() and status_csv.exists() and alerts_csv.exists() and audit_csv.exists()):
        cleaned_df, report = clean_inventory_data(
            raw_df,
            audit_output_path=audit_csv,
            cleaned_output_path=cleaned_csv,
            report_md_path=PROJECT_ROOT / "reports" / "data_quality_report.md",
        )
        rop_df = calculate_reorder_points(cleaned_df)
        status_df, alerts_df = detect_stockouts(rop_df, alerts_output_path=alerts_csv)
        status_df = classify_velocity(status_df)
        status_df.to_csv(status_csv, index=False)
        report_dict = report.to_dict()
    else:
        cleaned_df = pd.read_csv(cleaned_csv)
        status_df = pd.read_csv(status_csv)
        alerts_df = pd.read_csv(alerts_csv)
        _, report = clean_inventory_data(raw_df)
        report_dict = report.to_dict()

    audit_df = pd.read_csv(audit_csv)
    return raw_df, cleaned_df, status_df, alerts_df, {"report": report_dict, "audit_df": audit_df}


def _csv_download_button(df: pd.DataFrame, filename: str, label: str = "Download Filtered CSV") -> None:
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label=label,
        data=csv_bytes,
        file_name=filename,
        mime="text/csv",
    )


def main() -> None:
    raw_df, cleaned_df, status_df, alerts_df, dq_bundle = load_analytics_data()

    # Sidebar Navigation
    st.sidebar.title("📦 Supply Chain Ops")
    st.sidebar.caption("Inventory & Stock-Out Control Tower")

    qp_page = st.query_params.get("page")
    default_idx = PAGES.index(qp_page) if qp_page in PAGES else 0
    selected_page = st.sidebar.radio("Navigation", PAGES, index=default_idx)

    filtered_status, filtered_history, _ = render_sidebar_filters(status_df, cleaned_df)
    kpis = compute_inventory_kpis(filtered_status, filtered_history)

    st.title("Inventory and Stock-Out Analysis System")
    st.caption(
        f"Active Scope: **{len(filtered_status)} SKUs** | "
        f"**{len(filtered_history)} Historical Observations** | "
        "Status Indicators: 🔴 Out of Stock · 🟠 Low Stock · 🟢 Healthy Stock"
    )

    if filtered_status.empty:
        st.warning("No products match the selected filter criteria. Adjust sidebar filters.")
        return

    # -------------------------------------------------------------------------
    # PAGE 1: Executive Overview
    # -------------------------------------------------------------------------
    if selected_page == "Executive Overview":
        st.subheader("1. Executive Overview")
        render_kpi_row(kpis)
        st.markdown("---")

        col1, col2 = st.columns([1, 1.4])
        with col1:
            st.plotly_chart(chart_stock_status_donut(filtered_status), use_container_width=True)
        with col2:
            st.plotly_chart(chart_inventory_value_by_category(filtered_status), use_container_width=True)

        col3, col4 = st.columns(2)
        with col3:
            st.plotly_chart(chart_warehouse_exposure(filtered_status), use_container_width=True)
        with col4:
            st.plotly_chart(chart_velocity_scatter(filtered_status), use_container_width=True)

        st.subheader("Immediate Priority Replenishment Summary")
        priority = (
            filtered_status[filtered_status["at_risk_of_stockout"]]
            .sort_values(["current_stock", "avg_daily_demand"], ascending=[True, False])
            .head(10)
            .copy()
        )
        priority["Status Indicator"] = priority["stock_status"].apply(format_status_indicator)
        st.dataframe(
            priority[
                [
                    "product_id", "product_name", "category", "warehouse_location",
                    "Status Indicator", "current_stock", "reorder_point",
                    "stock_cover_days", "recommended_order_qty", "estimated_replenishment_cost",
                ]
            ],
            use_container_width=True,
            hide_index=True,
        )
        _csv_download_button(filtered_status, "executive_inventory_overview.csv")

    # -------------------------------------------------------------------------
    # PAGE 2: Inventory Monitoring
    # -------------------------------------------------------------------------
    elif selected_page == "Inventory Monitoring":
        st.subheader("2. Inventory Monitoring")
        render_kpi_row(kpis)

        status_filter = st.multiselect(
            "Filter by Stock Health Status",
            options=["Out of Stock", "Low Stock", "Healthy Stock"],
            default=["Out of Stock", "Low Stock", "Healthy Stock"],
        )
        mon_df = filtered_status[filtered_status["stock_status"].isin(status_filter)].copy()
        mon_df["Status Indicator"] = mon_df["stock_status"].apply(format_status_indicator)

        st.dataframe(
            mon_df[
                [
                    "product_id", "product_name", "category", "supplier_name",
                    "warehouse_location", "Status Indicator", "current_stock",
                    "safety_stock", "reorder_point", "avg_daily_demand",
                    "stock_cover_days", "unit_price", "inventory_value", "velocity_tier",
                ]
            ],
            use_container_width=True,
            hide_index=True,
        )
        _csv_download_button(mon_df, "inventory_monitoring_report.csv")

    # -------------------------------------------------------------------------
    # PAGE 3: Stock-Out Analysis
    # -------------------------------------------------------------------------
    elif selected_page == "Stock-Out Analysis":
        st.subheader("3. Stock-Out Risk & Active Alerts")
        at_risk = filtered_status[filtered_status["at_risk_of_stockout"]].copy()
        filtered_alerts = alerts_df[
            alerts_df["product_id"].isin(filtered_status["product_id"])
        ].copy()

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Active Alerts", len(filtered_alerts))
        m2.metric("Out-of-Stock (Red)", int((at_risk["stock_status"] == "Out of Stock").sum()))
        m3.metric("Low-Stock (Orange)", int((at_risk["stock_status"] == "Low Stock").sum()))
        m4.metric(
            "Replenishment Budget Needed",
            f"${at_risk['estimated_replenishment_cost'].sum():,.2f}",
        )

        col1, col2 = st.columns(2)
        with col1:
            if not filtered_alerts.empty:
                sev_counts = filtered_alerts["alert_severity"].value_counts().reset_index()
                sev_counts.columns = ["alert_severity", "count"]
                fig_sev = px.bar(
                    sev_counts,
                    x="alert_severity",
                    y="count",
                    color="alert_severity",
                    color_discrete_map={"CRITICAL": "#DC2626", "HIGH": "#F97316", "MEDIUM": "#F59E0B"},
                    title="Active Alerts by Severity",
                )
                st.plotly_chart(fig_sev, use_container_width=True)
        with col2:
            cat_risk = (
                at_risk.groupby("category", as_index=False)["estimated_replenishment_cost"]
                .sum()
                .sort_values("estimated_replenishment_cost", ascending=False)
            )
            fig_cost = px.bar(
                cat_risk,
                x="category",
                y="estimated_replenishment_cost",
                title="Estimated Replenishment Cost ($) by Category",
                color_discrete_sequence=["#DC2626"],
            )
            st.plotly_chart(fig_cost, use_container_width=True)

        st.markdown("### Active Stock-Out & Low-Stock Alert Queue")
        if not filtered_alerts.empty:
            st.dataframe(filtered_alerts, use_container_width=True, hide_index=True)
            _csv_download_button(filtered_alerts, "active_stock_alerts.csv", "Download Active Alerts CSV")
        else:
            st.success("No active stock-out alerts in the selected filter scope.")

    # -------------------------------------------------------------------------
    # PAGE 4: Reorder Point Analysis
    # -------------------------------------------------------------------------
    elif selected_page == "Reorder Point Analysis":
        st.subheader("4. Reorder Point & Safety Stock Optimization")
        st.info(
            "**Formulas Applied:**  \n"
            "`Safety Stock = (Max Daily Demand × Max Lead Time) − (Avg Daily Demand × Avg Lead Time)`  \n"
            "`Reorder Point = (Avg Daily Demand × Avg Lead Time) + Safety Stock`"
        )

        top_n = st.slider("Number of Priority SKUs to Visualize", min_value=10, max_value=min(60, len(filtered_status)), value=min(20, len(filtered_status)))
        st.plotly_chart(chart_rop_vs_current_stock(filtered_status, top_n=top_n), use_container_width=True)

        # Compare Legacy ROP vs Calculated ROP
        fig_comp = px.scatter(
            filtered_status,
            x="reorder_level",
            y="reorder_point",
            color="stock_status",
            color_discrete_map=STATUS_COLORS,
            hover_data=["product_id", "product_name", "safety_stock"],
            title="Legacy ERP Reorder Level vs. Scientifically Optimized Reorder Point",
            labels={"reorder_level": "Legacy Reorder Level", "reorder_point": "Optimized Reorder Point"},
        )
        max_axis = float(max(filtered_status["reorder_level"].max(), filtered_status["reorder_point"].max(), 10))
        fig_comp.add_shape(type="line", x0=0, y0=0, x1=max_axis, y1=max_axis, line=dict(dash="dash", color="#64748B"))
        st.plotly_chart(fig_comp, use_container_width=True)

        st.dataframe(
            filtered_status[
                [
                    "product_id", "product_name", "avg_daily_demand", "max_daily_demand",
                    "avg_lead_time", "max_lead_time", "safety_stock", "reorder_point",
                    "reorder_level", "rop_gap_vs_legacy", "current_stock", "stock_cover_days",
                ]
            ],
            use_container_width=True,
            hide_index=True,
        )
        _csv_download_button(filtered_status, "reorder_point_analysis.csv")

    # -------------------------------------------------------------------------
    # PAGE 5: Sales and Demand Trends
    # -------------------------------------------------------------------------
    elif selected_page == "Sales and Demand Trends":
        st.subheader("5. Sales and Demand Trends")
        st.plotly_chart(chart_demand_trends(filtered_history), use_container_width=True)

        col1, col2 = st.columns(2)
        with col1:
            vel_counts = filtered_status["velocity_tier"].value_counts().reset_index()
            vel_counts.columns = ["velocity_tier", "sku_count"]
            fig_vel = px.pie(
                vel_counts,
                names="velocity_tier",
                values="sku_count",
                color="velocity_tier",
                color_discrete_map=VELOCITY_COLORS,
                title="Product Demand Velocity Segmentation",
            )
            st.plotly_chart(fig_vel, use_container_width=True)

        with col2:
            top_movers = filtered_status.sort_values("avg_daily_demand", ascending=False).head(12)
            fig_top = px.bar(
                top_movers,
                x="avg_daily_demand",
                y="product_name",
                orientation="h",
                color="stock_status",
                color_discrete_map=STATUS_COLORS,
                title="Top 12 Fast-Moving Products (Avg Daily Demand)",
                labels={"avg_daily_demand": "Avg Daily Sales (Units)", "product_name": ""},
            )
            fig_top.update_layout(yaxis=dict(autorange="reversed"))
            st.plotly_chart(fig_top, use_container_width=True)

        st.markdown("### Zero-Demand & Slow-Moving SKUs (Capital Optimization Candidates)")
        slow_zero = filtered_status[
            filtered_status["velocity_tier"].isin(["Zero-Demand (Dead Stock)", "Slow-Moving"])
        ].sort_values("inventory_value", ascending=False)
        st.dataframe(
            slow_zero[
                [
                    "product_id", "product_name", "category", "velocity_tier",
                    "avg_daily_demand", "current_stock", "inventory_value", "stock_cover_days",
                ]
            ],
            use_container_width=True,
            hide_index=True,
        )
        _csv_download_button(slow_zero, "slow_and_zero_demand_skus.csv")

    # -------------------------------------------------------------------------
    # PAGE 6: Supplier Performance
    # -------------------------------------------------------------------------
    elif selected_page == "Supplier Performance":
        st.subheader("6. Supplier Lead-Time & Risk Performance")
        st.plotly_chart(chart_supplier_lead_times(filtered_history), use_container_width=True)

        sup_summary = (
            filtered_status.groupby(["supplier_id", "supplier_name"], as_index=False)
            .agg(
                supplied_skus=("product_id", "nunique"),
                avg_lead_time=("avg_lead_time", "mean"),
                max_lead_time=("max_lead_time", "max"),
                at_risk_skus=("at_risk_of_stockout", "sum"),
                total_inventory_value=("inventory_value", "sum"),
                replenishment_spend=("estimated_replenishment_cost", "sum"),
            )
            .round(2)
            .sort_values("avg_lead_time", ascending=False)
        )
        st.dataframe(sup_summary, use_container_width=True, hide_index=True)

        fig_box = px.box(
            filtered_history,
            x="supplier_name",
            y="lead_time_days",
            color="supplier_name",
            title="Lead-Time Variability Distribution Across Suppliers",
            labels={"lead_time_days": "Observed Lead Time (Days)", "supplier_name": "Supplier"},
        )
        fig_box.update_layout(showlegend=False)
        st.plotly_chart(fig_box, use_container_width=True)
        _csv_download_button(sup_summary, "supplier_performance_report.csv")

    # -------------------------------------------------------------------------
    # PAGE 7: Data Quality Report
    # -------------------------------------------------------------------------
    elif selected_page == "Data Quality Report":
        st.subheader("7. Data Quality Audit & Cleaning Transparency")
        rep = dq_bundle["report"]
        audit_df = dq_bundle["audit_df"]

        q1, q2, q3, q4 = st.columns(4)
        q1.metric("Raw Rows Loaded", rep["raw_row_count"])
        q2.metric("Cleaned Rows Output", rep["cleaned_row_count"])
        q3.metric(
            "Duplicates Handled",
            rep["exact_duplicates_removed"] + rep["key_duplicates_resolved"],
            help="Exact duplicates + key-level conflict duplicates logged and resolved.",
        )
        q4.metric("Negative Stock Flagged", rep["negative_stock_count"])

        col1, col2 = st.columns(2)
        with col1:
            miss_df = pd.DataFrame(
                [
                    {
                        "Column": k,
                        "Missing Before": v,
                        "Missing After": rep["missing_counts_after"].get(k, 0),
                    }
                    for k, v in rep["missing_counts_before"].items()
                ]
            )
            st.markdown("### Missing Value Remediation Summary")
            st.dataframe(miss_df, use_container_width=True, hide_index=True)

        with col2:
            if not audit_df.empty and "anomaly_type" in audit_df.columns:
                anom_counts = audit_df["anomaly_type"].value_counts().reset_index()
                anom_counts.columns = ["anomaly_type", "count"]
                fig_anom = px.bar(
                    anom_counts,
                    x="anomaly_type",
                    y="count",
                    color="anomaly_type",
                    title="Flagged Data-Quality Anomalies by Category",
                )
                fig_anom.update_layout(showlegend=False)
                st.plotly_chart(fig_anom, use_container_width=True)

        st.markdown("### Full Anomaly Audit Log (Zero Silent Deletions)")
        st.dataframe(audit_df, use_container_width=True, hide_index=True)
        _csv_download_button(audit_df, "data_quality_audit_log.csv", "Download Audit Log CSV")


if __name__ == "__main__":
    main()

"""Sidebar global filters for the Streamlit dashboard."""

from __future__ import annotations

import pandas as pd
import streamlit as st


def render_sidebar_filters(
    status_df: pd.DataFrame,
    history_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """
    Render global sidebar filters (search, category, warehouse, supplier, date range)
    and return filtered snapshots + filtered historical time-series.
    """
    st.sidebar.markdown("---")
    st.sidebar.subheader("Global Filters")

    search_text = st.sidebar.text_input(
        "Search Product (ID or Name)",
        placeholder="e.g., PRD-1001 or SSD",
    ).strip()

    categories = sorted(status_df["category"].dropna().unique().tolist())
    selected_categories = st.sidebar.multiselect(
        "Category",
        options=categories,
        default=categories,
    )

    warehouses = sorted(status_df["warehouse_location"].dropna().unique().tolist())
    selected_warehouses = st.sidebar.multiselect(
        "Warehouse Location",
        options=warehouses,
        default=warehouses,
    )

    suppliers = sorted(status_df["supplier_name"].dropna().unique().tolist())
    selected_suppliers = st.sidebar.multiselect(
        "Supplier",
        options=suppliers,
        default=suppliers,
    )

    # Date range filter on historical observations
    hist_dates = pd.to_datetime(
        history_df["record_date"] if "record_date" in history_df.columns else history_df["last_restock_date"],
        errors="coerce",
    ).dropna()

    if not hist_dates.empty:
        min_dt = hist_dates.min().date()
        max_dt = hist_dates.max().date()
        date_range = st.sidebar.date_input(
            "Observation Date Range",
            value=(min_dt, max_dt),
            min_value=min_dt,
            max_value=max_dt,
        )
    else:
        date_range = None

    # Apply filters to status_df
    mask = (
        status_df["category"].isin(selected_categories)
        & status_df["warehouse_location"].isin(selected_warehouses)
        & status_df["supplier_name"].isin(selected_suppliers)
    )
    if search_text:
        q = search_text.lower()
        mask = mask & (
            status_df["product_id"].str.lower().str.contains(q, na=False)
            | status_df["product_name"].str.lower().str.contains(q, na=False)
        )
    filtered_status = status_df[mask].copy()

    # Apply filters to history_df
    h_mask = (
        history_df["category"].isin(selected_categories)
        & history_df["warehouse_location"].isin(selected_warehouses)
        & history_df["supplier_name"].isin(selected_suppliers)
    )
    if search_text:
        q = search_text.lower()
        h_mask = h_mask & (
            history_df["product_id"].str.lower().str.contains(q, na=False)
            | history_df["product_name"].str.lower().str.contains(q, na=False)
        )
    if date_range and isinstance(date_range, tuple) and len(date_range) == 2:
        start_d, end_d = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
        dt_series = pd.to_datetime(
            history_df["record_date"] if "record_date" in history_df.columns else history_df["last_restock_date"],
            errors="coerce",
        )
        h_mask = h_mask & (dt_series >= start_d) & (dt_series <= end_d)

    filtered_history = history_df[h_mask].copy()

    filter_meta = {
        "search": search_text,
        "categories": selected_categories,
        "warehouses": selected_warehouses,
        "suppliers": selected_suppliers,
        "date_range": date_range,
    }
    return filtered_status, filtered_history, filter_meta

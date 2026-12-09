"""
Data Cleaning & Data-Quality Auditing Module.

Implements transparent, non-destructive cleaning for inventory and sales data:
- Preserves raw audit trails in an anomaly log instead of silently deleting rows.
- Detects and documents exact duplicates and key-level conflicts.
- Flags and normalizes negative stock records.
- Imputes missing numeric and categorical attributes with documented fallback rules.
- Generates a comprehensive Markdown data-quality report.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd


REQUIRED_COLUMNS = [
    "product_id",
    "product_name",
    "category",
    "supplier_id",
    "current_stock",
    "reorder_level",
    "daily_sales",
    "lead_time_days",
    "unit_price",
    "order_quantity",
    "last_restock_date",
    "warehouse_location",
]

NUMERIC_COLUMNS = [
    "current_stock",
    "reorder_level",
    "daily_sales",
    "lead_time_days",
    "unit_price",
    "order_quantity",
]


@dataclass
class CleaningReport:
    """Structured summary of data quality findings and cleaning actions."""

    raw_row_count: int = 0
    cleaned_row_count: int = 0
    exact_duplicates_removed: int = 0
    key_duplicates_resolved: int = 0
    negative_stock_count: int = 0
    zero_stock_count: int = 0
    zero_sales_count: int = 0
    missing_counts_before: dict[str, int] = field(default_factory=dict)
    missing_counts_after: dict[str, int] = field(default_factory=dict)
    imputation_summary: dict[str, int] = field(default_factory=dict)
    invalid_numeric_coercions: dict[str, int] = field(default_factory=dict)
    anomaly_records: pd.DataFrame = field(default_factory=pd.DataFrame)

    def to_dict(self) -> dict[str, Any]:
        return {
            "raw_row_count": self.raw_row_count,
            "cleaned_row_count": self.cleaned_row_count,
            "exact_duplicates_removed": self.exact_duplicates_removed,
            "key_duplicates_resolved": self.key_duplicates_resolved,
            "negative_stock_count": self.negative_stock_count,
            "zero_stock_count": self.zero_stock_count,
            "zero_sales_count": self.zero_sales_count,
            "missing_counts_before": self.missing_counts_before,
            "missing_counts_after": self.missing_counts_after,
            "imputation_summary": self.imputation_summary,
            "invalid_numeric_coercions": self.invalid_numeric_coercions,
        }


def validate_schema(df: pd.DataFrame) -> list[str]:
    """Return list of missing required columns, empty if schema is valid."""
    return [col for col in REQUIRED_COLUMNS if col not in df.columns]


def _coerce_numeric_columns(
    df: pd.DataFrame, report: CleaningReport
) -> pd.DataFrame:
    """Coerce numeric columns safely and track any non-numeric string coercions."""
    out = df.copy()
    for col in NUMERIC_COLUMNS:
        if col not in out.columns:
            continue
        before_na = int(out[col].isna().sum())
        out[col] = pd.to_numeric(out[col], errors="coerce")
        after_na = int(out[col].isna().sum())
        coerced = max(0, after_na - before_na)
        if coerced > 0:
            report.invalid_numeric_coercions[col] = coerced
    return out


def clean_inventory_data(
    df_raw: pd.DataFrame,
    audit_output_path: Path | None = None,
    cleaned_output_path: Path | None = None,
    report_md_path: Path | None = None,
) -> tuple[pd.DataFrame, CleaningReport]:
    """
    Clean raw inventory dataset while preserving full anomaly audit logs.

    Cleaning Decisions:
    1. Schema validation ensures all 12 core columns exist.
    2. Exact duplicate rows are logged to the anomaly audit table and deduplicated
       (keeping first occurrence).
    3. Key-level duplicate records (same product_id + record_date/last_restock_date +
       warehouse_location) are logged and resolved by keeping the last recorded entry.
    4. Negative `current_stock` values are preserved in `raw_current_stock`, flagged
       with `is_negative_stock = True`, and clamped to 0.0 for operational stock-out
       calculations (negative physical stock indicates unrecorded shrink/oversell).
    5. Missing `lead_time_days` are imputed via Product median -> Supplier median ->
       Global median (rounded to integer days, minimum 1 day).
    6. Missing `daily_sales` are imputed via Product median -> 0.0.
    7. Missing `unit_price` are imputed via Product median -> Category median -> Global median.
    8. Missing `warehouse_location` is imputed with the product's mode warehouse or
       'WH-UNASSIGNED'.
    9. Missing `last_restock_date` is filled from `record_date` or the latest valid date.
    """
    missing_cols = validate_schema(df_raw)
    if missing_cols:
        raise ValueError(f"Input dataset is missing required columns: {missing_cols}")

    report = CleaningReport(raw_row_count=len(df_raw))
    df = df_raw.copy()

    # Standardize string columns
    for str_col in ["product_id", "product_name", "category", "supplier_id", "warehouse_location"]:
        if str_col in df.columns:
            df[str_col] = df[str_col].astype("string").str.strip()
            df.loc[df[str_col] == "", str_col] = pd.NA

    report.missing_counts_before = {col: int(df[col].isna().sum()) for col in df.columns}
    df = _coerce_numeric_columns(df, report)

    anomaly_frames: list[pd.DataFrame] = []

    # 1. Exact duplicate detection
    exact_dup_mask = df.duplicated(keep="first")
    report.exact_duplicates_removed = int(exact_dup_mask.sum())
    if report.exact_duplicates_removed > 0:
        dup_rows = df[exact_dup_mask].copy()
        dup_rows["anomaly_type"] = "EXACT_DUPLICATE"
        dup_rows["cleaning_action"] = "Removed exact duplicate row (kept first occurrence)"
        anomaly_frames.append(dup_rows)
    df = df[~exact_dup_mask].copy()

    # 2. Key-level duplicate detection (same product + observation/restock date + warehouse)
    key_cols = ["product_id", "warehouse_location"]
    if "record_date" in df.columns:
        key_cols.append("record_date")
    else:
        key_cols.append("last_restock_date")

    key_dup_mask = df.duplicated(subset=key_cols, keep="last")
    report.key_duplicates_resolved = int(key_dup_mask.sum())
    if report.key_duplicates_resolved > 0:
        kdup_rows = df[key_dup_mask].copy()
        kdup_rows["anomaly_type"] = "KEY_CONFLICT_DUPLICATE"
        kdup_rows["cleaning_action"] = (
            f"Resolved key conflict on {tuple(key_cols)} by retaining latest entry"
        )
        anomaly_frames.append(kdup_rows)
    df = df[~key_dup_mask].copy().reset_index(drop=True)

    # 3. Negative stock flagging & clamping
    df["raw_current_stock"] = df["current_stock"]
    neg_mask = df["current_stock"].notna() & (df["current_stock"] < 0)
    report.negative_stock_count = int(neg_mask.sum())
    if report.negative_stock_count > 0:
        neg_rows = df[neg_mask].copy()
        neg_rows["anomaly_type"] = "NEGATIVE_STOCK"
        neg_rows["cleaning_action"] = (
            "Preserved raw_current_stock; clamped current_stock to 0 for stock-out/KPI math"
        )
        anomaly_frames.append(neg_rows)

    df["is_negative_stock"] = neg_mask
    df.loc[neg_mask, "current_stock"] = 0.0
    df["current_stock"] = df["current_stock"].fillna(0.0)

    # 4. Missing value auditing & hierarchical imputation
    df["was_imputed"] = False
    df["imputation_notes"] = ""

    # 4a. lead_time_days
    lt_missing = df["lead_time_days"].isna() | (df["lead_time_days"] <= 0)
    lt_missing_count = int(lt_missing.sum())
    if lt_missing_count > 0:
        lt_rows = df[lt_missing].copy()
        lt_rows["anomaly_type"] = "MISSING_OR_INVALID_LEAD_TIME"
        lt_rows["cleaning_action"] = "Imputed using product -> supplier -> global median lead time"
        anomaly_frames.append(lt_rows)

        valid_lt = df.loc[~lt_missing]
        prod_lt_med = valid_lt.groupby("product_id")["lead_time_days"].median()
        sup_lt_med = valid_lt.groupby("supplier_id")["lead_time_days"].median()
        global_lt_med = float(valid_lt["lead_time_days"].median()) if not valid_lt.empty else 5.0

        for idx in df.index[lt_missing]:
            pid = df.at[idx, "product_id"]
            sid = df.at[idx, "supplier_id"]
            val = prod_lt_med.get(pid, np.nan)
            if pd.isna(val):
                val = sup_lt_med.get(sid, np.nan)
            if pd.isna(val):
                val = global_lt_med
            df.at[idx, "lead_time_days"] = float(max(1.0, round(float(val))))
            df.at[idx, "was_imputed"] = True
            df.at[idx, "imputation_notes"] += "lead_time_days; "
    report.imputation_summary["lead_time_days"] = lt_missing_count

    # 4b. daily_sales
    sales_missing = df["daily_sales"].isna() | (df["daily_sales"] < 0)
    sales_missing_count = int(sales_missing.sum())
    if sales_missing_count > 0:
        s_rows = df[sales_missing].copy()
        s_rows["anomaly_type"] = "MISSING_OR_NEGATIVE_SALES"
        s_rows["cleaning_action"] = "Imputed using product median daily_sales (fallback 0.0)"
        anomaly_frames.append(s_rows)

        valid_sales = df.loc[~sales_missing]
        prod_sales_med = valid_sales.groupby("product_id")["daily_sales"].median()
        for idx in df.index[sales_missing]:
            pid = df.at[idx, "product_id"]
            val = prod_sales_med.get(pid, 0.0)
            df.at[idx, "daily_sales"] = round(float(0.0 if pd.isna(val) else max(0.0, val)), 2)
            df.at[idx, "was_imputed"] = True
            df.at[idx, "imputation_notes"] += "daily_sales; "
    report.imputation_summary["daily_sales"] = sales_missing_count

    # 4c. unit_price
    price_missing = df["unit_price"].isna() | (df["unit_price"] <= 0)
    price_missing_count = int(price_missing.sum())
    if price_missing_count > 0:
        p_rows = df[price_missing].copy()
        p_rows["anomaly_type"] = "MISSING_OR_INVALID_PRICE"
        p_rows["cleaning_action"] = "Imputed using product -> category -> global median unit_price"
        anomaly_frames.append(p_rows)

        valid_price = df.loc[~price_missing]
        prod_price_med = valid_price.groupby("product_id")["unit_price"].median()
        cat_price_med = valid_price.groupby("category")["unit_price"].median()
        global_price_med = float(valid_price["unit_price"].median()) if not valid_price.empty else 50.0
        for idx in df.index[price_missing]:
            pid = df.at[idx, "product_id"]
            cat = df.at[idx, "category"]
            val = prod_price_med.get(pid, np.nan)
            if pd.isna(val):
                val = cat_price_med.get(cat, np.nan)
            if pd.isna(val):
                val = global_price_med
            df.at[idx, "unit_price"] = round(float(val), 2)
            df.at[idx, "was_imputed"] = True
            df.at[idx, "imputation_notes"] += "unit_price; "
    report.imputation_summary["unit_price"] = price_missing_count

    # 4d. warehouse_location
    wh_missing = df["warehouse_location"].isna()
    wh_missing_count = int(wh_missing.sum())
    if wh_missing_count > 0:
        w_rows = df[wh_missing].copy()
        w_rows["anomaly_type"] = "MISSING_WAREHOUSE"
        w_rows["cleaning_action"] = "Imputed using product primary warehouse (fallback WH-UNASSIGNED)"
        anomaly_frames.append(w_rows)

        valid_wh = df.loc[~wh_missing]
        prod_wh_mode = valid_wh.groupby("product_id")["warehouse_location"].agg(
            lambda x: x.mode().iloc[0] if not x.mode().empty else "WH-UNASSIGNED"
        )
        for idx in df.index[wh_missing]:
            pid = df.at[idx, "product_id"]
            df.at[idx, "warehouse_location"] = str(prod_wh_mode.get(pid, "WH-UNASSIGNED"))
            df.at[idx, "was_imputed"] = True
            df.at[idx, "imputation_notes"] += "warehouse_location; "
    report.imputation_summary["warehouse_location"] = wh_missing_count

    # 4e. last_restock_date
    date_missing = df["last_restock_date"].isna() | (df["last_restock_date"].astype("string").str.strip() == "")
    date_missing_count = int(date_missing.sum())
    if date_missing_count > 0:
        d_rows = df[date_missing].copy()
        d_rows["anomaly_type"] = "MISSING_RESTOCK_DATE"
        d_rows["cleaning_action"] = "Filled missing last_restock_date from record_date or median date"
        anomaly_frames.append(d_rows)

        fallback_date = (
            df["record_date"] if "record_date" in df.columns else pd.Series("2026-11-15", index=df.index)
        )
        df.loc[date_missing, "last_restock_date"] = fallback_date.loc[date_missing]
        df.loc[date_missing, "was_imputed"] = True
        df.loc[date_missing, "imputation_notes"] += "last_restock_date; "
    report.imputation_summary["last_restock_date"] = date_missing_count

    # Ensure reorder_level and order_quantity are non-negative numbers
    df["reorder_level"] = df["reorder_level"].fillna(0.0).clip(lower=0.0)
    df["order_quantity"] = df["order_quantity"].fillna(0.0).clip(lower=0.0)
    df["imputation_notes"] = df["imputation_notes"].str.rstrip("; ")

    # Parse dates cleanly
    df["last_restock_date"] = pd.to_datetime(df["last_restock_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    if "record_date" in df.columns:
        df["record_date"] = pd.to_datetime(df["record_date"], errors="coerce").dt.strftime("%Y-%m-%d")

    # Zero-stock & zero-sales statistics on cleaned records
    report.zero_stock_count = int((df["current_stock"] == 0).sum())
    report.zero_sales_count = int((df["daily_sales"] == 0).sum())
    report.cleaned_row_count = len(df)
    report.missing_counts_after = {col: int(df[col].isna().sum()) for col in df.columns}

    if anomaly_frames:
        report.anomaly_records = pd.concat(anomaly_frames, ignore_index=True)
    else:
        report.anomaly_records = pd.DataFrame(columns=list(df.columns) + ["anomaly_type", "cleaning_action"])

    if audit_output_path is not None:
        audit_output_path.parent.mkdir(parents=True, exist_ok=True)
        report.anomaly_records.to_csv(audit_output_path, index=False)

    if cleaned_output_path is not None:
        cleaned_output_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(cleaned_output_path, index=False)

    if report_md_path is not None:
        write_data_quality_report(report, df, report_md_path)

    return df, report


def write_data_quality_report(
    report: CleaningReport, df_cleaned: pd.DataFrame, output_path: Path
) -> None:
    """Generate a detailed Markdown Data Quality & Cleaning Decisions Report."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    missing_rows = []
    for col, before_cnt in report.missing_counts_before.items():
        after_cnt = report.missing_counts_after.get(col, 0)
        missing_rows.append(f"| `{col}` | {before_cnt} | {after_cnt} |")

    anomaly_breakdown = ""
    if not report.anomaly_records.empty and "anomaly_type" in report.anomaly_records.columns:
        counts = report.anomaly_records["anomaly_type"].value_counts()
        anomaly_lines = [f"| `{k}` | {int(v)} |" for k, v in counts.items()]
        anomaly_breakdown = "\n".join(anomaly_lines)
    else:
        anomaly_breakdown = "| None | 0 |"

    zero_sales_products = (
        df_cleaned.groupby("product_id")["daily_sales"]
        .sum()
        .loc[lambda s: s == 0]
        .index.tolist()
    )

    content = f"""# Data Quality & Cleaning Audit Report

**Generated:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}  
**System:** Inventory and Stock-Out Analysis System  
**Policy:** *Zero silent deletions.* Every anomalous, duplicate, negative, or imputed record is logged to `data/processed/data_quality_audit.csv`.

---

## 1. Dataset Volume Summary

| Metric | Count |
|---|---:|
| Raw Records Loaded | {report.raw_row_count} |
| Exact Duplicate Rows Removed (Logged) | {report.exact_duplicates_removed} |
| Key-Conflict Duplicates Resolved (Logged) | {report.key_duplicates_resolved} |
| Final Cleaned Records | {report.cleaned_row_count} |
| Distinct Products (`product_id`) | {df_cleaned['product_id'].nunique()} |
| Distinct Suppliers (`supplier_id`) | {df_cleaned['supplier_id'].nunique()} |
| Distinct Warehouses (`warehouse_location`) | {df_cleaned['warehouse_location'].nunique()} |

---

## 2. Anomaly Audit Breakdown

| Anomaly Category | Records Flagged |
|---|---:|
{anomaly_breakdown}

### Operational Edge Cases Observed
- **Negative Stock Records Detected:** {report.negative_stock_count} (preserved in `raw_current_stock`, flagged via `is_negative_stock = True`, clamped to `0` for replenishment and stock-out risk calculations).
- **Zero Stock Observations:** {report.zero_stock_count} record snapshots with `current_stock == 0`.
- **Zero Sales Observations:** {report.zero_sales_count} record snapshots with `daily_sales == 0`.
- **Zero-Demand (Dead Stock) SKUs:** {len(zero_sales_products)} products (`{", ".join(zero_sales_products)}`).

---

## 3. Missing Value & Imputation Audit

| Column | Missing Before | Missing After |
|---|---:|---:|
{chr(10).join(missing_rows)}

---

## 4. Documented Cleaning Rules & Justification

1. **Exact Duplicate Removal:** Rows identical across all columns are flagged as `EXACT_DUPLICATE` in the audit CSV and deduplicated keeping the first occurrence so demand averages are not artificially weighted.
2. **Key-Conflict Resolution:** Multiple snapshots sharing `(product_id, record_date, warehouse_location)` are logged as `KEY_CONFLICT_DUPLICATE` and resolved by retaining the last reported snapshot (`keep="last"`).
3. **Negative Stock Handling:** Negative `current_stock` values indicate unrecorded warehouse receipts, timing lags, or cycle-count errors. Deleting them would hide critical stock-out discrepancies; instead, `raw_current_stock` retains the original figure while `current_stock` is clamped to `0.0` so downstream KPIs and reorder alerts treat the SKU as Out of Stock requiring immediate audit.
4. **Lead Time Imputation:** Missing or `<= 0` `lead_time_days` values are imputed hierarchically using `product median -> supplier median -> global median` (rounded to integer days, minimum 1 day).
5. **Sales Imputation:** Missing `daily_sales` values are imputed with the product's historical median daily sales (or `0.0` if no prior sales exist).
6. **Unit Price & Warehouse Imputation:** Missing `unit_price` uses `product median -> category median -> global median`; missing `warehouse_location` uses the product's primary warehouse mode.
7. **Zero-Sales Preservation:** Products with `daily_sales = 0` are intentionally preserved because identifying non-moving / dead stock is a core inventory optimization objective.
"""
    output_path.write_text(content, encoding="utf-8")


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    raw_df = pd.read_csv(root / "data" / "sample_inventory.csv")
    cleaned_df, rep = clean_inventory_data(
        raw_df,
        audit_output_path=root / "data" / "processed" / "data_quality_audit.csv",
        cleaned_output_path=root / "data" / "processed" / "cleaned_inventory.csv",
        report_md_path=root / "reports" / "data_quality_report.md",
    )
    print(f"Cleaned {rep.raw_row_count} -> {rep.cleaned_row_count} rows. Audit saved.")

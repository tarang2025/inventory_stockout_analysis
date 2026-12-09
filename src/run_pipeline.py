"""
End-to-End Analytics Pipeline Runner.

Executes:
1. Dataset generation (`data/sample_inventory.csv` & `data/raw/raw_inventory_sales.csv`)
2. Data cleaning & audit reporting (`data/processed/cleaned_inventory.csv`, `reports/data_quality_report.md`)
3. Reorder point & safety stock calculations (`data/processed/reorder_points.csv`)
4. Stock-out detection & alert generation (`data/processed/inventory_status.csv`, `data/processed/stock_alerts.csv`)
5. Inventory KPI computation & Power BI export (`powerbi/inventory_kpi_data.csv`)
6. Oracle SQL insert script generation (`database/02_insert_data.sql`)
7. Local SQLite database build & verification (`data/processed/inventory_local.db`)
"""

from __future__ import annotations

from pathlib import Path
import json

from src.generate_data import generate_inventory_dataset
from src.data_cleaning import clean_inventory_data
from src.reorder_calculation import calculate_reorder_points
from src.stockout_detection import detect_stockouts
from src.inventory_metrics import compute_inventory_kpis, export_powerbi_dataset, classify_velocity
from src.sqlite_runner import generate_oracle_insert_sql, build_and_verify_sqlite_db


def run_full_pipeline(project_root: Path | None = None) -> dict:
    root = project_root or Path(__file__).resolve().parent.parent

    # 1. Generate realistic sample dataset
    sample_csv = root / "data" / "sample_inventory.csv"
    raw_csv = root / "data" / "raw" / "raw_inventory_sales.csv"
    df_raw = generate_inventory_dataset(sample_csv, raw_csv)

    # 2. Clean data & generate data quality audit
    df_cleaned, clean_report = clean_inventory_data(
        df_raw,
        audit_output_path=root / "data" / "processed" / "data_quality_audit.csv",
        cleaned_output_path=root / "data" / "processed" / "cleaned_inventory.csv",
        report_md_path=root / "reports" / "data_quality_report.md",
    )

    # 3. Calculate Reorder Points & Safety Stock
    rop_df = calculate_reorder_points(df_cleaned)
    rop_df.to_csv(root / "data" / "processed" / "reorder_points.csv", index=False)

    # 4. Detect Stock-Outs & Generate Alerts
    status_df, alerts_df = detect_stockouts(
        rop_df,
        alerts_output_path=root / "data" / "processed" / "stock_alerts.csv",
    )
    status_df = classify_velocity(status_df)
    status_df.to_csv(root / "data" / "processed" / "inventory_status.csv", index=False)

    # 5. Compute KPIs & Power BI Export
    kpis = compute_inventory_kpis(status_df, df_cleaned)
    (root / "data" / "processed" / "kpi_summary.json").write_text(
        json.dumps(kpis, indent=2), encoding="utf-8"
    )
    export_powerbi_dataset(status_df, root / "powerbi" / "inventory_kpi_data.csv")

    # Also export historical time-series & alerts for Power BI star-schema compatibility
    df_cleaned.to_csv(root / "powerbi" / "inventory_sales_timeseries.csv", index=False)
    alerts_df.to_csv(root / "powerbi" / "stock_alerts_export.csv", index=False)

    # 6. Generate Oracle 02_insert_data.sql
    generate_oracle_insert_sql(
        df_cleaned=df_cleaned,
        status_df=status_df,
        output_sql_path=root / "database" / "02_insert_data.sql",
    )

    # 7. Build & Verify Local SQLite Database
    sqlite_counts = build_and_verify_sqlite_db(
        df_cleaned=df_cleaned,
        status_df=status_df,
        alerts_df=alerts_df,
        db_path=root / "data" / "processed" / "inventory_local.db",
    )

    return {
        "raw_rows": len(df_raw),
        "cleaned_rows": len(df_cleaned),
        "products": len(status_df),
        "alerts": len(alerts_df),
        "kpis": kpis,
        "cleaning_report": clean_report.to_dict(),
        "sqlite_table_counts": sqlite_counts,
    }


if __name__ == "__main__":
    summary = run_full_pipeline()
    print(json.dumps(summary, indent=2))

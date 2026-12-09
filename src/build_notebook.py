"""Build and execute the Jupyter Notebook `notebooks/inventory_analysis.ipynb`."""

from pathlib import Path
import nbformat as nbf


def create_notebook(nb_path: Path) -> None:
    nb = nbf.v4.new_notebook()
    cells = []

    cells.append(nbf.v4.new_markdown_cell(
        "# Inventory and Stock-Out Analysis System — Exploratory & Analytical Notebook\n\n"
        "**Domain:** Operations, IT, and Supply Chain Management  \n"
        "This notebook walks through raw data inspection, transparent cleaning & anomaly auditing, "
        "Safety Stock & Reorder Point optimization, Stock-Out detection, Executive KPIs, and "
        "SQLite relational verification."
    ))

    cells.append(nbf.v4.new_code_cell(
        "import sys\n"
        "from pathlib import Path\n"
        "import sqlite3\n"
        "import pandas as pd\n"
        "import numpy as np\n"
        "import plotly.express as px\n\n"
        "ROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()\n"
        "if str(ROOT) not in sys.path:\n"
        "    sys.path.insert(0, str(ROOT))\n\n"
        "from src.data_cleaning import clean_inventory_data\n"
        "from src.reorder_calculation import calculate_reorder_points\n"
        "from src.stockout_detection import detect_stockouts\n"
        "from src.inventory_metrics import compute_inventory_kpis, classify_velocity\n"
        "print('Project Root:', ROOT)"
    ))

    cells.append(nbf.v4.new_markdown_cell("## 1. Load Raw Dataset & Inspect Schema / Anomalies"))
    cells.append(nbf.v4.new_code_cell(
        "raw_df = pd.read_csv(ROOT / 'data' / 'sample_inventory.csv')\n"
        "print(f'Raw Shape: {raw_df.shape}')\n"
        "display(raw_df.head())\n"
        "print('\\nMissing values before cleaning:')\n"
        "print(raw_df.isna().sum()[raw_df.isna().sum() > 0])\n"
        "print('\\nNegative stock rows:', (raw_df['current_stock'] < 0).sum())\n"
        "print('Exact duplicate rows:', raw_df.duplicated().sum())"
    ))

    cells.append(nbf.v4.new_markdown_cell("## 2. Data Cleaning & Audit Trail"))
    cells.append(nbf.v4.new_code_cell(
        "cleaned_df, clean_report = clean_inventory_data(raw_df)\n"
        "print('Cleaning Summary:', clean_report.to_dict())\n"
        "display(clean_report.anomaly_records[['product_id', 'anomaly_type', 'cleaning_action']].value_counts().reset_index(name='count'))"
    ))

    cells.append(nbf.v4.new_markdown_cell("## 3. Safety Stock & Reorder Point Calculation"))
    cells.append(nbf.v4.new_code_cell(
        "rop_df = calculate_reorder_points(cleaned_df)\n"
        "display(rop_df[['product_id', 'product_name', 'avg_daily_demand', 'max_daily_demand', 'avg_lead_time', 'max_lead_time', 'safety_stock', 'reorder_point', 'current_stock', 'stock_cover_days']].head(10))"
    ))

    cells.append(nbf.v4.new_markdown_cell("## 4. Stock-Out Detection & Executive KPIs"))
    cells.append(nbf.v4.new_code_cell(
        "status_df, alerts_df = detect_stockouts(rop_df)\n"
        "status_df = classify_velocity(status_df)\n"
        "kpis = compute_inventory_kpis(status_df, cleaned_df)\n"
        "for k, v in kpis.items():\n"
        "    print(f'{k}: {v}')\n"
        "print('\\nStock Status Counts:')\n"
        "print(status_df['stock_status'].value_counts())\n"
        "display(alerts_df.head(10))"
    ))

    cells.append(nbf.v4.new_markdown_cell("## 5. Interactive Visualizations"))
    cells.append(nbf.v4.new_code_cell(
        "fig1 = px.pie(status_df, names='stock_status', hole=0.5, color='stock_status',\n"
        "              color_discrete_map={'Out of Stock':'#DC2626','Low Stock':'#F97316','Healthy Stock':'#16A34A'},\n"
        "              title='Inventory Health Breakdown')\n"
        "fig1.show()\n\n"
        "cat_val = status_df.groupby('category', as_index=False)['inventory_value'].sum().sort_values('inventory_value', ascending=False)\n"
        "fig2 = px.bar(cat_val, x='category', y='inventory_value', title='Inventory Value ($) by Category')\n"
        "fig2.show()"
    ))

    cells.append(nbf.v4.new_markdown_cell("## 6. Local SQLite View Verification (Oracle Schema Mirror)"))
    cells.append(nbf.v4.new_code_cell(
        "conn = sqlite3.connect(ROOT / 'data' / 'processed' / 'inventory_local.db')\n"
        "print('VW_EXECUTIVE_INVENTORY_KPI:')\n"
        "display(pd.read_sql_query('SELECT * FROM VW_EXECUTIVE_INVENTORY_KPI', conn))\n"
        "print('VW_SUPPLIER_PERFORMANCE:')\n"
        "display(pd.read_sql_query('SELECT * FROM VW_SUPPLIER_PERFORMANCE', conn))\n"
        "conn.close()"
    ))

    nb["cells"] = cells
    nb_path.parent.mkdir(parents=True, exist_ok=True)
    nbf.write(nb, nb_path)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    create_notebook(root / "notebooks" / "inventory_analysis.ipynb")
    print("Notebook created successfully.")

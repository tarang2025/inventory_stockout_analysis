"""
Dataset generator for the Inventory and Stock-Out Analysis System.

Generates a realistic multi-warehouse, multi-supplier inventory and daily sales
dataset (>= 600 records) with deliberate data quality anomalies for cleaning,
audit logging, reorder point optimization, and stock-out detection.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
import numpy as np
import pandas as pd


SUPPLIERS = [
    {"supplier_id": "SUP-001", "supplier_name": "Apex Industrial Supply", "base_lt": 3, "lt_spread": 2},
    {"supplier_id": "SUP-002", "supplier_name": "GlobalTech Components", "base_lt": 5, "lt_spread": 3},
    {"supplier_id": "SUP-003", "supplier_name": "SwiftLogistics Distributors", "base_lt": 2, "lt_spread": 1},
    {"supplier_id": "SUP-004", "supplier_name": "PrimeSource Manufacturing", "base_lt": 8, "lt_spread": 4},
    {"supplier_id": "SUP-005", "supplier_name": "Continental Freight & Goods", "base_lt": 12, "lt_spread": 6},
    {"supplier_id": "SUP-006", "supplier_name": "Vertex Packaging & Hardware", "base_lt": 4, "lt_spread": 2},
]

WAREHOUSES = [
    "WH-NORTH-DEL",
    "WH-WEST-MUM",
    "WH-SOUTH-BLR",
    "WH-EAST-KOL",
    "WH-CENTRAL-HYD",
]

PRODUCT_CATALOG = [
    # Fast-moving Electronics & IT Hardware
    ("PRD-1001", "USB-C Docking Station Pro", "IT Hardware", "SUP-002", 145.00, "fast", 28.0),
    ("PRD-1002", "Wireless Ergonomic Mouse", "IT Hardware", "SUP-003", 32.50, "fast", 45.0),
    ("PRD-1003", "Cat6A Ethernet Patch Cable 5m", "Networking", "SUP-006", 9.75, "fast", 65.0),
    ("PRD-1004", "27-inch IPS Business Monitor", "IT Hardware", "SUP-002", 289.00, "fast", 18.0),
    ("PRD-1005", "NVMe M.2 SSD 1TB Enterprise", "Storage", "SUP-002", 112.00, "fast", 32.0),
    ("PRD-1006", "Managed 24-Port Gigabit Switch", "Networking", "SUP-004", 340.00, "medium", 8.5),
    ("PRD-1007", "UPS Battery Backup 1500VA", "Power & Cooling", "SUP-005", 215.00, "medium", 7.0),
    ("PRD-1008", "Thermal Barcode Label Roll (1000)", "Warehouse Supplies", "SUP-006", 14.50, "fast", 52.0),
    ("PRD-1009", "Handheld 2D Barcode Scanner", "Warehouse Supplies", "SUP-001", 125.00, "medium", 11.0),
    ("PRD-1010", "Heavy-Duty Stretch Film 18in", "Packaging", "SUP-006", 24.00, "fast", 40.0),
    # Industrial & Operations
    ("PRD-1011", "Safety Nitrile Gloves (Box 100)", "Safety Gear", "SUP-003", 16.80, "fast", 58.0),
    ("PRD-1012", "ANSI Hard Hat Class E", "Safety Gear", "SUP-001", 29.00, "medium", 12.0),
    ("PRD-1013", "Hydraulic Pallet Jack Seal Kit", "MRO Parts", "SUP-004", 48.50, "slow", 1.8),
    ("PRD-1014", "Conveyor Roller Bearing 6205", "MRO Parts", "SUP-001", 19.20, "medium", 14.0),
    ("PRD-1015", "Industrial LED High-Bay Light", "Electrical", "SUP-004", 135.00, "medium", 6.5),
    ("PRD-1016", "Forklift Propane Regulator", "MRO Parts", "SUP-005", 168.00, "slow", 1.2),
    ("PRD-1017", "Corrugated Shipping Box 16x12x10", "Packaging", "SUP-006", 2.40, "fast", 120.0),
    ("PRD-1018", "RFID Asset Tracking Tag (Pack 50)", "Warehouse Supplies", "SUP-002", 62.00, "medium", 9.5),
    ("PRD-1019", "Server Rack Cooling Fan Module", "Power & Cooling", "SUP-004", 88.00, "slow", 2.5),
    ("PRD-1020", "Anti-Static ESD Wrist Strap", "Safety Gear", "SUP-003", 7.50, "medium", 15.0),
    # More IT, Office & Supply Chain SKUs
    ("PRD-1021", "Mechanical Keyboard Enterprise", "IT Hardware", "SUP-002", 79.00, "medium", 13.0),
    ("PRD-1022", "SFP+ 10G Fiber Transceiver", "Networking", "SUP-004", 54.00, "medium", 10.0),
    ("PRD-1023", "Laser Toner Cartridge Black", "Office Supplies", "SUP-003", 84.00, "fast", 24.0),
    ("PRD-1024", "A4 Printer Paper Ream (500 Sheets)", "Office Supplies", "SUP-006", 6.20, "fast", 75.0),
    ("PRD-1025", "Surge Protector 8-Outlet Metal", "Power & Cooling", "SUP-001", 34.00, "medium", 16.0),
    ("PRD-1026", "4U Wall-Mount Network Cabinet", "Networking", "SUP-005", 245.00, "slow", 1.5),
    ("PRD-1027", "Digital Vernier Caliper 150mm", "MRO Parts", "SUP-001", 42.00, "slow", 2.8),
    ("PRD-1028", "Pallet Corner Protectors (Pack 100)", "Packaging", "SUP-006", 31.00, "medium", 11.0),
    ("PRD-1029", "Smart Temperature Data Logger", "Warehouse Supplies", "SUP-002", 95.00, "slow", 2.2),
    ("PRD-1030", "3M Particulate Respirator N95 (20)", "Safety Gear", "SUP-003", 27.50, "fast", 30.0),
    # Slow-moving & Zero-sales items
    ("PRD-1031", "Legacy Serial Console Cable DB9", "Networking", "SUP-005", 18.00, "zero", 0.0),
    ("PRD-1032", "Proprietary Tape Drive Cleaner", "Storage", "SUP-005", 64.00, "zero", 0.0),
    ("PRD-1033", "Spare Crane Pendant Controller", "MRO Parts", "SUP-005", 410.00, "zero", 0.0),
    ("PRD-1034", "Dot Matrix Continuous Ribbon", "Office Supplies", "SUP-004", 11.50, "zero", 0.0),
    ("PRD-1035", "High-Voltage Arc Flash Visor", "Safety Gear", "SUP-004", 155.00, "slow", 0.8),
    ("PRD-1036", "Enterprise Wi-Fi 6E Access Point", "Networking", "SUP-002", 310.00, "medium", 7.5),
    ("PRD-1037", "Industrial Floor Marking Tape", "Warehouse Supplies", "SUP-006", 19.50, "medium", 12.5),
    ("PRD-1038", "LTO-9 Ultrium Data Cartridge", "Storage", "SUP-004", 98.00, "slow", 2.0),
    ("PRD-1039", "AC Servo Motor Coupling 24mm", "MRO Parts", "SUP-005", 76.00, "slow", 1.4),
    ("PRD-1040", "Steel Strapping Tensioner Tool", "Packaging", "SUP-001", 115.00, "slow", 1.6),
    # Additional SKUs to reach 60 products -> 600+ rows
    ("PRD-1041", "Laptop Privacy Screen 14in", "IT Hardware", "SUP-003", 39.00, "medium", 10.5),
    ("PRD-1042", "Dual-Monitor VESA Desk Arm", "IT Hardware", "SUP-001", 89.00, "medium", 8.0),
    ("PRD-1043", "PoE+ Injector 30W Industrial", "Networking", "SUP-004", 44.00, "medium", 9.0),
    ("PRD-1044", "Rackmount PDU 12-Outlet 20A", "Power & Cooling", "SUP-005", 175.00, "slow", 3.2),
    ("PRD-1045", "Bubble Cushioning Wrap Roll 24in", "Packaging", "SUP-006", 28.00, "fast", 35.0),
    ("PRD-1046", "Steel-Toe Work Boots Size 10", "Safety Gear", "SUP-001", 118.00, "slow", 3.5),
    ("PRD-1047", "Warehouse Magnetic Bin Labels", "Warehouse Supplies", "SUP-003", 21.00, "medium", 14.0),
    ("PRD-1048", "SSD External Rugged 2TB", "Storage", "SUP-002", 165.00, "medium", 9.5),
    ("PRD-1049", "DIN Rail Power Supply 24V 5A", "Electrical", "SUP-004", 58.00, "slow", 3.0),
    ("PRD-1050", "Heavy-Duty Packing Tape (36 Rolls)", "Packaging", "SUP-006", 46.00, "fast", 42.0),
    ("PRD-1051", "Webcam 1080p Conference Pro", "IT Hardware", "SUP-002", 68.00, "medium", 11.5),
    ("PRD-1052", "Noise-Canceling Headset USB", "IT Hardware", "SUP-003", 92.00, "fast", 20.0),
    ("PRD-1053", "Fireproof Document Safe Box", "Office Supplies", "SUP-005", 220.00, "slow", 1.1),
    ("PRD-1054", "Spill Containment Tray 4-Drum", "Safety Gear", "SUP-005", 325.00, "slow", 0.9),
    ("PRD-1055", "PLC Ethernet Communication Module", "Electrical", "SUP-004", 460.00, "zero", 0.0),
    ("PRD-1056", "Thermal Transfer Ribbon Wax 110mm", "Warehouse Supplies", "SUP-006", 15.00, "fast", 38.0),
    ("PRD-1057", "Fiber Optic Patch Cord LC-LC 3m", "Networking", "SUP-001", 16.00, "medium", 18.0),
    ("PRD-1058", "Industrial Vacuum HEPA Filter", "MRO Parts", "SUP-001", 52.00, "slow", 2.6),
    ("PRD-1059", "Smart UPS Network Mgmt Card", "Power & Cooling", "SUP-002", 195.00, "slow", 1.9),
    ("PRD-1060", "Kraft Void Fill Paper Roll", "Packaging", "SUP-006", 33.00, "fast", 29.0),
]


def generate_inventory_dataset(
    output_csv: Path,
    raw_csv: Path,
    seed: int = 42,
    periods_per_product: int = 10,
) -> pd.DataFrame:
    """
    Generate >= 600 realistic inventory and sales records with deliberate anomalies.

    Each product receives 10 observation periods over the last 90 days so that
    average/max daily demand and average/max lead time can be computed cleanly,
    plus deliberate edge cases (zero sales, negative stock, zero stock, missing
    values, and duplicate records).
    """
    rng = np.random.default_rng(seed)
    sup_map = {s["supplier_id"]: s for s in SUPPLIERS}
    end_date = date(2026, 12, 1)
    rows: list[dict] = []

    # Assign deterministic stock health archetypes so dashboard & alerts show rich variety
    out_of_stock_ids = {"PRD-1002", "PRD-1007", "PRD-1011", "PRD-1017", "PRD-1030", "PRD-1052"}
    negative_stock_ids = {"PRD-1005", "PRD-1014", "PRD-1023", "PRD-1045"}
    low_stock_ids = {
        "PRD-1001", "PRD-1003", "PRD-1004", "PRD-1008", "PRD-1009",
        "PRD-1010", "PRD-1012", "PRD-1018", "PRD-1021", "PRD-1024",
        "PRD-1036", "PRD-1041", "PRD-1050", "PRD-1056",
    }

    for idx, (pid, pname, cat, sid, price, velocity, base_sales) in enumerate(PRODUCT_CATALOG):
        sup = sup_map[sid]
        primary_wh = WAREHOUSES[idx % len(WAREHOUSES)]
        # Initial healthy baseline stock
        baseline_stock = max(int(base_sales * (sup["base_lt"] + 14)), 25)

        for p in range(periods_per_product):
            obs_date = end_date - timedelta(days=(periods_per_product - 1 - p) * 9)
            restock_offset = int(rng.integers(2, 18))
            last_restock = obs_date - timedelta(days=restock_offset)

            if velocity == "zero":
                daily_sales = 0.0
            else:
                noise = rng.normal(1.0, 0.28)
                # Add realistic demand spike on 1-2 periods
                spike = 1.65 if p in (4, 8) and idx % 3 == 0 else 1.0
                daily_sales = round(max(0.0, base_sales * noise * spike), 2)

            lead_time = int(max(1, sup["base_lt"] + rng.integers(-1, sup["lt_spread"] + 1)))

            # Reorder level heuristic from legacy ERP (to contrast with optimized ROP)
            legacy_reorder = int(round(max(10, base_sales * sup["base_lt"] * 1.15)))

            # Stock trajectory: latest period reflects current operational health
            if p == periods_per_product - 1:
                if pid in out_of_stock_ids:
                    curr_stock = 0
                elif pid in negative_stock_ids:
                    curr_stock = -int(rng.integers(3, 19))
                elif pid in low_stock_ids:
                    curr_stock = int(max(1, round(base_sales * sup["base_lt"] * rng.uniform(0.35, 0.85))))
                else:
                    curr_stock = int(max(15, round(base_sales * (sup["base_lt"] + rng.uniform(8, 20))) + 20))
            else:
                curr_stock = int(max(5, baseline_stock + rng.integers(-int(baseline_stock * 0.35), int(baseline_stock * 0.45))))

            order_qty = int(max(10, round(max(base_sales, 2.0) * 14 / 5) * 5))
            wh = primary_wh if rng.random() > 0.15 else WAREHOUSES[(idx + p) % len(WAREHOUSES)]

            rows.append(
                {
                    "product_id": pid,
                    "product_name": pname,
                    "category": cat,
                    "supplier_id": sid,
                    "supplier_name": sup["supplier_name"],
                    "current_stock": float(curr_stock),
                    "reorder_level": float(legacy_reorder),
                    "daily_sales": daily_sales,
                    "lead_time_days": float(lead_time),
                    "unit_price": price,
                    "order_quantity": float(order_qty),
                    "last_restock_date": last_restock.isoformat(),
                    "record_date": obs_date.isoformat(),
                    "warehouse_location": wh,
                }
            )

    df = pd.DataFrame(rows)

    # Deliberately introduce realistic data-quality issues (documented in audit report)
    # 1. Additional historical negative stock anomalies (4 earlier records)
    neg_indices = [15, 112, 245, 388]
    for ni in neg_indices:
        df.loc[ni, "current_stock"] = -float(rng.integers(2, 15))

    # 2. Missing values across key columns
    for mi in [22, 87, 154, 219, 311, 427, 503, 578]:
        df.loc[mi, "lead_time_days"] = np.nan
    for mi in [44, 168, 289, 412, 535]:
        df.loc[mi, "daily_sales"] = np.nan
    for mi in [71, 260, 490]:
        df.loc[mi, "unit_price"] = np.nan
    for mi in [95, 333, 466, 551]:
        df.loc[mi, "warehouse_location"] = np.nan
    for mi in [130, 375]:
        df.loc[mi, "last_restock_date"] = np.nan

    # 3. Exact duplicate records (10 rows)
    exact_dups = df.iloc[[10, 55, 102, 189, 234, 301, 367, 444, 512, 588]].copy()

    # 4. Key-conflicting duplicate records (5 rows: same product_id + record_date + warehouse_location, slightly different qty/sales)
    key_dups = df.iloc[[25, 140, 275, 405, 520]].copy()
    key_dups["daily_sales"] = (key_dups["daily_sales"].fillna(5.0) + 3.0).round(2)
    key_dups["current_stock"] = key_dups["current_stock"] + 4.0

    df_final = pd.concat([df, exact_dups, key_dups], ignore_index=True)

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    raw_csv.parent.mkdir(parents=True, exist_ok=True)
    df_final.to_csv(output_csv, index=False)
    df_final.to_csv(raw_csv, index=False)
    return df_final


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    df_out = generate_inventory_dataset(
        output_csv=root / "data" / "sample_inventory.csv",
        raw_csv=root / "data" / "raw" / "raw_inventory_sales.csv",
    )
    print(f"Generated {len(df_out)} records across {df_out['product_id'].nunique()} products.")

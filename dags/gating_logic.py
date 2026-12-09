from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("DATA_DIR", ROOT / "data"))
OUTPUT_DIR = Path(os.environ.get("OUTPUT_DIR", ROOT / "output"))
DB_PATH = Path(os.environ.get("DB_PATH", DATA_DIR / "supply_chain.db"))

SHORTAGE_SQL = """
SELECT
    b.part_id,
    b.part_name,
    b.qty_per_car,
    p.week,
    p.cars_planned,
    p.cars_planned * b.qty_per_car AS qty_needed,
    COALESCE(i.on_hand, 0) AS on_hand,
    COALESCE(o.arriving_qty, 0) AS arriving_qty,
    COALESCE(i.on_hand, 0) + COALESCE(o.arriving_qty, 0) AS qty_supply,
    MAX(
        p.cars_planned * b.qty_per_car
        - (COALESCE(i.on_hand, 0) + COALESCE(o.arriving_qty, 0)),
        0
    ) AS qty_short,
    CAST(
        (COALESCE(i.on_hand, 0) + COALESCE(o.arriving_qty, 0))
        / b.qty_per_car AS INTEGER
    ) AS max_cars
FROM bom AS b
CROSS JOIN build_plan AS p
LEFT JOIN inventory AS i ON i.part_id = b.part_id
LEFT JOIN open_po AS o ON o.part_id = b.part_id
ORDER BY qty_short DESC, max_cars ASC
"""


# rebuild the database from the input csvs
def load_csvs() -> str:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    try:
        for csv_name, table in (
            ("build_plan.csv", "build_plan"),
            ("bom.csv", "bom"),
            ("inventory.csv", "inventory"),
            ("open_po.csv", "open_po"),
        ):
            path = DATA_DIR / csv_name
            pd.read_csv(path).to_sql(table, conn, index=False, if_exists="replace")
        conn.commit()
    finally:
        conn.close()
    return str(DB_PATH)


# run the query and flag the limiting parts
def run_sql_report() -> str:
    conn = sqlite3.connect(DB_PATH)
    try:
        report = pd.read_sql_query(SHORTAGE_SQL, conn)
        min_cars = int(report["max_cars"].min())
        report["is_gate"] = report["max_cars"].eq(min_cars).map({True: "YES", False: ""})
        report.to_sql("gating_report", conn, index=False, if_exists="replace")
        conn.commit()
    finally:
        conn.close()
    return str(DB_PATH)


# write the csv and log the gate
def export_csv() -> str:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        report = pd.read_sql_query(
            "SELECT * FROM gating_report ORDER BY qty_short DESC, max_cars ASC",
            conn,
        )
    finally:
        conn.close()

    out_path = OUTPUT_DIR / "gating_report.csv"
    report.to_csv(out_path, index=False)

    gate = report.loc[report["is_gate"] == "YES"].iloc[0]
    print(
        f"Gate: {gate['part_name']} ({gate['part_id']}) — "
        f"short {int(gate['qty_short'])} units, "
        f"caps the build at {int(gate['max_cars'])} cars"
    )
    return str(out_path)


# run the report without airflow
def run_all() -> str:
    load_csvs()
    run_sql_report()
    return export_csv()


if __name__ == "__main__":
    print(run_all())

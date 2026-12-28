"""Step 3: create the MySQL schema, load the raw rows and run the SQL transformations."""
from __future__ import annotations

import time
from pathlib import Path

import pandas as pd
from sqlalchemy import Connection

from src.config import PROCESSED, ROOT, engine, rules
from src.data_processing.clean import EXCLUDED, PRODUCT_PARQUET

DEPARTMENTS = {1: "Sales", 2: "Marketing", 3: "Operations", 4: "Technology", 5: "General and Administration"}
SCENARIOS = {1: ("Base", "Approved plan assumptions"), 2: ("Upside", "Stronger demand and pricing"),
             3: ("Downside", "Weaker demand and higher costs")}
# class: (P&L line, counts in net revenue, department that owns the cost)
LEDGER = {
    "SALE": ("Gross merchandise sales", True, None), "RETURN": ("Returns", True, None),
    "SHIPPING": ("Shipping income", True, None), "DISCOUNT": ("Discounts", True, None),
    "MANUAL_ADJ": ("Manual adjustments", True, None),
    "MARKETPLACE_FEE": ("Marketplace fees", False, 1), "COMMISSION": ("Commission", False, 1),
    "SAMPLES": ("Samples", False, 2), "BANK_CHARGE": ("Bank charges", False, 5),
    "BAD_DEBT": ("Bad debt", False, 5),
}


def run_script(conn: Connection, path: Path, **params: str) -> None:
    sql = path.read_text()
    for key, value in params.items():
        sql = sql.replace("{" + key + "}", value)
    lines = [ln.split("-- ")[0] for ln in sql.splitlines()]  # comments may contain semicolons
    # A plain cursor leaves % signs in the SQL alone.
    with conn.connection.cursor() as cursor:
        for statement in "\n".join(lines).split(";"):
            if statement.strip():
                cursor.execute(statement)


def seed(conn: Connection) -> None:
    cfg = rules()

    def put(table: str, rows: list[dict]) -> None:
        pd.DataFrame(rows).to_sql(table, conn, if_exists="append", index=False)

    put("dim_department", [{"department_id": k, "department_name": v} for k, v in DEPARTMENTS.items()])
    put("dim_scenario", [{"scenario_id": k, "scenario_name": n, "description": d} for k, (n, d) in SCENARIOS.items()])
    put("dim_record_class",
        [{"record_class": c, "pnl_line": line, "in_net_revenue": rev, "is_included": True, "department_id": dep,
          "reason": None} for c, (line, rev, dep) in LEDGER.items()]
        + [{"record_class": c, "pnl_line": "Excluded", "in_net_revenue": False, "is_included": False,
            "department_id": None, "reason": why} for c, why in EXCLUDED.items()])
    put("ref_special_code",
        [{"code": c, "match_type": "EXACT", "record_class": k} for c, k in cfg["special_codes"].items()]
        + [{"code": c, "match_type": "PREFIX", "record_class": k} for c, k in cfg["special_prefixes"].items()])
    put("ref_linked_correction", [
        {"invoice_no": f[f"{side}_invoice"], "code": f[f"{side}_code"], "reason": f["reason"]}
        for f in cfg["linked_corrections"] for side in ("sale", "reversal")])
    put("financial_assumption", [{
        "assumption_key": "gbp_usd_rate", "value": cfg["currency"]["gbp_usd_rate"], "unit": "USD per GBP",
        "data_label": "SIMULATED", "source": "Constant rate: mean of " + cfg["currency"]["rate_source"]}])
    products = pd.read_parquet(PRODUCT_PARQUET).rename(columns={"code": "stock_code", "name": "product_name"})
    products.to_sql("dim_product", conn, if_exists="append", index=False, chunksize=2000, method="multi")


def build(raw: pd.DataFrame) -> None:
    csv = PROCESSED / "staging.csv"
    raw.reset_index(drop=True).rename_axis("raw_id").rename(index=lambda i: i + 1).to_csv(
        csv, na_rep="NULL", lineterminator="\n", date_format="%Y-%m-%d %H:%M:%S")
    folder = ROOT / "database" / "ingestion"
    with engine().connect() as conn:
        steps = [
            ("schema", lambda: run_script(conn, ROOT / "database" / "schema.sql")),
            ("seed reference tables", lambda: seed(conn)),
            ("load raw rows", lambda: run_script(conn, folder / "01_load_staging.sql", csv_path=str(csv))),
            ("clean", lambda: run_script(conn, folder / "02_clean.sql")),
            ("transform", lambda: run_script(conn, folder / "03_transform.sql")),
            ("views", lambda: run_script(conn, folder / "04_views.sql")),
        ]
        for name, step in steps:
            start = time.time()
            step()
            conn.commit()
            print(f"  {name:<24}{time.time() - start:6.1f}s", flush=True)
    csv.unlink()

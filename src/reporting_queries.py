"""Run the SQL library:  python -m src.reporting_queries [name-part]"""
from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from src.config import ROOT, engine

FOLDER = ROOT / "database" / "queries"


def run_query(name: str, conn_engine=None) -> pd.DataFrame:
    sql = next(FOLDER.glob(f"{name}*.sql")).read_text()
    with (conn_engine or engine()).connect() as conn, conn.connection.cursor() as cur:
        cur.execute(sql.replace(";", "") if sql.count(";") > 1 else sql)
        return pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])


def run_all(part: str = "") -> dict[str, pd.DataFrame]:
    names = sorted(p.stem for p in FOLDER.glob("*.sql") if part in p.stem)
    eng = engine()
    with ThreadPoolExecutor(max_workers=4) as pool:  # independent reads, so run four at once
        return dict(zip(names, pool.map(lambda n: run_query(n, eng), names)))


if __name__ == "__main__":
    pd.set_option("display.width", 220, "display.max_columns", 20, "display.max_colwidth", 45)
    for name, table in run_all(sys.argv[1] if len(sys.argv) > 1 else "").items():
        print(f"\n=== {name} ===\n{table.to_string(index=False)}")

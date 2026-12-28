"""Recalculate the workbook in LibreOffice and compare every statement line with Python."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import openpyxl
import pandas as pd

from src.reporting.excel_model import NAMES, Model

LINES = {"I": ["gross_sales", "returns", "discounts", "shipping_income", "net_revenue", "cogs", "gross_profit", "opex", "ebitda",
               "depreciation", "ebit", "interest", "tax", "net_income"],
         "S": ["cash", "receivables", "inventory", "ppe_net", "total_assets", "payables", "accrued", "tax_payable", "loan",
               "total_liabilities", "retained_earnings"],
         "F": ["cfo", "cfi", "cff"]}


def soffice() -> str | None:
    return os.environ.get("SOFFICE") or shutil.which("soffice")


def recalculated(path: Path):
    """The workbook with formulas evaluated. The original file is not touched."""
    with tempfile.TemporaryDirectory() as tmp:
        # own profile folder, so several checks can run at once
        subprocess.run([soffice(), f"-env:UserInstallation=file://{tmp}/profile", "--headless", "--convert-to", "xlsx",
                        "--outdir", f"{tmp}/out", str(path)], check=True, capture_output=True, timeout=120)
        return openpyxl.load_workbook(Path(tmp) / "out" / path.name, data_only=True)


def largest_gap(book, model: Model, block: int, statements: pd.DataFrame) -> float:
    gap = 0.0
    for sheet, keys in LINES.items():
        ws = book[NAMES[sheet]]
        for k in keys:
            for m in range(1, 13):
                gap = max(gap, abs(ws[f"{model.col(block, m)}{model.row[sheet, k]}"].value - statements.at[m, k]))
    return gap


def errors(book) -> list[str]:
    return [f"{ws.title}!{c.coordinate}={c.value}" for ws in book for r in ws.iter_rows() for c in r
            if isinstance(c.value, str) and c.value.startswith("#")]

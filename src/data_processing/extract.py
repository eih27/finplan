"""Step 1: read the UCI workbook once and cache it as Parquet, unchanged.

Every raw row gets a stable `source_row_id` (sheet + Excel row number) so any
later decision about a row can be traced back to the original spreadsheet.
"""
from __future__ import annotations

import hashlib
import urllib.request
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DOWNLOAD_DIR = ROOT / "data" / "raw" / "uci_download"
ZIP_PATH = DOWNLOAD_DIR / "online_retail_ii.zip"
XLSX_PATH = DOWNLOAD_DIR / "online_retail_II.xlsx"
RAW_PARQUET = ROOT / "data" / "raw" / "transactions_raw.parquet"

URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
SHA256 = "572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb"
SHEETS = {"Year 2009-2010": "A", "Year 2010-2011": "B"}
COLUMNS = {
    "Invoice": "invoice_no", "StockCode": "stock_code", "Description": "description",
    "Quantity": "quantity", "InvoiceDate": "invoice_ts", "Price": "unit_price",
    "Customer ID": "customer_id", "Country": "country",
}


def download() -> Path:
    """Fetch the zip if missing, and check it is the exact file we analysed."""
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    if not ZIP_PATH.exists():
        urllib.request.urlretrieve(URL, ZIP_PATH)
    digest = hashlib.sha256(ZIP_PATH.read_bytes()).hexdigest()
    if digest != SHA256:
        raise ValueError(f"Dataset checksum differs from the analysed version: {digest}")
    if not XLSX_PATH.exists():
        with zipfile.ZipFile(ZIP_PATH) as z:
            z.extract("online_retail_II.xlsx", DOWNLOAD_DIR)
    return XLSX_PATH


def _read_sheet(sheet: str) -> pd.DataFrame:
    df = pd.read_excel(XLSX_PATH, sheet_name=sheet, engine="calamine",
                       dtype={"Invoice": str, "StockCode": str, "Description": str})
    df = df.rename(columns=COLUMNS)[list(COLUMNS.values())]
    df.insert(0, "source_sheet", sheet)
    # +2: Excel rows start at 1 and row 1 is the header.
    df.insert(0, "source_row_id", [f"{SHEETS[sheet]}{i + 2}" for i in range(len(df))])
    return df


def extract(force: bool = False) -> pd.DataFrame:
    if RAW_PARQUET.exists() and not force:
        return pd.read_parquet(RAW_PARQUET)
    download()
    with ProcessPoolExecutor(max_workers=2) as pool:
        raw = pd.concat(pool.map(_read_sheet, SHEETS), ignore_index=True)
    raw["invoice_ts"] = pd.to_datetime(raw["invoice_ts"])
    raw["customer_id"] = raw["customer_id"].astype("Int64")
    raw.to_parquet(RAW_PARQUET, index=False)
    return raw


if __name__ == "__main__":
    df = extract(force=True)
    print(f"{len(df):,} raw rows cached to {RAW_PARQUET}")

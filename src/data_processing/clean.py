"""Step 2: give every raw row a finance class. No row is ever dropped silently.

Output keeps all raw rows and adds:
  record_class  what the row is (SALE, RETURN, SHIPPING, BAD_DEBT, DUPLICATE_LINE ...)
  is_included   False = kept in the exclusion log, never counted in any total
  amount_usd    quantity x GBP price x the constant exchange rate
"""
from __future__ import annotations

import re

import pandas as pd

from src.config import PROCESSED, rules

CLEAN_PARQUET = PROCESSED / "transactions_classified.parquet"
PRODUCT_PARQUET = PROCESSED / "products.parquet"

# What makes two rows "the same row"
IDENTITY = ["invoice_no", "stock_code", "description", "quantity",
            "invoice_ts", "unit_price", "customer_id", "country"]

EXCLUDED = {
    "DUPLICATE_SHEET": "Same rows appear in both yearly sheets (1-9 Dec 2010)",
    "DUPLICATE_LINE": "Identical in every field to an earlier row in the same sheet",
    "TEST": "Test product codes",
    "ZERO_PRICE": "Price is zero: stock write-offs and notes, no revenue effect",
    "GIFT_VOUCHER": "Voucher sales are a liability until redeemed, not revenue",
    "REVERSED_ORDER": "Order cancelled in full the same day: an entry error, not a sale and return",
}
NET_REVENUE = ["SALE", "RETURN", "SHIPPING", "DISCOUNT", "MANUAL_ADJ"]
OBSERVED_COSTS = ["MARKETPLACE_FEE", "BANK_CHARGE", "COMMISSION", "BAD_DEBT", "SAMPLES"]


def _reversal_pairs(df: pd.DataFrame) -> pd.Index:
    """Rows where a sale and its full cancellation happened on the same day.

    The nth sale is matched to the nth cancellation of the same customer, product,
    price and size, so one cancellation can never cancel two sales.
    """
    m = df[df["record_class"].isin(["SALE", "RETURN"]) & df["customer_id"].notna()].copy()
    m["size"] = m["quantity"].abs()
    m["day"] = m["invoice_ts"].dt.normalize()
    key = ["customer_id", "code", "unit_price", "size", "day"]
    m = m.sort_values(["invoice_ts", "raw_id"])
    m["nth"] = m.groupby(key + ["record_class"]).cumcount()
    cols = key + ["nth", "raw_id", "invoice_ts"]
    pairs = m.loc[m["record_class"] == "SALE", cols].merge(
        m.loc[m["record_class"] == "RETURN", cols], on=key + ["nth"], suffixes=("_s", "_r"))
    pairs = pairs[pairs["invoice_ts_r"] >= pairs["invoice_ts_s"]]
    return pd.Index(pd.concat([pairs["raw_id_s"], pairs["raw_id_r"]]))


def classify(raw: pd.DataFrame) -> pd.DataFrame:
    cfg = rules()
    df = raw.reset_index(drop=True).copy()
    df["raw_id"] = df.index + 1
    df["code"] = df["stock_code"].str.strip().str.upper()
    is_cancel = df["invoice_no"].str.startswith("C")

    # Later assignments win, so the order runs from the weakest rule to the strongest.
    df["record_class"] = "SALE"
    df.loc[is_cancel, "record_class"] = "RETURN"
    special = df["code"].map(cfg["special_codes"])
    df["record_class"] = special.fillna(df["record_class"])
    for prefix, cls in cfg["special_prefixes"].items():
        df.loc[df["code"].str.startswith(prefix), "record_class"] = cls
    df.loc[df["unit_price"] == 0, "record_class"] = "ZERO_PRICE"

    df.loc[df.duplicated(["source_sheet"] + IDENTITY), "record_class"] = "DUPLICATE_LINE"
    # The sheets overlap: drop the earlier sheet's copy of any invoice also in the later sheet.
    sheets = sorted(df["source_sheet"].unique())
    if len(sheets) == 2:
        in_later = df.loc[df["source_sheet"] == sheets[1], "invoice_no"].unique()
        overlap = (df["source_sheet"] == sheets[0]) & df["invoice_no"].isin(in_later)
        df.loc[overlap, "record_class"] = "DUPLICATE_SHEET"

    df.loc[df["raw_id"].isin(_reversal_pairs(df)), "record_class"] = "REVERSED_ORDER"
    for fix in cfg["linked_corrections"]:
        hit = (((df["invoice_no"] == fix["sale_invoice"]) & (df["code"] == fix["sale_code"]))
               | ((df["invoice_no"] == fix["reversal_invoice"]) & (df["code"] == fix["reversal_code"])))
        df.loc[hit, "record_class"] = "REVERSED_ORDER"

    df["is_included"] = ~df["record_class"].isin(EXCLUDED)
    df["amount_gbp"] = df["quantity"] * df["unit_price"]
    df["amount_usd"] = df["amount_gbp"] * cfg["currency"]["gbp_usd_rate"]
    df["month"] = df["invoice_ts"].dt.to_period("M").dt.to_timestamp()
    return df


def categorise(name: str) -> str:
    words = set(re.findall(r"[A-Z0-9'\-]+", name.upper()))
    for cat in rules()["product_categories"]:
        if words & set(cat["words"]):
            return cat["name"]
    return rules()["default_category"]


def product_table(df: pd.DataFrame) -> pd.DataFrame:
    """One row per merchandise code, named by its most common description."""
    m = df[df["record_class"].isin(["SALE", "RETURN"])]
    names = (m.assign(name=m["description"].str.strip()).dropna(subset=["name"])
             .groupby(["code", "name"]).size().rename("n").reset_index()
             .sort_values(["code", "n", "name"], ascending=[True, False, True])
             .drop_duplicates("code"))
    out = m[["code"]].drop_duplicates().merge(names[["code", "name"]], on="code", how="left")
    out["name"] = out["name"].fillna("(no description)")
    out["category"] = out["name"].map(categorise)
    return out.sort_values("code", ignore_index=True)


def load_classified(columns: list[str] | None = None) -> pd.DataFrame:
    return pd.read_parquet(CLEAN_PARQUET, columns=columns)


def run(raw: pd.DataFrame) -> pd.DataFrame:
    df = classify(raw)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    df.to_parquet(CLEAN_PARQUET, index=False, compression="zstd", compression_level=9)     # small enough to keep in git
    product_table(df).to_parquet(PRODUCT_PARQUET, index=False)
    return df


if __name__ == "__main__":
    from src.data_processing.extract import extract
    d = run(extract())
    print(d.groupby(["is_included", "record_class"]).agg(rows=("raw_id", "size"), usd=("amount_usd", "sum")).round(2))
    p = pd.read_parquet(PRODUCT_PARQUET)
    s = d[d.record_class.eq("SALE")].merge(p, on="code").groupby("category").amount_usd.sum()
    print(len(p), "products"); print((s / s.sum()).round(3).sort_values(ascending=False))
    rev = d[d.record_class.eq("REVERSED_ORDER") & (d.quantity > 0)].nlargest(5, "amount_usd")
    print(rev[["invoice_no", "code", "quantity", "amount_usd"]])
    print("max price decimals ok:", ((d.unit_price * 10000).round() - d.unit_price * 10000).abs().max() < 1e-4)

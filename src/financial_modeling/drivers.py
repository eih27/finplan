"""Observed commercial drivers by fiscal month, plus the simulated unit cost of each product."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import pandas as pd
import yaml

from src.config import ROOT
from src.data_processing.clean import OBSERVED_COSTS, PRODUCT_PARQUET, load_classified

YEARS = (2010, 2011)
MONTHS = range(1, 13)
COST_NAMES = {"MARKETPLACE_FEE": "marketplace_fees", "BANK_CHARGE": "bank_charges",
              "COMMISSION": "commission", "BAD_DEBT": "bad_debt", "SAMPLES": "samples"}


@lru_cache
def assumptions() -> dict:
    return yaml.safe_load((ROOT / "config" / "assumptions.yaml").read_text())


CATEGORIES = list(assumptions()["cost_ratio_of_list_price"])


@dataclass(frozen=True)
class YearDrivers:
    """What happened in one fiscal year. Rows are fiscal months 1-12."""
    units: pd.DataFrame        # by category
    sales: pd.DataFrame        # gross sales by category
    cogs: pd.DataFrame         # gross cost of sales by category (simulated unit cost x observed units)
    monthly: pd.DataFrame      # returns, discounts, shipping_income, orders, customers, cogs_recovered, observed costs


@lru_cache
def lines() -> pd.DataFrame:
    """Included rows from the two complete fiscal years."""
    df = load_classified(["raw_id", "invoice_no", "code", "record_class", "quantity", "amount_usd", "unit_price",
                          "customer_id", "country", "month", "is_included"])
    df = df[df["is_included"] & (df["month"] <= "2011-11-01")].drop(columns="is_included")
    df["fm"] = (df["month"].dt.month % 12 + 1).astype("int16")
    df["fy"] = (df["month"].dt.year + (df["fm"] == 1)).astype("int16")
    df = df.drop(columns="month").merge(pd.read_parquet(PRODUCT_PARQUET), on="code", how="left")
    # repeated text stored once: keeps the app small enough for a free host
    return df.astype({c: "category" for c in ("invoice_no", "record_class", "country", "name")})


@lru_cache
def product_costs() -> pd.DataFrame:
    """SIMULATED unit cost per product and year, from its observed list price."""
    a = assumptions()
    sale = lines().query("record_class == 'SALE'")
    # list price in USD per unit; amount/quantity avoids re-applying the exchange rate
    sale = sale.assign(price_usd=sale["amount_usd"] / sale["quantity"])
    lst = sale.groupby(["code", "category", "fy"])["price_usd"].median().unstack("fy").reset_index()
    ratio = lst["category"].map(a["cost_ratio_of_list_price"])
    up = 1 + a["cases"]["actual_2011"]["unit_cost_increase"]
    out = lst[["code", "category"]].copy()
    out["list_price"] = lst[2010].fillna(lst[2011])
    out[2010] = ratio * out["list_price"]
    # Products first sold in FY2011 are priced at FY2011 cost already.
    out[2011] = out[2010].where(lst[2010].isna(), out[2010] * up)
    return out.set_index("code")


@lru_cache
def costed_lines() -> pd.DataFrame:
    """Sales and return lines with their simulated cost."""
    m = lines().query("record_class in ['SALE', 'RETURN']").copy()
    cost = product_costs()[list(YEARS)].stack().rename("unit_cost").rename_axis(["code", "fy"]).reset_index()
    m = m.merge(cost, on=["code", "fy"], how="left")
    # Codes that were only ever returned have no sale price to cost from.
    m["unit_cost"] = m["unit_cost"].fillna(0.0)
    m["cost_usd"] = m["quantity"] * m["unit_cost"]
    return m


@lru_cache
def observed_year(fy: int) -> YearDrivers:
    ln = lines()[lines()["fy"] == fy]
    m = costed_lines()[costed_lines()["fy"] == fy]
    sale, ret = m[m["record_class"] == "SALE"], m[m["record_class"] == "RETURN"]

    def by_cat(col: str) -> pd.DataFrame:
        return (sale.pivot_table(index="fm", columns="category", values=col, aggfunc="sum")
                .reindex(index=MONTHS, columns=CATEGORIES).fillna(0.0).astype(float))

    def total(mask: pd.Series) -> pd.Series:
        return ln[mask].groupby("fm")["amount_usd"].sum().reindex(MONTHS, fill_value=0.0)

    cls = ln["record_class"]
    keep = assumptions()["returned_goods_resalable"]
    monthly = pd.DataFrame({
        "returns": total(cls == "RETURN"),
        "discounts": total(cls.isin(["DISCOUNT", "MANUAL_ADJ"])),
        "shipping_income": total(cls == "SHIPPING"),
        "orders": sale.groupby("fm")["invoice_no"].nunique().reindex(MONTHS, fill_value=0),
        "customers": sale.groupby("fm")["customer_id"].nunique().reindex(MONTHS, fill_value=0),
        "cogs_recovered": (-keep * ret.groupby("fm")["cost_usd"].sum()).reindex(MONTHS, fill_value=0.0),
        **{COST_NAMES[c]: -total(cls == c) for c in OBSERVED_COSTS},
    })
    return YearDrivers(by_cat("quantity"), by_cat("amount_usd"), by_cat("cost_usd"), monthly)

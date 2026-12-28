"""Product, customer and country contribution.

Direct costs: unit cost of goods, less returned stock put back.
Allocated variable costs: fulfillment by order line and unit, marketing and payment fees by net sales.
Not allocated: payroll, rent, software, professional fees, shipping income and the observed fees. No product causes them.
"""
from __future__ import annotations

from functools import lru_cache

import pandas as pd

from src.config import PROCESSED
from src.financial_modeling.drivers import assumptions, costed_lines, product_costs


@lru_cache
def contribution_lines(fy: int) -> pd.DataFrame:
    case, keep = assumptions()["cases"][f"actual_{fy}"], assumptions()["returned_goods_resalable"]
    m = costed_lines().query("fy == @fy").copy()
    sale = m["record_class"] == "SALE"
    m["gross_sales"], m["returns"] = m["amount_usd"].where(sale, 0.0), -m["amount_usd"].where(~sale, 0.0)
    m["units"] = m["quantity"].where(sale, 0)
    m["cogs"] = m["cost_usd"].where(sale, m["cost_usd"] * keep)
    # an order's handling cost is shared equally by its lines
    lines_in_order = m[sale].groupby(["fm", "invoice_no"])["raw_id"].transform("size")
    m["fulfillment"] = (case["fulfillment_per_order"] / lines_in_order).reindex(m.index).fillna(0.0) + m["units"] * case["fulfillment_per_unit"]
    m["selling"] = m["amount_usd"] * (case["marketing_pct"] + case["payment_processing_pct"])
    return m


def _summary(m: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    g = m.groupby(by)[["units", "gross_sales", "returns", "cogs", "fulfillment", "selling"]].sum()
    g["net_sales"] = g["gross_sales"] - g["returns"]
    g["gross_margin"] = g["net_sales"] - g["cogs"]
    g["contribution"] = g["gross_margin"] - g["fulfillment"] - g["selling"]
    net = g["net_sales"].where(g["net_sales"] > 0)
    g["asp"] = g["gross_sales"] / g["units"].where(g["units"] > 0)
    g["gross_margin_pct"], g["contribution_pct"] = g["gross_margin"] / net, g["contribution"] / net
    g["return_rate"] = g["returns"] / g["gross_sales"].where(g["gross_sales"] > 0)
    return g.sort_values("contribution", ascending=False)


def _pick(fy: int, country: str | None = None, category: str | None = None, through: int = 12) -> pd.DataFrame:
    """Lines for the year up to fiscal month `through`, for one country or category if given."""
    m = contribution_lines(fy)
    keep = m["fm"] <= through
    if country:
        keep &= m["country"] == country
    if category:
        keep &= m["category"] == category
    return m[keep]


@lru_cache
def products(fy: int = 2011, country: str | None = None, through: int = 12) -> pd.DataFrame:
    g = _summary(_pick(fy, country, through=through), ["code", "name", "category"]).reset_index().set_index("code")
    prior = _summary(_pick(fy - 1, country, through=through), ["code"]) if fy > 2010 else None
    g["price_realization"] = g["asp"] / product_costs()["list_price"]      # 1.0 = sold at list price
    if prior is not None:
        g["prior_net_sales"] = prior["net_sales"].reindex(g.index).fillna(0.0)
        g["growth"] = g["net_sales"] / g["prior_net_sales"].where(g["prior_net_sales"] > 0) - 1
        g["contribution_change"] = g["contribution"] - prior["contribution"].reindex(g.index).fillna(0.0)
        g["flag"] = flags(g)
    return g


def flags(g: pd.DataFrame) -> pd.Series:
    """One label per product; the first rule that fits wins."""
    big = g["net_sales"] >= g["net_sales"].quantile(0.90)
    median = g.loc[g["net_sales"] > 0, "contribution_pct"].median()
    out = pd.Series("", index=g.index)
    out[big & (g["growth"] > 0.25) & (g["contribution_pct"] >= median)] = "Growing and profitable"
    out[(g["price_realization"] < 0.80) & big] = "Pricing opportunity"
    out[(g["growth"] < -0.25) & (g["prior_net_sales"] >= g["prior_net_sales"].quantile(0.90))] = "Underperforming"
    out[big & (g["contribution_pct"] < median - 0.10)] = "High revenue, low margin"
    out[g["net_sales"].gt(0) & (g["contribution"] < 0)] = "Loses money"
    return out


def pricing_opportunity(floor: float = 0.80, through: int = 12) -> pd.DataFrame:
    """Extra sales if large, heavily discounted products were sold at `floor` of list price, with no volume loss."""
    g = products(2011, None, through)
    t = g[(g["price_realization"] < floor) & (g["net_sales"] >= g["net_sales"].quantile(0.90))].copy()
    t["uplift"] = t["gross_sales"] * (floor / t["price_realization"] - 1)
    return t.sort_values("uplift", ascending=False)


def customers(fy: int = 2011, country: str | None = None, category: str | None = None, through: int = 12) -> pd.DataFrame:
    m = _pick(fy, country, category, through)
    return _summary(m[m["customer_id"].notna()], ["customer_id"])


def countries(fy: int = 2011, category: str | None = None) -> pd.DataFrame:
    return _summary(_pick(fy, category=category), ["country"])


def concentration(s: pd.Series, tops=(1, 10, 50)) -> dict:
    """Share held by the largest names, plus the HHI (0-10,000; above 2,500 is highly concentrated)."""
    share = s.clip(lower=0).sort_values(ascending=False) / s.clip(lower=0).sum()
    return {**{f"top_{n}": float(share.iloc[:n].sum()) for n in tops}, "hhi": float((share ** 2).sum() * 10_000)}


if __name__ == "__main__":
    products().to_csv(PROCESSED / "product_profitability_fy2011.csv")

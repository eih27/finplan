"""Download Chipotle's reported figures from the SEC and save them by quarter:  python -m src.data.sec

Filings give nine months and the full year, so Q4 is the difference. Cash flows are reported year to date, so each quarter is
the change since the last one. Nothing is estimated. Lines the filings do not tag are the balance of a reported total.
"""
from __future__ import annotations

import json
import urllib.request
from datetime import date

import pandas as pd

from src.config import DATA

URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK0001058090.json"
FIRST, OUT = "2018Q1", DATA / "financials.csv"
FLOWS = {
    "revenue": ["Revenues"], "food": ["CostDirectMaterial", "FoodAndBeverageCostOfSales"], "labor": ["CostDirectLabor"], "occupancy": ["OccupancyNet"],
    "other_operating": ["OtherCostAndExpenseOperating"], "g_and_a": ["GeneralAndAdministrativeExpense"], "depreciation": ["DepreciationDepletionAndAmortization"],
    "pre_opening": ["PreOpeningCosts"], "total_costs": ["CostsAndExpenses"], "operating_income": ["OperatingIncomeLoss"],
    "tax": ["IncomeTaxExpenseBenefit"],
    "net_income": ["NetIncomeLoss"], "stock_comp": ["ShareBasedCompensation"], "cash_from_operations": ["NetCashProvidedByUsedInOperatingActivities"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment"], "cash_from_investing": ["NetCashProvidedByUsedInInvestingActivities"],
    "buybacks": ["PaymentsForRepurchaseOfCommonStock"], "cash_from_financing": ["NetCashProvidedByUsedInFinancingActivities"],
    "fx_on_cash": ["EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"],
    "change_in_cash": ["CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseIncludingExchangeRateEffect"]}
BALANCES = {
    "cash": ["CashAndCashEquivalentsAtCarryingValue"], "investments": ["MarketableSecuritiesCurrent", "HeldToMaturitySecuritiesCurrent"], "receivables": ["AccountsReceivableNetCurrent"],
    "inventory": ["InventoryNet"], "property": ["PropertyPlantAndEquipmentNet"], "lease_assets": ["OperatingLeaseRightOfUseAsset"], "total_assets": ["Assets"],
    "payables": ["AccountsPayableCurrent"], "accrued_payroll": ["EmployeeRelatedLiabilitiesCurrent"], "accrued_other": ["AccruedLiabilitiesCurrent"],
    "lease_current": ["OperatingLeaseLiabilityCurrent"], "lease_long_term": ["OperatingLeaseLiabilityNoncurrent"], "unearned": ["ContractWithCustomerLiabilityCurrent"],
    "total_liabilities": ["Liabilities"], "equity": ["StockholdersEquity"],
    "cash_and_restricted": ["CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"]}


def _series(facts: dict, tags: list[str]) -> dict[tuple[str, str], float]:
    """{(start, end): value}, taking the most recently filed figure and the first tag that has it."""
    out: dict = {}
    for tag in tags:
        found: dict = {}
        for x in sorted(facts.get(tag, {}).get("units", {}).get("USD", []), key=lambda x: x["filed"]):
            found[(x.get("start", ""), x["end"])] = float(x["val"])
        out = {**found, **out}
    return out


def _quarterly(s: dict, year: int) -> list[float | None]:
    ends = [f"{year}-03-31", f"{year}-06-30", f"{year}-09-30", f"{year}-12-31"]
    starts = [f"{year}-01-01", f"{year}-04-01", f"{year}-07-01", f"{year}-10-01"]
    ytd = [s.get((starts[0], e)) for e in ends]
    out = []
    for i in range(4):
        single, before = s.get((starts[i], ends[i])), ytd[i - 1] if i else 0.0
        if i and before is None and all(v is not None for v in out):
            before = sum(out)
        out.append(single if single is not None else ytd[i] - before if None not in (ytd[i], before) else None)
    return out


def build(facts: dict) -> pd.DataFrame:
    years = range(int(FIRST[:4]), date.today().year + 1)
    index = [f"{y}Q{q}" for y in years for q in range(1, 5)]
    flows = {k: [v for y in years for v in _quarterly(_series(facts, t), y)] for k, t in FLOWS.items()}
    ends = [f"{y}-{e}" for y in years for e in ("03-31", "06-30", "09-30", "12-31")]
    stocks = {k: [_series(facts, t).get(("", e)) for e in ends] for k, t in BALANCES.items()}
    df = pd.DataFrame({**flows, **stocks}, index=pd.Index(index, name="quarter"), dtype=float)
    df = df[df["revenue"].notna()]
    named = ["food", "labor", "occupancy", "other_operating", "g_and_a", "depreciation", "pre_opening"]
    df["impairment"] = df["total_costs"] - df[named].sum(axis=1, min_count=len(named))
    df["pretax_income"] = df["net_income"] + df["tax"]
    df["other_income"] = df["pretax_income"] - df["operating_income"]
    return df


def main() -> None:
    request = urllib.request.Request(URL, headers={"User-Agent": "research-script/1.0"})
    with urllib.request.urlopen(request, timeout=60) as r:
        facts = json.load(r)["facts"]["us-gaap"]
    df = build(facts)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, float_format="%.0f")
    print(f"Saved {len(df)} quarters, {df.index[0]} to {df.index[-1]}")


if __name__ == "__main__":
    main()

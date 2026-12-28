"""Every cross-system check in one table:  python -m src.validation  (also writes docs/validation_report.md)"""
from __future__ import annotations

import openpyxl
import pandas as pd

from src.budgeting.plan import budget_2011
from src.config import ROOT, engine
from src.data_processing.clean import EXCLUDED, NET_REVENUE, load_classified
from src.data_processing.extract import RAW_PARQUET
from src.financial_modeling.drivers import MONTHS, assumptions
from src.financial_modeling.engine import integrity_checks
from src.financial_modeling.history import actuals, opening_for
from src.forecasting.rolling import accuracy, best_method, history
from src.reporting.excel_model import NAMES, OUT, Model, title
from src.reporting_queries import run_query
from src.scenario_planning.scenarios import named
from src.variance_analysis.profitability import contribution_lines, products
from src.variance_analysis.variance import budget_vs_actual, category_pvm, ebitda_bridge

CENT = 0.01
LAST_RUN = ROOT / "reports" / "last_full_check.csv"      # so a hosted copy can say when the skipped checks last passed


def _row(area: str, check: str, gap: float, limit: float = CENT, unit: str = "$", note: str = "") -> dict:
    return {"Area": area, "Check": check, "Largest gap": f"{unit}{gap:,.2f}" if unit == "$" else f"{gap:,.0f} {unit}",
            "Result": "PASS" if gap <= limit else "FAIL", "Note": note}


def data_checks() -> list[dict]:
    df = load_classified(["source_row_id", "amount_gbp", "is_included", "record_class"])
    months = history().index
    if RAW_PARQUET.exists():
        raw = pd.read_parquet(RAW_PARQUET, columns=["source_row_id", "quantity", "unit_price"])
        out = [
            _row("Data", "Every raw row is kept exactly once", abs(len(raw) - df["source_row_id"].nunique()), 0, "rows", f"{len(raw):,} rows"),
            _row("Data", "Raw value = classified value (GBP)", abs((raw["quantity"] * raw["unit_price"]).sum() - df["amount_gbp"].sum())),
        ]
    else:
        out = [{"Area": "Data", "Check": "Raw file = cleaned file", "Largest gap": "", "Result": "NOT RUN", "Note": "The raw file is not on this machine"}]
    return out + [
        _row("Data", "Every excluded row has a documented reason", int((~df["is_included"] & ~df["record_class"].isin(EXCLUDED)).sum()), 0, "rows",
             f"{int((~df['is_included']).sum()):,} rows excluded"),
        _row("Data", "24 complete, consecutive months", abs(len(months) - 24) + abs(len(pd.date_range(months[0], months[-1], freq="MS")) - 24), 0, "months"),
    ]


def model_checks() -> list[dict]:
    cases = {"FY2010 actual": (actuals(2010), 2010), "FY2011 budget": (budget_2011().statements, 2011), "FY2011 actual": (actuals(2011), 2011),
             **{f"FY2012 {n}": (named(n).statements, 2012) for n in assumptions()["scenarios"]}}
    t = pd.DataFrame({n: integrity_checks(s, opening_for(fy))["largest_gap"] for n, (s, fy) in cases.items()})
    out = [_row("Statements", rule, gap, note=f"{len(cases)} cases, every month") for rule, gap in t.max(axis=1).items()]

    bridge, pvm, v = 0.0, 0.0, None
    for months in [None, *([m] for m in MONTHS)]:
        b, p, v = ebitda_bridge(months), category_pvm(months), budget_vs_actual(months)
        bridge = max(bridge, abs(b.iloc[:-1].sum() - b.iloc[-1]))
        pvm = max(pvm, abs(p["sales"]["total"].sum() - v.at["gross_sales", "variance"]))
    out.append(_row("Variance", "EBITDA bridge steps add up", bridge, note="Full year and each month"))
    out.append(_row("Variance", "Volume + mix + price = sales variance", pvm, note="Full year and each month"))
    lines = contribution_lines(2011)
    out.append(_row("Profitability", "Products add up to total net sales", abs(products()["net_sales"].sum() - lines["amount_usd"].sum())))
    return out


def sql_checks() -> list[dict]:
    try:
        eng = engine()
        eng.connect().close()
    except Exception:  # noqa: BLE001 - the app must still open without a database
        return [{"Area": "SQL", "Check": "SQL = Python", "Largest gap": "", "Result": "NOT RUN", "Note": "MySQL is not running"}]
    df = load_classified(["record_class", "month", "amount_usd"])
    py = df[df["record_class"].isin(NET_REVENUE)].groupby("month")["amount_usd"].sum()
    sql = pd.read_sql("SELECT month_start, net_revenue FROM v_monthly_revenue", eng, parse_dates=["month_start"]).set_index("month_start")["net_revenue"].astype(float)
    out = [_row("SQL", "Monthly net revenue: SQL = Python", (py - sql.reindex(py.index)).abs().fillna(float("inf")).max(), note=f"{len(py)} months")]
    t, v = run_query("14", eng).set_index("account")["variance_usd"].astype(float), budget_vs_actual()["variance"].rename(index=title)
    out.append(_row("SQL", "Budget variances: SQL = Python", (t - v.reindex(t.index)).abs().fillna(float("inf")).max(), 1, note=f"{len(t)} accounts, SQL rounds to $1"))
    t = run_query("18", eng).set_index("scenario_name")
    gap = max(abs(float(t.at[n, "ebitda_usd"]) - named(n).statements["ebitda"].sum()) for n in t.index)
    out.append(_row("SQL", "Scenario EBITDA: SQL = Python", gap, 1, note="SQL rounds to $1"))
    return out


def excel_checks() -> list[dict]:
    """Compare the values saved in the workbook with Python. The test suite also recalculates it from scratch."""
    wb = openpyxl.load_workbook(OUT, data_only=True) if OUT.exists() else None
    if wb is None or not _saved(wb):
        return [{"Area": "Excel", "Check": "Excel = Python", "Largest gap": "", "Result": "NOT RUN", "Note": "Open and save the workbook in Excel once, so it stores its results"}]
    out = []
    for sheet, keys in (("I", ["net_revenue", "cogs", "gross_profit", "opex", "ebitda", "net_income"]), ("S", ["cash", "total_assets", "retained_earnings"]), ("F", ["cfo"])):
        ws = wb[NAMES[sheet]]
        rows = {str(r[0].value): r[0].row for r in ws.iter_rows(max_col=1) if r[0].value}
        gap = max(abs(ws[f"{Model.col(b, m)}{rows[title(k)]}"].value - s.at[m, k])
                  for b, s in enumerate((budget_2011().statements, named("Base").statements)) for k in keys for m in MONTHS)
        out.append(_row("Excel", f"{NAMES[sheet]}: Excel = Python", gap, note="FY2011 budget and FY2012 Base"))
    return out


def _saved(wb) -> bool:
    """A workbook written by Python holds formulas without results until a spreadsheet program saves it."""
    return any(isinstance(c.value, (int, float)) for r in wb[NAMES["I"]].iter_rows(min_row=6, min_col=4, max_col=6) for c in r)


def run_all() -> pd.DataFrame:
    return pd.DataFrame(data_checks() + model_checks() + sql_checks() + excel_checks())


if __name__ == "__main__":
    t, a = run_all(), accuracy()["all"]
    print(t.to_string(index=False))
    lines = ["# Validation report", "", "Generated by `python -m src.validation`. Dollar checks allow one cent unless noted.", "",
             "| Area | Check | Largest gap | Result | Note |", "|---|---|---:|---|---|",
             *(f"| {' | '.join(map(str, r))} |" for r in t.itertuples(index=False)), "",
             "## Forecast accuracy", "", "Tested on months each method had not seen. Lower WAPE is better; negative bias means forecasts ran low.", "",
             "| Method | Forecasts | MAE | RMSE | WAPE | Bias |", "|---|---:|---:|---:|---:|---:|",
             *(f"| {m} | {r.forecasts:.0f} | ${r.MAE:,.0f} | ${r.RMSE:,.0f} | {r.WAPE:.1%} | {r.bias:+.1%} |" for m, r in a.iterrows()), "",
             f"Chosen method: **{best_method()}**. This is accuracy, not a pass or fail check: all test months fall in FY2011.", ""]
    (ROOT / "docs" / "validation_report.md").write_text("\n".join(lines))
    if not (t["Result"] == "NOT RUN").any():
        t.assign(Date=pd.Timestamp.today().strftime("%B %-d, %Y")).to_csv(LAST_RUN, index=False)
    raise SystemExit(int((t["Result"] == "FAIL").any()))

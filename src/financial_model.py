"""Driver-based budgeting, rolling FY outlook, and indirect-method cash flow modeling."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.variance_profitability import COST_COMPONENTS


DAYS_PER_MONTH = 30.4375


def build_driver_based_budget(
    enriched_df: pd.DataFrame,
    gl_df: pd.DataFrame,
    config: dict[str, Any],
) -> dict[str, pd.DataFrame]:
    """Generate a driver-based monthly and G/L-level budget for the target planning year.

    Uses the latest complete actual year (e.g., 2025) seasonal curve combined with
    company-level growth, cost-ratio, and inflation assumptions from YAML config.
    """
    planning_cfg = config["planning"]
    target_year = int(planning_cfg["target_fiscal_year"])
    base_year = int(enriched_df["fiscal_year"].max())
    base_df = enriched_df[enriched_df["fiscal_year"] == base_year].copy()

    growth_map = {int(k): float(v) / 100.0 for k, v in planning_cfg["revenue_growth_pct"].items()}
    pers_infl = float(planning_cfg["personnel_inflation_pct"]) / 100.0
    opex_eff = float(planning_cfg["opex_efficiency_pct"]) / 100.0
    depr_grow = float(planning_cfg["depreciation_growth_pct"]) / 100.0

    rows = []
    for _, r in base_df.iterrows():
        cc = int(r["company_code"])
        rev_growth = growth_map.get(cc, 0.05)
        rev = float(r["Actual_Revenue"]) * (1.0 + rev_growth)
        # COGS scales with revenue volume (preserving base-year COGS ratio)
        cogs_ratio = float(r["Actual_COGS_Abs"]) / max(float(r["Actual_Revenue"]), 1.0)
        cogs = rev * cogs_ratio
        personnel = float(r["Actual_Personnel_Abs"]) * (1.0 + pers_infl)
        opex = float(r["Actual_OPEX_Abs"]) * (1.0 + opex_eff)
        depreciation = float(r["Actual_Depreciation_Abs"]) * (1.0 + depr_grow)
        gp = rev - cogs
        op = gp - personnel - opex - depreciation
        rows.append(
            {
                "company_code": cc,
                "fiscal_year": target_year,
                "fiscal_month": int(r["fiscal_month"]),
                "currency": r["currency"],
                "Base_Year_Reference": base_year,
                "Driver_Revenue_Growth_%": rev_growth * 100.0,
                "Plan_Revenue": rev,
                "Plan_COGS": cogs,
                "Plan_Personnel": personnel,
                "Plan_OPEX": opex,
                "Plan_Depreciation": depreciation,
                "Plan_Gross_Profit": gp,
                "Plan_Operating_Profit": op,
                "Plan_Gross_Margin_%": (gp / rev * 100.0) if rev else 0.0,
                "Plan_Operating_Margin_%": (op / rev * 100.0) if rev else 0.0,
            }
        )

    monthly_plan = pd.DataFrame(rows).sort_values(["company_code", "fiscal_month"]).reset_index(drop=True)

    # Disaggregate category plan down to G/L account level using dim_gl_account PL_RATIO weights
    pnl_gl = gl_df[gl_df["CATEGORY"] != "BALANCE_SHEET"].copy()
    cat_sum = pnl_gl.groupby("CATEGORY")["PL_RATIO"].transform("sum")
    pnl_gl["Category_Weight"] = pnl_gl["PL_RATIO"] / cat_sum.replace(0, np.nan)

    cat_to_col = {
        "REVENUE": "Plan_Revenue",
        "COGS": "Plan_COGS",
        "PERSONNEL": "Plan_Personnel",
        "OPEX": "Plan_OPEX",
        "DEPRECIATION": "Plan_Depreciation",
    }

    gl_rows = []
    annual_plan = monthly_plan.groupby(["company_code", "fiscal_year", "currency"], as_index=False)[
        list(cat_to_col.values())
    ].sum()

    for _, ar in annual_plan.iterrows():
        for _, gr in pnl_gl.iterrows():
            cat = gr["CATEGORY"]
            amt = float(ar[cat_to_col[cat]]) * float(gr["Category_Weight"])
            gl_rows.append(
                {
                    "company_code": int(ar["company_code"]),
                    "fiscal_year": int(ar["fiscal_year"]),
                    "currency": ar["currency"],
                    "gl_account": int(gr["HKONT"]),
                    "gl_account_name": gr["TXT50"],
                    "financial_category": cat,
                    "seasonality_driver": gr["SEASONALITY"],
                    "category_weight": float(gr["Category_Weight"]),
                    "annual_plan_amount": amt,
                }
            )

    return {
        "monthly_budget_plan": monthly_plan,
        "gl_budget_plan": pd.DataFrame(gl_rows),
    }


def compute_fy_rolling_outlook(
    enriched_df: pd.DataFrame,
    fiscal_year: int | None = None,
    actuals_through_month: int = 9,
) -> pd.DataFrame:
    """Compute YTD Actual + Forecast-To-Go (FY Outlook) vs. Full-Year Budget."""
    yr = int(fiscal_year or enriched_df["fiscal_year"].max())
    sub = enriched_df[enriched_df["fiscal_year"] == yr].copy()
    sub["Is_YTD_Actual"] = sub["fiscal_month"] <= actuals_through_month

    sub["Outlook_Revenue"] = np.where(
        sub["Is_YTD_Actual"], sub["Actual_Revenue"], sub["Forecast_Revenue"]
    )
    sub["Outlook_Operating_Profit"] = np.where(
        sub["Is_YTD_Actual"], sub["Actual_Operating_Profit"], sub["Forecast_Operating_Profit"]
    )

    outlook = (
        sub.groupby(["company_code", "fiscal_year", "currency"], as_index=False)
        .agg(
            YTD_Actual_Revenue=(
                "Actual_Revenue",
                lambda s: s[sub.loc[s.index, "Is_YTD_Actual"]].sum(),
            ),
            Remaining_Forecast_Revenue=(
                "Forecast_Revenue",
                lambda s: s[~sub.loc[s.index, "Is_YTD_Actual"]].sum(),
            ),
            FY_Outlook_Revenue=("Outlook_Revenue", "sum"),
            FY_Budget_Revenue=("Budget_Revenue", "sum"),
            FY_Actual_Revenue=("Actual_Revenue", "sum"),
            FY_Outlook_Operating_Profit=("Outlook_Operating_Profit", "sum"),
            FY_Budget_Operating_Profit=("Budget_Operating_Profit", "sum"),
            FY_Actual_Operating_Profit=("Actual_Operating_Profit", "sum"),
        )
    )
    outlook["Actuals_Cutoff_Month"] = actuals_through_month
    outlook["Outlook_vs_Budget_Rev_Var"] = (
        outlook["FY_Outlook_Revenue"] - outlook["FY_Budget_Revenue"]
    )
    outlook["Outlook_vs_Budget_OP_Var"] = (
        outlook["FY_Outlook_Operating_Profit"] - outlook["FY_Budget_Operating_Profit"]
    )
    return outlook


def build_indirect_cash_flow(
    enriched_df: pd.DataFrame,
    config: dict[str, Any],
    dso_override_by_company: dict[int, float] | None = None,
    dpo_override_by_company: dict[int, float] | None = None,
) -> pd.DataFrame:
    """Build monthly 3-statement Working Capital & Indirect Cash Flow schedule.

    Models Balance Sheet accounts from dim_gl_account.csv (140000 AR, 160000 AP,
    170000/490000 Payroll Clearing & Accrued Liabilities, 199000 Accum. Depreciation)
    to link Operating Profit to Operating Cash Flow and Free Cash Flow.
    """
    cf_cfg = config["cash_flow"]
    tax_rate = float(cf_cfg["tax_rate_pct"]) / 100.0
    capex_pct = float(cf_cfg["capex_pct_of_revenue"]) / 100.0
    wc_days = {int(k): v for k, v in cf_cfg["working_capital_days"].items()}

    df = enriched_df.sort_values(["company_code", "date"]).copy()
    frames = []

    for cc, grp in df.groupby("company_code", sort=True):
        g = grp.copy().reset_index(drop=True)
        params = wc_days.get(int(cc), {"dso_days": 45.0, "dpo_days": 38.0, "accrued_pct_of_opex_personnel": 12.0})
        dso = float(dso_override_by_company.get(int(cc), params["dso_days"])) if dso_override_by_company else float(params["dso_days"])
        dpo = float(dpo_override_by_company.get(int(cc), params["dpo_days"])) if dpo_override_by_company else float(params["dpo_days"])
        acc_pct = float(params["accrued_pct_of_opex_personnel"]) / 100.0

        g["EBITDA"] = g["Actual_Operating_Profit"] + g["Actual_Depreciation_Abs"]
        g["Estimated_Cash_Taxes"] = np.maximum(0.0, g["Actual_Operating_Profit"] * tax_rate)
        g["NOPAT"] = g["Actual_Operating_Profit"] - g["Estimated_Cash_Taxes"]

        # Working capital balances mapped to SAP BS G/L accounts
        g["Ending_AR_140000"] = g["Actual_Revenue"] * (dso / DAYS_PER_MONTH)
        g["Ending_AP_160000"] = g["Actual_COGS_Abs"] * (dpo / DAYS_PER_MONTH)
        g["Ending_Accrued_170_490"] = (g["Actual_Personnel_Abs"] + g["Actual_OPEX_Abs"]) * acc_pct
        g["Net_Working_Capital"] = (
            g["Ending_AR_140000"] - g["Ending_AP_160000"] - g["Ending_Accrued_170_490"]
        )
        g["Delta_NWC"] = g["Net_Working_Capital"].diff().fillna(0.0)

        # Indirect Operating Cash Flow = NOPAT + D&A - Increase in NWC
        g["Operating_Cash_Flow"] = (
            g["NOPAT"] + g["Actual_Depreciation_Abs"] - g["Delta_NWC"]
        )
        g["CapEx"] = g["Actual_Revenue"] * capex_pct
        g["Free_Cash_Flow"] = g["Operating_Cash_Flow"] - g["CapEx"]
        g["Cumulative_FCF"] = g["Free_Cash_Flow"].cumsum()
        g["OCF_to_EBITDA_%"] = np.where(
            g["EBITDA"] != 0, (g["Operating_Cash_Flow"] / g["EBITDA"]) * 100.0, 0.0
        )
        g["DSO_Days"] = dso
        g["DPO_Days"] = dpo
        frames.append(g)

    cols = [
        "company_code",
        "fiscal_year",
        "fiscal_month",
        "date",
        "currency",
        "Actual_Revenue",
        "EBITDA",
        "Actual_Depreciation_Abs",
        "Actual_Operating_Profit",
        "Estimated_Cash_Taxes",
        "NOPAT",
        "Ending_AR_140000",
        "Ending_AP_160000",
        "Ending_Accrued_170_490",
        "Net_Working_Capital",
        "Delta_NWC",
        "Operating_Cash_Flow",
        "CapEx",
        "Free_Cash_Flow",
        "Cumulative_FCF",
        "OCF_to_EBITDA_%",
        "DSO_Days",
        "DPO_Days",
    ]
    return pd.concat(frames, ignore_index=True)[cols]


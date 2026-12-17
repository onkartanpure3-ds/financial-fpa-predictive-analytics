"""Best-case, Base-case, and Worst-case scenario modeling for P&L and Cash Flow."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.financial_model import DAYS_PER_MONTH


def run_scenario_analysis(
    monthly_budget_plan: pd.DataFrame,
    config: dict[str, Any],
    monthly_predictions: pd.DataFrame | None = None,
) -> dict[str, pd.DataFrame]:
    """Run deterministic Best/Base/Worst P&L and Cash Flow scenarios on the forward plan year.

    Also aggregates P10 (Worst) / P50 (Base) / P90 (Best) probabilistic revenue bands
    from the Random Forest ensemble when `monthly_predictions` is provided.
    """
    scenarios_cfg = config["scenarios"]
    cf_cfg = config["cash_flow"]
    tax_rate = float(cf_cfg["tax_rate_pct"]) / 100.0
    capex_pct = float(cf_cfg["capex_pct_of_revenue"]) / 100.0
    wc_days = {int(k): v for k, v in cf_cfg["working_capital_days"].items()}

    monthly_frames = []
    for scenario_name in ("Best", "Base", "Worst"):
        sc = scenarios_cfg[scenario_name]
        rev_shock = float(sc["revenue_shock_pct"]) / 100.0
        cogs_bps = float(sc["cogs_ratio_bps"]) / 10000.0
        pers_shock = float(sc["personnel_shock_pct"]) / 100.0
        opex_shock = float(sc["opex_shock_pct"]) / 100.0
        depr_shock = float(sc["depreciation_shock_pct"]) / 100.0
        dso_delta = float(sc["dso_delta_days"])
        dpo_delta = float(sc["dpo_delta_days"])

        for cc, grp in monthly_budget_plan.groupby("company_code", sort=True):
            g = grp.sort_values("fiscal_month").copy().reset_index(drop=True)
            params = wc_days.get(
                int(cc), {"dso_days": 45.0, "dpo_days": 38.0, "accrued_pct_of_opex_personnel": 12.0}
            )
            dso = max(5.0, float(params["dso_days"]) + dso_delta)
            dpo = max(5.0, float(params["dpo_days"]) + dpo_delta)
            acc_pct = float(params["accrued_pct_of_opex_personnel"]) / 100.0

            base_cogs_ratio = g["Plan_COGS"] / g["Plan_Revenue"].replace(0, np.nan)
            scen_cogs_ratio = np.clip(base_cogs_ratio + cogs_bps, 0.05, 0.95)

            rev = g["Plan_Revenue"] * (1.0 + rev_shock)
            cogs = rev * scen_cogs_ratio
            personnel = g["Plan_Personnel"] * (1.0 + pers_shock)
            opex = g["Plan_OPEX"] * (1.0 + opex_shock)
            depreciation = g["Plan_Depreciation"] * (1.0 + depr_shock)

            gp = rev - cogs
            op = gp - personnel - opex - depreciation
            ebitda = op + depreciation
            taxes = np.maximum(0.0, op * tax_rate)
            nopat = op - taxes

            ar = rev * (dso / DAYS_PER_MONTH)
            ap = cogs * (dpo / DAYS_PER_MONTH)
            accrued = (personnel + opex) * acc_pct
            nwc = ar - ap - accrued
            delta_nwc = nwc.diff().fillna(0.0)
            ocf = nopat + depreciation - delta_nwc
            capex = rev * capex_pct
            fcf = ocf - capex

            monthly_frames.append(
                pd.DataFrame(
                    {
                        "company_code": int(cc),
                        "fiscal_year": g["fiscal_year"],
                        "fiscal_month": g["fiscal_month"],
                        "currency": g["currency"],
                        "scenario": scenario_name,
                        "Scenario_Revenue": rev,
                        "Scenario_COGS": cogs,
                        "Scenario_Gross_Profit": gp,
                        "Scenario_Personnel": personnel,
                        "Scenario_OPEX": opex,
                        "Scenario_Depreciation": depreciation,
                        "Scenario_Operating_Profit": op,
                        "Scenario_EBITDA": ebitda,
                        "Scenario_Operating_Cash_Flow": ocf,
                        "Scenario_Free_Cash_Flow": fcf,
                        "Scenario_Gross_Margin_%": np.where(rev != 0, gp / rev * 100.0, 0.0),
                        "Scenario_Operating_Margin_%": np.where(rev != 0, op / rev * 100.0, 0.0),
                    }
                )
            )

    monthly_scenarios = pd.concat(monthly_frames, ignore_index=True)

    annual_scenarios = (
        monthly_scenarios.groupby(["company_code", "fiscal_year", "currency", "scenario"], as_index=False)
        .agg(
            Annual_Revenue=("Scenario_Revenue", "sum"),
            Annual_COGS=("Scenario_COGS", "sum"),
            Annual_Gross_Profit=("Scenario_Gross_Profit", "sum"),
            Annual_Personnel=("Scenario_Personnel", "sum"),
            Annual_OPEX=("Scenario_OPEX", "sum"),
            Annual_Depreciation=("Scenario_Depreciation", "sum"),
            Annual_Operating_Profit=("Scenario_Operating_Profit", "sum"),
            Annual_EBITDA=("Scenario_EBITDA", "sum"),
            Annual_Operating_Cash_Flow=("Scenario_Operating_Cash_Flow", "sum"),
            Annual_Free_Cash_Flow=("Scenario_Free_Cash_Flow", "sum"),
        )
    )
    annual_scenarios["Annual_Gross_Margin_%"] = np.where(
        annual_scenarios["Annual_Revenue"] != 0,
        annual_scenarios["Annual_Gross_Profit"] / annual_scenarios["Annual_Revenue"] * 100.0,
        0.0,
    )
    annual_scenarios["Annual_Operating_Margin_%"] = np.where(
        annual_scenarios["Annual_Revenue"] != 0,
        annual_scenarios["Annual_Operating_Profit"] / annual_scenarios["Annual_Revenue"] * 100.0,
        0.0,
    )

    out: dict[str, pd.DataFrame] = {
        "monthly_scenarios": monthly_scenarios,
        "annual_scenarios": annual_scenarios,
    }

    if monthly_predictions is not None and not monthly_predictions.empty:
        rev_bands = monthly_predictions[monthly_predictions["component"] == "Revenue"][
            [
                "company_code",
                "fiscal_year",
                "fiscal_month",
                "date",
                "currency",
                "Actual_Value",
                "Rolling_Forecast",
                "Ridge_Trend_Seasonal",
                "Random_Forest_Lag",
                "RF_P10",
                "RF_P50",
                "RF_P90",
            ]
        ].copy()
        out["probabilistic_revenue_bands"] = rev_bands

    return out


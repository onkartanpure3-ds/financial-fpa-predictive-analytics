"""Budget vs. Actual variance decomposition, OP bridge, and cost driver analysis."""

from __future__ import annotations

import numpy as np
import pandas as pd


COST_COMPONENTS = ("COGS", "Personnel", "OPEX", "Depreciation")


def _safe_pct(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    """Compute percentage (0-100 scale) safely without ZeroDivisionError."""
    denom = denominator.replace(0, np.nan)
    return (numerator / denom) * 100.0


def compute_budget_and_forecast_variances(
    df: pd.DataFrame,
    fx_rates: dict[str, float] | None = None,
) -> pd.DataFrame:
    """Enrich monthly P&L data with Budget profits, full Budget variances, F/U flags, and YTD totals.

    Args:
        df: Standardized output of `load_actual_budget_forecast`.
        fx_rates: Optional currency->EUR multiplier mapping to append EUR-converted columns.
    """
    out = df.copy()

    # Budget profit & margin metrics (missing from original actual_budget_forecast.csv export)
    out["Budget_Gross_Profit"] = out["Budget_Revenue"] - out["Budget_COGS"]
    out["Budget_Operating_Profit"] = (
        out["Budget_Gross_Profit"]
        - out["Budget_Personnel"]
        - out["Budget_OPEX"]
        - out["Budget_Depreciation"]
    )

    # Margin percentages (Actual, Budget, Forecast)
    out["Actual_Gross_Margin_%"] = _safe_pct(out["Actual_Gross_Profit"], out["Actual_Revenue"])
    out["Budget_Gross_Margin_%"] = _safe_pct(out["Budget_Gross_Profit"], out["Budget_Revenue"])
    out["Forecast_Gross_Margin_%"] = _safe_pct(out["Forecast_Gross_Profit"], out["Forecast_Revenue"])

    out["Actual_Operating_Margin_%"] = _safe_pct(out["Actual_Operating_Profit"], out["Actual_Revenue"])
    out["Budget_Operating_Margin_%"] = _safe_pct(out["Budget_Operating_Profit"], out["Budget_Revenue"])
    out["Forecast_Operating_Margin_%"] = _safe_pct(
        out["Forecast_Operating_Profit"], out["Forecast_Revenue"]
    )

    out["Gross_Margin_Budget_Var_bps"] = (
        out["Actual_Gross_Margin_%"] - out["Budget_Gross_Margin_%"]
    ) * 100.0
    out["Operating_Margin_Budget_Var_bps"] = (
        out["Actual_Operating_Margin_%"] - out["Budget_Operating_Margin_%"]
    ) * 100.0

    # Revenue & profit Actual vs. Budget variances (+ is Favorable)
    for metric in ("Revenue", "Gross_Profit", "Operating_Profit"):
        var_col = f"{metric}_Budget_Var"
        out[var_col] = out[f"Actual_{metric}"] - out[f"Budget_{metric}"]
        out[f"{metric}_Budget_Var_%"] = _safe_pct(out[var_col], out[f"Budget_{metric}"].abs())
        out[f"{metric}_Budget_Status"] = np.where(out[var_col] >= 0, "Favorable", "Unfavorable")

    # Cost Actual vs. Budget variances (Actual_Abs - Budget: <= 0 is Favorable cost savings)
    for comp in COST_COMPONENTS:
        var_col = f"{comp}_Budget_Var"
        out[var_col] = out[f"Actual_{comp}_Abs"] - out[f"Budget_{comp}"]
        out[f"{comp}_Budget_Var_%"] = _safe_pct(out[var_col], out[f"Budget_{comp}"])
        out[f"{comp}_Budget_Status"] = np.where(out[var_col] <= 0, "Favorable", "Unfavorable")

    # YTD cumulative tracking per company & fiscal year
    out = out.sort_values(["company_code", "fiscal_year", "fiscal_month"]).reset_index(drop=True)
    grp = out.groupby(["company_code", "fiscal_year"])
    for col in (
        "Actual_Revenue",
        "Budget_Revenue",
        "Actual_Operating_Profit",
        "Budget_Operating_Profit",
    ):
        out[f"YTD_{col}"] = grp[col].cumsum()

    if fx_rates:
        fx_mult = out["currency"].map(fx_rates).fillna(1.0)
        out["fx_rate_to_eur"] = fx_mult
        for col in (
            "Actual_Revenue",
            "Budget_Revenue",
            "Forecast_Revenue",
            "Actual_Gross_Profit",
            "Budget_Gross_Profit",
            "Actual_Operating_Profit",
            "Budget_Operating_Profit",
            "Forecast_Operating_Profit",
        ):
            out[f"{col}_EUR"] = out[col] * fx_mult

    return out


def build_operating_profit_bridge(enriched_df: pd.DataFrame) -> pd.DataFrame:
    """Decompose Budget-to-Actual Operating Profit variance into dollar P&L driver impacts.

    Accounting identity guaranteed on every row:
        Budget_Operating_Profit
        + Revenue_OP_Impact
        + COGS_OP_Impact
        + Personnel_OP_Impact
        + OPEX_OP_Impact
        + Depreciation_OP_Impact
        == Actual_Operating_Profit
    """
    bridge = enriched_df[
        ["company_code", "fiscal_year", "fiscal_month", "date", "currency", "Budget_Operating_Profit"]
    ].copy()

    bridge["Revenue_OP_Impact"] = enriched_df["Actual_Revenue"] - enriched_df["Budget_Revenue"]
    for comp in COST_COMPONENTS:
        # Cost below budget increases Operating Profit -> positive impact
        bridge[f"{comp}_OP_Impact"] = enriched_df[f"Budget_{comp}"] - enriched_df[f"Actual_{comp}_Abs"]

    bridge["Actual_Operating_Profit"] = enriched_df["Actual_Operating_Profit"]
    bridge["Total_OP_Variance"] = (
        bridge["Actual_Operating_Profit"] - bridge["Budget_Operating_Profit"]
    )
    bridge["Bridge_Reconciliation_Diff"] = (
        bridge["Budget_Operating_Profit"]
        + bridge["Revenue_OP_Impact"]
        + bridge["COGS_OP_Impact"]
        + bridge["Personnel_OP_Impact"]
        + bridge["OPEX_OP_Impact"]
        + bridge["Depreciation_OP_Impact"]
        - bridge["Actual_Operating_Profit"]
    )
    return bridge


def analyze_cost_drivers_and_profitability(
    enriched_df: pd.DataFrame,
    gl_df: pd.DataFrame,
    raw_actuals: pd.DataFrame | None = None,
    profit_center_df: pd.DataFrame | None = None,
    cost_center_df: pd.DataFrame | None = None,
) -> dict[str, pd.DataFrame]:
    """Analyze cost structure (fixed vs. variable), entity cost ratios, and optional PC/CC P&L."""
    # 1. Entity-year cost-to-revenue driver summary
    annual = (
        enriched_df.groupby(["company_code", "fiscal_year", "currency"], as_index=False)
        .agg(
            Actual_Revenue=("Actual_Revenue", "sum"),
            Actual_COGS=("Actual_COGS_Abs", "sum"),
            Actual_Personnel=("Actual_Personnel_Abs", "sum"),
            Actual_OPEX=("Actual_OPEX_Abs", "sum"),
            Actual_Depreciation=("Actual_Depreciation_Abs", "sum"),
            Actual_Gross_Profit=("Actual_Gross_Profit", "sum"),
            Actual_Operating_Profit=("Actual_Operating_Profit", "sum"),
            Budget_Revenue=("Budget_Revenue", "sum"),
            Budget_Operating_Profit=("Budget_Operating_Profit", "sum"),
        )
    )
    for comp in COST_COMPONENTS:
        annual[f"{comp}_pct_of_Revenue"] = _safe_pct(annual[f"Actual_{comp}"], annual["Actual_Revenue"])
    annual["Gross_Margin_%"] = _safe_pct(annual["Actual_Gross_Profit"], annual["Actual_Revenue"])
    annual["Operating_Margin_%"] = _safe_pct(annual["Actual_Operating_Profit"], annual["Actual_Revenue"])
    annual["Total_Cost_pct_of_Revenue"] = 100.0 - annual["Operating_Margin_%"]

    # YoY Operating Leverage = % change in Operating Profit / % change in Revenue
    annual = annual.sort_values(["company_code", "fiscal_year"]).reset_index(drop=True)
    annual["Revenue_YoY_%"] = annual.groupby("company_code")["Actual_Revenue"].pct_change() * 100.0
    annual["OP_YoY_%"] = annual.groupby("company_code")["Actual_Operating_Profit"].pct_change() * 100.0
    annual["Degree_of_Operating_Leverage"] = annual["OP_YoY_%"] / annual["Revenue_YoY_%"].replace(0, np.nan)

    # 2. G/L Cost Behavior Taxonomy from dim_gl_account (Fixed vs. Variable/Seasonal)
    pnl_gl = gl_df[gl_df["CATEGORY"] != "BALANCE_SHEET"].copy()
    pnl_gl["Cost_Behavior"] = np.where(
        pnl_gl["SEASONALITY"].isin(["cogs", "revenue"]),
        "Variable (Volume-Linked)",
        np.where(
            pnl_gl["SEASONALITY"] == "flat",
            "Fixed / Committed",
            "Semi-Variable / Seasonal Discretionary",
        ),
    )

    # Map category-level fixed vs variable split across annual actuals
    behavior_weights = (
        pnl_gl.groupby(["CATEGORY", "Cost_Behavior"], as_index=False)["PL_RATIO"].sum()
    )
    cat_totals = behavior_weights.groupby("CATEGORY")["PL_RATIO"].transform("sum")
    behavior_weights["Category_Share"] = behavior_weights["PL_RATIO"] / cat_totals.replace(0, np.nan)

    results: dict[str, pd.DataFrame] = {
        "entity_cost_drivers": annual,
        "gl_cost_taxonomy": pnl_gl[
            ["HKONT", "TXT50", "CATEGORY", "SEASONALITY", "PL_RATIO", "Cost_Behavior"]
        ],
        "behavior_weights": behavior_weights,
    }

    # 3. Optional transaction-level Profit Center & Cost Center Group P&L (when raw ACDOCA is present)
    if raw_actuals is not None and profit_center_df is not None and cost_center_df is not None:
        tx = raw_actuals.merge(
            gl_df[["HKONT", "CATEGORY"]], on="HKONT", how="left"
        )
        tx["signed_amount"] = np.where(tx["SHKZG"] == "S", tx["DMBTR"], -tx["DMBTR"])
        pnl_tx = tx[tx["CATEGORY"].isin(["REVENUE", "COGS", "PERSONNEL", "OPEX", "DEPRECIATION"])].copy()
        # Convert to economic contribution: Revenue positive, Costs negative
        pnl_tx["economic_amount"] = -pnl_tx["signed_amount"]

        pc_summary = (
            pnl_tx.groupby(["BUKRS", "PRCTR", "GJAHR", "WAERS", "CATEGORY"], as_index=False)[
                "economic_amount"
            ]
            .sum()
            .pivot_table(
                index=["BUKRS", "PRCTR", "GJAHR", "WAERS"],
                columns="CATEGORY",
                values="economic_amount",
                fill_value=0.0,
            )
            .reset_index()
        )
        pc_summary.columns.name = None
        for col in ("REVENUE", "COGS", "PERSONNEL", "OPEX", "DEPRECIATION"):
            if col not in pc_summary.columns:
                pc_summary[col] = 0.0
        pc_summary["Operating_Profit"] = (
            pc_summary["REVENUE"]
            + pc_summary["COGS"]
            + pc_summary["PERSONNEL"]
            + pc_summary["OPEX"]
            + pc_summary["DEPRECIATION"]
        )
        pc_summary["Operating_Margin_%"] = _safe_pct(
            pc_summary["Operating_Profit"], pc_summary["REVENUE"]
        )
        pc_summary = pc_summary.merge(profit_center_df, on=["BUKRS", "PRCTR"], how="left")
        results["profit_center_pnl"] = pc_summary

    return results


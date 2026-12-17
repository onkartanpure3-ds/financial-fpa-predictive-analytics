"""Tests for accounting identities, driver-based budgeting, and indirect cash flow."""

from pathlib import Path

import numpy as np
import pytest

from src.data_loader import load_actual_budget_forecast, load_config, load_master_data
from src.financial_model import (
    build_driver_based_budget,
    build_indirect_cash_flow,
    compute_fy_rolling_outlook,
)
from src.variance_profitability import compute_budget_and_forecast_variances

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def base_inputs():
    config = load_config(ROOT / "config" / "fpa_assumptions.yaml")
    master = load_master_data(ROOT / "data")
    abf = load_actual_budget_forecast(ROOT / "data")
    enriched = compute_budget_and_forecast_variances(abf, fx_rates=config["fx_rates_to_eur"])
    return config, master, enriched


def test_pnl_accounting_identities(base_inputs):
    _, _, enriched = base_inputs
    assert len(enriched) == 144

    gp_check = enriched["Actual_Revenue"] - enriched["Actual_COGS_Abs"]
    op_check = (
        gp_check
        - enriched["Actual_Personnel_Abs"]
        - enriched["Actual_OPEX_Abs"]
        - enriched["Actual_Depreciation_Abs"]
    )
    assert np.allclose(gp_check, enriched["Actual_Gross_Profit"], atol=1e-4)
    assert np.allclose(op_check, enriched["Actual_Operating_Profit"], atol=1e-4)


def test_driver_based_budget_reconciles_to_gl(base_inputs):
    config, master, enriched = base_inputs
    budget = build_driver_based_budget(enriched, master["gl_account"], config)
    monthly = budget["monthly_budget_plan"]
    gl_plan = budget["gl_budget_plan"]

    assert len(monthly) == 36
    assert set(monthly["fiscal_year"]) == {config["planning"]["target_fiscal_year"]}
    assert len(gl_plan) == 3 * 14  # 3 companies x 14 P&L G/L accounts

    rev_monthly = monthly.groupby("company_code")["Plan_Revenue"].sum()
    rev_gl = gl_plan[gl_plan["financial_category"] == "REVENUE"].groupby("company_code")[
        "annual_plan_amount"
    ].sum()
    # pyrefly: ignore[bad-argument-type]
    assert np.allclose(rev_monthly.values, rev_gl.values, atol=1e-4)


def test_indirect_cash_flow_identities(base_inputs):
    config, _, enriched = base_inputs
    cf = build_indirect_cash_flow(enriched, config)
    assert len(cf) == 144
    assert not cf.isna().any().any()

    ocf_expected = cf["NOPAT"] + cf["Actual_Depreciation_Abs"] - cf["Delta_NWC"]
    fcf_expected = cf["Operating_Cash_Flow"] - cf["CapEx"]
    assert np.allclose(cf["Operating_Cash_Flow"], ocf_expected, atol=1e-4)
    assert np.allclose(cf["Free_Cash_Flow"], fcf_expected, atol=1e-4)


def test_fy_rolling_outlook_boundaries(base_inputs):
    _, _, enriched = base_inputs
    full_actual = compute_fy_rolling_outlook(enriched, fiscal_year=2025, actuals_through_month=12)
    full_forecast = compute_fy_rolling_outlook(enriched, fiscal_year=2025, actuals_through_month=0)

    assert np.allclose(full_actual["FY_Outlook_Revenue"], full_actual["FY_Actual_Revenue"], atol=1e-4)
    # pyrefly: ignore[bad-argument-type]
    # pyrefly: ignore[bad-argument-type]
    assert np.all(full_forecast["YTD_Actual_Revenue"] == 0.0)


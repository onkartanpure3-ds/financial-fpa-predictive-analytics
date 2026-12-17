"""Tests for Operating Profit Variance Bridge, Cost Drivers, and Scenario monotonicity."""

from pathlib import Path

import numpy as np
import pytest

from src.data_loader import load_actual_budget_forecast, load_config, load_master_data
from src.financial_model import build_driver_based_budget
from src.forecasting import run_multi_component_forecast_benchmark
from src.scenarios import run_scenario_analysis
from src.variance_profitability import (
    analyze_cost_drivers_and_profitability,
    build_operating_profit_bridge,
    compute_budget_and_forecast_variances,
)

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def pipeline_parts():
    config = load_config(ROOT / "config" / "fpa_assumptions.yaml")
    master = load_master_data(ROOT / "data")
    abf = load_actual_budget_forecast(ROOT / "data")
    enriched = compute_budget_and_forecast_variances(abf, fx_rates=config["fx_rates_to_eur"])
    return config, master, enriched


def test_operating_profit_bridge_exact_reconciliation(pipeline_parts):
    _, _, enriched = pipeline_parts
    bridge = build_operating_profit_bridge(enriched)
    assert len(bridge) == 144
    assert bridge["Bridge_Reconciliation_Diff"].abs().max() < 1e-6


def test_variance_favorable_unfavorable_flags(pipeline_parts):
    _, _, enriched = pipeline_parts
    # Where Actual_Revenue < Budget_Revenue, status must be Unfavorable
    rev_miss = enriched[enriched["Actual_Revenue"] < enriched["Budget_Revenue"]]
    assert (rev_miss["Revenue_Budget_Status"] == "Unfavorable").all()

    # Where Actual_COGS_Abs < Budget_COGS, cost savings must be Favorable
    cogs_save = enriched[enriched["Actual_COGS_Abs"] < enriched["Budget_COGS"]]
    assert (cogs_save["COGS_Budget_Status"] == "Favorable").all()


def test_cost_driver_ratios_sum_consistently(pipeline_parts):
    _, master, enriched = pipeline_parts
    drivers = analyze_cost_drivers_and_profitability(enriched, master["gl_account"])
    annual = drivers["entity_cost_drivers"]
    assert len(annual) == 12  # 3 companies x 4 years

    total_cost_pct = (
        annual["COGS_pct_of_Revenue"]
        + annual["Personnel_pct_of_Revenue"]
        + annual["OPEX_pct_of_Revenue"]
        + annual["Depreciation_pct_of_Revenue"]
    )
    assert np.allclose(total_cost_pct + annual["Operating_Margin_%"], 100.0, atol=1e-4)


def test_scenario_ordering_and_quantile_bands(pipeline_parts):
    config, master, enriched = pipeline_parts
    budget = build_driver_based_budget(enriched, master["gl_account"], config)
    fc = run_multi_component_forecast_benchmark(enriched, config)
    scen = run_scenario_analysis(
        budget["monthly_budget_plan"],
        config,
        monthly_predictions=fc["monthly_predictions"],
    )

    ann = scen["annual_scenarios"].pivot(
        index=["company_code", "fiscal_year", "currency"],
        columns="scenario",
        values=["Annual_Revenue", "Annual_Operating_Profit", "Annual_Free_Cash_Flow"],
    )
    assert (ann[("Annual_Revenue", "Best")] > ann[("Annual_Revenue", "Base")]).all()
    assert (ann[("Annual_Revenue", "Base")] > ann[("Annual_Revenue", "Worst")]).all()
    assert (ann[("Annual_Operating_Profit", "Best")] > ann[("Annual_Operating_Profit", "Base")]).all()
    assert (ann[("Annual_Operating_Profit", "Base")] > ann[("Annual_Operating_Profit", "Worst")]).all()
    assert (ann[("Annual_Free_Cash_Flow", "Best")] > ann[("Annual_Free_Cash_Flow", "Worst")]).all()

    bands = scen["probabilistic_revenue_bands"]
    assert (bands["RF_P90"] >= bands["RF_P50"]).all()
    assert (bands["RF_P50"] >= bands["RF_P10"]).all()


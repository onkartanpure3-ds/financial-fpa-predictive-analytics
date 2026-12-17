"""Tests for MAPE, RMSE, WAPE, Bias, and chronological forecast benchmarking."""

from pathlib import Path

import numpy as np

from src.data_loader import load_actual_budget_forecast, load_config
from src.forecasting import (
    compute_bias_pct,
    compute_mae,
    compute_mape,
    compute_rmse,
    compute_wape,
    run_multi_component_forecast_benchmark,
)
from src.variance_profitability import compute_budget_and_forecast_variances

ROOT = Path(__file__).resolve().parents[1]


def test_accuracy_metrics_known_values():
    y_true = np.array([100.0, 200.0])
    y_pred = np.array([110.0, 180.0])  # errors: +10 (+10%), -20 (-10%)

    assert np.isclose(compute_mae(y_true, y_pred), 15.0)
    assert np.isclose(compute_rmse(y_true, y_pred), np.sqrt((100.0 + 400.0) / 2.0))
    assert np.isclose(compute_mape(y_true, y_pred), 10.0)
    assert np.isclose(compute_wape(y_true, y_pred), 10.0)
    assert np.isclose(compute_bias_pct(y_true, y_pred), 0.0)


def test_mape_and_wape_zero_guard():
    assert compute_mape(np.array([0.0, 0.0]), np.array([1.0, 2.0])) == 0.0
    assert compute_wape(np.array([0.0, 0.0]), np.array([1.0, 2.0])) == 0.0


def test_benchmark_reproduces_baseline_and_covers_all_entities():
    config = load_config(ROOT / "config" / "fpa_assumptions.yaml")
    abf = load_actual_budget_forecast(ROOT / "data")
    enriched = compute_budget_and_forecast_variances(abf)

    res = run_multi_component_forecast_benchmark(enriched, config)
    bench = res["benchmark_summary"]

    # 3 companies x 5 P&L components x 4 forecast methods = 60 benchmark rows
    assert len(bench) == 60
    assert set(bench["company_code"]) == {1000, 2000, 3000}
    assert set(bench["component"]) == {"Revenue", "COGS", "Personnel", "OPEX", "Depreciation"}

    # Reconcile Company 1000 (2025) Revenue MAPE & RMSE with original notebook outputs (5.69% / 6.27%)
    c1000_rev = bench[(bench["company_code"] == 1000) & (bench["component"] == "Revenue")]
    rolling_mape = float(
        c1000_rev.loc[c1000_rev["forecast_method"] == "Rolling_Forecast", "MAPE_%"].iloc[0]
    )
    rf_row = c1000_rev.loc[c1000_rev["forecast_method"] == "Random_Forest_Lag"].iloc[0]

    assert abs(rolling_mape - 5.69) < 0.05
    assert abs(float(rf_row["MAPE_%"]) - 6.27) < 0.05
    assert abs(float(rf_row["RMSE"]) - 11_530_780.23) < 5_000.0


-- ============================================================================
-- FP&A Extensions - 03: Forecast Accuracy (MAPE, RMSE, Bias) & Scenarios
-- Target tables populated from data/extensions/*.csv
-- ============================================================================

USE fpa_analytics;

CREATE TABLE IF NOT EXISTS forecast_monthly_predictions (
    company_code INT NOT NULL,
    fiscal_year INT NOT NULL,
    fiscal_month INT NOT NULL,
    forecast_date DATE NOT NULL,
    currency VARCHAR(10) NOT NULL,
    component VARCHAR(30) NOT NULL,
    Actual_Value DECIMAL(18, 2) NOT NULL,
    Rolling_Forecast DECIMAL(18, 2) NOT NULL,
    Seasonal_Naive_Lag12 DECIMAL(18, 2) NOT NULL,
    Ridge_Trend_Seasonal DECIMAL(18, 2) NOT NULL,
    Random_Forest_Lag DECIMAL(18, 2) NOT NULL,
    RF_P10 DECIMAL(18, 2) NOT NULL,
    RF_P50 DECIMAL(18, 2) NOT NULL,
    RF_P90 DECIMAL(18, 2) NOT NULL,
    PRIMARY KEY (company_code, fiscal_year, fiscal_month, component)
);

CREATE TABLE IF NOT EXISTS scenarios_annual (
    company_code INT NOT NULL,
    fiscal_year INT NOT NULL,
    currency VARCHAR(10) NOT NULL,
    scenario VARCHAR(20) NOT NULL,
    Annual_Revenue DECIMAL(18, 2) NOT NULL,
    Annual_COGS DECIMAL(18, 2) NOT NULL,
    Annual_Gross_Profit DECIMAL(18, 2) NOT NULL,
    Annual_Personnel DECIMAL(18, 2) NOT NULL,
    Annual_OPEX DECIMAL(18, 2) NOT NULL,
    Annual_Depreciation DECIMAL(18, 2) NOT NULL,
    Annual_Operating_Profit DECIMAL(18, 2) NOT NULL,
    Annual_EBITDA DECIMAL(18, 2) NOT NULL,
    Annual_Operating_Cash_Flow DECIMAL(18, 2) NOT NULL,
    Annual_Free_Cash_Flow DECIMAL(18, 2) NOT NULL,
    Annual_Gross_Margin_Pct DECIMAL(8, 4) NOT NULL,
    Annual_Operating_Margin_Pct DECIMAL(8, 4) NOT NULL,
    PRIMARY KEY (company_code, fiscal_year, scenario)
);

-- 1. SQL MAPE, RMSE & Bias Benchmark across All Entities and Forecast Methods
WITH unpivoted_preds AS (
    SELECT company_code, currency, component, 'Rolling_Forecast' AS method, Actual_Value, Rolling_Forecast AS pred FROM forecast_monthly_predictions
    UNION ALL
    SELECT company_code, currency, component, 'Seasonal_Naive_Lag12', Actual_Value, Seasonal_Naive_Lag12 FROM forecast_monthly_predictions
    UNION ALL
    SELECT company_code, currency, component, 'Ridge_Trend_Seasonal', Actual_Value, Ridge_Trend_Seasonal FROM forecast_monthly_predictions
    UNION ALL
    SELECT company_code, currency, component, 'Random_Forest_Lag', Actual_Value, Random_Forest_Lag FROM forecast_monthly_predictions
)
SELECT
    company_code,
    currency,
    component,
    method,
    COUNT(*) AS months_evaluated,
    AVG(ABS(Actual_Value - pred)) AS mae,
    SQRT(AVG(POWER(Actual_Value - pred, 2))) AS rmse,
    100.0 * AVG(ABS(Actual_Value - pred) / NULLIF(Actual_Value, 0)) AS mape_pct,
    100.0 * SUM(ABS(Actual_Value - pred)) / NULLIF(SUM(ABS(Actual_Value)), 0) AS wape_pct,
    100.0 * AVG((pred - Actual_Value) / NULLIF(Actual_Value, 0)) AS bias_pct
FROM unpivoted_preds
GROUP BY company_code, currency, component, method
ORDER BY company_code, component, mape_pct ASC;

-- 2. Best / Base / Worst Scenario Comparison Pivot
SELECT
    company_code,
    fiscal_year,
    currency,
    MAX(CASE WHEN scenario = 'Worst' THEN Annual_Revenue END) AS worst_revenue,
    MAX(CASE WHEN scenario = 'Base'  THEN Annual_Revenue END) AS base_revenue,
    MAX(CASE WHEN scenario = 'Best'  THEN Annual_Revenue END) AS best_revenue,
    MAX(CASE WHEN scenario = 'Worst' THEN Annual_Operating_Profit END) AS worst_operating_profit,
    MAX(CASE WHEN scenario = 'Base'  THEN Annual_Operating_Profit END) AS base_operating_profit,
    MAX(CASE WHEN scenario = 'Best'  THEN Annual_Operating_Profit END) AS best_operating_profit,
    MAX(CASE WHEN scenario = 'Worst' THEN Annual_Free_Cash_Flow END) AS worst_fcf,
    MAX(CASE WHEN scenario = 'Base'  THEN Annual_Free_Cash_Flow END) AS base_fcf,
    MAX(CASE WHEN scenario = 'Best'  THEN Annual_Free_Cash_Flow END) AS best_fcf
FROM scenarios_annual
GROUP BY company_code, fiscal_year, currency
ORDER BY company_code, fiscal_year;


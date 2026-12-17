-- ============================================================================
-- FP&A Extensions - 02: Operating Profit Variance Bridge, YTD & Cost Drivers
-- Target dialect: MySQL 8.0+ (reads fpa_enriched_monthly / dim_gl_account)
-- ============================================================================

USE fpa_analytics;

-- 1. Monthly & Annual Operating Profit Variance Bridge (Budget -> Actual)
-- Note: Actual_COGS, Actual_Personnel, Actual_OPEX, Actual_Depreciation in
-- actual_budget_forecast.csv are negative; ABS() standardizes positive costs.
CREATE OR REPLACE VIEW vw_operating_profit_variance_bridge AS
SELECT
    company_code,
    fiscal_year,
    fiscal_month,
    currency,
    Budget_Operating_Profit,
    (Actual_Revenue - Budget_Revenue) AS revenue_op_impact,
    (Budget_COGS - ABS(Actual_COGS)) AS cogs_op_impact,
    (Budget_Personnel - ABS(Actual_Personnel)) AS personnel_op_impact,
    (Budget_OPEX - ABS(Actual_OPEX)) AS opex_op_impact,
    (Budget_Depreciation - ABS(Actual_Depreciation)) AS depreciation_op_impact,
    Actual_Operating_Profit,
    (Actual_Operating_Profit - Budget_Operating_Profit) AS total_op_variance,
    100.0 * (Actual_Operating_Profit - Budget_Operating_Profit)
        / NULLIF(ABS(Budget_Operating_Profit), 0) AS op_variance_pct
FROM fpa_enriched_monthly;

-- 2. YTD Cumulative Budget vs. Actual Tracking (Window Functions)
SELECT
    company_code,
    fiscal_year,
    fiscal_month,
    currency,
    Actual_Revenue,
    Budget_Revenue,
    SUM(Actual_Revenue) OVER (
        PARTITION BY company_code, fiscal_year
        ORDER BY fiscal_month
    ) AS ytd_actual_revenue,
    SUM(Budget_Revenue) OVER (
        PARTITION BY company_code, fiscal_year
        ORDER BY fiscal_month
    ) AS ytd_budget_revenue,
    SUM(Actual_Operating_Profit) OVER (
        PARTITION BY company_code, fiscal_year
        ORDER BY fiscal_month
    ) AS ytd_actual_operating_profit,
    SUM(Budget_Operating_Profit) OVER (
        PARTITION BY company_code, fiscal_year
        ORDER BY fiscal_month
    ) AS ytd_budget_operating_profit
FROM fpa_enriched_monthly
ORDER BY company_code, fiscal_year, fiscal_month;

-- 3. Entity Cost-to-Revenue Ratios & Operating Leverage
WITH annual_pnl AS (
    SELECT
        company_code,
        fiscal_year,
        currency,
        SUM(Actual_Revenue) AS revenue,
        SUM(ABS(Actual_COGS)) AS cogs,
        SUM(ABS(Actual_Personnel)) AS personnel,
        SUM(ABS(Actual_OPEX)) AS opex,
        SUM(ABS(Actual_Depreciation)) AS depreciation,
        SUM(Actual_Gross_Profit) AS gross_profit,
        SUM(Actual_Operating_Profit) AS operating_profit
    FROM fpa_enriched_monthly
    GROUP BY company_code, fiscal_year, currency
)
SELECT
    company_code,
    fiscal_year,
    currency,
    revenue,
    100.0 * cogs / NULLIF(revenue, 0) AS cogs_pct_of_revenue,
    100.0 * personnel / NULLIF(revenue, 0) AS personnel_pct_of_revenue,
    100.0 * opex / NULLIF(revenue, 0) AS opex_pct_of_revenue,
    100.0 * depreciation / NULLIF(revenue, 0) AS depreciation_pct_of_revenue,
    100.0 * gross_profit / NULLIF(revenue, 0) AS gross_margin_pct,
    100.0 * operating_profit / NULLIF(revenue, 0) AS operating_margin_pct
FROM annual_pnl
ORDER BY company_code, fiscal_year;

-- 4. G/L Fixed vs. Variable Cost Behavior Taxonomy
SELECT
    HKONT AS gl_account,
    TXT50 AS gl_account_name,
    CATEGORY AS financial_category,
    SEASONALITY AS seasonality_driver,
    PL_RATIO AS baseline_pl_ratio,
    CASE
        WHEN SEASONALITY IN ('cogs', 'revenue') THEN 'Variable (Volume-Linked)'
        WHEN SEASONALITY = 'flat' THEN 'Fixed / Committed'
        ELSE 'Semi-Variable / Seasonal Discretionary'
    END AS cost_behavior_class
FROM dim_gl_account
WHERE CATEGORY <> 'BALANCE_SHEET'
ORDER BY CATEGORY, PL_RATIO DESC;


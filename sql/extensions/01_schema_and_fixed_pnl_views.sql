-- ============================================================================
-- FP&A Extensions - 01: Schema DDL & Sign-Corrected P&L / Master Views
-- Preserves original repository (by Shruti Meshram); resolves sign-convention
-- bugs and missing table DDLs identified in sql/mysql_fpa_analysis.sql.
-- Target dialect: MySQL 8.0+
-- ============================================================================

CREATE DATABASE IF NOT EXISTS fpa_analytics;
USE fpa_analytics;

-- ----------------------------------------------------------------------------
-- 1. Dimension Tables (mapped directly to data/master_data/*.csv)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_company_code (
    BUKRS INT PRIMARY KEY,
    LAND1 VARCHAR(10) NOT NULL,
    WAERS VARCHAR(10) NOT NULL,
    BUTXT VARCHAR(100) NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_gl_account (
    HKONT INT PRIMARY KEY,
    TXT50 VARCHAR(120) NOT NULL,
    CATEGORY VARCHAR(30) NOT NULL,
    NORMAL_SIDE CHAR(1) NOT NULL,
    SEASONALITY VARCHAR(30) NOT NULL,
    PL_RATIO DECIMAL(10, 4) NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_profit_center (
    BUKRS INT NOT NULL,
    PRCTR VARCHAR(20) NOT NULL,
    PTEXT VARCHAR(100) NOT NULL,
    PRIMARY KEY (BUKRS, PRCTR)
);

CREATE TABLE IF NOT EXISTS dim_cost_center_group (
    BUKRS INT NOT NULL,
    KOSTL_GROUP VARCHAR(40) NOT NULL,
    GROUP_TXT VARCHAR(100) NOT NULL,
    PRIMARY KEY (BUKRS, KOSTL_GROUP)
);

CREATE TABLE IF NOT EXISTS dim_cost_center (
    BUKRS INT NOT NULL,
    KOSTL BIGINT NOT NULL,
    KOSTL_GROUP VARCHAR(40) NOT NULL,
    CC_TYPE VARCHAR(30) NOT NULL,
    PRCTR VARCHAR(20) NOT NULL,
    KTEXT VARCHAR(100) NOT NULL,
    PRIMARY KEY (BUKRS, KOSTL)
);

-- ----------------------------------------------------------------------------
-- 2. Fact & Extension Tables
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS acdoca_actuals (
    BUKRS INT NOT NULL,
    BELNR BIGINT NOT NULL,
    GJAHR INT NOT NULL,
    MONAT INT NOT NULL,
    BUDAT DATE NOT NULL,
    BLDAT DATE NULL,
    BLART VARCHAR(10) NULL,
    WAERS VARCHAR(10) NOT NULL,
    VERSION VARCHAR(10) NULL,
    USNAM VARCHAR(50) NULL,
    STBLG VARCHAR(30) NULL,
    BUZEI INT NOT NULL,
    BSCHL VARCHAR(10) NULL,
    SHKZG CHAR(1) NOT NULL,
    HKONT INT NOT NULL,
    KOSTL BIGINT NULL,
    PRCTR VARCHAR(20) NULL,
    DMBTR DECIMAL(18, 2) NOT NULL,
    WRBTR DECIMAL(18, 2) NULL,
    PRIMARY KEY (BUKRS, GJAHR, BELNR, BUZEI)
);

CREATE TABLE IF NOT EXISTS plan_versions (
    BUKRS INT NOT NULL,
    GJAHR INT NOT NULL,
    MONAT INT NOT NULL,
    VERSION INT NOT NULL,
    VERSION_TXT VARCHAR(50) NOT NULL,
    KOSTL BIGINT NULL,
    PRCTR VARCHAR(20) NULL,
    HKONT INT NOT NULL,
    CATEGORY VARCHAR(30) NOT NULL,
    WAERS VARCHAR(10) NOT NULL,
    DMBTR DECIMAL(18, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS fpa_enriched_monthly (
    company_code INT NOT NULL,
    fiscal_year INT NOT NULL,
    fiscal_month INT NOT NULL,
    currency VARCHAR(10) NOT NULL,
    Actual_Revenue DECIMAL(18, 2) NOT NULL,
    Actual_COGS DECIMAL(18, 2) NOT NULL,
    Actual_Personnel DECIMAL(18, 2) NOT NULL,
    Actual_OPEX DECIMAL(18, 2) NOT NULL,
    Actual_Depreciation DECIMAL(18, 2) NOT NULL,
    Budget_COGS DECIMAL(18, 2) NOT NULL,
    Budget_Depreciation DECIMAL(18, 2) NOT NULL,
    Budget_OPEX DECIMAL(18, 2) NOT NULL,
    Budget_Personnel DECIMAL(18, 2) NOT NULL,
    Budget_Revenue DECIMAL(18, 2) NOT NULL,
    Forecast_COGS DECIMAL(18, 2) NOT NULL,
    Forecast_Depreciation DECIMAL(18, 2) NOT NULL,
    Forecast_OPEX DECIMAL(18, 2) NOT NULL,
    Forecast_Personnel DECIMAL(18, 2) NOT NULL,
    Forecast_Revenue DECIMAL(18, 2) NOT NULL,
    Actual_Gross_Profit DECIMAL(18, 2) NOT NULL,
    Actual_Operating_Profit DECIMAL(18, 2) NOT NULL,
    Budget_Gross_Profit DECIMAL(18, 2) NOT NULL,
    Budget_Operating_Profit DECIMAL(18, 2) NOT NULL,
    PRIMARY KEY (company_code, fiscal_year, fiscal_month)
);

-- ----------------------------------------------------------------------------
-- 3. Sign-Corrected Views (Fixes revenue + positive_cogs sign error)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_financial_actuals_ext AS
SELECT
    a.BUKRS AS company_code,
    a.BELNR AS document_number,
    a.GJAHR AS fiscal_year,
    a.MONAT AS fiscal_month,
    a.BUDAT AS posting_date,
    a.WAERS AS currency,
    a.BUZEI AS line_item,
    a.SHKZG AS debit_credit,
    a.HKONT AS gl_account,
    a.KOSTL AS cost_center,
    a.PRCTR AS profit_center,
    a.DMBTR AS local_currency_amount,
    g.TXT50 AS gl_account_name,
    g.CATEGORY AS financial_category,
    g.SEASONALITY AS seasonality_driver,
    CASE
        WHEN a.SHKZG = 'S' THEN a.DMBTR
        WHEN a.SHKZG = 'H' THEN -a.DMBTR
        ELSE NULL
    END AS signed_amount
FROM acdoca_actuals a
LEFT JOIN dim_gl_account g
    ON a.HKONT = g.HKONT;

-- Positive magnitudes for both Revenue and Expenses; Gross/Operating Profit subtract costs.
CREATE OR REPLACE VIEW vw_monthly_pnl_corrected AS
WITH monthly_components AS (
    SELECT
        company_code,
        fiscal_year,
        fiscal_month,
        currency,
        -SUM(CASE WHEN financial_category = 'REVENUE' THEN signed_amount ELSE 0 END) AS revenue,
        SUM(CASE WHEN financial_category = 'COGS' THEN signed_amount ELSE 0 END) AS cogs,
        SUM(CASE WHEN financial_category = 'PERSONNEL' THEN signed_amount ELSE 0 END) AS personnel,
        SUM(CASE WHEN financial_category = 'OPEX' THEN signed_amount ELSE 0 END) AS opex,
        SUM(CASE WHEN financial_category = 'DEPRECIATION' THEN signed_amount ELSE 0 END) AS depreciation
    FROM vw_financial_actuals_ext
    GROUP BY company_code, fiscal_year, fiscal_month, currency
)
SELECT
    company_code,
    fiscal_year,
    fiscal_month,
    currency,
    revenue,
    cogs,
    personnel,
    opex,
    depreciation,
    (revenue - cogs) AS gross_profit,
    (revenue - cogs - personnel - opex - depreciation) AS operating_profit,
    100.0 * (revenue - cogs) / NULLIF(revenue, 0) AS gross_margin_pct,
    100.0 * (revenue - cogs - personnel - opex - depreciation) / NULLIF(revenue, 0) AS operating_margin_pct
FROM monthly_components;

-- Corrected Cost Center Expense Ranking (debit-normal signed_amount is positive expense)
CREATE OR REPLACE VIEW vw_cost_center_spending_corrected AS
SELECT
    f.company_code,
    f.fiscal_year,
    f.cost_center,
    cc.KOSTL_GROUP AS cost_center_group,
    cc.CC_TYPE AS cost_center_type,
    f.currency,
    SUM(f.signed_amount) AS total_expense
FROM vw_financial_actuals_ext f
LEFT JOIN dim_cost_center cc
    ON f.company_code = cc.BUKRS AND f.cost_center = cc.KOSTL
WHERE f.financial_category IN ('COGS', 'PERSONNEL', 'OPEX', 'DEPRECIATION')
  AND f.cost_center IS NOT NULL
GROUP BY
    f.company_code, f.fiscal_year, f.cost_center,
    cc.KOSTL_GROUP, cc.CC_TYPE, f.currency;

-- Profit Center Full P&L & Margin View (previously only Revenue was analyzed)
CREATE OR REPLACE VIEW vw_profit_center_pnl AS
WITH pc_comp AS (
    SELECT
        f.company_code,
        f.fiscal_year,
        f.profit_center,
        pc.PTEXT AS profit_center_name,
        f.currency,
        -SUM(CASE WHEN f.financial_category = 'REVENUE' THEN f.signed_amount ELSE 0 END) AS revenue,
        SUM(CASE WHEN f.financial_category = 'COGS' THEN f.signed_amount ELSE 0 END) AS cogs,
        SUM(CASE WHEN f.financial_category IN ('PERSONNEL', 'OPEX', 'DEPRECIATION') THEN f.signed_amount ELSE 0 END) AS opex_and_depr
    FROM vw_financial_actuals_ext f
    LEFT JOIN dim_profit_center pc
        ON f.company_code = pc.BUKRS AND f.profit_center = pc.PRCTR
    WHERE f.profit_center IS NOT NULL
    GROUP BY f.company_code, f.fiscal_year, f.profit_center, pc.PTEXT, f.currency
)
SELECT
    company_code,
    fiscal_year,
    profit_center,
    profit_center_name,
    currency,
    revenue,
    cogs,
    opex_and_depr,
    (revenue - cogs - opex_and_depr) AS operating_profit,
    100.0 * (revenue - cogs - opex_and_depr) / NULLIF(revenue, 0) AS operating_margin_pct
FROM pc_comp;


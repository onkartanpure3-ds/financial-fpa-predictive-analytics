# Power BI Integration Guide for FP&A Extensions

This guide explains how to connect the newly generated datasets in `data/extensions/` to `powerbi/Financial_Performance_FPA_Predictive_Analytics.pbix` without altering any existing visuals.

## 1. Run the Extension Pipeline
```bash
python scripts/run_fpa_pipeline.py
```
This populates `data/extensions/` with:
- `enriched_actual_budget_forecast.csv`
- `operating_profit_variance_bridge.csv`
- `cash_flow_schedule.csv`
- `forecast_monthly_predictions.csv`
- `forecast_accuracy_benchmark.csv`
- `scenarios_monthly.csv`

## 2. Add Tables & Relationships in Power BI Desktop
1. **Get Data -> Text/CSV** for `cash_flow_schedule.csv`, `forecast_monthly_predictions.csv`, `forecast_accuracy_benchmark.csv`, and `scenarios_monthly.csv`.
2. Link each new table on `company_code` (to `dim_company_code[BUKRS]`) and `fiscal_year`/`fiscal_month` (or a shared `Date` dimension). Keep currency slicing (`EUR`, `USD`, `INR`) active on all pages so currencies are never summed unadjusted.
3. Import measures from `powerbi/extensions/extensions_dax_measures.dax`.

## 3. Recommended New Report Pages
- **Page 5 — Variance Bridge & Cost Drivers:**
  - Waterfall chart using `Budget Operating Profit`, `Bridge Revenue Impact`, `Bridge COGS Impact`, `Bridge Personnel Impact`, `Bridge OPEX Impact`, `Bridge Depreciation Impact`, and `Operating Profit`.
  - Add `ML Revenue RMSE` and `Rolling Forecast Revenue RMSE` cards alongside `MAPE %` on Page 3.
- **Page 6 — Cash Flow & Liquidity:**
  - KPI cards for `Total EBITDA`, `Operating Cash Flow`, `Free Cash Flow`, and `Cash Conversion Ratio %`.
  - Line & clustered column chart showing monthly `EBITDA` vs `Operating Cash Flow` and cumulative `Free Cash Flow`.
- **Page 7 — Scenario Planning (Best / Base / Worst):**
  - Slicer on `scenarios_monthly[scenario]` (`Best`, `Base`, `Worst`).
  - Clustered column & line comparison for `Scenario Revenue`, `Scenario Operating Profit`, `Scenario Free Cash Flow`, plus `Best Case Upside OP` and `Worst Case Downside OP` cards.


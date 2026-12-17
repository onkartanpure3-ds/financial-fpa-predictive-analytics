# FP&A Predictive Analytics — Extensions & Enhancements Documentation

> **Attribution & Preservation Notice:**  
> The original Financial Performance & FP&A Predictive Analytics project (notebook, MySQL analysis, Power BI `.pbix`, DAX measures, analytical outputs, and documentation) was authored by **Shruti Meshram** using the SAP FP&A dataset by **Ajay Kumar** ([doi.org/10.5281/zenodo.21888240](https://doi.org/10.5281/zenodo.21888240), CC BY 4.0).  
> All original files remain preserved intact. Every enhancement listed below is documented and stored separately under `config/`, `src/`, `scripts/`, `sql/extensions/`, `powerbi/extensions/`, `tests/`, `data/extensions/`, and `reports/`.

---

## Summary of New Capabilities Added

| FP&A Domain | Enhancement Implemented | Key Files |
|---|---|---|
| **1. Financial Planning & Budgeting** | Driver-based 2026 monthly & G/L-level budget engine using `dim_gl_account.csv` (`PL_RATIO`, `SEASONALITY`) + YTD Actual & Forecast-to-Go (`FY Rolling Outlook`) + optional EUR FX translation | `config/fpa_assumptions.yaml`, `src/financial_model.py` |
| **2. Revenue, Cost & Cash Flow Forecasting** | Expanded ML & statistical forecasting to **all 3 companies** (`1000` EUR, `2000` USD, `3000` INR) and **all 5 P&L lines** (`Revenue`, `COGS`, `Personnel`, `OPEX`, `Depreciation`), plus an **Indirect Cash Flow & Working Capital schedule** (`140000` AR, `160000` AP, `170000/490000` Accrued Liabilities) | `src/forecasting.py`, `src/financial_model.py` |
| **3. Budget vs. Actual Variance Analysis** | Full Actual vs. Budget dollar & `%` variances, Favorable/Unfavorable flags, YTD cumulative tracking, and an exact **Operating Profit Variance Bridge** (`Budget OP + Rev/COGS/Pers/OPEX/Depr Impacts = Actual OP`) | `src/variance_profitability.py`, `sql/extensions/02_variance_bridge_and_drivers.sql` |
| **4. Financial Modeling** | Integrated P&L → EBITDA → NOPAT → Net Working Capital (`Delta_NWC`) → Operating Cash Flow → CapEx → Free Cash Flow model | `src/financial_model.py` |
| **5. Profitability & Cost Driver Analysis** | Entity cost-to-revenue ratios, Degree of Operating Leverage, G/L Fixed vs. Variable cost taxonomy, and optional Profit Center P&L (`vw_profit_center_pnl` / `profit_center_pnl`) | `src/variance_profitability.py`, `sql/extensions/01_schema_and_fixed_pnl_views.sql` |
| **6. Scenario Analysis (Best / Base / Worst)** | Deterministic Best / Base / Worst driver shocks across P&L & Cash Flow + stochastic `P10` / `P50` / `P90` Random Forest tree-quantile intervals | `src/scenarios.py`, `powerbi/extensions/extensions_dax_measures.dax` |
| **7. Forecast Accuracy (MAPE & RMSE)** | Standardized `MAE`, `RMSE`, `MAPE %`, `WAPE %`, and `Bias %` across Rolling Forecast, Seasonal Naive, Ridge Trend+Seasonal, and Random Forest, plus expanding-window walk-forward CV and SQL/DAX accuracy parity | `src/forecasting.py`, `sql/extensions/03_forecast_accuracy_scenarios.sql`, `powerbi/extensions/extensions_dax_measures.dax` |
| **8. Management Reporting & Automation** | Reproducible CLI pipeline generating normalized extension CSVs, automated Markdown variance commentary (`reports/management_report.md`), and a formatted 7-tab Excel Management Pack (`reports/FPA_Management_Pack.xlsx`) | `scripts/run_fpa_pipeline.py`, `src/reporting.py`, `powerbi/extensions/PBIX_Integration_Guide.md` |

## Defects Resolved in Extension SQL & DAX
1. **SQL P&L Sign Convention (`sql/extensions/01_schema_and_fixed_pnl_views.sql`):** Fixes `revenue + cogs` (which added positive debit expenses to positive revenue in `sql/mysql_fpa_analysis.sql`) by explicitly subtracting positive expense magnitudes (`revenue - cogs - personnel - opex - depreciation`), and fixes `vw_cost_center_spending_corrected` to sum positive expense rather than negating debit balances.
2. **DAX Scale & Hardcoding (`powerbi/extensions/extensions_dax_measures.dax`):** Eliminates the decimal-vs-100 scale mismatch in `ML MAPE` vs `2025 Rolling Forecast MAPE`, removes hardcoded `company_code = 1000, fiscal_year = 2025` filters, and adds `ML Revenue RMSE`, `Rolling Forecast Revenue RMSE`, and `ML Forecast Bias %`.

## How to Run & Test
```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Execute end-to-end FP&A pipeline
python scripts/run_fpa_pipeline.py

# 3. Run automated verification suite
pytest -v
```


# Financial Performance & FP&A Predictive Analytics

**End-to-end financial planning, performance reporting, revenue forecasting and transaction anomaly detection using Python, MySQL and Power BI.**

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white) ![MySQL](https://img.shields.io/badge/MySQL-4479A1?style=flat-square&logo=mysql&logoColor=white) ![Power BI](https://img.shields.io/badge/Power%20BI-F2C811?style=flat-square&logo=powerbi&logoColor=black) ![Scikit-learn](https://img.shields.io/badge/Scikit--learn-F7931E?style=flat-square&logo=scikitlearn&logoColor=white)

## Executive Summary

This project demonstrates a Financial Planning & Analysis (FP&A) workflow using SAP-style accounting data. It transforms raw financial transactions into validated financial reports, budget variance insights, predictive revenue forecasts and risk indicators through a four-page Power BI dashboard.

The solution processes **159,934 accounting transaction lines across 79,967 accounting documents**, covering fiscal years 2022–2025 and three company codes.

## Table of Contents

- [Business Objectives](#business-objectives)
- [Key Results](#key-results)
- [Dataset](#dataset)
- [Technology Stack](#technology-stack)
- [Solution Architecture](#solution-architecture)
- [Analytical Methodology](#analytical-methodology)
- [Power BI Dashboard](#power-bi-dashboard)
- [Key Findings](#key-findings)
- [Repository Structure](#repository-structure)
- [Getting Started](#getting-started)
- [Limitations and Future Enhancements](#limitations-and-future-enhancements)

## Business Objectives

- Validate accounting data and reconcile debit and credit entries.
- Construct monthly Profit & Loss (P&L) statements and monitor profitability.
- Compare actual financial performance against budget and rolling forecasts.
- Evaluate machine-learning revenue forecasts against the existing planning baseline.
- Identify potentially unusual transactions for finance review.
- Consolidate financial KPIs into an executive reporting dashboard.

## Key Results

| Performance indicator | Result |
|:---|---:|
| Accounting transaction lines analyzed | 159,934 |
| Accounting documents | 79,967 |
| Document-level debit/credit reconciliation | **100%** |
| Random Forest revenue forecast MAPE (2025) | **6.27%** |
| Rolling forecast MAPE (2025) | **5.69%** |
| Potential unusual transactions flagged | **1,578 (0.99%)** |

## Dataset

The project uses an SAP-style FP&A dataset containing ACDOCA universal journal transactions, general ledger (G/L), cost center and profit center master data, alongside Budget and Rolling Forecast plan versions.

| Attribute | Description |
|:---|:---|
| Fiscal period | 2022–2025 |
| Company codes | 1000, 2000, 3000 |
| Currencies | EUR, USD, INR |
| Planning versions | Budget and Rolling Forecast |
| Dataset author | Ajay Kumar |
| Data license | CC BY 4.0 |

**Dataset source:** [SAP FP&A Dataset — Zenodo](https://doi.org/10.5281/zenodo.21888240)

Large raw transaction files are excluded from the repository and must be downloaded from the original source.

## Technology Stack

| Technology | Application |
|:---|:---|
| Python / Pandas | Data cleaning, transformation and financial analysis |
| Scikit-learn | Revenue forecasting and anomaly detection |
| MySQL | Data validation, financial views and analytical queries |
| Power BI | Financial dashboards and management reporting |
| DAX | Financial measures and KPI calculations |
| Kaggle | Python notebook environment |

## Solution Architecture

```mermaid
flowchart TD
    A[SAP-style financial transactions and master data] --> B[Python: Cleaning and validation]
    B --> C[Financial classification and P&L]
    C --> D[Budget and variance analysis]
    C --> E[Random Forest revenue forecasting]
    B --> F[Isolation Forest anomaly detection]
    B --> G[MySQL financial analysis]
    C --> H[Power BI and DAX]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I[Financial reporting and decision support]
```

*Conceptual view of the analytical workflow.*

## Analytical Methodology

### 1. Data Cleaning & Financial Reconciliation

- Standardized SAP field names and checked missing values and duplicates.
- Created signed transaction amounts using debit-positive and credit-negative conventions.
- Reconciled debit and credit amounts at accounting document level.

### 2. Financial Classification & Profitability Analysis

Mapped G/L accounts into Revenue, Cost of Goods Sold (COGS), Personnel, Operating Expenses (OPEX), Depreciation and Balance Sheet categories. Constructed monthly P&L metrics, including gross profit, operating profit and associated margins.

### 3. Budget & Variance Analysis

Compared actual results against Budget and Rolling Forecast at monthly and financial component levels to support performance monitoring and identification of deviations from plan.

### 4. Predictive Revenue Forecasting

| Model configuration | Description |
|:---|:---|
| Algorithm | Random Forest Regressor |
| Features | Revenue lags: 1, 2, 3 and 12 periods |
| Validation approach | Chronological train/test split |
| Test period | January–December 2025 |
| Evaluation metrics | MAE, RMSE and MAPE |
| Benchmark | Rolling Forecast |

The chronological split preserves the time ordering of the observations. The model is evaluated against the existing rolling forecast rather than in isolation.

### 5. Financial Anomaly Detection

Applied Isolation Forest with a 1% contamination setting using transaction amount, financial category and debit/credit context. The resulting flags identify transactions that may warrant further investigation.

### 6. SQL-Based Financial Analysis

Developed MySQL queries for data-quality checks, reusable financial views, revenue and profitability analysis, expense reporting and variance analysis.

## Power BI Dashboard

The report organizes financial analysis into four dedicated pages:

| Page | Reporting focus |
|:---|:---|
| **01 — Executive FP&A** | Financial performance, P&L and profitability |
| **02 — Budget & Variance** | Actual vs. Budget and Rolling Forecast comparisons |
| **03 — Forecast & ML** | Revenue predictions and forecast accuracy |
| **04 — Financial Anomaly Detection** | Potential unusual transactions for finance review |

[Explore Power BI files](./powerbi/) · [Explore SQL analysis](./sql/) · [Explore Python notebooks](./notebooks/)

## Key Findings

- **Financial data integrity:** 100% document-level debit/credit reconciliation was achieved. This does not establish that every transaction is error-free.
- **Forecast benchmarking:** The rolling forecast outperformed Random Forest on the 2025 test period, with MAPE of 5.69% versus 6.27% — a difference of 0.58 percentage points.
- **Seasonality:** The lag-12 feature had the highest importance, suggesting a year-over-year pattern in the model's revenue predictions.
- **Risk monitoring:** 1,578 transaction lines were flagged as potentially unusual, providing candidates for targeted finance review rather than confirmed fraud cases.

## Repository Structure

```text
.
├── notebooks/    # Python analysis, forecasting and anomaly detection
├── sql/          # MySQL validation and financial analysis queries
├── powerbi/      # Power BI report (.pbix) and DAX measures
├── data/         # Analysis outputs and master-data dimension tables
├── docs/         # Full project documentation
└── README.md     # Project overview and usage guide
```

## Getting Started

### Prerequisites

- Python with Pandas and Scikit-learn (or a Kaggle notebook environment)
- MySQL
- Power BI Desktop

Install the core Python libraries if running locally:

```bash
pip install pandas scikit-learn
```

### Reproduce the Workflow

1. Clone or download this repository.
2. Download the raw dataset from the [original Zenodo source](https://doi.org/10.5281/zenodo.21888240).
3. Open the notebook in `notebooks/` and configure dataset paths for your environment.
4. Run the data validation, financial analysis, forecasting and anomaly detection workflow.
5. Configure the MySQL environment and execute the relevant scripts in `sql/`.
6. Open the `.pbix` report in Power BI Desktop, configure its data sources and refresh the report as needed.
7. Consult `docs/` for project-specific implementation details.

These are general setup instructions; exact filenames, dependency versions and database configuration are not specified in the reference documentation.

## Limitations and Future Enhancements

**Current limitations**

- EUR, USD and INR amounts are not aggregated together because no foreign exchange conversion was applied.
- Feature importance indicates model reliance, not causation.
- Anomaly flags are review candidates, not proof of accounting errors or fraud.
- Forecast performance is reported for the 2025 test period and does not establish future accuracy.

**Proposed future enhancements (not implemented)**

- Introduce FX conversion for consolidated multi-currency reporting.
- Evaluate additional forecasting models using rolling time-series validation.
- Extend financial planning to scenario modeling and cash flow forecasting.
- Automate data refresh and recurring management reporting.

## Acknowledgements & Data Attribution

Dataset credit: **Ajay Kumar**, SAP FP&A dataset, [Zenodo](https://doi.org/10.5281/zenodo.21888240), licensed under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

The dataset license applies to the source data; a separate repository code license is not specified in the reference README.

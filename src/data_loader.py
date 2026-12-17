"""Data loading and schema validation utilities for FP&A extensions."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import yaml


REQUIRED_ABF_COLUMNS = {
    "company_code",
    "fiscal_year",
    "fiscal_month",
    "currency",
    "Actual_Revenue",
    "Actual_COGS",
    "Actual_Personnel",
    "Actual_OPEX",
    "Actual_Depreciation",
    "Budget_Revenue",
    "Budget_COGS",
    "Budget_Personnel",
    "Budget_OPEX",
    "Budget_Depreciation",
    "Forecast_Revenue",
    "Forecast_COGS",
    "Forecast_Personnel",
    "Forecast_OPEX",
    "Forecast_Depreciation",
    "Actual_Gross_Profit",
    "Actual_Operating_Profit",
}


def load_config(config_path: Path | str) -> dict[str, Any]:
    """Load YAML FP&A assumptions and model parameters."""
    path = Path(config_path)
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_master_data(data_dir: Path | str) -> dict[str, pd.DataFrame]:
    """Load SAP-style master dimension CSVs from data/master_data."""
    master_dir = Path(data_dir) / "master_data"
    return {
        "company": pd.read_csv(master_dir / "dim_company_code.csv"),
        "gl_account": pd.read_csv(master_dir / "dim_gl_account.csv"),
        "cost_center": pd.read_csv(master_dir / "dim_cost_center.csv"),
        "cost_center_group": pd.read_csv(master_dir / "dim_cost_center_group.csv"),
        "profit_center": pd.read_csv(master_dir / "dim_profit_center.csv"),
    }


def load_actual_budget_forecast(data_dir: Path | str) -> pd.DataFrame:
    """Load monthly Actual vs. Budget vs. Forecast P&L data and standardize expense magnitudes.

    Preserves all original columns while adding positive magnitude columns
    (Actual_*_Abs) and a canonical month-start `date` column.
    """
    path = Path(data_dir) / "actual_budget_forecast.csv"
    df = pd.read_csv(path)
    missing = REQUIRED_ABF_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns in {path}: {sorted(missing)}")

    df = df.copy()
    df["company_code"] = df["company_code"].astype(int)
    df["fiscal_year"] = df["fiscal_year"].astype(int)
    df["fiscal_month"] = df["fiscal_month"].astype(int)
    df["date"] = pd.to_datetime(
        df["fiscal_year"].astype(str)
        + "-"
        + df["fiscal_month"].astype(str).str.zfill(2)
        + "-01"
    )
    df = df.sort_values(["company_code", "date"]).reset_index(drop=True)

    # Original export stores Actual_* costs as negative numbers and Budget/Forecast as positive.
    for comp in ("COGS", "Personnel", "OPEX", "Depreciation"):
        df[f"Actual_{comp}_Abs"] = df[f"Actual_{comp}"].abs()

    return df


def load_optional_raw_data(raw_dir: Path | str) -> dict[str, pd.DataFrame] | None:
    """Load raw Zenodo transaction files if present locally under data/raw/."""
    raw_path = Path(raw_dir)
    actuals_file = raw_path / "acdoca_actuals.csv"
    plan_file = raw_path / "plan_versions.csv"
    if not actuals_file.exists():
        return None
    out: dict[str, pd.DataFrame] = {
        "acdoca_actuals": pd.read_csv(actuals_file, low_memory=False)
    }
    if plan_file.exists():
        out["plan_versions"] = pd.read_csv(plan_file, low_memory=False)
    return out


def load_existing_outputs(data_dir: Path | str) -> dict[str, pd.DataFrame]:
    """Load existing notebook output CSVs for benchmarking and reconciliation."""
    base = Path(data_dir)
    return {
        "forecast_results": pd.read_csv(base / "forecast_results.csv"),
        "anomaly_investigation": pd.read_csv(base / "anomaly_investigation.csv"),
        "final_kpi_summary": pd.read_csv(base / "final_kpi_summary.csv"),
    }


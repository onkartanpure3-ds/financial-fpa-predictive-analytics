"""Multi-entity, multi-component forecasting and MAPE/RMSE/Bias evaluation."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


TARGET_MAP = {
    "Revenue": ("Actual_Revenue", "Forecast_Revenue"),
    "COGS": ("Actual_COGS_Abs", "Forecast_COGS"),
    "Personnel": ("Actual_Personnel_Abs", "Forecast_Personnel"),
    "OPEX": ("Actual_OPEX_Abs", "Forecast_OPEX"),
    "Depreciation": ("Actual_Depreciation_Abs", "Forecast_Depreciation"),
}


def compute_mae(y_true: np.ndarray | pd.Series, y_pred: np.ndarray | pd.Series) -> float:
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    return float(np.mean(np.abs(yt - yp)))


def compute_rmse(y_true: np.ndarray | pd.Series, y_pred: np.ndarray | pd.Series) -> float:
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    return float(np.sqrt(np.mean((yt - yp) ** 2)))


def compute_mape(y_true: np.ndarray | pd.Series, y_pred: np.ndarray | pd.Series) -> float:
    """Compute Mean Absolute Percentage Error on a 0-100 scale, guarding zeros."""
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    mask = yt != 0
    if not np.any(mask):
        return 0.0
    return float(np.mean(np.abs((yt[mask] - yp[mask]) / yt[mask])) * 100.0)


def compute_wape(y_true: np.ndarray | pd.Series, y_pred: np.ndarray | pd.Series) -> float:
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    denom = np.sum(np.abs(yt))
    if denom == 0:
        return 0.0
    return float((np.sum(np.abs(yt - yp)) / denom) * 100.0)


def compute_bias_pct(y_true: np.ndarray | pd.Series, y_pred: np.ndarray | pd.Series) -> float:
    """Percentage Forecast Bias: positive = over-forecasting, negative = under-forecasting."""
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    mask = yt != 0
    if not np.any(mask):
        return 0.0
    return float(np.mean((yp[mask] - yt[mask]) / yt[mask]) * 100.0)


def evaluate_forecast_series(
    y_true: np.ndarray | pd.Series, y_pred: np.ndarray | pd.Series
) -> dict[str, float]:
    """Return standardized MAE, RMSE, MAPE (%), WAPE (%), and Bias (%) metrics."""
    return {
        "MAE": compute_mae(y_true, y_pred),
        "RMSE": compute_rmse(y_true, y_pred),
        "MAPE_%": compute_mape(y_true, y_pred),
        "WAPE_%": compute_wape(y_true, y_pred),
        "Bias_%": compute_bias_pct(y_true, y_pred),
    }


def _prepare_lag_features(series_df: pd.DataFrame, target_col: str) -> pd.DataFrame:
    """Build chronological lag and cyclical seasonal features without future leakage."""
    d = series_df.sort_values("date").reset_index(drop=True).copy()
    d["time_idx"] = np.arange(len(d), dtype=float)
    d["month_sin"] = np.sin(2.0 * np.pi * d["fiscal_month"] / 12.0)
    d["month_cos"] = np.cos(2.0 * np.pi * d["fiscal_month"] / 12.0)
    for lag in (1, 2, 3, 12):
        d[f"lag_{lag}"] = d[target_col].shift(lag)
    return d


def _fit_and_predict_models(
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    target_col: str,
    random_state: int = 42,
) -> dict[str, np.ndarray]:
    """Fit Seasonal Naive, Ridge Trend+Seasonal, and Random Forest models on lag-ready splits."""
    assert train_df["date"].max() < test_df["date"].min(), "Chronological leakage detected!"

    lag_features = ["lag_1", "lag_2", "lag_3", "lag_12"]
    ridge_features = ["time_idx", "month_sin", "month_cos", "lag_1", "lag_12"]

    # 1. Seasonal Naive (lag_12)
    seasonal_naive_pred = test_df["lag_12"].to_numpy(dtype=float)

    # 2. Ridge Trend + Seasonal (captures secular growth trend + YoY seasonality)
    ridge = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    ridge.fit(train_df[ridge_features], train_df[target_col])
    ridge_pred = ridge.predict(test_df[ridge_features])

    # 3. Random Forest (matches original notebook hyperparameters) + tree-quantile intervals
    rf = RandomForestRegressor(n_estimators=300, max_depth=5, random_state=random_state)
    rf.fit(train_df[lag_features], train_df[target_col])
    rf_pred = rf.predict(test_df[lag_features])

    tree_preds = np.vstack([tree.predict(test_df[lag_features].to_numpy()) for tree in rf.estimators_])
    rf_p10 = np.percentile(tree_preds, 10, axis=0)
    rf_p50 = np.percentile(tree_preds, 50, axis=0)
    rf_p90 = np.percentile(tree_preds, 90, axis=0)

    return {
        "Seasonal_Naive_Lag12": seasonal_naive_pred,
        "Ridge_Trend_Seasonal": ridge_pred,
        "Random_Forest_Lag": rf_pred,
        "RF_P10": rf_p10,
        "RF_P50": rf_p50,
        "RF_P90": rf_p90,
    }


def run_multi_component_forecast_benchmark(
    enriched_df: pd.DataFrame,
    config: dict[str, Any],
) -> dict[str, pd.DataFrame]:
    """Forecast Revenue and Cost components across all companies and benchmark MAPE & RMSE."""
    fc_cfg = config["forecasting"]
    horizon = int(fc_cfg["test_horizon_months"])
    seed = int(fc_cfg["random_state"])

    summary_rows: list[dict[str, Any]] = []
    prediction_rows: list[pd.DataFrame] = []
    wf_rows: list[dict[str, Any]] = []

    for cc, grp in enriched_df.groupby("company_code", sort=True):
        currency = str(grp["currency"].iloc[0])
        for comp_name, (actual_col, rolling_col) in TARGET_MAP.items():
            feat_df = _prepare_lag_features(grp, actual_col).dropna().reset_index(drop=True)
            train_df = feat_df.iloc[:-horizon].copy()
            test_df = feat_df.iloc[-horizon:].copy()

            preds = _fit_and_predict_models(train_df, test_df, actual_col, random_state=seed)
            y_true = test_df[actual_col].to_numpy(dtype=float)

            method_preds = {
                "Rolling_Forecast": test_df[rolling_col].to_numpy(dtype=float),
                "Seasonal_Naive_Lag12": preds["Seasonal_Naive_Lag12"],
                "Ridge_Trend_Seasonal": preds["Ridge_Trend_Seasonal"],
                "Random_Forest_Lag": preds["Random_Forest_Lag"],
            }

            for method_name, y_hat in method_preds.items():
                metrics = evaluate_forecast_series(y_true, y_hat)
                summary_rows.append(
                    {
                        "company_code": int(cc),
                        "currency": currency,
                        "component": comp_name,
                        "forecast_method": method_name,
                        "train_months": len(train_df),
                        "test_months": len(test_df),
                        "test_start": str(test_df["date"].min().date()),
                        "test_end": str(test_df["date"].max().date()),
                        **metrics,
                    }
                )

            pred_frame = test_df[["company_code", "fiscal_year", "fiscal_month", "date", "currency"]].copy()
            pred_frame["component"] = comp_name
            pred_frame["Actual_Value"] = y_true
            pred_frame["Rolling_Forecast"] = method_preds["Rolling_Forecast"]
            pred_frame["Seasonal_Naive_Lag12"] = method_preds["Seasonal_Naive_Lag12"]
            pred_frame["Ridge_Trend_Seasonal"] = method_preds["Ridge_Trend_Seasonal"]
            pred_frame["Random_Forest_Lag"] = method_preds["Random_Forest_Lag"]
            pred_frame["RF_P10"] = preds["RF_P10"]
            pred_frame["RF_P50"] = preds["RF_P50"]
            pred_frame["RF_P90"] = preds["RF_P90"]
            prediction_rows.append(pred_frame)

            # Expanding-window walk-forward validation for Revenue (3 folds on 36 lag-ready rows)
            if comp_name == "Revenue" and len(feat_df) >= 30:
                for train_end in (18, 24, 30):
                    wf_train = feat_df.iloc[:train_end].copy()
                    wf_test = feat_df.iloc[train_end : train_end + 6].copy()
                    if len(wf_test) == 0:
                        continue
                    wf_preds = _fit_and_predict_models(wf_train, wf_test, actual_col, random_state=seed)
                    wf_true = wf_test[actual_col].to_numpy(dtype=float)
                    for m_name in ("Seasonal_Naive_Lag12", "Ridge_Trend_Seasonal", "Random_Forest_Lag"):
                        m_metrics = evaluate_forecast_series(wf_true, wf_preds[m_name])
                        wf_rows.append(
                            {
                                "company_code": int(cc),
                                "currency": currency,
                                "fold_train_months": len(wf_train),
                                "fold_test_months": len(wf_test),
                                "test_start": str(wf_test["date"].min().date()),
                                "test_end": str(wf_test["date"].max().date()),
                                "forecast_method": m_name,
                                **m_metrics,
                            }
                        )

    benchmark_df = pd.DataFrame(summary_rows)
    # Identify best model per company & component by lowest RMSE and lowest MAPE
    best_by_mape = benchmark_df.loc[
        benchmark_df.groupby(["company_code", "component"])["MAPE_%"].idxmin(),
        ["company_code", "component", "forecast_method"],
    ].rename(columns={"forecast_method": "Best_Method_by_MAPE"})
    benchmark_df = benchmark_df.merge(best_by_mape, on=["company_code", "component"], how="left")

    return {
        "benchmark_summary": benchmark_df,
        "monthly_predictions": pd.concat(prediction_rows, ignore_index=True),
        "walk_forward_cv": pd.DataFrame(wf_rows),
    }


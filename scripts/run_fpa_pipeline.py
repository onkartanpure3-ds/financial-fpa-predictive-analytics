"""End-to-end automated FP&A analytics, forecasting, scenario, and reporting pipeline."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.data_loader import (
    load_actual_budget_forecast,
    load_config,
    load_master_data,
    load_optional_raw_data,
)
from src.financial_model import (
    build_driver_based_budget,
    build_indirect_cash_flow,
    compute_fy_rolling_outlook,
)
from src.forecasting import run_multi_component_forecast_benchmark
from src.reporting import export_excel_management_pack, generate_markdown_management_report
from src.scenarios import run_scenario_analysis
from src.variance_profitability import (
    analyze_cost_drivers_and_profitability,
    build_operating_profit_bridge,
    compute_budget_and_forecast_variances,
)


def run_pipeline(root_dir: Path = ROOT_DIR) -> dict[str, Path]:
    """Execute the full FP&A extension pipeline and write normalized CSVs and reports."""
    config = load_config(root_dir / "config" / "fpa_assumptions.yaml")
    data_dir = root_dir / "data"
    ext_data_dir = data_dir / "extensions"
    ext_data_dir.mkdir(parents=True, exist_ok=True)
    reports_dir = root_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    master = load_master_data(data_dir)
    abf = load_actual_budget_forecast(data_dir)
    raw = load_optional_raw_data(data_dir / "raw")

    # 1. Variance & Profitability Analysis
    enriched = compute_budget_and_forecast_variances(abf, fx_rates=config["fx_rates_to_eur"])
    op_bridge = build_operating_profit_bridge(enriched)
    driver_outputs = analyze_cost_drivers_and_profitability(
        enriched,
        master["gl_account"],
        raw_actuals=raw["acdoca_actuals"] if raw else None,
        profit_center_df=master["profit_center"],
        cost_center_df=master["cost_center"],
    )

    # 2. Driver-Based Budgeting, Rolling Outlook & Indirect Cash Flow
    budget_outputs = build_driver_based_budget(enriched, master["gl_account"], config)
    fy_outlook = compute_fy_rolling_outlook(enriched, actuals_through_month=9)
    cash_flow = build_indirect_cash_flow(enriched, config)

    # 3. Multi-Company, Multi-Component Forecasting & Accuracy Evaluation
    fc_outputs = run_multi_component_forecast_benchmark(enriched, config)

    # 4. Best / Base / Worst Scenario Modeling
    scenario_outputs = run_scenario_analysis(
        budget_outputs["monthly_budget_plan"],
        config,
        monthly_predictions=fc_outputs["monthly_predictions"],
    )

    # 5. Persist normalized extension datasets (leaving original data/*.csv untouched)
    outputs_to_write = {
        "enriched_actual_budget_forecast.csv": enriched,
        "operating_profit_variance_bridge.csv": op_bridge,
        "entity_cost_drivers.csv": driver_outputs["entity_cost_drivers"],
        "gl_cost_taxonomy.csv": driver_outputs["gl_cost_taxonomy"],
        "driver_based_budget_2026.csv": budget_outputs["monthly_budget_plan"],
        "gl_budget_plan_2026.csv": budget_outputs["gl_budget_plan"],
        "fy_rolling_outlook.csv": fy_outlook,
        "cash_flow_schedule.csv": cash_flow,
        "forecast_accuracy_benchmark.csv": fc_outputs["benchmark_summary"],
        "forecast_monthly_predictions.csv": fc_outputs["monthly_predictions"],
        "forecast_walk_forward_cv.csv": fc_outputs["walk_forward_cv"],
        "scenarios_monthly.csv": scenario_outputs["monthly_scenarios"],
        "scenarios_annual.csv": scenario_outputs["annual_scenarios"],
    }
    if "profit_center_pnl" in driver_outputs:
        outputs_to_write["profit_center_pnl.csv"] = driver_outputs["profit_center_pnl"]

    written_paths: dict[str, Path] = {}
    for fname, frame in outputs_to_write.items():
        dest = ext_data_dir / fname
        frame.to_csv(dest, index=False)
        written_paths[fname] = dest

    # 6. Automated Management Reports
    md_path = generate_markdown_management_report(
        reports_dir / "management_report.md",
        enriched,
        op_bridge,
        cash_flow,
        fc_outputs["benchmark_summary"],
        scenario_outputs["annual_scenarios"],
        config,
    )
    written_paths["management_report.md"] = md_path

    excel_sheets = {
        "Executive_Summary": driver_outputs["entity_cost_drivers"],
        "Variance_Bridge": op_bridge,
        "FY_Rolling_Outlook": fy_outlook,
        "Cash_Flow_Schedule": cash_flow,
        "Forecast_Accuracy": fc_outputs["benchmark_summary"],
        "2026_Budget_Plan": budget_outputs["monthly_budget_plan"],
        "Scenarios_Annual": scenario_outputs["annual_scenarios"],
    }
    xlsx_path = export_excel_management_pack(reports_dir / "FPA_Management_Pack.xlsx", excel_sheets)
    written_paths["FPA_Management_Pack.xlsx"] = xlsx_path

    return written_paths


def main() -> None:
    parser = argparse.ArgumentParser(description="Run FP&A predictive analytics extensions pipeline.")
    parser.add_argument(
        "--root",
        type=Path,
        default=ROOT_DIR,
        help="Repository root directory (defaults to parent of scripts/).",
    )
    args = parser.parse_args()
    paths = run_pipeline(args.root)
    print(f"FP&A pipeline completed successfully. Generated {len(paths)} artifacts:")
    for key, p in paths.items():
        print(f"  - {key}: {p}")


if __name__ == "__main__":
    main()


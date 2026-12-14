from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from climepi.annual import forecast_annual_cases, validate_annual_panel


def make_annual_panel(years: int = 20) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "pathogen": ["MALARIA"] * years,
            "country_iso3": ["CMR"] * years,
            "year": list(range(2000, 2000 + years)),
            "cases": [float(500 + i * 20 + (i % 3) * 5) for i in range(years)],
        }
    )


class AnnualPanelTests(unittest.TestCase):
    def test_validation_rejects_duplicate_country_year(self) -> None:
        panel = make_annual_panel(12)
        panel.loc[1, "year"] = panel.loc[0, "year"]
        with self.assertRaisesRegex(ValueError, "Une ligne maximum"):
            validate_annual_panel(panel)

    def test_validation_rejects_negative_precipitation(self) -> None:
        panel = make_annual_panel(12)
        panel["precip_total_mm"] = 100.0
        panel.loc[0, "precip_total_mm"] = -1.0
        with self.assertRaisesRegex(ValueError, "precip_total_mm"):
            validate_annual_panel(panel)

    def test_forecast_uses_case_history_and_tests_on_later_years(self) -> None:
        run = forecast_annual_cases(make_annual_panel(), "MALARIA", "CMR")
        self.assertEqual(run.forecast_year, 2020)
        self.assertTrue((run.backtest["target_year"] >= run.backtest["year"].max() - 3).all())
        self.assertIn("naive_previous_year_mae", run.metrics)
        self.assertIn("case history only", run.forecast["forecast_basis"].iloc[0])

    def test_missing_calendar_year_does_not_create_fake_lag(self) -> None:
        panel = make_annual_panel(14)
        panel = panel.loc[panel["year"] != 2010]
        with self.assertRaisesRegex(ValueError, "Données annuelles insuffisantes"):
            forecast_annual_cases(panel, "MALARIA", "CMR")

    def test_rainfall_backtest_compares_same_years_against_case_only_model(self) -> None:
        panel = make_annual_panel(24)
        panel["precip_total_mm"] = [
            500 + ((year * 17) % 300) for year in panel["year"]
        ]
        run = forecast_annual_cases(panel, "MALARIA", "CMR")
        self.assertIsNotNone(run.climate_metrics)
        self.assertEqual(
            len(run.climate_backtest), run.climate_metrics["test_years"]
        )
        self.assertIn(
            "precip_total_mm", run.climate_feature_importance["feature"].values
        )
        self.assertIn("case history only", run.forecast["forecast_basis"].iloc[0])


if __name__ == "__main__":
    unittest.main()

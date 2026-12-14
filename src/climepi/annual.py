from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error


ANNUAL_REQUIRED_COLUMNS = ["pathogen", "country_iso3", "year", "cases"]


def validate_annual_panel(data: pd.DataFrame) -> pd.DataFrame:
    missing = sorted(set(ANNUAL_REQUIRED_COLUMNS) - set(data.columns))
    if missing:
        raise ValueError(f"Colonnes requises absentes : {', '.join(missing)}")
    panel = data.copy()
    panel["pathogen"] = panel["pathogen"].astype(str).str.strip().str.upper()
    panel["country_iso3"] = panel["country_iso3"].astype(str).str.strip().str.upper()
    panel["year"] = pd.to_numeric(panel["year"], errors="raise").astype(int)
    panel["cases"] = pd.to_numeric(panel["cases"], errors="raise")
    if "precip_total_mm" in panel:
        panel["precip_total_mm"] = pd.to_numeric(
            panel["precip_total_mm"], errors="raise"
        )
    if not panel["country_iso3"].str.fullmatch(r"[A-Z]{3}").all():
        raise ValueError("country_iso3 doit contenir un code ISO alpha-3.")
    if (panel["cases"].dropna() < 0).any():
        raise ValueError("La colonne cases ne peut pas contenir de valeurs négatives.")
    if "precip_total_mm" in panel and (
        panel["precip_total_mm"].dropna() < 0
    ).any():
        raise ValueError(
            "La colonne precip_total_mm ne peut pas contenir de valeurs négatives."
        )
    if panel.duplicated(["pathogen", "country_iso3", "year"]).any():
        raise ValueError("Une ligne maximum est autorisée par pathogène, pays et année.")
    if panel["year"].lt(1900).any() or panel["year"].gt(2100).any():
        raise ValueError("Année hors plage autorisée.")
    return panel.sort_values(["pathogen", "country_iso3", "year"]).reset_index(drop=True)


@dataclass
class AnnualForecastRun:
    pathogen: str
    country_iso3: str
    latest_observed_year: int
    forecast_year: int
    metrics: dict[str, float | int | None]
    backtest: pd.DataFrame
    forecast: pd.DataFrame
    model: RandomForestRegressor
    feature_importance: pd.DataFrame
    climate_metrics: dict[str, float | int | None] | None
    climate_backtest: pd.DataFrame | None
    climate_feature_importance: pd.DataFrame | None


def _features_for_country(country: pd.DataFrame) -> pd.DataFrame:
    country = country.sort_values("year").copy()
    features = country[["year", "cases"]].copy()
    if "precip_total_mm" in country:
        features["precip_total_mm"] = country["precip_total_mm"].to_numpy()
    for lag in (1, 2, 3):
        lagged = country[["year", "cases"]].copy()
        lagged["year"] += lag
        features = features.merge(
            lagged.rename(columns={"cases": f"cases_lag_{lag}y"}),
            on="year",
            how="left",
            validate="one_to_one",
        )
    targets = country[["year", "cases"]].copy()
    targets["year"] -= 1
    targets = targets.rename(columns={"cases": "future_cases"})
    features = features.merge(targets, on="year", how="left", validate="one_to_one")
    features["target_year"] = features["year"] + 1
    return features


def forecast_eligible_countries(data: pd.DataFrame, pathogen: str) -> list[str]:
    """Return countries with enough consecutive history and a forecastable latest year."""
    panel = validate_annual_panel(data)
    pathogen = pathogen.upper()
    eligible: list[str] = []
    for country_iso3, country in panel.loc[
        panel["pathogen"] == pathogen
    ].groupby("country_iso3"):
        years = set(country["year"].astype(int))
        latest_year = max(years)
        has_latest_lags = all(latest_year - lag in years for lag in (1, 2, 3))
        valid_targets = sum(
            all(year - lag in years for lag in (1, 2, 3)) and year + 1 in years
            for year in years
        )
        if has_latest_lags and valid_targets >= 10:
            eligible.append(country_iso3)
    return sorted(eligible)


def forecast_annual_cases(
    data: pd.DataFrame,
    pathogen: str,
    country_iso3: str,
) -> AnnualForecastRun:
    """Backtest case/climate models and forecast next-year cases from case history."""
    panel = validate_annual_panel(data)
    pathogen = pathogen.upper()
    country_iso3 = country_iso3.upper()
    country = panel.loc[
        (panel["pathogen"] == pathogen) & (panel["country_iso3"] == country_iso3)
    ].copy()
    if country.empty:
        raise ValueError(f"Aucune observation pour {pathogen} en {country_iso3}.")

    features = _features_for_country(country)
    feature_columns = [f"cases_lag_{lag}y" for lag in (1, 2, 3)]
    labelled = features.dropna(subset=[*feature_columns, "future_cases"])
    if len(labelled) < 10:
        raise ValueError(
            "Données annuelles insuffisantes : au moins 10 années cibles avec "
            "trois années consécutives d'historique sont requises."
        )

    test_count = max(2, int(np.ceil(len(labelled) * 0.2)))
    if len(labelled) - test_count < 6:
        test_count = len(labelled) - 6
    train = labelled.iloc[:-test_count]
    test = labelled.iloc[-test_count:]
    regressor = RandomForestRegressor(
        n_estimators=300,
        min_samples_leaf=2,
        n_jobs=1,
        random_state=42,
    )
    regressor.fit(train[feature_columns], train["future_cases"])
    test_predictions = np.maximum(0, regressor.predict(test[feature_columns]))
    seasonal_predictions = test[feature_columns[0]].to_numpy(dtype=float)
    actual = test["future_cases"].to_numpy(dtype=float)

    latest_year = int(country["year"].max())
    latest = features.loc[features["year"] == latest_year].dropna(
        subset=feature_columns
    )
    if latest.empty:
        raise ValueError(
            "Il faut trois années consécutives de cas observés pour produire "
            "une projection à un an."
        )

    final_model = RandomForestRegressor(
        n_estimators=300,
        min_samples_leaf=2,
        n_jobs=1,
        random_state=42,
    )
    final_model.fit(labelled[feature_columns], labelled["future_cases"])
    predicted_cases = max(
        0.0, float(final_model.predict(latest[feature_columns])[0])
    )
    backtest = test[["year", "target_year", "future_cases"]].copy()
    backtest["predicted_cases"] = test_predictions
    backtest["naive_previous_year"] = seasonal_predictions
    forecast = pd.DataFrame(
        [
            {
                "pathogen": pathogen,
                "country_iso3": country_iso3,
                "latest_observed_year": latest_year,
                "forecast_year": latest_year + 1,
                "predicted_cases": predicted_cases,
                "forecast_basis": "case history only; no climate covariates",
            }
        ]
    )
    importance = pd.DataFrame(
        {"feature": feature_columns, "importance": final_model.feature_importances_}
    ).sort_values("importance", ascending=False)
    metrics: dict[str, float | int | None] = {
        "test_years": len(test),
        "mae": float(mean_absolute_error(actual, test_predictions)),
        "rmse": float(np.sqrt(mean_squared_error(actual, test_predictions))),
        "naive_previous_year_mae": float(
            mean_absolute_error(actual, seasonal_predictions)
        ),
        "naive_previous_year_rmse": float(
            np.sqrt(mean_squared_error(actual, seasonal_predictions))
        ),
    }

    climate_metrics: dict[str, float | int | None] | None = None
    climate_backtest: pd.DataFrame | None = None
    climate_importance: pd.DataFrame | None = None
    if "precip_total_mm" in features:
        climate_labelled = labelled.dropna(subset=["precip_total_mm"])
        if len(climate_labelled) >= 10:
            climate_test_count = max(
                2, int(np.ceil(len(climate_labelled) * 0.2))
            )
            if len(climate_labelled) - climate_test_count < 6:
                climate_test_count = len(climate_labelled) - 6
            climate_train = climate_labelled.iloc[:-climate_test_count]
            climate_test = climate_labelled.iloc[-climate_test_count:]
            climate_features = [*feature_columns, "precip_total_mm"]

            case_model_on_climate_years = RandomForestRegressor(
                n_estimators=300,
                min_samples_leaf=2,
                n_jobs=1,
                random_state=42,
            )
            case_model_on_climate_years.fit(
                climate_train[feature_columns], climate_train["future_cases"]
            )
            case_predictions = np.maximum(
                0, case_model_on_climate_years.predict(climate_test[feature_columns])
            )

            climate_model = RandomForestRegressor(
                n_estimators=300,
                min_samples_leaf=2,
                n_jobs=1,
                random_state=42,
            )
            climate_model.fit(
                climate_train[climate_features], climate_train["future_cases"]
            )
            climate_predictions = np.maximum(
                0, climate_model.predict(climate_test[climate_features])
            )
            climate_actual = climate_test["future_cases"].to_numpy(dtype=float)
            climate_metrics = {
                "test_years": len(climate_test),
                "case_only_mae": float(
                    mean_absolute_error(climate_actual, case_predictions)
                ),
                "case_only_rmse": float(
                    np.sqrt(mean_squared_error(climate_actual, case_predictions))
                ),
                "climate_model_mae": float(
                    mean_absolute_error(climate_actual, climate_predictions)
                ),
                "climate_model_rmse": float(
                    np.sqrt(mean_squared_error(climate_actual, climate_predictions))
                ),
            }
            climate_backtest = climate_test[
                ["year", "target_year", "future_cases", "precip_total_mm"]
            ].copy()
            climate_backtest["case_only_prediction"] = case_predictions
            climate_backtest["climate_model_prediction"] = climate_predictions
            climate_importance = pd.DataFrame(
                {
                    "feature": climate_features,
                    "importance": climate_model.feature_importances_,
                }
            ).sort_values("importance", ascending=False)

    return AnnualForecastRun(
        pathogen=pathogen,
        country_iso3=country_iso3,
        latest_observed_year=latest_year,
        forecast_year=latest_year + 1,
        metrics=metrics,
        backtest=backtest,
        forecast=forecast,
        model=final_model,
        feature_importance=importance,
        climate_metrics=climate_metrics,
        climate_backtest=climate_backtest,
        climate_feature_importance=climate_importance,
    )

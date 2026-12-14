from __future__ import annotations

from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException, Query

from climepi.annual import forecast_annual_cases, validate_annual_panel

ROOT = Path(__file__).resolve().parents[1]
PANEL_PATH = ROOT / "data" / "processed" / "national_annual_cases.csv"
app = FastAPI(
    title="CLIM-EPI-AFRICA API",
    description="API de recherche pour des séries nationales annuelles de santé.",
    version="0.2.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/pathogens")
def pathogens() -> dict[str, list[str]]:
    return {"pathogens": ["MALARIA", "CHOLERA"]}


@app.get("/annual-series")
def annual_series(
    pathogen: str = Query(..., pattern="^(MALARIA|CHOLERA)$"),
    country_iso3: str = Query(..., pattern="^[A-Za-z]{3}$"),
) -> dict[str, object]:
    panel = _load_panel()
    selected = panel.loc[
        (panel["pathogen"] == pathogen)
        & (panel["country_iso3"] == country_iso3.upper())
    ]
    if selected.empty:
        raise HTTPException(
            status_code=404,
            detail=f"Aucune série disponible pour {pathogen} en {country_iso3.upper()}.",
        )
    return {"observations": selected.to_dict(orient="records")}


@app.get("/annual-forecast")
def annual_forecast(
    pathogen: str = Query(..., pattern="^(MALARIA|CHOLERA)$"),
    country_iso3: str = Query(..., pattern="^[A-Za-z]{3}$"),
) -> dict[str, object]:
    try:
        run = forecast_annual_cases(_load_panel(), pathogen, country_iso3)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return {
        "pathogen": run.pathogen,
        "country_iso3": run.country_iso3,
        "forecast_year": run.forecast_year,
        "metrics": run.metrics,
        "climate_metrics": run.climate_metrics,
        "forecast": run.forecast.to_dict(orient="records"),
        "climate_backtest": (
            None
            if run.climate_backtest is None
            else run.climate_backtest.to_dict(orient="records")
        ),
    }


def _load_panel() -> pd.DataFrame:
    if not PANEL_PATH.exists():
        raise HTTPException(
            status_code=503,
            detail=(
                "Dataset annuel absent. Exécuter "
                "`python scripts/build_national_annual_dataset.py`."
            ),
        )
    try:
        return validate_annual_panel(pd.read_csv(PANEL_PATH))
    except (ValueError, KeyError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

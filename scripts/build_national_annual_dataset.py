#!/usr/bin/env python3
"""Build a country-year disease-count dataset from downloaded WHO GHO CSV files."""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WHO = ROOT / "data" / "raw" / "who"
OUTPUT = ROOT / "data" / "processed" / "national_annual_cases.csv"
SOURCES = {
    "estimated_malaria_cases.csv": ("MALARIA", "estimated_cases"),
    "reported_cholera_cases.csv": ("CHOLERA", "reported_cases"),
}
NUMBER = re.compile(r"[-+]?\d[\d\s,]*\.?\d*")


def _read_number(row: pd.Series) -> float | None:
    candidate = row.get("NumericValue")
    if pd.notna(candidate) and str(candidate).strip():
        try:
            value = float(candidate)
            return value if value >= 0 else None
        except ValueError:
            pass
    raw = str(row.get("Value", "")).strip()
    match = NUMBER.search(raw)
    if match is None:
        return None
    normalized = match.group(0).replace(" ", "").replace(",", "")
    try:
        value = float(normalized)
    except ValueError:
        return None
    return value if value >= 0 else None


def build() -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for filename, (pathogen, case_definition) in SOURCES.items():
        source = WHO / filename
        if not source.exists():
            raise FileNotFoundError(
                f"Fichier OMS absent : {source}. Lancez d'abord "
                "`python scripts/download_public_data.py --skip-chirps`."
            )
        raw = pd.read_csv(source, dtype=str)
        eligible = raw.loc[
            (raw["SpatialDimType"] == "COUNTRY")
            & (raw["TimeDimType"] == "YEAR")
            & (raw["ParentLocationCode"] == "AFR")
            & raw["TimeDim"].str.fullmatch(r"\d{4}", na=False)
        ].copy()
        for dim in ("Dim1", "Dim2", "Dim3"):
            eligible = eligible.loc[eligible[dim].fillna("").eq("")]
        eligible["cases"] = eligible.apply(_read_number, axis=1)
        eligible = eligible.dropna(subset=["cases"])
        frame = pd.DataFrame(
            {
                "pathogen": pathogen,
                "country_iso3": eligible["SpatialDim"].str.upper(),
                "year": eligible["TimeDim"].astype(int),
                "cases": eligible["cases"].astype(float),
                "case_definition": case_definition,
                "source_indicator": eligible["IndicatorCode"],
                "source_time_dimension": eligible["TimeDimType"],
            }
        )
        frames.append(frame)
    panel = pd.concat(frames, ignore_index=True)
    if panel.duplicated(["pathogen", "country_iso3", "year"]).any():
        duplicates = panel.loc[
            panel.duplicated(["pathogen", "country_iso3", "year"], keep=False)
        ]
        raise ValueError(
            f"Doublons pathogène-pays-année détectés :\n{duplicates.head(10)}"
        )
    climate_path = OUTPUT.parent / "national_annual_precipitation.csv"
    if climate_path.exists():
        climate = pd.read_csv(climate_path)
        required_climate = {"country_iso3", "year", "precip_total_mm"}
        missing_climate = sorted(required_climate - set(climate.columns))
        if missing_climate:
            raise ValueError(
                "Colonnes absentes du fichier climatique : "
                + ", ".join(missing_climate)
            )
        if climate.duplicated(["country_iso3", "year"]).any():
            raise ValueError("Doublons pays-année dans les précipitations nationales.")
        panel = panel.merge(
            climate,
            on=["country_iso3", "year"],
            how="left",
            validate="many_to_one",
        )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    panel.sort_values(["pathogen", "country_iso3", "year"]).to_csv(
        OUTPUT, index=False
    )
    print(f"Dataset national annuel : {OUTPUT}")
    print(
        panel.groupby(["pathogen", "case_definition"]).agg(
            countries=("country_iso3", "nunique"),
            rows=("year", "count"),
            first_year=("year", "min"),
            last_year=("year", "max"),
            climate_years=("precip_total_mm", "count")
            if "precip_total_mm" in panel
            else ("year", "count"),
        ).to_string()
    )
    return panel


if __name__ == "__main__":
    build()

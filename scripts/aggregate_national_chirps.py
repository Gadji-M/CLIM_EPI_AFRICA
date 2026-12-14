#!/usr/bin/env python3
"""Aggregate annual CHIRPS rainfall rasters over downloaded pilot-country polygons."""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.features import geometry_mask

ROOT = Path(__file__).resolve().parents[1]
BOUNDARIES = ROOT / "data" / "raw" / "boundaries"
RASTERS = ROOT / "data" / "raw" / "chirps_v3_annual_africa"
OUTPUT = ROOT / "data" / "processed" / "national_annual_precipitation.csv"
RASTER_YEAR = re.compile(r"chirps-v3\.0\.(\d{4})\.tif$")


def load_country_geometries() -> dict[str, list[dict[str, object]]]:
    geometries: dict[str, list[dict[str, object]]] = {}
    for metadata_path in sorted(BOUNDARIES.glob("geoBoundaries-*-ADM2.metadata.json")):
        country = metadata_path.name.split("-")[1]
        geojson_path = BOUNDARIES / f"geoBoundaries-{country}-ADM2.geojson"
        if not geojson_path.exists():
            raise FileNotFoundError(f"Géométries ADM2 manquantes : {geojson_path}")
        geojson = json.loads(geojson_path.read_text(encoding="utf-8"))
        features = geojson.get("features", [])
        if not features:
            raise ValueError(f"Aucun polygone ADM2 dans {geojson_path}")
        geometries[country] = [
            feature["geometry"] for feature in features if feature.get("geometry")
        ]
    if not geometries:
        raise FileNotFoundError(
            "Aucune limite ADM2 trouvée. Téléchargez d'abord les frontières "
            "pays avec scripts/download_public_data.py."
        )
    return geometries


def aggregate() -> pd.DataFrame:
    geometries = load_country_geometries()
    rows: list[dict[str, object]] = []
    raster_paths = sorted(RASTERS.glob("chirps-v3.0.*.tif"))
    if not raster_paths:
        raise FileNotFoundError(
            "Aucun raster annuel CHIRPS trouvé. Lancez "
            "`python scripts/download_annual_chirps.py`."
        )

    for raster_path in raster_paths:
        match = RASTER_YEAR.fullmatch(raster_path.name)
        if match is None:
            continue
        year = int(match.group(1))
        with rasterio.open(raster_path) as source:
            values = source.read(1, masked=True).astype("float64")
            height, width = values.shape
            latitudes = source.transform.f + (
                np.arange(height) + 0.5
            ) * source.transform.e
            area_weights = np.broadcast_to(
                np.cos(np.deg2rad(latitudes))[:, None], (height, width)
            )
            for country_iso3, shapes in geometries.items():
                inside = geometry_mask(
                    shapes,
                    out_shape=(height, width),
                    transform=source.transform,
                    invert=True,
                )
                valid = (
                    inside
                    & ~np.ma.getmaskarray(values)
                    & np.isfinite(np.asarray(values.data))
                )
                if not valid.any():
                    raise ValueError(
                        f"Aucun pixel CHIRPS valide pour {country_iso3} en {year}."
                    )
                weights = area_weights[valid]
                mean_precipitation = float(
                    np.average(np.asarray(values.data)[valid], weights=weights)
                )
                rows.append(
                    {
                        "country_iso3": country_iso3,
                        "year": year,
                        "precip_total_mm": mean_precipitation,
                        "climate_source": "CHIRPS v3 annual Africa, 0.05 degree",
                        "spatial_method": (
                            "area-weighted mean over country ADM2 union; "
                            "cos(latitude) pixel-area approximation"
                        ),
                    }
                )

    result = pd.DataFrame(rows).sort_values(["country_iso3", "year"])
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUTPUT, index=False)
    print(f"Agrégat national CHIRPS écrit : {OUTPUT}")
    print(
        result.groupby("country_iso3").agg(
            years=("year", "nunique"),
            first_year=("year", "min"),
            last_year=("year", "max"),
        ).to_string()
    )
    return result


if __name__ == "__main__":
    aggregate()

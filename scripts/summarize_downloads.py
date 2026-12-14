#!/usr/bin/env python3
"""Summarize locally downloaded public data without modifying the source files."""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUTPUT = ROOT / "docs" / "Downloaded-data-summary.md"


def main() -> None:
    lines = [
        "# Bilan des données téléchargées",
        "",
        "Généré le 12 décembre 2026 à partir des fichiers présents dans `data/raw/`.",
        "Ce bilan décrit les fichiers reçus et leur adéquation à l'analyse nationale annuelle.",
        "",
        "## WHO Global Health Observatory",
        "",
        "| Fichier/indicateur | Lignes | Pays africains | Années OMS AFR | Année max mondiale |",
        "|---|---:|---:|---:|---:|",
    ]
    for path in sorted((RAW / "who").glob("*.csv")):
        with path.open(encoding="utf-8-sig", newline="") as source:
            records = list(csv.DictReader(source))
        africa = [
            row for row in records
            if row.get("ParentLocationCode") == "AFR"
            and row.get("TimeDim", "").isdigit()
        ]
        years = [int(row["TimeDim"]) for row in africa]
        country_count = len({row.get("SpatialDim") for row in africa})
        max_year = max(
            (int(row["TimeDim"]) for row in records if row.get("TimeDim", "").isdigit()),
            default=0,
        )
        lines.append(
            f"| `{path.name}` | {len(records)} | {country_count} | "
            f"{min(years)}–{max(years)} | {max_year} |"
        )

    lines.extend(
        [
            "",
            "Les indicateurs choléra téléchargés ne comportent que des valeurs "
            "jusqu’en 2016 dans cette extraction; les indicateurs paludisme "
            "remontent jusqu’en 2025. Les valeurs sont annuelles et nationales. "
            "Les séries sont nationales et annuelles; le paludisme correspond à "
            "des estimations et le choléra à des cas rapportés.",
        ]
    )
    annual_panel = ROOT / "data" / "processed" / "national_annual_cases.csv"
    lines.extend(["", "## Dataset sanitaire annuel", ""])
    if annual_panel.exists():
        import pandas as pd
        from climepi.annual import forecast_eligible_countries

        panel = pd.read_csv(annual_panel)
        lines.extend(
            [
                f"- Fichier : `{annual_panel.relative_to(ROOT)}`.",
                f"- Lignes : {len(panel):,}.",
                "",
                "| Maladie | Pays | Lignes | Première année | Dernière année | Séries éligibles au rétro-test |",
                "|---|---:|---:|---:|---:|---:|",
            ]
        )
        for pathogen, records in panel.groupby("pathogen"):
            eligible = len(forecast_eligible_countries(panel, pathogen))
            lines.append(
                f"| {pathogen} | {records['country_iso3'].nunique()} | "
                f"{len(records)} | {records['year'].min()} | {records['year'].max()} | "
                f"{eligible} |"
            )
    else:
        lines.append(
            "Dataset non généré. Lancer `python scripts/build_national_annual_dataset.py`."
        )
    lines.extend(
        [
            "",
            "## Limites administratives",
            "",
            "| Fichier | Polygones ADM2 | Identifiants |",
            "|---|---:|---|",
        ]
    )
    for path in sorted((RAW / "boundaries").glob("*.geojson")):
        geojson = json.loads(path.read_text(encoding="utf-8"))
        features = geojson.get("features", [])
        shape_ids = [
            feature.get("properties", {}).get("shapeID")
            for feature in features
        ]
        lines.append(
            f"| `{path.name}` | {len(features)} | "
            f"`shapeID` ({sum(value is not None for value in shape_ids)} présents) |"
        )

    rasters = sorted((RAW / "chirps_v3_monthly_africa").glob("*.tif"))
    raster_bytes = sum(path.stat().st_size for path in rasters)
    annual_rasters = sorted((RAW / "chirps_v3_annual_africa").glob("*.tif"))
    annual_raster_bytes = sum(path.stat().st_size for path in annual_rasters)
    lines.extend(
        [
            "",
            "## Climat",
            "",
            f"- Produit : CHIRPS v3 mensuel, sous-domaine Afrique, GeoTIFF.",
            f"- Fichiers présents : {len(rasters)}.",
            (
                f"- Période : {rasters[0].stem.removeprefix('chirps-v3.0.')} à "
                f"{rasters[-1].stem.removeprefix('chirps-v3.0.')}, soit "
                "janvier–décembre 2024."
                if rasters
                else "- Aucun GeoTIFF CHIRPS trouvé."
            ),
            f"- Taille totale : {raster_bytes:,} octets.",
            "- Résolution publiée : 0,05°; agrégation zonale et alignement temporel à réaliser.",
            f"- Rasters annuels CHIRPS Afrique : {len(annual_rasters)} fichier(s), "
            f"{annual_raster_bytes:,} octets.",
            (
                f"- Période annuelle : {annual_rasters[0].stem.removeprefix('chirps-v3.0.')} "
                f"à {annual_rasters[-1].stem.removeprefix('chirps-v3.0.')}."
                if annual_rasters
                else "- Aucun raster CHIRPS annuel trouvé."
            ),
            "",
            "## Sources non présentes dans le téléchargement",
            "",
            "- Aucun jeu numérique homogène pour dengue ou Ebola n’a été trouvé "
            "dans l’API GHO consultée. Les rapports WHO DON sont narratifs et non "
            "exhaustifs; ils ne sont pas utilisés comme zéros ni comme labels.",
            "- ERA5 et la température annuelle nationale ne sont pas téléchargés ici. "
            "ERA5 requiert un compte CDS; les données sanitaires complémentaires "
            "nationales requièrent un accord d’accès.",
            "- Les rasters mensuels CHIRPS couvrent 2024; les rasters annuels "
            "historiques 2000–2023 sont listés ci-dessous pour l'analyse comparative.",
            "",
            "Pour régénérer ce rapport après une autre extraction :",
            "`python scripts/summarize_downloads.py`.",
            "",
        ]
    )
    annual_climate = ROOT / "data" / "processed" / "national_annual_precipitation.csv"
    if annual_climate.exists():
        import pandas as pd

        climate = pd.read_csv(annual_climate)
        lines.extend(
            [
                "",
                "## Précipitations annuelles agrégées",
                "",
                f"- Fichier : `{annual_climate.relative_to(ROOT)}`.",
                f"- Pays : {climate['country_iso3'].nunique()}; lignes : {len(climate)}.",
                f"- Période : {climate['year'].min()}–{climate['year'].max()}.",
                "- Méthode : moyenne nationale pondérée par cos(latitude) sur les pixels valides.",
            ]
        )
    OUTPUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Bilan écrit : {OUTPUT}")


if __name__ == "__main__":
    main()

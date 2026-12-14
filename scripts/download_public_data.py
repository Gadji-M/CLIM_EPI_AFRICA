#!/usr/bin/env python3
"""Download public pilot data; national annual health data are not district-week data."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
GHO = "https://ghoapi.azureedge.net/api"
GEOBOUNDARIES = "https://www.geoboundaries.org/api/current/gbOpen"
CHIRPS = "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/africa/tifs"

WHO_INDICATORS = {
    "MALARIA_EST_CASES": "estimated_malaria_cases",
    "MALARIA_CONF_CASES": "reported_confirmed_malaria_cases",
    "CHOLERA_0000000001": "reported_cholera_cases",
    "CHOLERA_0000000002": "reported_cholera_deaths",
}


def download_file(session: requests.Session, url: str, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and target.stat().st_size:
        print(f"Déjà présent : {target.relative_to(ROOT)}")
        return
    print(f"Téléchargement : {url}")
    temporary = target.with_suffix(target.suffix + ".part")
    with session.get(url, stream=True, timeout=(20, 180)) as response:
        response.raise_for_status()
        with temporary.open("wb") as output:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    output.write(chunk)
    temporary.replace(target)
    print(f"Enregistré : {target.relative_to(ROOT)} ({target.stat().st_size:,} octets)")


def download_who_indicators(session: requests.Session) -> None:
    destination = RAW / "who"
    destination.mkdir(parents=True, exist_ok=True)
    for code, label in WHO_INDICATORS.items():
        target = destination / f"{label}.csv"
        if target.exists() and target.stat().st_size:
            print(f"Déjà présent : {target.relative_to(ROOT)}")
            continue

        url = f"{GHO}/{code}"
        records: list[dict[str, Any]] = []
        while url:
            response = session.get(url, timeout=60)
            response.raise_for_status()
            payload = response.json()
            records.extend(payload.get("value", []))
            url = payload.get("@odata.nextLink")

        if not records:
            raise RuntimeError(f"L'API OMS n'a renvoyé aucune donnée pour {code}.")
        fields = sorted({key for record in records for key in record})
        with target.open("w", newline="", encoding="utf-8") as output:
            writer = csv.DictWriter(output, fieldnames=fields)
            writer.writeheader()
            writer.writerows(records)
        print(
            f"Enregistré : {target.relative_to(ROOT)} "
            f"({len(records):,} observations nationales annuelles)"
        )


def download_boundaries(session: requests.Session, countries: list[str]) -> None:
    destination = RAW / "boundaries"
    for country in countries:
        response = session.get(
            f"{GEOBOUNDARIES}/{country}/ADM2/", timeout=60
        )
        response.raise_for_status()
        metadata = response.json()
        url = metadata.get("gjDownloadURL")
        if not url:
            raise RuntimeError(f"Aucun lien GeoJSON ADM2 renvoyé pour {country}.")
        download_file(
            session,
            url,
            destination / f"geoBoundaries-{country}-ADM2.geojson",
        )
        (destination / f"geoBoundaries-{country}-ADM2.metadata.json").write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )


def download_chirps(
    session: requests.Session, start_year: int, end_year: int
) -> None:
    destination = RAW / "chirps_v3_monthly_africa"
    for year in range(start_year, end_year + 1):
        for month in range(1, 13):
            filename = f"chirps-v3.0.{year}.{month:02d}.tif"
            download_file(
                session,
                f"{CHIRPS}/{filename}",
                destination / filename,
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-year", type=int, default=2024)
    parser.add_argument("--end-year", type=int, default=2024)
    parser.add_argument(
        "--countries",
        nargs="+",
        default=["CMR", "SEN", "KEN"],
        help="Codes ISO3 des pays pilotes pour les limites ADM2.",
    )
    parser.add_argument("--skip-chirps", action="store_true")
    parser.add_argument("--skip-boundaries", action="store_true")
    parser.add_argument("--skip-who", action="store_true")
    args = parser.parse_args()
    if args.start_year > args.end_year:
        parser.error("--start-year doit être inférieur ou égal à --end-year.")
    if args.start_year < 1981 or args.end_year > 2026:
        parser.error("CHIRPS v3 couvre les années 1981 à aujourd'hui.")

    with requests.Session() as session:
        session.headers["User-Agent"] = "CLIM-EPI-AFRICA/0.1 (research prototype)"
        if not args.skip_who:
            download_who_indicators(session)
        if not args.skip_boundaries:
            download_boundaries(session, args.countries)
        if not args.skip_chirps:
            download_chirps(session, args.start_year, args.end_year)


if __name__ == "__main__":
    main()

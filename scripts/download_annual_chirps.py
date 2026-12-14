#!/usr/bin/env python3
"""Download annual CHIRPS v3 Africa GeoTIFFs for country-level climate summaries."""

from __future__ import annotations

import argparse
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "data" / "raw" / "chirps_v3_annual_africa"
BASE_URL = "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/annual/africa/tifs"


def download_year(year: int) -> tuple[int, Path, int]:
    filename = f"chirps-v3.0.{year}.tif"
    target = DESTINATION / filename
    if target.exists() and target.stat().st_size:
        return year, target, target.stat().st_size

    temporary = target.with_suffix(".tif.part")
    for attempt in range(4):
        try:
            with requests.get(
                f"{BASE_URL}/{filename}",
                stream=True,
                timeout=(90, 180),
            ) as response:
                response.raise_for_status()
                with temporary.open("wb") as output:
                    for chunk in response.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            output.write(chunk)
            temporary.replace(target)
            break
        except requests.RequestException:
            temporary.unlink(missing_ok=True)
            if attempt == 3:
                raise
            time.sleep(2**attempt)
    return year, target, target.stat().st_size


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-year", type=int, default=2000)
    parser.add_argument("--end-year", type=int, default=2023)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if args.start_year > args.end_year:
        parser.error("--start-year doit être inférieur ou égal à --end-year.")
    if args.start_year < 1981 or args.end_year > 2023:
        parser.error("Les GeoTIFF annuels CHIRPS Afrique disponibles couvrent 1981–2023.")
    if not 1 <= args.workers <= 4:
        parser.error("--workers doit être compris entre 1 et 4.")

    DESTINATION.mkdir(parents=True, exist_ok=True)
    years = range(args.start_year, args.end_year + 1)
    total_bytes = 0
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {executor.submit(download_year, year): year for year in years}
        for future in as_completed(futures):
            year, path, size = future.result()
            total_bytes += size
            print(f"{year}: {path.relative_to(ROOT)} ({size:,} octets)")
    print(
        f"Téléchargement terminé : {args.end_year - args.start_year + 1} fichiers, "
        f"{total_bytes:,} octets."
    )


if __name__ == "__main__":
    main()

# Bilan des données téléchargées

Généré le 12 décembre 2026 à partir des fichiers présents dans `data/raw/`.
Ce bilan décrit les fichiers reçus et leur adéquation à l'analyse nationale annuelle.

## WHO Global Health Observatory

| Fichier/indicateur | Lignes | Pays africains | Années OMS AFR | Année max mondiale |
|---|---:|---:|---:|---:|
| `estimated_malaria_cases.csv` | 2964 | 44 | 2000–2025 | 2025 |
| `reported_cholera_cases.csv` | 2469 | 47 | 1970–2016 | 2016 |
| `reported_cholera_deaths.csv` | 2375 | 47 | 1970–2016 | 2016 |
| `reported_confirmed_malaria_cases.csv` | 2351 | 43 | 2000–2025 | 2025 |

Les indicateurs choléra téléchargés ne comportent que des valeurs jusqu’en 2016 dans cette extraction; les indicateurs paludisme remontent jusqu’en 2025. Les valeurs sont annuelles et nationales. Les séries sont nationales et annuelles; le paludisme correspond à des estimations et le choléra à des cas rapportés.

## Dataset sanitaire annuel

- Fichier : `data/processed/national_annual_cases.csv`.
- Lignes : 2,149.

| Maladie | Pays | Lignes | Première année | Dernière année | Séries éligibles au rétro-test |
|---|---:|---:|---:|---:|---:|
| CHOLERA | 47 | 1005 | 1970 | 2016 | 12 |
| MALARIA | 44 | 1144 | 2000 | 2025 | 44 |

## Limites administratives

| Fichier | Polygones ADM2 | Identifiants |
|---|---:|---|
| `geoBoundaries-CMR-ADM2.geojson` | 60 | `shapeID` (60 présents) |
| `geoBoundaries-KEN-ADM2.geojson` | 290 | `shapeID` (290 présents) |
| `geoBoundaries-SEN-ADM2.geojson` | 45 | `shapeID` (45 présents) |

## Climat

- Produit : CHIRPS v3 mensuel, sous-domaine Afrique, GeoTIFF.
- Fichiers présents : 12.
- Période : 2024.01 à 2024.12, soit janvier–décembre 2024.
- Taille totale : 62,079,286 octets.
- Résolution publiée : 0,05°; agrégation zonale et alignement temporel à réaliser.
- Rasters annuels CHIRPS Afrique : 24 fichier(s), 142,089,710 octets.
- Période annuelle : 2000 à 2023.

## Sources non présentes dans le téléchargement

- Aucun jeu numérique homogène pour dengue ou Ebola n’a été trouvé dans l’API GHO consultée. Les rapports WHO DON sont narratifs et non exhaustifs; ils ne sont pas utilisés comme zéros ni comme labels.
- ERA5 et la température annuelle nationale ne sont pas téléchargés ici. ERA5 requiert un compte CDS; les données sanitaires complémentaires nationales requièrent un accord d’accès.
- Les rasters mensuels CHIRPS couvrent 2024; les rasters annuels historiques 2000–2023 sont listés ci-dessous pour l'analyse comparative.

Pour régénérer ce rapport après une autre extraction :
`python scripts/summarize_downloads.py`.


## Précipitations annuelles agrégées

- Fichier : `data/processed/national_annual_precipitation.csv`.
- Pays : 3; lignes : 72.
- Période : 2000–2023.
- Méthode : moyenne nationale pondérée par cos(latitude) sur les pixels valides.
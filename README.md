# CLIM-EPI-AFRICA

Prototype de recherche sur l’épidémiologie des maladies infectieuses et le
climat en Afrique. À la demande de l’utilisateur, l’application travaille
maintenant au niveau **national et annuel**, sans données par district.

> **Interprétation scientifique :** les séries OMS actuellement disponibles
> permettent d’explorer les tendances annuelles du paludisme et du choléra.
> L’API GHO consultée ne fournit pas de séries numériques adéquates pour la
> dengue et Ebola; ces maladies ne sont donc pas modélisées dans cette version.
> La projection annuelle fournie est un modèle de référence basé uniquement sur
> les cas passés. Un rétro-test historique compare aussi ce modèle à une version
> intégrant les précipitations nationales CHIRPS pour le Cameroun, le Sénégal et
> le Kenya. Cette comparaison ne prouve pas un effet causal et ne constitue pas
> une alerte sanitaire.

## Contenu

- `app/dashboard.py` : graphiques nationaux annuels et projection expérimentale à un an.
- `app/api.py` : API FastAPI (`/health`, `/pathogens`, `/annual-series`, `/annual-forecast`).
- `src/climepi/annual.py` : validation, rétro-test temporel et modèle annuel de référence.
- `scripts/download_public_data.py` : téléchargements des indicateurs OMS et des données ouvertes.
- `scripts/build_national_annual_dataset.py` : construction du CSV national annuel depuis les extractions OMS.
- `scripts/generate_thesis.py` : génération du mémoire Word, de ses tableaux et de ses figures.
- `scripts/generate_presentation.py` : génération du diaporama de soutenance PowerPoint.
- `database/schema.sql` : schéma relationnel pays/année.
- `docs/Memoire_CLIM_EPI_AFRICA.docx` : mémoire de travail conforme au template.
- `docs/data-sources.md`, `docs/Downloaded-data-summary.md` et `data/README.md` : sources, bilan et format.

## Installation

Python 3.11 ou plus récent :

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[app,dev,thesis,climate,presentation]"
```

## Données téléchargées

Dans cette extraction : quatre indicateurs annuels nationaux OMS pour le
paludisme et le choléra, les limites ADM2 du Cameroun, du Sénégal et du Kenya,
12 rasters CHIRPS mensuels pour 2024 et 24 rasters annuels Afrique pour
2000–2023 (environ 142 Mo) pour les précipitations nationales des pays pilotes.
Les détails et les périodes sont dans
[`docs/Downloaded-data-summary.md`](docs/Downloaded-data-summary.md).
Les limites ADM2 sont conservées comme ressources de référence, mais ne sont pas
requises par l’analyse nationale.

Pour refaire l’extraction :

```bash
python scripts/download_public_data.py --skip-chirps --skip-boundaries
python scripts/build_national_annual_dataset.py
```

Le dataset sanitaire est écrit dans
`data/processed/national_annual_cases.csv`. Les cas paludisme sont des
**estimations OMS**; les cas choléra sont des **cas rapportés**. Ils ne sont pas
directement comparables. L’extraction disponible va jusqu’en 2025 pour les
indicateurs paludisme et jusqu’en 2016 pour le choléra.

Les GeoTIFF CHIRPS mensuels téléchargés couvrent 2024; en plus, des rasters
annuels 2000–2023 ont été téléchargés et agrégés. Pour reproduire cette étape et
obtenir la série historique de précipitations au niveau national pour les trois
pays pilotes (Cameroun, Sénégal, Kenya), exécuter :

```bash
python scripts/download_annual_chirps.py --start-year 2000 --end-year 2023
python scripts/aggregate_national_chirps.py
python scripts/build_national_annual_dataset.py
```

Le téléchargement CHIRPS 2000–2023 représente environ 140 Mo. L’agrégation
produit une moyenne nationale pondérée par l’aire approximative des pixels
(`cos(latitude)`) et joint `precip_total_mm` au panel OMS. La validation du
modèle compare alors, sur les mêmes années cibles, le modèle basé sur les cas au
modèle basé sur cas et précipitations retardées. La projection de l’année
suivante reste basée sur l’historique des cas lorsque la pluie de la dernière
année observée n’est pas disponible. Une température annuelle nationale doit
encore être ajoutée; pluie seule n’est pas une représentation complète du climat.
Consulter [`docs/data-sources.md`](docs/data-sources.md) pour les licences et
limites.

## Visualiser le dashboard

Depuis le dossier du projet :

```bash
source .venv/bin/activate
streamlit run app/dashboard.py
```

Ouvrir ensuite l’adresse affichée par Streamlit, généralement
`http://localhost:8501`. Sélectionner **Paludisme** ou **Choléra**, puis un code
pays ISO3. La page affiche la série annuelle disponible. Le bouton
**« Évaluer et projeter l’année suivante »** lance une projection exploratoire si
le pays a assez d’années consécutives; elle compare un modèle Random Forest à la
référence « même nombre que l’année précédente ».

Un CSV annuel compatible peut aussi être importé dans l’application. Les colonnes
minimales sont `pathogen`, `country_iso3`, `year`, `cases`. Les métadonnées
facultatives `case_definition` et `source_indicator` aident à interpréter la
série. Une ligne représente un pathogène, un pays et une année.

## Régénérer le mémoire

Après la préparation des jeux sanitaires et climatiques, exécuter :

```bash
python scripts/generate_thesis.py
```

Le modèle DOCX institutionnel utilisé doit être présent à la racine du projet;
il n’est pas inclus dans le dépôt.

Le document Word est écrit dans `docs/Memoire_CLIM_EPI_AFRICA.docx`. Le chapitre
des résultats contient des tableaux calculés depuis les CSV préparés et des
figures PNG intégrées au document; les images temporaires sont supprimées à la
fin de la génération.

Le diaporama de soutenance se génère avec :

```bash
python scripts/generate_presentation.py
```

Il est écrit dans `docs/Soutenance_CLIM_EPI_AFRICA.pptx`.

## API facultative

```bash
uvicorn app.api:app --reload
```

- `GET /health`
- `GET /pathogens`
- `GET /annual-series?pathogen=MALARIA&country_iso3=CMR`
- `GET /annual-forecast?pathogen=MALARIA&country_iso3=CMR`

La réponse de `/annual-forecast` contient les métriques du rétro-test cas-seuls
et, si les données sont disponibles, celles de la comparaison historique avec
les précipitations. La projection à un an reste toujours basée sur les cas.

## Étendre les données climatiques nationales

Le pipeline CHIRPS permet une première comparaison temporelle avec la pluie
annuelle pour trois pays pilotes. Étendre l’agrégation aux autres pays et ajouter
la température annuelle. Documenter les sources, unités, périodes et méthodes
spatiales. Contrôler les facteurs confondants (interventions, accès aux soins,
changements de déclaration), la qualité des estimations OMS et les intervalles
d’incertitude. Les scénarios CMIP6 restent à intégrer. Dengue et Ebola ne seront
ajoutés aux modèles que lorsque des séries nationales annuelles numériques,
documentées et vérifiables seront disponibles.

## Vérification

```bash
python -m pytest
```

## Références principales

- Copernicus Climate Change Service. *ERA5 hourly data on single levels*.
  [CDS](https://cds.climate.copernicus.eu/).
- Funk, C. et al. (2026). *The Climate Hazards Center Infrared Precipitation
  with Stations, Version 3*. Scientific Data, 13, 718.
  [doi:10.1038/s41597-026-07096-4](https://doi.org/10.1038/s41597-026-07096-4).
- IPCC (2022). *Climate Change 2022: Impacts, Adaptation and Vulnerability*,
  Chapter 9: Africa. [AR6 WGII](https://www.ipcc.ch/report/ar6/wg2/chapter/chapter-9/).
- WHO (2025). *World malaria report 2025*.
  [Publication](https://www.who.int/publications/i/item/9789240117822).
- WHO. *Global Health Observatory OData API*.
  [Documentation](https://www.who.int/data/gho/info/gho-odata-api).
- WHO. *Disease Outbreak News*.
  [Archive](https://www.who.int/emergencies/disease-outbreak-news).

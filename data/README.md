# Données nationales annuelles et gouvernance

Les téléchargements sont enregistrés dans `data/raw/`. Ce répertoire est exclu du
contrôle de version, car les rasters climatiques peuvent représenter plusieurs
centaines de mégaoctets. Les tables préparées vont dans `data/processed/`.

## Panel sanitaire

Le format du prototype est un CSV annuel agrégé au niveau national, sans donnée
individuelle nominative :

| Colonne | Type | Exemple / unité |
|---|---|---|
| `pathogen` | texte | `MALARIA`, `CHOLERA` |
| `country_iso3` | texte | Code pays ISO alpha-3, p. ex. `CMR` |
| `year` | entier | Année de l'observation, p. ex. `2024` |
| `cases` | nombre >= 0 | Cas annuels, selon la définition de source |
| `case_definition` | texte | `estimated_cases`, `reported_cases`, etc. |
| `source_indicator` | texte | Code de l'indicateur d'origine |

Une ligne représente une combinaison unique `pathogen`, `country_iso3`, année.
Le script `scripts/build_national_annual_dataset.py` génère
`data/processed/national_annual_cases.csv` depuis les CSV OMS téléchargés. Le
paludisme est l'estimation des cas; le choléra est le nombre de cas rapportés.
Ces définitions ne doivent pas être comparées directement ni confondues.

## Variables climatiques

Le script `scripts/download_annual_chirps.py` télécharge les précipitations
annuelles CHIRPS v3 pour l'Afrique (2000–2023 par défaut).
`scripts/aggregate_national_chirps.py` calcule, pour les frontières ADM2
téléchargées (Cameroun, Sénégal, Kenya), une moyenne nationale pondérée par
l'aire approximative des pixels (`cos(latitude)`). Le résultat est
`data/processed/national_annual_precipitation.csv`. Le script de construction
du panel joint cette variable aux cas par `country_iso3` et `year`.

L'analyse climatique utilise la pluie de l'année précédente (disponible lors
de la prévision de l'année suivante) et la compare au modèle fondé uniquement
sur les cas. Les prévisions de l'année suivant le dernier cas observé restent
basées sur les cas seuls si la covariable climatique de la dernière année n'est
pas disponible. Une température annuelle nationale reste à ajouter; toute
conclusion est exploratoire et ne prouve pas une causalité.

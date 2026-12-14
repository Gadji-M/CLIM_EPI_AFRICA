# Sources, disponibilité et limites

Consultées le 12 décembre 2026. Vérifier les versions, dates de mise à jour et
licences à chaque extraction.

| Domaine | Source | Utilisation | Accès et limites |
|---|---|---|---|
| Précipitations | [CHIRPS v3, Climate Hazards Center](https://www.chc.ucsb.edu/data/chirps3), [dépôt de données](https://data.chc.ucsb.edu/products/CHIRPS/v3.0/) | Rasters annuels d'Afrique agrégés par pays pour les trois pays pilotes | Public, 0,05°, données annuelles jusqu'en 2023; citation et attribution CC BY 4.0. La moyenne pays utilise les limites ADM2 et une pondération cos(latitude), approximation d'aire. |
| Réanalyse atmosphérique | [Copernicus Climate Data Store](https://cds.climate.copernicus.eu/) | Température, humidité dérivée du point de rosée, vent et précipitations ERA5 | Gratuit après inscription/acceptation des conditions; requêtes volumineuses et identifiants CDS nécessaires. Le script ne prétend pas télécharger ERA5 sans configuration. |
| Santé, paludisme/choléra | [WHO Global Health Observatory OData API](https://www.who.int/data/gho/info/gho-odata-api) | Séries annuelles nationales; le tableau de bord utilise les estimations de cas paludisme et les cas rapportés choléra | Public; dans l'extraction actuelle, paludisme 2000–2025 (44 pays africains) et choléra 1970–2016 (47 pays africains). Couverture, complétude et définitions diffèrent. |
| Santé, dengue/Ebola | [WHO Disease Outbreak News](https://www.who.int/emergencies/disease-outbreak-news) et bulletins situationnels | Vérification de contexte et d'évènements; pas de modèle dans cette version | Rapports narratifs sélectionnés, non exhaustifs et sans panel annuel homogène. Ne pas les convertir en « absence de cas ». |
| Surveillance de routine | IDSR, DHIS2 et ministères de la Santé | Source nationale complémentaire pouvant améliorer les séries sanitaires annuelles | À obtenir via les autorités et accords de partage; contrôler définitions de cas, révisions et complétude. |
| Limites géographiques | [geoBoundaries, API ADM2](https://www.geoboundaries.org/) | Ressource de référence téléchargée, non utilisée par l'analyse nationale | Le script récupère le GeoJSON courant et ses métadonnées; respecter CC BY 4.0. |
| Projections climatiques | [Copernicus Climate Data Store — CMIP6](https://cds.climate.copernicus.eu/) | Sensibilité future SSP2-4.5 / SSP5-8.5, à ajouter après l'évaluation historique | Scénarios, modèles et biais doivent être explicités; ce ne sont pas des prévisions météorologiques déterministes. |

## Choix de cadrage

À la demande de l'utilisateur, l'application est passée à l'échelle nationale et
annuelle. Les données numériques publiques utilisables dans l'extraction actuelle
couvrent le paludisme et le choléra. La dengue et Ebola sont exclues des modèles
jusqu'à ce que des séries nationales annuelles fiables, documentées et
comparables soient identifiées. Les bulletins WHO DON sont des rapports narratifs
sélectionnés; ils ne constituent pas une série exhaustive de cas.

Les 12 fichiers CHIRPS mensuels couvrent 2024; le téléchargement annuel
historique (2000–2023) est fourni séparément et l'agrégation se limite aux
frontières des pays pilotes déjà présentes dans `data/raw/boundaries/`.
L'évaluation du modèle avec pluie compare des années historiques communes.
La projection après le dernier cas observé reste univariée si la pluie de cette
année manque. Une température annuelle est à intégrer; aucune conclusion
causale ne peut être tirée de cette comparaison seule.

Référence récente : WHO (2025), [World malaria report 2025](https://www.who.int/publications/i/item/9789240117822).

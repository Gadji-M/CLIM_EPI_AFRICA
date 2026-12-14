#!/usr/bin/env python3
"""Generate an editable French thesis draft using the supplied M1 DOCX template."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "Template de Projet Informatique Master1 (1) (2).docx"
OUTPUT = ROOT / "docs" / "Memoire_CLIM_EPI_AFRICA.docx"
PANEL_PATH = ROOT / "data" / "processed" / "national_annual_cases.csv"
PRECIPITATION_PATH = ROOT / "data" / "processed" / "national_annual_precipitation.csv"
PILOT_COUNTRIES = ("CMR", "KEN", "SEN")
COUNTRY_LABELS = {
    "CMR": "Cameroun",
    "KEN": "Kenya",
    "SEN": "Sénégal",
}

sys.path.insert(0, str(ROOT / "src"))
from climepi.annual import forecast_annual_cases, forecast_eligible_countries


def add_table(
    document: Document,
    title: str,
    headers: list[str],
    rows: list[list[str]],
) -> None:
    caption = document.add_paragraph()
    caption.paragraph_format.space_before = Pt(6)
    caption.paragraph_format.space_after = Pt(3)
    caption_run = caption.add_run(title)
    caption_run.bold = True
    caption_run.font.name = "Times New Roman"
    caption_run.font.size = Pt(9)
    table = document.add_table(rows=1, cols=len(headers))
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        border = OxmlElement(f"w:{edge}")
        border.set(qn("w:val"), "single")
        border.set(qn("w:sz"), "4")
        border.set(qn("w:space"), "0")
        border.set(qn("w:color"), "808080")
        borders.append(border)
    table._tbl.tblPr.append(borders)
    table.autofit = True
    for cell, value in zip(table.rows[0].cells, headers):
        cell.text = value
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.name = "Times New Roman"
            run.font.size = Pt(8)
    for values in rows:
        cells = table.add_row().cells
        for cell, value in zip(cells, values):
            cell.text = value
            for paragraph_item in cell.paragraphs:
                paragraph_item.paragraph_format.space_after = Pt(0)
                for run in paragraph_item.runs:
                    run.font.name = "Times New Roman"
                    run.font.size = Pt(8)


def add_figure(document: Document, title: str, image_path: Path) -> None:
    image = document.add_paragraph()
    image.alignment = WD_ALIGN_PARAGRAPH.CENTER
    image.add_run().add_picture(str(image_path), width=Inches(6.1))
    caption = document.add_paragraph()
    caption.paragraph_format.space_after = Pt(6)
    caption_run = caption.add_run(title)
    caption_run.bold = True
    caption_run.font.name = "Times New Roman"
    caption_run.font.size = Pt(9)


def format_count(value: float) -> str:
    return f"{value:,.1f}".replace(",", " ").replace(".", ",")


def create_result_assets(
    panel: pd.DataFrame,
    precipitation: pd.DataFrame,
    image_directory: Path,
) -> tuple[dict[str, Path], list[dict[str, object]]]:
    import numpy as np

    image_directory.mkdir(parents=True, exist_ok=True)
    os.environ["MPLCONFIGDIR"] = str(image_directory / "matplotlib-config")
    os.environ["XDG_CACHE_HOME"] = str(image_directory / "cache")
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    matplotlib.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9,
            "axes.titlesize": 11,
            "axes.labelsize": 9,
            "legend.fontsize": 8,
            "figure.dpi": 160,
        }
    )
    figures: dict[str, Path] = {}

    cases_figure, axes = plt.subplots(2, 1, figsize=(7.4, 7.4), constrained_layout=True)
    for axis, pathogen, title in zip(
        axes,
        ("MALARIA", "CHOLERA"),
        ("Paludisme — estimations OMS", "Choléra — cas rapportés OMS"),
    ):
        disease = panel.loc[panel["pathogen"] == pathogen]
        for country_iso3 in PILOT_COUNTRIES:
            series = disease.loc[disease["country_iso3"] == country_iso3]
            if not series.empty:
                axis.plot(
                    series["year"],
                    series["cases"],
                    marker="o",
                    markersize=2.5,
                    linewidth=1.2,
                    label=COUNTRY_LABELS[country_iso3],
                )
        axis.set_title(title, loc="left")
        axis.set_ylabel("Cas (échelle symlog)")
        axis.set_yscale("symlog", linthresh=1)
        axis.grid(True, alpha=0.25)
        axis.legend(frameon=False, ncol=3, loc="upper left")
    axes[-1].set_xlabel("Année")
    figures["cases"] = image_directory / "annual_cases_pilot_countries.png"
    cases_figure.savefig(figures["cases"], bbox_inches="tight")
    plt.close(cases_figure)

    rainfall_figure, axis = plt.subplots(figsize=(7.4, 4.2), constrained_layout=True)
    for country_iso3 in PILOT_COUNTRIES:
        series = precipitation.loc[precipitation["country_iso3"] == country_iso3]
        axis.plot(
            series["year"],
            series["precip_total_mm"],
            marker="o",
            markersize=2.5,
            linewidth=1.2,
            label=COUNTRY_LABELS[country_iso3],
        )
    axis.set_title("Précipitations annuelles CHIRPS agrégées par pays", loc="left")
    axis.set_xlabel("Année")
    axis.set_ylabel("Précipitations totales (mm)")
    axis.grid(True, alpha=0.25)
    axis.legend(frameon=False, ncol=3)
    figures["rainfall"] = image_directory / "annual_rainfall_pilot_countries.png"
    rainfall_figure.savefig(figures["rainfall"], bbox_inches="tight")
    plt.close(rainfall_figure)

    comparison_rows: list[dict[str, object]] = []
    for pathogen in ("MALARIA", "CHOLERA"):
        eligible = set(forecast_eligible_countries(panel, pathogen))
        for country_iso3 in PILOT_COUNTRIES:
            if country_iso3 not in eligible:
                continue
            run = forecast_annual_cases(panel, pathogen, country_iso3)
            if run.climate_metrics is None or run.climate_backtest is None:
                continue
            metrics = run.climate_metrics
            comparison_rows.append(
                {
                    "pathogen": pathogen,
                    "country_iso3": country_iso3,
                    "target_years": (
                        f"{run.climate_backtest['target_year'].min()}–"
                        f"{run.climate_backtest['target_year'].max()}"
                    ),
                    "test_years": int(metrics["test_years"]),
                    "case_only_mae": float(metrics["case_only_mae"]),
                    "climate_mae": float(metrics["climate_model_mae"]),
                    "mae_change_pct": (
                        100
                        * (
                            float(metrics["climate_model_mae"])
                            - float(metrics["case_only_mae"])
                        )
                        / float(metrics["case_only_mae"])
                    ),
                    "case_only_rmse": float(metrics["case_only_rmse"]),
                    "climate_rmse": float(metrics["climate_model_rmse"]),
                    "rmse_change_pct": (
                        100
                        * (
                            float(metrics["climate_model_rmse"])
                            - float(metrics["case_only_rmse"])
                        )
                        / float(metrics["case_only_rmse"])
                    ),
                }
            )
    if not comparison_rows:
        raise ValueError("Aucun rétro-test climat-cas exploitable pour générer les résultats.")

    comparison_figure, axis = plt.subplots(
        figsize=(7.4, 4.4), constrained_layout=True
    )
    labels = [
        f"{'Paludisme' if row['pathogen'] == 'MALARIA' else 'Choléra'} — "
        f"{COUNTRY_LABELS[str(row['country_iso3'])]}"
        for row in comparison_rows
    ]
    changes = [float(row["mae_change_pct"]) for row in comparison_rows]
    colors = ["#2f855a" if value < 0 else "#c53030" for value in changes]
    positions = np.arange(len(labels))
    axis.barh(positions, changes, color=colors, height=0.62)
    axis.set_yticks(positions, labels)
    axis.invert_yaxis()
    axis.axvline(0, color="#333333", linewidth=0.8)
    axis.set_xlabel("Variation relative de la MAE (%)")
    axis.set_title("Écart de MAE : modèle cas + pluie vs cas seuls", loc="left")
    axis.grid(axis="x", alpha=0.25)
    for position, value in zip(positions, changes):
        axis.annotate(
            f"{value:+.1f}%",
            (value, position),
            xytext=(4 if value >= 0 else -4, 0),
            textcoords="offset points",
            ha="left" if value >= 0 else "right",
            va="center",
            fontsize=8,
        )
    figures["mae"] = image_directory / "climate_backtest_mae_change.png"
    comparison_figure.savefig(figures["mae"], bbox_inches="tight")
    plt.close(comparison_figure)
    return figures, comparison_rows


def clear_body(document: Document) -> None:
    body = document._element.body
    for element in list(body):
        if not element.tag.endswith("}sectPr"):
            body.remove(element)


def paragraph(document: Document, text: str, *, bold: bool = False) -> None:
    item = document.add_paragraph()
    item.paragraph_format.space_after = Pt(6)
    item.paragraph_format.line_spacing = 1.35
    run = item.add_run(text)
    run.bold = bold


def heading(document: Document, text: str, level: int = 1) -> None:
    document.add_heading(text, level=level)


def bullet(document: Document, text: str) -> None:
    item = document.add_paragraph()
    item.paragraph_format.left_indent = Inches(0.25)
    item.paragraph_format.space_after = Pt(3)
    item.add_run(f"- {text}")


def build() -> None:
    if not TEMPLATE.exists():
        raise FileNotFoundError(f"Template M1 introuvable : {TEMPLATE}")
    if not PANEL_PATH.exists() or not PRECIPITATION_PATH.exists():
        raise FileNotFoundError(
            "Les données sanitaires et climatiques préparées sont nécessaires "
            "pour calculer les tableaux et figures. Exécuter d’abord le pipeline "
            "de construction des jeux nationaux annuels."
        )
    panel = pd.read_csv(PANEL_PATH)
    precipitation = pd.read_csv(PRECIPITATION_PATH)
    with TemporaryDirectory(prefix="clim-epi-thesis-") as image_directory:
        figures, comparison_rows = create_result_assets(
            panel, precipitation, Path(image_directory)
        )
        _build_document(panel, precipitation, figures, comparison_rows)


def _build_document(
    panel: pd.DataFrame,
    precipitation: pd.DataFrame,
    figures: dict[str, Path],
    comparison_rows: list[dict[str, object]],
) -> None:
    document = Document(TEMPLATE)
    document.core_properties.author = "CLIM-EPI-AFRICA"
    document.core_properties.last_modified_by = "CLIM-EPI-AFRICA"
    document.core_properties.title = (
        "Prédiction de l’impact du changement climatique sur les maladies "
        "infectieuses en Afrique"
    )
    document.core_properties.subject = "Mémoire de Master 1 — prototype de recherche"
    clear_body(document)
    normal = document.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    for style_name in ("Heading 1", "Heading 2", "Heading 3"):
        document.styles[style_name].font.name = "Times New Roman"

    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run("Dakar Institute of Technology\n").bold = True
    p.add_run("Habilitation n°3386-21 FEV.2024\n")
    p.add_run("Domaine : Sciences et Technologies\nDépartement : Informatique\n")
    p.add_run("Spécialité : Intelligence Artificielle\n\n")
    p.add_run("PROJET INFORMATIQUE — MASTER 1\n\n").bold = True
    p.add_run(
        "PRÉDICTION DE L’IMPACT DU CHANGEMENT CLIMATIQUE SUR "
        "L’ÉPIDÉMIOLOGIE DES PRINCIPALES MALADIES INFECTIEUSES EN AFRIQUE\n"
    ).bold = True
    p.add_run(
        "Conception d’un prototype explicable de surveillance prédictive "
        "(paludisme, choléra, dengue et Ebola)\n\n"
    )
    p.add_run("Présenté par : [Nom et prénom de l’étudiant·e]\n")
    p.add_run("Encadrant·e : [Nom de l’encadrant·e]\n")
    p.add_run("Soutenu à [lieu] le [date]\n")
    p.add_run("Année académique : [20XX–20XX]\n")
    p.add_run("Version de travail — 12 décembre 2026")
    document.add_page_break()

    heading(document, "DÉDICACE")
    paragraph(document, "[À compléter par l’étudiant·e.]")
    heading(document, "REMERCIEMENTS")
    paragraph(document, "[À compléter après validation avec l’encadrement et les partenaires.]")
    heading(document, "GLOSSAIRE")
    for term in [
        "ADM2 : unité administrative de niveau district/deuxième niveau.",
        "CHIRPS : Climate Hazards Center Infrared Precipitation with Stations.",
        "CMIP6 : ensemble de modèles climatiques de la phase 6 du Coupled Model Intercomparison Project.",
        "DHIS2 / IDSR : systèmes nationaux de gestion de l’information sanitaire et de surveillance intégrée des maladies.",
        "ERA5 : réanalyse atmosphérique du Copernicus Climate Change Service.",
        "SHAP : méthode d’explication des prédictions fondée sur les valeurs de Shapley.",
        "sMAPE : erreur absolue moyenne symétrique en pourcentage.",
        "XAI : intelligence artificielle explicable.",
    ]:
        bullet(document, term)
    heading(document, "LISTE DES FIGURES")
    for entry in [
        "Figure 1 — Évolution annuelle des cas de paludisme et de choléra dans les pays pilotes.",
        "Figure 2 — Précipitations annuelles CHIRPS agrégées dans les pays pilotes.",
        "Figure 3 — Variation de la MAE entre le modèle cas seuls et le modèle cas + pluie.",
    ]:
        paragraph(document, entry)
    heading(document, "LISTE DES TABLEAUX")
    for entry in [
        "Tableau 1 — Couverture des séries sanitaires analysées.",
        "Tableau 2 — Résumé des précipitations nationales CHIRPS, 2000–2023.",
        "Tableau 3 — Comparaison des rétro-tests cas seuls et cas + pluie.",
    ]:
        paragraph(document, entry)
    heading(document, "RÉSUMÉ")
    paragraph(
        document,
        "Ce mémoire décrit un prototype de surveillance exploratoire à l’échelle "
        "nationale et annuelle. L’extraction OMS étudiée contient des estimations "
        "annuelles de cas de paludisme (44 pays africains, 2000–2025) et des cas "
        "rapportés de choléra (47 pays, 1970–2016). Un outil produit un tableau "
        "national annuel; un modèle Random Forest à un an compare les historiques "
        "de cas à une référence naïve. Des précipitations CHIRPS annuelles ont été "
        "agrégées pour 2000–2023 au niveau national au Cameroun, au Sénégal et au "
        "Kenya. Le rétro-test compare, sur les années communes, les retards de cas "
        "seuls à un modèle intégrant la pluie de l’année précédente. La projection "
        "après la dernière année sanitaire observée reste basée sur les cas seuls, "
        "car les données climatiques s’arrêtent en 2023. Cette comparaison ne "
        "prouve pas un effet causal. Des séries OMS annuelles "
        "comparables n’ont pas été établies ici pour dengue et Ebola; ces deux "
        "maladies ne sont pas modélisées. Le mémoire distingue les résultats "
        "logiciels des conclusions épidémiologiques et présente les étapes "
        "nécessaires à une future analyse climat-santé."
    )
    paragraph(document, "Mots-clés : changement climatique, Afrique, données nationales annuelles, paludisme, choléra, séries temporelles.")
    heading(document, "ABSTRACT")
    paragraph(
        document,
        "This thesis presents an exploratory national annual surveillance prototype. "
        "The downloaded WHO data include annual estimated malaria cases for 44 "
        "African countries (2000–2025) and reported cholera cases for 47 countries "
        "(1970–2016). The implementation builds a country-year dataset and an "
        "annual one-step Random Forest benchmark evaluated against a previous-year "
        "naive baseline. Annual CHIRPS rainfall was aggregated for 2000–2023 for "
        "Cameroon, Senegal and Kenya. Historical backtesting compares a case-only "
        "model with a model that also uses previous-year rainfall on common target "
        "years. The projection after the latest health observation remains "
        "case-only because climate coverage ends in 2023. This is not a causal "
        "climate-impact estimate. No comparable annual WHO series for dengue "
        "or Ebola was established in this extraction, so these diseases are not "
        "modelled. The dashboard is a research prototype, not an operational alert system."
    )
    paragraph(document, "Keywords: climate change, Africa, annual national data, malaria, cholera, time series.")
    heading(document, "SOMMAIRE")
    paragraph(document, "La table des matières sera générée dans Word à partir des styles de titres.")
    document.add_page_break()

    heading(document, "INTRODUCTION")
    heading(document, "Contexte et justification", 2)
    paragraph(
        document,
        "Les variations de température, de pluviométrie et d’humidité peuvent modifier "
        "les habitats des vecteurs, les conditions de survie des agents infectieux "
        "et l’exposition des populations. En Afrique, ces facteurs coexistent avec "
        "des différences d’accès aux soins, de densité de population, de couverture "
        "diagnostique et de qualité de déclaration. Une association prédictive entre "
        "climat et cas déclarés ne démontre donc pas une causalité et peut refléter "
        "des biais de surveillance ou des facteurs socio-sanitaires."
    )
    heading(document, "Problématique", 2)
    paragraph(
        document,
        "Comment concevoir un prototype reproductible d’analyse des tendances "
        "annuelles nationales de cas et de projection à un an, tout en distinguant "
        "clairement un modèle de référence fondé sur les cas d’une analyse "
        "d’impact climatique qui exige des covariables annuelles alignées ?"
    )
    heading(document, "Objectifs de la recherche", 2)
    for item in [
        "Harmoniser les observations sanitaires annuelles par code pays et documenter les définitions de cas.",
        "Comparer une projection à un an fondée sur les cas à une référence naïve de persistance annuelle.",
        "Évaluer le modèle sur les dernières années sans utiliser les observations futures pendant l’apprentissage.",
        "Préparer un schéma d’intégration de variables climatiques annuelles nationales avec provenance et méthode spatiale.",
        "Inclure au modèle le paludisme et le choléra, disponibles dans l’extraction; garder dengue et Ebola hors modèle jusqu’à l’obtention de séries numériques comparables.",
    ]:
        bullet(document, item)
    heading(document, "Structure du mémoire", 2)
    paragraph(
        document,
        "Le chapitre I présente le domaine et les limites des travaux; le chapitre II "
        "décrit besoins, données et méthodologie; le chapitre III détaille "
        "l’implémentation et distingue les tests logiciels des résultats "
        "épidémiologiques à établir. La conclusion formule les limites et perspectives."
    )
    heading(document, "Conclusion")
    paragraph(document, "La question scientifique exige à la fois un pipeline reproductible et des séries sanitaires de qualité. L’accès aux données et la validation externe constituent des conditions préalables.")

    heading(document, "CHAPITRE I : ÉTAT DE L’ART")
    heading(document, "État de l’art sur le domaine d’application", 2)
    paragraph(
        document,
        "Les réanalyses comme ERA5 fournissent des champs météorologiques cohérents "
        "dans le temps; les produits satellitaires tels que CHIRPS v3 proposent "
        "des estimations de précipitations à haute résolution depuis 1981. Une "
        "analyse annuelle nationale exige toutefois une agrégation surfacique "
        "documentée, une période commune aux données de santé et la prise en "
        "compte de l’hétérogénéité climatique entre régions d’un même pays."
    )
    paragraph(
        document,
        "Le paludisme implique des cycles vectoriels et parasitaires sensibles à "
        "plusieurs composantes environnementales; le choléra dépend aussi de "
        "l’eau, de l’assainissement et de la capacité de réponse; la dengue est "
        "transmise principalement par des Aedes et varie avec urbanisation et "
        "mobilité. Ebola survient par flambées relativement rares, dont la "
        "transmission dépend fortement des chaînes de contact et de la réponse "
        "sanitaire. Ces différences interdisent de supposer un même mécanisme ou "
        "une même fenêtre climatique pour les quatre pathogènes."
    )
    heading(document, "Travaux pertinents et méthodes", 2)
    paragraph(
        document,
        "Les approches de séries temporelles (modèles autorégressifs) offrent une "
        "référence simple; les forêts et arbres boosting capturent des interactions "
        "non linéaires à partir de tableaux de retards; les réseaux récurrents "
        "nécessitent davantage de données et de ressources. Les validations "
        "aléatoires sont inadaptées aux séries temporelles car elles peuvent "
        "laisser fuiter l’information du futur. Une validation temporelle "
        "expansive et une validation spatiale externe sont requises."
    )
    paragraph(
        document,
        "SHAP peut décrire la contribution des variables à une sortie du modèle, "
        "mais n’établit pas d’effet causal. Les importances de forêt affichées par "
        "le prototype sont des diagnostics internes, et ne doivent pas être "
        "présentées comme des valeurs SHAP."
    )
    heading(document, "Lacunes de recherche", 2)
    paragraph(
        document,
        "Les données disponibles ici sont annuelles et nationales : elles ne "
        "constituent pas un panel commun aux quatre maladies. Le paludisme repose "
        "sur des estimations OMS et le choléra sur des cas rapportés; ces définitions "
        "et périodes ne sont pas interchangeables. Les cas sous-déclarés, les "
        "ruptures de surveillance et les déterminants non climatiques biaisent "
        "l’estimation. Les précipitations historiques ne sont disponibles que "
        "pour trois pays pilotes; aucune température annuelle n’est intégrée. "
        "Les projections CMIP6 exigeraient correction de biais et analyse "
        "multi-modèles."
    )
    heading(document, "Conclusion")
    paragraph(document, "La littérature justifie un prototype explicable, mais la disponibilité et la comparabilité des observations sanitaires déterminent la portée scientifique des conclusions.")

    heading(document, "CHAPITRE II : ANALYSE DES BESOINS ET MÉTHODOLOGIE")
    heading(document, "I. Spécification des besoins et des données", 2)
    heading(document, "Analyse et spécification des besoins", 3)
    for item in [
        "Besoin fonctionnel : sélectionner paludisme ou choléra et un pays, examiner les cas annuels et lancer une projection expérimentale à un an.",
        "Besoin de qualité : données agrégées, années et unités cohérentes, codes pays ISO3, définition des cas et traçabilité des sources.",
        "Besoin de gouvernance : aucun identifiant individuel; autorisation nationale et contrôle d’accès requis pour les données sensibles.",
        "Pathogènes modélisés : MALARIA et CHOLERA. DENGUE et EBOLA sont explicitement indisponibles pour une modélisation annuelle comparable dans les sources examinées.",
    ]:
        bullet(document, item)
    heading(document, "Sources de données", 3)
    paragraph(
        document,
        "Le WHO GHO OData expose des cas annuels nationaux. Les séries extraites "
        "comprennent 44 pays et 1 144 lignes d’estimations paludisme (2000–2025) "
        "et 47 pays et 1 005 lignes de cas choléra rapportés (1970–2016). Des "
        "rasters CHIRPS annuels sont agrégés sur le Cameroun, le Sénégal et le "
        "Kenya pour 2000–2023; les fichiers CHIRPS mensuels couvrent 2024. "
        "ERA5 reste accessible via le Climate "
        "Data Store sous conditions d’inscription. Les rapports WHO DON sont "
        "événementiels et non exhaustifs. Voir docs/data-sources.md."
    )
    heading(document, "Prétraitement des données", 3)
    paragraph(
        document,
        "Le jeu d’analyse comporte pathogen, country_iso3, year et cases, avec "
        "métadonnées de définition et de source; precip_total_mm est disponible "
        "pour les pays pilotes et les années couvertes. Il contrôle codes ISO3, valeurs "
        "non négatives et unicité pathogène-pays-année. Les retards annuels sont "
        "raccordés à l’année calendaire exacte; les trous de série ne sont pas "
        "imputés implicitement et ne deviennent jamais zéro."
    )
    heading(document, "II. Méthodologie", 2)
    heading(document, "Choix des algorithmes et justification", 3)
    paragraph(
        document,
        "Une forêt aléatoire de régression estime les cas de l’année suivante à "
        "partir des cas des trois années précédentes. Les observations sont "
        "séparées par année; les dernières observations servent au rétro-test et "
        "la référence est le nombre de cas de l’année précédente. La variante "
        "climat-cas ajoute les précipitations nationales de l’année précédente "
        "lorsqu’elles sont disponibles. La comparaison est limitée aux mêmes "
        "années cibles et aux trois pays pilotes; elle évalue une capacité "
        "prédictive, sans inférer de causalité."
    )
    heading(document, "Protocole d’évaluation et métriques", 3)
    paragraph(
        document,
        "Le rétro-test utilise les dernières années disponibles; le modèle "
        "n’apprend que sur les années antérieures. Les métriques sont MAE et RMSE, "
        "comparées à la référence naïve « année précédente ». Pour les années "
        "communes avec CHIRPS, les modèles cas seuls et climat-cas sont aussi "
        "comparés sur les mêmes cibles. L’évaluation est réalisée séparément par "
        "pays et maladie; les intervalles d’incertitude, la validation externe et "
        "les facteurs de confusion restent à traiter avant toute conclusion "
        "scientifique."
    )
    heading(document, "Conclusion")
    paragraph(document, "La méthode limite les fuites temporelles et rend les hypothèses visibles; la validation spatiale, la calibration et les comparaisons étendues restent des travaux obligatoires.")

    heading(document, "CHAPITRE III : IMPLÉMENTATION ET RÉSULTATS")
    heading(document, "Analyse exploratoire des données", 2)
    paragraph(
        document,
        "L’extraction construite comprend 1 144 lignes d’estimations paludisme "
        "pour 44 pays entre 2000 et 2025 et 1 005 lignes de cas choléra rapportés "
        "pour 47 pays entre 1970 et 2016. La définition des cas diffère; les "
        "deux maladies ne sont pas comparées en valeurs brutes. Le tableau de "
        "bord permet de visualiser les séries annuelles pays par pays."
    )
    coverage_rows = []
    for pathogen, case_type in (
        ("MALARIA", "Estimations OMS"),
        ("CHOLERA", "Cas rapportés OMS"),
    ):
        records = panel.loc[panel["pathogen"] == pathogen]
        coverage_rows.append(
            [
                "Paludisme" if pathogen == "MALARIA" else "Choléra",
                case_type,
                str(records["country_iso3"].nunique()),
                f"{len(records):,}".replace(",", " "),
                f"{records['year'].min()}–{records['year'].max()}",
            ]
        )
    add_table(
        document,
        "Tableau 1 — Couverture des séries sanitaires analysées",
        ["Maladie", "Nature des données", "Pays", "Observations", "Période"],
        coverage_rows,
    )
    add_figure(
        document,
        "Figure 1 — Évolution annuelle des cas dans les trois pays pilotes. "
        "L’échelle symlog conserve les zéros et facilite la lecture de séries "
        "d’amplitudes différentes; les définitions OMS restent distinctes.",
        figures["cases"],
    )
    rainfall_summary = (
        precipitation.groupby("country_iso3")["precip_total_mm"]
        .agg(["mean", "min", "max"])
        .reindex(PILOT_COUNTRIES)
    )
    rainfall_rows = [
        [
            f"{COUNTRY_LABELS[country_iso3]} ({country_iso3})",
            f"{precipitation.loc[precipitation['country_iso3'] == country_iso3, 'year'].min()}–"
            f"{precipitation.loc[precipitation['country_iso3'] == country_iso3, 'year'].max()}",
            f"{values['mean']:.1f}".replace(".", ","),
            f"{values['min']:.1f}".replace(".", ","),
            f"{values['max']:.1f}".replace(".", ","),
        ]
        for country_iso3, values in rainfall_summary.iterrows()
    ]
    add_table(
        document,
        "Tableau 2 — Résumé des précipitations nationales CHIRPS (mm)",
        ["Pays", "Période", "Moyenne", "Minimum", "Maximum"],
        rainfall_rows,
    )
    add_figure(
        document,
        "Figure 2 — Précipitations annuelles CHIRPS agrégées au niveau national "
        "pour le Cameroun, le Kenya et le Sénégal, 2000–2023. La pondération "
        "cos(latitude) approxime l’aire des pixels; elle n’est pas pondérée par "
        "la population.",
        figures["rainfall"],
    )
    heading(document, "Résultats des modèles et interprétation", 2)
    paragraph(
        document,
        "Le prototype réalise un rétro-test par pays avec un modèle de cas annuels "
        "et, pour les trois pays pilotes, une variante intégrant les précipitations "
        "de l’année précédente sur les années communes. Les métriques MAE et RMSE "
        "sont calculées sur les mêmes années cibles. Ces résultats restent "
        "exploratoires; la projection de l’année suivant la dernière observation "
        "sanitaire reste basée sur l’historique des cas, faute de pluie observée "
        "après 2023. Sur les trois pays pilotes, le modèle climat-cas améliore "
        "légèrement les métriques du paludisme au Kenya, mais les dégrade au "
        "Cameroun et au Sénégal. Pour le choléra au Cameroun, MAE et RMSE "
        "diminuent sur seulement trois années de test. L’effet prédictif n’est "
        "donc pas constant et ces petits rétro-tests ne permettent pas de conclure."
    )
    comparison_table_rows = []
    for row in comparison_rows:
        pathogen_label = (
            "Paludisme" if row["pathogen"] == "MALARIA" else "Choléra"
        )
        comparison_table_rows.append(
            [
                f"{pathogen_label} — {COUNTRY_LABELS[str(row['country_iso3'])]}",
                f"{row['target_years']} ({row['test_years']})",
                f"{format_count(float(row['case_only_mae']))} / "
                f"{format_count(float(row['climate_mae']))}",
                f"{format_count(float(row['case_only_rmse']))} / "
                f"{format_count(float(row['climate_rmse']))}",
                f"{float(row['mae_change_pct']):+.1f}%".replace(".", ","),
                f"{float(row['rmse_change_pct']):+.1f}%".replace(".", ","),
            ]
        )
    add_table(
        document,
        "Tableau 3 — Comparaison des rétro-tests (cas seuls / cas + pluie)",
        [
            "Maladie — pays",
            "Années test (n)",
            "MAE (cas / climat)",
            "RMSE (cas / climat)",
            "Δ MAE",
            "Δ RMSE",
        ],
        comparison_table_rows,
    )
    paragraph(
        document,
        "Les colonnes MAE et RMSE donnent successivement le modèle cas seuls puis "
        "le modèle cas + pluie. Δ correspond à 100 × (erreur avec pluie − erreur "
        "cas seuls) / erreur cas seuls; une valeur négative indique une erreur "
        "plus faible dans ce rétro-test, pas un effet causal."
    )
    add_figure(
        document,
        "Figure 3 — Variation relative de la MAE du modèle cas + pluie par rapport "
        "au modèle cas seuls. Une valeur négative indique une MAE plus faible; "
        "l’évaluation repose sur les mêmes années cibles pour chaque paire.",
        figures["mae"],
    )
    heading(document, "Discussion", 2)
    paragraph(
        document,
        "Le choix national-annuel rend les données OMS directement visualisables "
        "et permet un benchmark de séries temporelles à un an. Le rétro-test "
        "climat-cas ajoute les précipitations dans trois pays, mais une éventuelle "
        "amélioration prédictive ne suffit pas à établir un effet causal. La "
        "température et d’autres facteurs restent absents. Les estimations "
        "paludisme et les déclarations choléra ont des incertitudes et des "
        "mécanismes de notification différents."
    )
    heading(document, "Outils de développement et de déploiement", 2)
    paragraph(
        document,
        "Le prototype utilise Python, pandas, scikit-learn, FastAPI et Streamlit. "
        "Le schéma SQL décrit les pays, observations annuelles de santé/climat et "
        "prévisions. Le tableau de bord permet de visualiser les séries annuelles "
        "nationales et d’évaluer une projection à un an; l’API expose les séries "
        "et projections. Un Dockerfile est fourni. Le modèle et les données "
        "nécessitent encore versionnement, enregistrement MLflow/DVC, température "
        "et validation scientifique externe."
    )
    heading(document, "Conclusion")
    paragraph(document, "Une chaîne logicielle de recherche exécutable est préparée. Toute interprétation comme impact climatique exige davantage de variables, des données sanitaires complémentaires et une validation indépendante.")

    heading(document, "CONCLUSION GÉNÉRALE")
    heading(document, "Bilan de l’étude", 2)
    paragraph(
        document,
        "Le travail a transformé le cahier des charges en un prototype national "
        "annuel qui télécharge et harmonise des séries OMS de cas paludisme et "
        "choléra, visualise les données, produit un rétro-test de projection à "
        "un an, agrège des précipitations nationales CHIRPS pour trois pays, "
        "compare des rétro-tests et expose une API. La projection après la dernière "
        "année sanitaire reste basée sur les cas; l’évaluation avec pluie ne "
        "constitue pas un résultat causal ni une alerte opérationnelle."
    )
    heading(document, "Perspectives", 2)
    for item in [
        "Étendre les séries annuelles OMS par des données nationales officielles et documenter leur définition, complétude et incertitude.",
        "Ajouter des températures annuelles nationales ERA5 sur une période commune aux séries de santé.",
        "Étendre les précipitations CHIRPS agrégées au reste des pays africains et documenter les pondérations spatiales.",
        "Comparer les modèles cas seuls et climat-cas avec validation chronologique, covariables et intervalles d’incertitude.",
        "Ajouter des intervalles de prédiction, analyses de sensibilité, facteurs confondants et projections CMIP6 après validation.",
        "Rechercher des séries annuelles dengue/Ebola comparables avant leur intégration; mener une validation indépendante avant tout usage sanitaire.",
    ]:
        bullet(document, item)

    heading(document, "BIBLIOGRAPHIE")
    for reference in [
        "Copernicus Climate Change Service. ERA5 hourly data on single levels. Climate Data Store.",
        "Funk, C. et al. (2026). The Climate Hazards Center Infrared Precipitation with Stations, Version 3. Scientific Data, 13, 718. https://doi.org/10.1038/s41597-026-07096-4",
        "Hersbach, H. et al. (2020). The ERA5 global reanalysis. Quarterly Journal of the Royal Meteorological Society, 146, 1999–2049. https://doi.org/10.1002/qj.3803",
        "IPCC (2022). Climate Change 2022: Impacts, Adaptation and Vulnerability. Working Group II, Chapter 9: Africa.",
        "Runfola, D. et al. (2020). geoBoundaries: A global database of political administrative boundaries. PLOS ONE, 15(4), e0231866. https://doi.org/10.1371/journal.pone.0231866",
        "World Health Organization (2025). World malaria report 2025. https://www.who.int/publications/i/item/9789240117822",
        "World Health Organization. Global Health Observatory OData API. https://www.who.int/data/gho/info/gho-odata-api",
    ]:
        paragraph(document, reference)
    heading(document, "WEBOGRAPHIE")
    for url in [
        "CHIRPS v3 : https://www.chc.ucsb.edu/data/chirps3",
        "WHO Disease Outbreak News : https://www.who.int/emergencies/disease-outbreak-news",
        "geoBoundaries : https://www.geoboundaries.org/",
        "Copernicus Climate Data Store : https://cds.climate.copernicus.eu/",
    ]:
        paragraph(document, url)
    heading(document, "ANNEXES")
    paragraph(document, "Annexe A — Format CSV et dictionnaire de données : data/README.md.")
    paragraph(document, "Annexe B — Inventaire des sources, accès et licences : docs/data-sources.md.")
    paragraph(document, "Annexe C — Code source, tests et guide d’utilisation : dépôt du projet.")
    paragraph(document, "Annexe D — Tableaux et figures des résultats : chapitre III.")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    document.save(OUTPUT)
    print(f"Mémoire généré : {OUTPUT}")


if __name__ == "__main__":
    build()

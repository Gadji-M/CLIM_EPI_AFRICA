#!/usr/bin/env python3
"""Generate a French thesis-defense PowerPoint from the prepared annual data."""

from __future__ import annotations

import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scripts.generate_thesis import (  # noqa: E402
    COUNTRY_LABELS,
    PANEL_PATH,
    PILOT_COUNTRIES,
    PRECIPITATION_PATH,
    create_result_assets,
)

OUTPUT = ROOT / "docs" / "Soutenance_CLIM_EPI_AFRICA.pptx"

COLORS = {
    "navy": "142C3B",
    "navy_light": "203F50",
    "teal": "087E82",
    "teal_light": "D9F0EE",
    "coral": "E77C61",
    "gold": "E5B85C",
    "ink": "1C2C36",
    "muted": "5E707A",
    "paper": "F5F8F8",
    "white": "FFFFFF",
    "line": "D9E1E3",
    "green": "2F855A",
    "red": "C53030",
    "soft_green": "E1F1E8",
    "soft_red": "F9E8E4",
}

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)


def color(name: str) -> RGBColor:
    value = COLORS.get(name, name)
    return RGBColor.from_string(value)


def add_box(
    slide,
    x: float,
    y: float,
    width: float,
    height: float,
    fill: str,
    *,
    rounded: bool = True,
    line: str | None = None,
    radius_shape=MSO_SHAPE.ROUNDED_RECTANGLE,
):
    shape = slide.shapes.add_shape(
        radius_shape if rounded else MSO_SHAPE.RECTANGLE,
        Inches(x),
        Inches(y),
        Inches(width),
        Inches(height),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = color(fill)
    if line:
        shape.line.color.rgb = color(line)
    else:
        shape.line.fill.background()
    return shape


def add_text(
    slide,
    text: str,
    x: float,
    y: float,
    width: float,
    height: float,
    *,
    size: float = 16,
    font_color: str = "ink",
    bold: bool = False,
    align=PP_ALIGN.LEFT,
    valign=MSO_ANCHOR.TOP,
    font_name: str = "Aptos",
    margin: float = 0.02,
):
    shape = slide.shapes.add_textbox(
        Inches(x), Inches(y), Inches(width), Inches(height)
    )
    frame = shape.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = Inches(margin)
    frame.margin_right = Inches(margin)
    frame.margin_top = Inches(margin)
    frame.margin_bottom = Inches(margin)
    frame.vertical_anchor = valign
    for index, line in enumerate(text.split("\n")):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = align
        paragraph.space_after = Pt(3)
        paragraph.line_spacing = 1.05
        run = paragraph.add_run()
        run.text = line
        run.font.name = font_name
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = color(font_color)
    return shape


def add_standard_slide(presentation: Presentation, section: str, title: str, number: int):
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = color("paper")
    add_text(
        slide,
        section.upper(),
        0.62,
        0.28,
        10.8,
        0.24,
        size=9,
        font_color="teal",
        bold=True,
    )
    add_text(slide, title, 0.62, 0.61, 12.0, 0.56, size=27, font_color="navy", bold=True)
    add_box(slide, 0.62, 1.25, 12.1, 0.018, "line", rounded=False)
    add_box(slide, 0.62, 7.12, 12.1, 0.014, "line", rounded=False)
    add_text(
        slide,
        "CLIM-EPI-AFRICA  •  Mémoire de Master 1",
        0.65,
        7.19,
        8.5,
        0.18,
        size=8,
        font_color="muted",
    )
    add_text(
        slide,
        f"{number:02d}",
        12.0,
        7.17,
        0.65,
        0.2,
        size=9,
        font_color="teal",
        bold=True,
        align=PP_ALIGN.RIGHT,
    )
    return slide


def add_card(
    slide,
    x: float,
    y: float,
    width: float,
    height: float,
    title: str,
    body: str,
    *,
    accent: str = "teal",
    fill: str = "white",
    title_size: float = 15,
    body_size: float = 12,
):
    add_box(slide, x, y, width, height, fill, line="line")
    add_box(slide, x, y, 0.075, height, accent, rounded=False)
    add_text(
        slide,
        title,
        x + 0.24,
        y + 0.20,
        width - 0.45,
        0.44,
        size=title_size,
        font_color="navy",
        bold=True,
    )
    add_text(
        slide,
        body,
        x + 0.24,
        y + 0.72,
        width - 0.45,
        height - 0.85,
        size=body_size,
        font_color="muted",
    )


def add_pill(slide, text: str, x: float, y: float, width: float, fill: str = "teal_light"):
    add_box(slide, x, y, width, 0.35, fill)
    add_text(
        slide,
        text,
        x + 0.08,
        y + 0.02,
        width - 0.16,
        0.25,
        size=9,
        font_color="teal" if fill == "teal_light" else "navy",
        bold=True,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )


def add_metric(
    slide,
    x: float,
    y: float,
    width: float,
    label: str,
    value: str,
    *,
    accent: str = "teal",
    note: str = "",
):
    add_box(slide, x, y, width, 1.18, "white", line="line")
    add_text(slide, label.upper(), x + 0.16, y + 0.13, width - 0.3, 0.2, size=8, font_color="muted", bold=True)
    add_text(slide, value, x + 0.16, y + 0.36, width - 0.3, 0.48, size=23, font_color=accent, bold=True)
    if note:
        add_text(slide, note, x + 0.16, y + 0.86, width - 0.3, 0.2, size=8, font_color="muted")


def add_ppt_table(
    slide,
    headers: list[str],
    rows: list[list[str]],
    x: float,
    y: float,
    width: float,
    height: float,
    *,
    font_size: float = 10,
    column_widths: list[float] | None = None,
):
    table_shape = slide.shapes.add_table(
        len(rows) + 1,
        len(headers),
        Inches(x),
        Inches(y),
        Inches(width),
        Inches(height),
    )
    table = table_shape.table
    if column_widths:
        for column, column_width in zip(table.columns, column_widths):
            column.width = Inches(column_width)
    for row_index, values in enumerate([headers, *rows]):
        for column_index, value in enumerate(values):
            cell = table.cell(row_index, column_index)
            cell.text = value
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.08)
            cell.margin_top = Inches(0.04)
            cell.margin_bottom = Inches(0.04)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = color(
                "navy" if row_index == 0 else ("white" if row_index % 2 else "paper")
            )
            for paragraph in cell.text_frame.paragraphs:
                paragraph.alignment = PP_ALIGN.LEFT
                paragraph.space_after = Pt(0)
                for run in paragraph.runs:
                    run.font.name = "Aptos"
                    run.font.size = Pt(font_size if row_index else font_size - 0.5)
                    run.font.bold = row_index == 0
                    run.font.color.rgb = color("white" if row_index == 0 else "ink")
    return table_shape


def add_chart(slide, image_path: Path, x: float, y: float, width: float):
    return slide.shapes.add_picture(
        str(image_path), Inches(x), Inches(y), width=Inches(width)
    )


def format_metric(value: float) -> str:
    return f"{value:,.0f}".replace(",", " ")


def build_deck() -> None:
    for required in (PANEL_PATH, PRECIPITATION_PATH):
        if not required.exists():
            raise FileNotFoundError(
                f"Données nécessaires au diaporama absentes : {required}"
            )

    panel = pd.read_csv(PANEL_PATH)
    precipitation = pd.read_csv(PRECIPITATION_PATH)
    with TemporaryDirectory(prefix="clim-epi-presentation-") as image_directory:
        figures, comparisons = create_result_assets(
            panel, precipitation, Path(image_directory)
        )
        presentation = Presentation()
        presentation.core_properties.author = "CLIM-EPI-AFRICA"
        presentation.core_properties.last_modified_by = "CLIM-EPI-AFRICA"
        presentation.core_properties.title = (
            "Climat et maladies infectieuses en Afrique"
        )
        presentation.core_properties.subject = (
            "Présentation de soutenance du mémoire de Master 1"
        )
        presentation.slide_width = SLIDE_W
        presentation.slide_height = SLIDE_H

        # 1. Cover
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = color("navy")
        add_box(slide, 0.72, 0.78, 0.08, 5.9, "teal", rounded=False)
        add_box(slide, 9.18, -0.55, 5.0, 5.0, "navy_light", radius_shape=MSO_SHAPE.OVAL)
        add_box(slide, 10.45, 2.45, 3.35, 3.35, "teal", radius_shape=MSO_SHAPE.OVAL)
        add_box(slide, 11.45, 4.35, 1.4, 1.4, "gold", radius_shape=MSO_SHAPE.OVAL)
        add_pill(slide, "SOUTENANCE • MASTER 1", 1.08, 0.85, 2.65)
        add_text(
            slide,
            "CLIM-EPI-AFRICA",
            1.08,
            1.55,
            7.5,
            0.45,
            size=18,
            font_color="teal_light",
            bold=True,
        )
        add_text(
            slide,
            "Climat et maladies\ninfectieuses en Afrique",
            1.08,
            2.12,
            8.25,
            1.6,
            size=34,
            font_color="white",
            bold=True,
        )
        add_text(
            slide,
            "Analyse nationale annuelle du paludisme et du choléra,\n"
            "avec une comparaison historique intégrant les précipitations",
            1.12,
            4.05,
            7.6,
            0.9,
            size=18,
            font_color="white",
        )
        add_text(
            slide,
            "Présenté par : [Nom et prénom]     •     Encadrant·e : [Nom]\n"
            "Dakar Institute of Technology  •  12 décembre 2026",
            1.12,
            6.05,
            8.0,
            0.55,
            size=11,
            font_color="teal_light",
        )
        add_text(slide, "01", 12.25, 7.1, 0.45, 0.2, size=9, font_color="teal_light", align=PP_ALIGN.RIGHT)

        # 2. Research question
        slide = add_standard_slide(presentation, "01 • Problématique", "Question de recherche et objectifs", 2)
        add_box(slide, 0.72, 1.62, 11.9, 1.62, "navy")
        add_text(
            slide,
            "La pluie annuelle améliore-t-elle la prédiction des cas infectieux "
            "au-delà de l’historique des cas ?",
            1.0,
            1.92,
            11.35,
            1.0,
            size=25,
            font_color="white",
            bold=True,
            align=PP_ALIGN.CENTER,
            valign=MSO_ANCHOR.MIDDLE,
        )
        add_card(
            slide,
            0.72,
            3.65,
            3.8,
            2.35,
            "01  Décrire",
            "Harmoniser les séries annuelles OMS et documenter leurs définitions et périodes.",
            accent="teal",
        )
        add_card(
            slide,
            4.75,
            3.65,
            3.8,
            2.35,
            "02  Comparer",
            "Évaluer cas seuls versus cas + pluie retardée sur les mêmes années cibles.",
            accent="coral",
        )
        add_card(
            slide,
            8.78,
            3.65,
            3.8,
            2.35,
            "03  Prototyper",
            "Mettre à disposition un tableau de bord exploratoire, sans alerte opérationnelle.",
            accent="gold",
        )
        add_text(
            slide,
            "L’objectif est prédictif et exploratoire — pas une estimation causale de l’impact climatique.",
            0.8,
            6.35,
            11.8,
            0.35,
            size=12,
            font_color="muted",
            align=PP_ALIGN.CENTER,
        )

        # 3. Data scope
        slide = add_standard_slide(presentation, "02 • Données", "Un panel national annuel, avec des limites de couverture", 3)
        add_metric(slide, 0.75, 1.62, 3.65, "Paludisme OMS", "44 pays", note="1 144 lignes • 2000–2025")
        add_metric(slide, 4.82, 1.62, 3.65, "Choléra OMS", "47 pays", accent="coral", note="1 005 lignes • 1970–2016")
        add_metric(slide, 8.89, 1.62, 3.65, "CHIRPS annuel", "3 pays", accent="navy", note="24 ans • 72 agrégats • 2000–2023")
        add_card(
            slide,
            0.75,
            3.15,
            5.75,
            2.05,
            "Sources et variables",
            "OMS GHO : estimations annuelles du paludisme et cas rapportés de choléra.\n"
            "CHIRPS v3 : précipitations annuelles, agrégées pour Cameroun, Kenya et Sénégal.",
            accent="teal",
            body_size=13,
        )
        add_card(
            slide,
            6.78,
            3.15,
            5.75,
            2.05,
            "Périmètre retenu",
            "Les données numériques annuelles examinées ne sont pas assez homogènes "
            "pour modéliser dengue et Ebola. Aucune valeur manquante n’est remplacée "
            "par zéro.",
            accent="coral",
            body_size=13,
        )
        add_text(
            slide,
            "Attention : cas estimés (paludisme) et cas rapportés (choléra) ne sont pas directement comparables.",
            0.85,
            5.67,
            11.7,
            0.5,
            size=14,
            font_color="navy",
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        add_text(
            slide,
            "Sources : WHO Global Health Observatory OData; CHIRPS v3, Climate Hazards Center.",
            0.82,
            6.45,
            11.7,
            0.25,
            size=9,
            font_color="muted",
        )

        # 4. Health series
        slide = add_standard_slide(presentation, "03 • Description", "Les séries sanitaires diffèrent fortement par maladie", 4)
        add_chart(slide, figures["cases"], 0.55, 1.42, 5.55)
        add_card(
            slide,
            6.35,
            1.65,
            6.05,
            1.35,
            "Paludisme",
            "Estimations OMS disponibles jusqu’en 2025 dans l’extraction étudiée.",
            accent="teal",
            body_size=12,
        )
        add_card(
            slide,
            6.35,
            3.22,
            6.05,
            1.35,
            "Choléra",
            "Cas rapportés; la couverture s’arrête en 2016 à l’échelle de l’extraction.",
            accent="coral",
            body_size=12,
        )
        add_box(slide, 6.35, 4.87, 6.05, 1.16, "teal_light")
        add_text(
            slide,
            "Lecture du graphique",
            6.6,
            5.05,
            5.55,
            0.28,
            size=13,
            font_color="navy",
            bold=True,
        )
        add_text(
            slide,
            "Échelle symlog pour visualiser ensemble les séries des trois pays pilotes, "
            "sans masquer les valeurs faibles.",
            6.6,
            5.42,
            5.45,
            0.48,
            size=11,
            font_color="muted",
        )
        add_text(
            slide,
            "Données OMS GHO; valeurs annuelles nationales. Ne pas interpréter les différences de niveau entre maladies.",
            0.72,
            6.55,
            11.8,
            0.22,
            size=8,
            font_color="muted",
        )

        # 5. Climate series
        slide = add_standard_slide(presentation, "04 • Climat", "Une première série de précipitations nationales", 5)
        add_chart(slide, figures["rainfall"], 0.65, 1.72, 7.25)
        add_metric(slide, 8.3, 1.8, 4.0, "Couverture CHIRPS", "2000–2023", note="24 années annuelles")
        add_metric(slide, 8.3, 3.15, 4.0, "Unités spatiales", "3 pays", accent="navy", note="CMR • KEN • SEN")
        add_card(
            slide,
            8.3,
            4.58,
            4.0,
            1.52,
            "Agrégation",
            "Moyenne nationale pondérée par cos(latitude), approximation d’aire des pixels; non pondérée par population.",
            accent="gold",
            body_size=11,
        )
        add_text(
            slide,
            "La pluie est une composante du climat; température et autres covariables ne sont pas encore intégrées.",
            0.75,
            6.42,
            11.9,
            0.3,
            size=11,
            font_color="muted",
        )

        # 6. Pipeline and features
        slide = add_standard_slide(presentation, "05 • Méthode", "Du panel annuel au rétro-test", 6)
        flow = [
            ("01", "Séries OMS", "Cas nationaux\npar année"),
            ("02", "Prétraitement", "ISO3, année,\nvalidation"),
            ("03", "Variables", "Retards de cas\n1–3 ans"),
            ("04", "Climat", "Pluie de l’année\nprécédente"),
            ("05", "Modèles", "Forêt aléatoire\net référence"),
        ]
        x_positions = [0.68, 3.16, 5.64, 8.12, 10.60]
        for index, (number, title, body) in enumerate(flow):
            x = x_positions[index]
            add_box(slide, x, 2.05, 2.0, 2.12, "white", line="line")
            add_pill(slide, number, x + 0.18, 2.25, 0.58)
            add_text(slide, title, x + 0.18, 2.82, 1.66, 0.4, size=14, font_color="navy", bold=True)
            add_text(slide, body, x + 0.18, 3.3, 1.68, 0.58, size=11, font_color="muted")
            if index < len(flow) - 1:
                add_box(
                    slide,
                    x + 2.05,
                    2.89,
                    0.35,
                    0.25,
                    "teal",
                    radius_shape=MSO_SHAPE.CHEVRON,
                )
        add_card(
            slide,
            0.72,
            4.65,
            5.75,
            1.45,
            "Modèle de référence",
            "Random Forest sur trois retards de cas; persistance (« cas de l’année précédente ») comme baseline.",
            accent="teal",
            body_size=12,
        )
        add_card(
            slide,
            6.78,
            4.65,
            5.75,
            1.45,
            "Variante climat-cas",
            "Même historique de cas + pluie retardée. Utilisée seulement dans le rétro-test; la projection finale reste cas-seuls.",
            accent="coral",
            body_size=12,
        )
        add_text(
            slide,
            "La pluie de l’année t sert à prévoir les cas de t+1; aucune pluie future n’est inventée.",
            0.85,
            6.42,
            11.6,
            0.3,
            size=11,
            font_color="muted",
            align=PP_ALIGN.CENTER,
        )

        # 7. Evaluation protocol
        slide = add_standard_slide(presentation, "06 • Évaluation", "Comparaison chronologique sur les mêmes années cibles", 7)
        add_text(slide, "Séries ordonnées dans le temps", 0.95, 1.75, 4.5, 0.35, size=16, font_color="navy", bold=True)
        add_box(slide, 0.95, 2.28, 7.25, 0.58, "teal")
        add_text(slide, "ENTRAÎNEMENT — années antérieures", 1.1, 2.4, 6.9, 0.22, size=12, font_color="white", bold=True)
        add_box(slide, 8.3, 2.28, 3.8, 0.58, "coral")
        add_text(slide, "TEST — dernières années", 8.48, 2.4, 3.4, 0.22, size=11, font_color="white", bold=True)
        add_text(
            slide,
            "Holdout chronologique (environ 20 % des cibles valides; minimum 2), "
            "sans mélange aléatoire des années.",
            0.98,
            3.08,
            11.1,
            0.58,
            size=13,
            font_color="muted",
        )
        add_card(
            slide,
            0.95,
            4.13,
            3.6,
            1.62,
            "MAE",
            "Erreur absolue moyenne, exprimée en cas.",
            accent="teal",
            body_size=12,
        )
        add_card(
            slide,
            4.86,
            4.13,
            3.6,
            1.62,
            "RMSE",
            "Pénalise davantage les erreurs importantes.",
            accent="coral",
            body_size=12,
        )
        add_card(
            slide,
            8.77,
            4.13,
            3.6,
            1.62,
            "Δ erreur (%)",
            "(cas + pluie − cas seuls) / cas seuls. Négatif = erreur plus faible.",
            accent="gold",
            body_size=11,
        )
        add_text(
            slide,
            "Les résultats dépendent de petits jeux de test; ils ne constituent pas une validation externe.",
            0.95,
            6.25,
            11.3,
            0.35,
            size=12,
            font_color="muted",
            align=PP_ALIGN.CENTER,
        )

        # 8. Malaria results
        slide = add_standard_slide(presentation, "07 • Résultats — paludisme", "La pluie n’améliore pas uniformément la MAE", 8)
        malaria_rows = [
            row for row in comparisons if row["pathogen"] == "MALARIA"
        ]
        malaria_table = [
            [
                COUNTRY_LABELS[str(row["country_iso3"])],
                format_metric(float(row["case_only_mae"])),
                format_metric(float(row["climate_mae"])),
                f"{float(row['mae_change_pct']):+.1f}%".replace(".", ","),
                f"{float(row['rmse_change_pct']):+.1f}%".replace(".", ","),
            ]
            for row in malaria_rows
        ]
        add_ppt_table(
            slide,
            ["Pays", "MAE cas seuls", "MAE cas + pluie", "Δ MAE", "Δ RMSE"],
            malaria_table,
            0.72,
            1.78,
            7.45,
            2.3,
            font_size=11,
            column_widths=[1.55, 1.55, 1.72, 1.25, 1.25],
        )
        add_box(slide, 8.45, 1.78, 4.18, 2.3, "white", line="line")
        add_text(
            slide,
            "Variation de MAE (%)",
            8.67,
            1.96,
            3.7,
            0.28,
            size=13,
            font_color="navy",
            bold=True,
        )
        zero_x = 10.75
        add_box(slide, zero_x, 2.38, 0.018, 1.36, "line", rounded=False)
        for index, row in enumerate(malaria_rows):
            y = 2.55 + index * 0.52
            delta = float(row["mae_change_pct"])
            bar_width = abs(delta) * 0.22
            bar_left = zero_x - bar_width if delta < 0 else zero_x
            add_text(
                slide,
                COUNTRY_LABELS[str(row["country_iso3"])],
                8.66,
                y - 0.02,
                1.45,
                0.25,
                size=9,
                font_color="muted",
            )
            add_box(
                slide,
                bar_left,
                y + 0.015,
                max(bar_width, 0.035),
                0.16,
                "green" if delta < 0 else "red",
                rounded=False,
            )
            value_x = bar_left + bar_width + 0.06 if delta >= 0 else bar_left - 0.62
            add_text(
                slide,
                f"{delta:+.1f}%".replace(".", ","),
                value_x,
                y - 0.045,
                0.58,
                0.25,
                size=9,
                font_color="ink",
                bold=True,
            )
        add_text(
            slide,
            "← MAE plus faible     0     MAE plus élevée →",
            8.68,
            3.78,
            3.75,
            0.2,
            size=8,
            font_color="muted",
            align=PP_ALIGN.CENTER,
        )
        add_box(slide, 0.78, 4.48, 11.7, 1.28, "white", line="line")
        add_text(
            slide,
            "Cibles 2020–2024 • 5 années de test par pays",
            1.05,
            4.72,
            5.6,
            0.3,
            size=16,
            font_color="navy",
            bold=True,
        )
        add_text(
            slide,
            "MAE : Cameroun +2,7 % • Kenya −0,3 % • Sénégal +0,6 %. "
            "La légère baisse au Kenya ne se retrouve pas dans les deux autres pays.",
            1.05,
            5.12,
            10.9,
            0.38,
            size=12,
            font_color="muted",
        )
        add_text(
            slide,
            "Les MAE restent dans l’unité des estimations OMS; les comparer entre pays demande prudence.",
            0.85,
            6.35,
            11.4,
            0.3,
            size=10,
            font_color="muted",
        )

        # 9. Cholera result
        slide = add_standard_slide(presentation, "08 • Résultats — choléra", "Résultat encourageant, mais très peu d’années testées", 9)
        cholera = next(row for row in comparisons if row["pathogen"] == "CHOLERA")
        add_box(slide, 0.85, 1.75, 4.2, 3.85, "navy")
        add_text(slide, "CAMEROUN", 1.18, 2.08, 3.5, 0.34, size=14, font_color="teal_light", bold=True)
        add_text(slide, "−16,9 %", 1.18, 2.65, 3.5, 0.78, size=34, font_color="white", bold=True)
        add_text(slide, "variation de la MAE", 1.18, 3.48, 3.5, 0.35, size=15, font_color="white")
        add_text(slide, "3 cibles de test • 2013–2015", 1.18, 4.35, 3.4, 0.3, size=12, font_color="teal_light")
        add_text(slide, "MAE et RMSE diminuent toutes deux de 16,9 %.", 1.18, 4.83, 3.5, 0.46, size=11, font_color="white")
        add_card(
            slide,
            5.55,
            1.78,
            6.55,
            1.35,
            "MAE",
            f"{format_metric(float(cholera['case_only_mae']))} → "
            f"{format_metric(float(cholera['climate_mae']))} cas",
            accent="teal",
            body_size=15,
        )
        add_card(
            slide,
            5.55,
            3.38,
            6.55,
            1.35,
            "RMSE",
            f"{format_metric(float(cholera['case_only_rmse']))} → "
            f"{format_metric(float(cholera['climate_rmse']))} cas",
            accent="coral",
            body_size=15,
        )
        add_box(slide, 5.55, 5.02, 6.55, 0.92, "soft_red")
        add_text(
            slide,
            "Interprétation limitée : seulement trois années de test au Cameroun; "
            "Kenya et Sénégal ne sont pas admissibles au même rétro-test annuel.",
            5.8,
            5.2,
            6.05,
            0.52,
            size=11,
            font_color="navy",
        )
        add_text(
            slide,
            "Il s’agit de cas rapportés, sensibles à la détection et à la qualité de la surveillance.",
            0.9,
            6.38,
            11.4,
            0.25,
            size=10,
            font_color="muted",
        )

        # 10. Interpretation
        slide = add_standard_slide(presentation, "09 • Discussion", "Ce que les résultats permettent — et ne permettent pas — de dire", 10)
        add_chart(slide, figures["mae"], 0.55, 1.55, 6.3)
        add_card(
            slide,
            7.05,
            1.65,
            5.45,
            1.35,
            "Signal hétérogène",
            "Baisse de MAE faible pour le paludisme au Kenya; hausse au Cameroun et au Sénégal.",
            accent="teal",
            body_size=11,
        )
        add_card(
            slide,
            7.05,
            3.22,
            5.45,
            1.35,
            "Petit échantillon de test",
            "5 années par pays pour le paludisme, 3 pour le choléra au Cameroun.",
            accent="coral",
            body_size=11,
        )
        add_card(
            slide,
            7.05,
            4.79,
            5.45,
            1.35,
            "Pas de causalité",
            "Pluie seule; pas de température, interventions, accès aux soins ni correction des biais de notification.",
            accent="gold",
            body_size=11,
        )
        add_text(
            slide,
            "Conclusion scientifique : pas de bénéfice prédictif robuste démontré par ces rétro-tests exploratoires.",
            0.75,
            6.48,
            11.8,
            0.26,
            size=12,
            font_color="navy",
            bold=True,
            align=PP_ALIGN.CENTER,
        )

        # 11. Prototype and next steps
        slide = add_standard_slide(presentation, "10 • Prototype", "Une plateforme de recherche, pas encore un système d’alerte", 11)
        add_card(
            slide,
            0.75,
            1.68,
            3.72,
            2.0,
            "Dashboard Streamlit",
            "Choix maladie/pays, séries annuelles, rétro-test et projection exploratoire.",
            accent="teal",
            body_size=12,
        )
        add_card(
            slide,
            4.8,
            1.68,
            3.72,
            2.0,
            "API FastAPI",
            "Santé, listes de pathogènes, séries nationales et résultats de prévision.",
            accent="coral",
            body_size=12,
        )
        add_card(
            slide,
            8.85,
            1.68,
            3.72,
            2.0,
            "Données traçables",
            "CSV pays–année, définition des cas et provenance des précipitations.",
            accent="gold",
            body_size=12,
        )
        add_text(slide, "Priorités avant toute utilisation sanitaire", 0.9, 4.12, 11.3, 0.38, size=18, font_color="navy", bold=True)
        priorities = [
            ("01", "Ajouter température annuelle et élargir les pays."),
            ("02", "Contrôler complétude, sous-déclaration et facteurs de confusion."),
            ("03", "Valider en rolling-origin et avec des données indépendantes."),
            ("04", "N’intégrer dengue et Ebola qu’avec des séries vérifiables."),
        ]
        for index, (number, label) in enumerate(priorities):
            y = 4.72 + index * 0.43
            add_pill(slide, number, 0.95, y, 0.62)
            add_text(slide, label, 1.82, y + 0.04, 10.2, 0.25, size=12, font_color="ink")

        # 12. Conclusion and references
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = color("navy")
        add_text(slide, "À RETENIR", 0.85, 0.62, 5.8, 0.35, size=12, font_color="teal_light", bold=True)
        add_text(
            slide,
            "Une première base est construite.\n"
            "Le signal climatique reste incertain.\n"
            "La validation doit continuer.",
            0.85,
            1.22,
            8.2,
            2.5,
            size=28,
            font_color="white",
            bold=True,
        )
        add_box(slide, 0.88, 4.18, 11.55, 0.018, "teal", rounded=False)
        add_text(slide, "Références principales", 0.9, 4.45, 4.0, 0.32, size=15, font_color="teal_light", bold=True)
        add_text(
            slide,
            "WHO Global Health Observatory OData — données sanitaires annuelles\n"
            "CHIRPS v3 — Climate Hazards Center, précipitations 0,05°\n"
            "Funk et al. (2026), Scientific Data, 13, 718 — CHIRPS v3\n"
            "WHO (2025), World malaria report 2025\n"
            "IPCC (2022), AR6 WGII, Chapter 9: Africa",
            0.9,
            4.95,
            8.8,
            1.35,
            size=10,
            font_color="white",
        )
        add_text(
            slide,
            "Merci\nQuestions ?",
            10.0,
            1.7,
            2.5,
            1.4,
            size=24,
            font_color="teal_light",
            bold=True,
            align=PP_ALIGN.CENTER,
            valign=MSO_ANCHOR.MIDDLE,
        )
        add_text(slide, "12", 12.25, 7.1, 0.45, 0.2, size=9, font_color="teal_light", align=PP_ALIGN.RIGHT)

        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        presentation.save(OUTPUT)
    print(f"PowerPoint généré : {OUTPUT} ({len(presentation.slides)} diapositives)")


if __name__ == "__main__":
    build_deck()

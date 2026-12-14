from __future__ import annotations

import hashlib
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from climepi.annual import (
    forecast_annual_cases,
    forecast_eligible_countries,
    validate_annual_panel,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PANEL = ROOT / "data" / "processed" / "national_annual_cases.csv"
PATHOGEN_LABELS = {
    "MALARIA": "Paludisme (cas estimés)",
    "CHOLERA": "Choléra (cas rapportés)",
}

st.set_page_config(page_title="CLIM-EPI-AFRICA", layout="wide")
st.title("CLIM-EPI-AFRICA | Surveillance nationale annuelle")
st.caption(
    "Prototype de recherche — les projections de cas ne sont pas des alertes "
    "sanitaires et ne mesurent pas, à elles seules, un effet causal du climat."
)
st.warning(
    "Cette version utilise des observations OMS annuelles au niveau national. "
    "La projection de l’année suivante repose sur l’historique des cas; lorsqu’un "
    "panel de pluie annuelle est disponible, un rétro-test historique comparatif "
    "est aussi présenté. Il ne prouve pas une causalité climatique."
)

uploaded = st.file_uploader("Importer des données annuelles agrégées (CSV)", type=["csv"])
if uploaded is not None:
    panel_source = pd.read_csv(uploaded)
elif DEFAULT_PANEL.exists():
    panel_source = pd.read_csv(DEFAULT_PANEL)
    st.info(f"Dataset local chargé : {DEFAULT_PANEL.relative_to(ROOT)}")
else:
    st.info(
        "Le dataset national annuel n’est pas encore créé. Dans le terminal, "
        "exécutez `python scripts/build_national_annual_dataset.py`."
    )
    st.stop()

try:
    panel = validate_annual_panel(panel_source)
except (ValueError, KeyError) as error:
    st.error(f"Dataset invalide : {error}")
    st.stop()

available_pathogens = sorted(
    set(panel["pathogen"]).intersection(PATHOGEN_LABELS)
)
if not available_pathogens:
    st.error("Aucune série paludisme ou choléra n’est présente dans ce fichier.")
    st.stop()

pathogen = st.sidebar.selectbox(
    "Maladie", available_pathogens, format_func=lambda value: PATHOGEN_LABELS[value]
)
pathogen_panel = panel.loc[panel["pathogen"] == pathogen]
eligible_countries = forecast_eligible_countries(panel, pathogen)
all_countries = sorted(pathogen_panel["country_iso3"].unique())
countries = eligible_countries + [
    country for country in all_countries if country not in eligible_countries
]
country_iso3 = st.sidebar.selectbox(
    "Pays (ISO3)",
    countries,
    format_func=lambda country: (
        f"{country} — projection disponible"
        if country in eligible_countries
        else f"{country} — historique trop court"
    ),
)
forecast_available = country_iso3 in eligible_countries
selected = pathogen_panel.loc[pathogen_panel["country_iso3"] == country_iso3]
case_definition = selected["case_definition"].dropna().unique() if "case_definition" in selected else []

summary = st.columns(4)
summary[0].metric("Pays", len(countries))
summary[1].metric("Années disponibles", selected["year"].nunique())
summary[2].metric("Première année", int(selected["year"].min()))
summary[3].metric("Dernière année", int(selected["year"].max()))
if len(case_definition):
    st.caption(f"Définition OMS : {case_definition[0]}. Voir les métadonnées et limites.")

chart = px.line(
    selected,
    x="year",
    y="cases",
    markers=True,
    labels={"year": "Année", "cases": "Nombre annuel de cas"},
    title=f"{PATHOGEN_LABELS[pathogen]} — {country_iso3}",
)
st.plotly_chart(chart, width="stretch")
st.dataframe(
    selected.sort_values("year", ascending=False),
    width="stretch",
    hide_index=True,
)

panel_fingerprint = hashlib.sha256(
    pd.util.hash_pandas_object(panel, index=True).values.tobytes()
).hexdigest()
run_key = (pathogen, country_iso3, panel_fingerprint)

st.subheader("Projection expérimentale à un an")
st.caption(
    "La projection utilise les cas seuls. La pluie est utilisée uniquement pour "
    "un rétro-test historique comparatif lorsqu’elle est disponible."
)
if not forecast_available:
    st.info(
        "Cette série reste consultable, mais elle ne contient pas assez d’années "
        "consécutives pour entraîner et rétro-tester la projection annuelle."
    )
if st.button(
    "Évaluer et projeter l’année suivante",
    type="primary",
    disabled=not forecast_available,
):
    try:
        st.session_state["annual_run"] = forecast_annual_cases(
            panel, pathogen, country_iso3
        )
        st.session_state["annual_run_key"] = run_key
    except ValueError as error:
        st.session_state.pop("annual_run", None)
        st.session_state.pop("annual_run_key", None)
        st.error(f"Projection impossible : {error}")

run = (
    st.session_state.get("annual_run")
    if st.session_state.get("annual_run_key") == run_key
    else None
)
if run is not None:
    if run.forecast_year <= date.today().year:
        timing = (
            "est déjà passée"
            if run.forecast_year < date.today().year
            else "est l’année en cours"
        )
        st.warning(
            f"La dernière observation disponible date de {run.latest_observed_year}; "
            f"l’année affichée ({run.forecast_year}) {timing} et ne constitue "
            "pas une prévision future."
        )
    projection, *metrics = st.columns(5)
    projection.metric(
        f"Cas estimés en {run.forecast_year}",
        f"{run.forecast.iloc[0]['predicted_cases']:,.0f}",
    )
    for column, label, key in zip(
        metrics,
        ["MAE modèle", "RMSE modèle", "MAE naïf", "RMSE naïf"],
        [
            "mae",
            "rmse",
            "naive_previous_year_mae",
            "naive_previous_year_rmse",
        ],
    ):
        column.metric(label, f"{run.metrics[key]:,.1f}")
    st.caption(
        "Projection de référence issue des cas historiques, pas une prévision "
        "climatique ni une alerte sanitaire."
    )
    comparison = run.backtest.melt(
        id_vars=["target_year"],
        value_vars=["future_cases", "predicted_cases", "naive_previous_year"],
        var_name="series",
        value_name="cases",
    )
    st.plotly_chart(
        px.line(
            comparison,
            x="target_year",
            y="cases",
            color="series",
            markers=True,
            labels={"target_year": "Année cible", "cases": "Cas"},
            title="Rétro-test annuel : modèle et référence naïve",
        ),
        width="stretch",
    )
    st.subheader("Importance des retards de cas")
    st.caption("Importance prédictive interne; aucune contribution climatique n’est estimée.")
    st.dataframe(run.feature_importance, width="stretch", hide_index=True)

    if run.climate_backtest is not None and run.climate_metrics is not None:
        st.subheader("Rétro-test historique : apport des précipitations")
        st.caption(
            "La précipitation nationale de l’année précédente est comparée au "
            "modèle de cas seuls sur les mêmes années cibles. Résultat exploratoire, "
            "non causal; pluie seule ne représente pas tout le climat."
        )
        climate_metrics = st.columns(4)
        for column, label, key in zip(
            climate_metrics,
            ["MAE cas seuls", "RMSE cas seuls", "MAE cas + pluie", "RMSE cas + pluie"],
            [
                "case_only_mae",
                "case_only_rmse",
                "climate_model_mae",
                "climate_model_rmse",
            ],
        ):
            column.metric(label, f"{run.climate_metrics[key]:,.1f}")
        climate_chart = run.climate_backtest.melt(
            id_vars=["target_year"],
            value_vars=[
                "future_cases",
                "case_only_prediction",
                "climate_model_prediction",
            ],
            var_name="series",
            value_name="cases",
        )
        st.plotly_chart(
            px.line(
                climate_chart,
                x="target_year",
                y="cases",
                color="series",
                markers=True,
                labels={"target_year": "Année cible", "cases": "Cas"},
                title="Comparaison sur les années avec cas et précipitations",
            ),
            width="stretch",
        )
        st.subheader("Importance du modèle avec précipitations")
        st.dataframe(
            run.climate_feature_importance,
            width="stretch",
            hide_index=True,
        )
    else:
        st.info(
            "Aucune série de précipitations nationale historique assez complète "
            "n’est jointe pour comparer un modèle climat-cas."
        )

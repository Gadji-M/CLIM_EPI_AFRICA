CREATE TABLE IF NOT EXISTS dim_countries (
    country_iso3 CHAR(3) PRIMARY KEY,
    country_name TEXT NOT NULL,
    boundary_source TEXT,
    boundary_version TEXT
);

CREATE TABLE IF NOT EXISTS fact_climate_annual (
    country_iso3 CHAR(3) NOT NULL REFERENCES dim_countries(country_iso3),
    year SMALLINT NOT NULL,
    temp_mean_c DOUBLE PRECISION,
    precip_total_mm DOUBLE PRECISION,
    climate_source TEXT NOT NULL,
    spatial_method TEXT NOT NULL,
    PRIMARY KEY (country_iso3, year)
);

CREATE TABLE IF NOT EXISTS fact_epidemiology_annual (
    country_iso3 CHAR(3) NOT NULL REFERENCES dim_countries(country_iso3),
    pathogen TEXT NOT NULL CHECK (pathogen IN ('MALARIA', 'CHOLERA')),
    year SMALLINT NOT NULL,
    cases DOUBLE PRECISION CHECK (cases IS NULL OR cases >= 0),
    case_definition TEXT NOT NULL,
    source_name TEXT NOT NULL,
    PRIMARY KEY (country_iso3, pathogen, year)
);

CREATE TABLE IF NOT EXISTS fact_model_forecasts_annual (
    forecast_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    model_run_id TEXT NOT NULL,
    country_iso3 CHAR(3) NOT NULL REFERENCES dim_countries(country_iso3),
    pathogen TEXT NOT NULL CHECK (pathogen IN ('MALARIA', 'CHOLERA')),
    forecast_generated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    forecast_year SMALLINT NOT NULL,
    horizon_years SMALLINT NOT NULL CHECK (horizon_years = 1),
    predicted_cases DOUBLE PRECISION NOT NULL CHECK (predicted_cases >= 0),
    model_basis TEXT NOT NULL,
    metrics JSONB NOT NULL DEFAULT '{}'::jsonb
);

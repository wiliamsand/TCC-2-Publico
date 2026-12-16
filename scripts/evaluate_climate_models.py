"""Avalia modelos climáticos tabulares com validação temporal aninhada."""

from __future__ import annotations

import argparse
import json
import math
import os
import tempfile
from pathlib import Path

os.environ.setdefault(
    "MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "tcc-passo-a-passo-matplotlib")
)

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import GridSearchCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.svm import SVR

from evaluate_baselines import (
    EXPECTED_MUNICIPALITIES,
    EXPECTED_YEARS,
    FIRST_TEST_YEAR,
    PROCESSED_DIR,
    REPORT_DIR as DEFAULT_REPORT_DIR,
    SCENARIO_NAMES,
    TARGET,
    load_datasets,
    r2_score,
    root_mean_squared_error,
)


RANDOM_STATE = 42
INNER_VALIDATION_YEARS = 4
DEFAULT_FIGURE_DIR = DEFAULT_REPORT_DIR / "figures"
BASELINE_METRICS_PATH = DEFAULT_REPORT_DIR / "baseline_metrics.csv"

SCENARIO_FILES = {
    "ate_janeiro": "dataset_ate_janeiro.csv",
    "ate_fevereiro": "dataset_ate_fevereiro.csv",
    "safra_completa": "dataset_safra_completa.csv",
}
EVALUATION_SOURCES = {
    "inicial": {
        "dataset_dir": PROCESSED_DIR,
        "report_dir": DEFAULT_REPORT_DIR,
        "title_suffix": "configuração inicial",
        "description": (
            "a configuração inicial do estudo: coordenadas manuais da primeira "
            "coleta, janelas iniciadas em maio e atributos climáticos mensais básicos"
        ),
    },
    "pontos_manuais": {
        "dataset_dir": PROCESSED_DIR / "comparacao_espacial" / "pontos_manuais",
        "report_dir": DEFAULT_REPORT_DIR / "comparacao_espacial" / "pontos_manuais",
        "title_suffix": "nova coleta dos pontos manuais",
        "description": (
            "a nova coleta controlada dos pontos manuais, janelas iniciadas em maio "
            "e atributos climáticos mensais básicos"
        ),
    },
    "centroides": {
        "dataset_dir": PROCESSED_DIR / "comparacao_espacial" / "centroides",
        "report_dir": DEFAULT_REPORT_DIR / "comparacao_espacial" / "centroides",
        "title_suffix": "centroides municipais",
        "description": (
            "os centroides calculados com a malha municipal de 2025, janelas "
            "iniciadas em maio e atributos climáticos mensais básicos"
        ),
    },
    "centroides_outubro": {
        "dataset_dir": (
            PROCESSED_DIR / "comparacao_janelas" / "centroides" / "outubro"
        ),
        "report_dir": (
            DEFAULT_REPORT_DIR / "comparacao_janelas" / "centroides" / "outubro"
        ),
        "title_suffix": "centroides e janela iniciada em outubro",
        "description": (
            "os centroides calculados com a malha municipal de 2025, janelas "
            "iniciadas em outubro e atributos climáticos mensais básicos"
        ),
    },
}

ECOPHYSIOLOGICAL_GROUP_NAMES = {
    "precipitacao": "precipitação",
    "deficiencia_hidrica": "deficiência hídrica",
    "excesso_hidrico": "excesso hídrico",
    "temperatura": "temperatura",
    "radiacao_solar": "radiação solar",
    "coeficiente_fototermico": "coeficiente fototérmico",
    "todos": "todos os grupos ecofisiológicos",
}
for group, display_name in ECOPHYSIOLOGICAL_GROUP_NAMES.items():
    EVALUATION_SOURCES[f"ecofisiologia_{group}"] = {
        "dataset_dir": (
            PROCESSED_DIR / "ecofisiologia" / "centroides" / "outubro" / group
        ),
        "report_dir": DEFAULT_REPORT_DIR / "ecofisiologia" / group,
        "title_suffix": f"atributos de {display_name}",
        "description": (
            "os centroides municipais, a janela iniciada em outubro, os atributos "
            f"mensais básicos e o grupo de {display_name}"
        ),
    }

CONFIGURATIONS = {
    "somente_clima": {
        "include_climate": True,
        "include_year": False,
        "include_municipality": False,
    },
    "somente_ano_municipio": {
        "include_climate": False,
        "include_year": True,
        "include_municipality": True,
    },
    "clima_ano_municipio": {
        "include_climate": True,
        "include_year": True,
        "include_municipality": True,
    },
}
CONFIGURATION_NAMES = {
    "somente_clima": "Somente clima",
    "somente_ano_municipio": "Ano e município",
    "clima_ano_municipio": "Clima, ano e município",
}
MODEL_NAMES = {
    "ridge": "Ridge",
    "svr_rbf": "SVR-RBF",
    "random_forest": "Random Forest",
    "gradient_boosting": "Gradient Boosting",
}
MODEL_ORDER = tuple(MODEL_NAMES)
CONFIGURATION_ORDER = tuple(CONFIGURATIONS)


class ModelingValidationError(ValueError):
    """Indica inconsistência nas entradas ou saídas da modelagem."""


def model_definitions() -> dict[str, dict[str, object]]:
    """Define estimadores e grades compactas registradas antes da avaliação."""
    return {
        "ridge": {
            "estimator": Ridge(),
            "parameters": {
                "model__alpha": [0.1, 1.0, 10.0, 100.0, 1000.0],
            },
        },
        "svr_rbf": {
            "estimator": SVR(kernel="rbf", gamma="scale"),
            "parameters": {
                "model__C": [100.0, 1000.0, 10000.0],
                "model__epsilon": [50.0, 200.0],
            },
        },
        "random_forest": {
            "estimator": RandomForestRegressor(
                n_estimators=200,
                max_features="sqrt",
                random_state=RANDOM_STATE,
                n_jobs=1,
            ),
            "parameters": {
                "model__max_depth": [None, 5, 10],
                "model__min_samples_leaf": [2, 5],
            },
        },
        "gradient_boosting": {
            "estimator": GradientBoostingRegressor(
                max_depth=2,
                min_samples_leaf=5,
                random_state=RANDOM_STATE,
            ),
            "parameters": {
                "model__n_estimators": [100, 200, 300],
                "model__learning_rate": [0.03, 0.1],
            },
        },
    }


def load_frames(dataset_dir: Path = PROCESSED_DIR) -> dict[str, pd.DataFrame]:
    scenario_paths = {
        scenario: dataset_dir / filename
        for scenario, filename in SCENARIO_FILES.items()
    }
    raw_datasets = load_datasets(scenario_paths)
    frames: dict[str, pd.DataFrame] = {}

    for scenario, rows in raw_datasets.items():
        frame = pd.DataFrame(rows)
        frame["ano"] = pd.to_numeric(frame["ano"], errors="raise").astype(int)
        frame[TARGET] = pd.to_numeric(frame[TARGET], errors="raise")
        climate_columns = climate_features(frame)
        frame[climate_columns] = frame[climate_columns].apply(
            pd.to_numeric, errors="raise"
        )
        numeric = frame[["ano", TARGET, *climate_columns]].to_numpy(dtype=float)
        if not np.isfinite(numeric).all():
            raise ModelingValidationError(f"Valor não finito no cenário {scenario}.")
        frame = frame.sort_values(["ano", "municipio"]).reset_index(drop=True)
        observations_per_year = frame.groupby("ano").size()
        if not (observations_per_year == EXPECTED_MUNICIPALITIES).all():
            raise ModelingValidationError(
                f"Quantidade de municípios por ano incorreta em {scenario}."
            )
        frames[scenario] = frame

    return frames


def climate_features(frame: pd.DataFrame) -> list[str]:
    excluded = {"ano", "municipio", TARGET}
    return [column for column in frame.columns if column not in excluded]


def make_pipeline(
    frame: pd.DataFrame,
    configuration: dict[str, bool],
    estimator: object,
) -> Pipeline:
    numeric_columns: list[str] = []
    if configuration["include_year"]:
        numeric_columns.append("ano")
    if configuration["include_climate"]:
        numeric_columns.extend(climate_features(frame))

    transformers: list[tuple[str, object, list[str]]] = []
    if numeric_columns:
        transformers.append(("numeric", StandardScaler(), numeric_columns))
    if configuration["include_municipality"]:
        transformers.append(
            (
                "municipality",
                OneHotEncoder(
                    drop="first",
                    handle_unknown="ignore",
                    sparse_output=False,
                ),
                ["municipio"],
            )
        )
    if not transformers:
        raise ModelingValidationError("Configuração sem atributos de entrada.")

    preprocessing = ColumnTransformer(
        transformers=transformers,
        remainder="drop",
        verbose_feature_names_out=False,
    )
    return Pipeline(
        [
            ("preprocessing", preprocessing),
            ("model", estimator),
        ]
    )


def make_inner_splits(
    training: pd.DataFrame,
) -> tuple[list[tuple[np.ndarray, np.ndarray]], list[int]]:
    years = sorted(training["ano"].unique().tolist())
    if len(years) <= INNER_VALIDATION_YEARS:
        raise ModelingValidationError("Anos insuficientes para a validação interna.")
    validation_years = years[-INNER_VALIDATION_YEARS:]
    year_values = training["ano"].to_numpy()
    splits: list[tuple[np.ndarray, np.ndarray]] = []

    for validation_year in validation_years:
        train_indices = np.flatnonzero(year_values < validation_year)
        validation_indices = np.flatnonzero(year_values == validation_year)
        if len(train_indices) == 0 or len(validation_indices) != EXPECTED_MUNICIPALITIES:
            raise ModelingValidationError(
                f"Fold interno inválido para o ano {validation_year}."
            )
        if year_values[train_indices].max() >= validation_year:
            raise ModelingValidationError("Ordem temporal violada na validação interna.")
        splits.append((train_indices, validation_indices))

    return splits, validation_years


def evaluate_models(
    frames: dict[str, pd.DataFrame],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    prediction_records: list[dict[str, int | float | str]] = []
    tuning_records: list[dict[str, int | float | str]] = []
    definitions = model_definitions()

    for scenario, frame in frames.items():
        for fold, test_year in enumerate(
            range(FIRST_TEST_YEAR, EXPECTED_YEARS[-1] + 1), start=1
        ):
            training = frame.loc[frame["ano"] < test_year].copy()
            testing = frame.loc[frame["ano"] == test_year].copy()
            if len(testing) != EXPECTED_MUNICIPALITIES:
                raise ModelingValidationError(
                    f"Teste externo inválido em {scenario}, {test_year}."
                )
            inner_splits, validation_years = make_inner_splits(training)

            for configuration_name, configuration in CONFIGURATIONS.items():
                for model_name, definition in definitions.items():
                    pipeline = make_pipeline(
                        frame,
                        configuration,
                        definition["estimator"],
                    )
                    search = GridSearchCV(
                        estimator=pipeline,
                        param_grid=definition["parameters"],
                        scoring="neg_mean_squared_error",
                        cv=inner_splits,
                        refit=True,
                        n_jobs=-1,
                        error_score="raise",
                    )
                    search.fit(training, training[TARGET])
                    predicted = search.predict(testing)

                    internal_rmse = math.sqrt(-float(search.best_score_))
                    tuning_records.append(
                        {
                            "cenario": scenario,
                            "configuracao": configuration_name,
                            "modelo": model_name,
                            "fold": fold,
                            "ano_teste": test_year,
                            "anos_validacao_interna": ",".join(
                                str(year) for year in validation_years
                            ),
                            "n_candidatos": len(search.cv_results_["params"]),
                            "rmse_validacao_interna_kg_ha": internal_rmse,
                            "melhores_parametros": json.dumps(
                                search.best_params_,
                                ensure_ascii=False,
                                sort_keys=True,
                            ),
                        }
                    )

                    for row, estimate in zip(
                        testing.itertuples(index=False), predicted, strict=True
                    ):
                        observed = float(getattr(row, TARGET))
                        prediction_records.append(
                            {
                                "cenario": scenario,
                                "configuracao": configuration_name,
                                "modelo": model_name,
                                "fold": fold,
                                "treino_inicio": int(training["ano"].min()),
                                "treino_fim": int(training["ano"].max()),
                                "ano": test_year,
                                "municipio": row.municipio,
                                "observado": observed,
                                "predito": float(estimate),
                                "erro": observed - float(estimate),
                            }
                        )

            print(f"Concluído: {scenario}, teste {test_year}", flush=True)

    return pd.DataFrame(prediction_records), pd.DataFrame(tuning_records)


def summarize_metrics(predictions: pd.DataFrame, by_year: bool) -> pd.DataFrame:
    grouping = ["cenario", "configuracao", "modelo"]
    if by_year:
        grouping.append("ano")

    records: list[dict[str, int | float | str]] = []
    for keys, group in predictions.groupby(grouping, sort=True):
        key_values = keys if isinstance(keys, tuple) else (keys,)
        record = dict(zip(grouping, key_values, strict=True))
        observed = group["observado"].astype(float).tolist()
        predicted = group["predito"].astype(float).tolist()
        record.update(
            {
                "n_previsoes": len(group),
                "rmse_kg_ha": root_mean_squared_error(observed, predicted),
                "r2": r2_score(observed, predicted),
            }
        )
        records.append(record)

    return pd.DataFrame(records).sort_values(grouping).reset_index(drop=True)


def load_best_baseline() -> pd.DataFrame:
    if not BASELINE_METRICS_PATH.exists():
        raise ModelingValidationError(
            f"Métricas de baseline não encontradas: {BASELINE_METRICS_PATH}"
        )
    baselines = pd.read_csv(BASELINE_METRICS_PATH)
    required = {"cenario", "modelo", "n_previsoes", "rmse_kg_ha", "r2"}
    if not required.issubset(baselines.columns):
        raise ModelingValidationError("Arquivo de baselines com colunas inesperadas.")
    reference = baselines.loc[baselines["modelo"] == "media_municipal"].copy()
    if len(reference) != len(SCENARIO_NAMES) or not (
        reference["n_previsoes"] == 168
    ).all():
        raise ModelingValidationError("Baseline municipal incompleto.")
    return reference[["cenario", "rmse_kg_ha", "r2"]].rename(
        columns={
            "rmse_kg_ha": "rmse_baseline_municipal_kg_ha",
            "r2": "r2_baseline_municipal",
        }
    )


def add_baseline_comparison(metrics: pd.DataFrame) -> pd.DataFrame:
    result = metrics.merge(load_best_baseline(), on="cenario", validate="many_to_one")
    result["delta_rmse_vs_baseline_kg_ha"] = (
        result["rmse_kg_ha"] - result["rmse_baseline_municipal_kg_ha"]
    )
    result["delta_r2_vs_baseline"] = (
        result["r2"] - result["r2_baseline_municipal"]
    )
    return result


def climate_contribution(metrics: pd.DataFrame) -> pd.DataFrame:
    records: list[dict[str, float | str]] = []
    for (scenario, model), group in metrics.groupby(["cenario", "modelo"]):
        indexed = group.set_index("configuracao")
        context = indexed.loc["somente_ano_municipio"]
        combined = indexed.loc["clima_ano_municipio"]
        records.append(
            {
                "cenario": scenario,
                "modelo": model,
                "rmse_ano_municipio_kg_ha": float(context["rmse_kg_ha"]),
                "rmse_clima_ano_municipio_kg_ha": float(combined["rmse_kg_ha"]),
                "delta_rmse_clima_kg_ha": float(combined["rmse_kg_ha"])
                - float(context["rmse_kg_ha"]),
                "r2_ano_municipio": float(context["r2"]),
                "r2_clima_ano_municipio": float(combined["r2"]),
                "delta_r2_clima": float(combined["r2"]) - float(context["r2"]),
            }
        )
    return pd.DataFrame(records).sort_values(["cenario", "modelo"]).reset_index(
        drop=True
    )


def validate_outputs(
    predictions: pd.DataFrame,
    tuning: pd.DataFrame,
    metrics: pd.DataFrame,
    annual_metrics: pd.DataFrame,
) -> None:
    expected_combinations = (
        len(SCENARIO_NAMES) * len(CONFIGURATIONS) * len(MODEL_NAMES)
    )
    expected_predictions = expected_combinations * 168
    expected_tuning = expected_combinations * 12
    expected_annual_metrics = expected_combinations * 12

    if len(predictions) != expected_predictions:
        raise ModelingValidationError(
            f"Quantidade inesperada de previsões: {len(predictions)}."
        )
    prediction_key = ["cenario", "configuracao", "modelo", "ano", "municipio"]
    if predictions.duplicated(prediction_key).any():
        raise ModelingValidationError("Há previsões externas duplicadas.")
    if not (predictions["treino_fim"] < predictions["ano"]).all():
        raise ModelingValidationError("Há previsão com treino posterior ao teste.")
    if len(tuning) != expected_tuning or tuning.duplicated(
        ["cenario", "configuracao", "modelo", "ano_teste"]
    ).any():
        raise ModelingValidationError("Registros de ajuste interno inconsistentes.")
    if len(metrics) != expected_combinations or not (
        metrics["n_previsoes"] == 168
    ).all():
        raise ModelingValidationError("Métricas agregadas inconsistentes.")
    if len(annual_metrics) != expected_annual_metrics or not (
        annual_metrics["n_previsoes"] == EXPECTED_MUNICIPALITIES
    ).all():
        raise ModelingValidationError("Métricas anuais inconsistentes.")


def configure_plots() -> None:
    plt.rcParams.update(
        {
            "figure.dpi": 120,
            "savefig.dpi": 180,
            "axes.grid": True,
            "grid.alpha": 0.3,
            "axes.titleweight": "bold",
            "font.family": "DejaVu Sans",
        }
    )


def generate_figures(
    predictions: pd.DataFrame,
    metrics: pd.DataFrame,
    contribution: pd.DataFrame,
    figure_dir: Path = DEFAULT_FIGURE_DIR,
) -> None:
    figure_dir.mkdir(parents=True, exist_ok=True)
    configure_plots()
    scenario_order = list(SCENARIO_NAMES)
    x = np.arange(len(MODEL_ORDER))
    width = 0.24
    colors = ["#4c78a8", "#f58518", "#54a24b"]

    figure, axes = plt.subplots(1, 3, figsize=(18, 6), sharey=True)
    for axis, scenario in zip(axes, scenario_order, strict=True):
        subset = metrics.loc[metrics["cenario"] == scenario]
        for index, configuration in enumerate(CONFIGURATION_ORDER):
            values = (
                subset.loc[subset["configuracao"] == configuration]
                .set_index("modelo")
                .loc[list(MODEL_ORDER), "rmse_kg_ha"]
            )
            axis.bar(
                x + (index - 1) * width,
                values,
                width,
                label=CONFIGURATION_NAMES[configuration],
                color=colors[index],
            )
        baseline = float(subset["rmse_baseline_municipal_kg_ha"].iloc[0])
        axis.axhline(
            baseline,
            color="#333333",
            linestyle="--",
            linewidth=1.2,
            label="Média municipal",
        )
        axis.set_title(SCENARIO_NAMES[scenario])
        axis.set_xticks(x, [MODEL_NAMES[model] for model in MODEL_ORDER], rotation=25)
        axis.set_xlabel("Modelo")
    axes[0].set_ylabel("RMSE (kg/ha)")
    handles, labels = axes[0].get_legend_handles_labels()
    figure.suptitle("Modelos e composições de atributos", y=0.98, fontsize=15)
    figure.legend(
        handles,
        labels,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.93),
        ncol=4,
        frameon=True,
    )
    figure.tight_layout(rect=(0, 0, 1, 0.82))
    figure.savefig(
        figure_dir / "comparacao_rmse_modelos_climaticos.png",
        bbox_inches="tight",
    )
    plt.close(figure)

    climate_metrics = metrics.loc[
        metrics["configuracao"].isin(["somente_clima", "clima_ano_municipio"])
    ]
    best_by_scenario = (
        climate_metrics.sort_values("rmse_kg_ha").groupby("cenario").first()
    )
    figure, axes = plt.subplots(1, 3, figsize=(17, 5.5), sharex=True, sharey=True)
    observed_min = float(predictions["observado"].min())
    observed_max = float(predictions["observado"].max())
    margin = (observed_max - observed_min) * 0.05
    limits = (observed_min - margin, observed_max + margin)
    for axis, scenario in zip(axes, scenario_order, strict=True):
        best = best_by_scenario.loc[scenario]
        subset = predictions.loc[
            (predictions["cenario"] == scenario)
            & (predictions["configuracao"] == best["configuracao"])
            & (predictions["modelo"] == best["modelo"])
        ]
        axis.scatter(
            subset["observado"],
            subset["predito"],
            alpha=0.62,
            s=26,
            color="#3a7d44",
        )
        axis.plot(limits, limits, linestyle="--", color="#333333", linewidth=1)
        axis.set(
            title=(
                f"{SCENARIO_NAMES[scenario]}\n"
                f"{MODEL_NAMES[str(best['modelo'])]} — "
                f"{CONFIGURATION_NAMES[str(best['configuracao'])]}"
            ),
            xlabel="Observado (kg/ha)",
            xlim=limits,
            ylim=limits,
        )
    axes[0].set_ylabel("Previsto (kg/ha)")
    figure.suptitle("Observado versus previsto — melhores modelos com clima", fontsize=15)
    figure.tight_layout()
    figure.savefig(
        figure_dir / "observado_vs_previsto_modelos_climaticos.png",
        bbox_inches="tight",
    )
    plt.close(figure)

    figure, axes = plt.subplots(1, 3, figsize=(17, 5.5), sharey=True)
    for axis, scenario in zip(axes, scenario_order, strict=True):
        subset = contribution.loc[contribution["cenario"] == scenario].set_index(
            "modelo"
        )
        values = subset.loc[list(MODEL_ORDER), "delta_rmse_clima_kg_ha"]
        colors_delta = np.where(values < 0, "#3a7d44", "#b44d4d")
        axis.bar(x, values, color=colors_delta)
        axis.axhline(0, color="#333333", linewidth=1)
        axis.set_title(SCENARIO_NAMES[scenario])
        axis.set_xticks(x, [MODEL_NAMES[model] for model in MODEL_ORDER], rotation=25)
        axis.set_xlabel("Modelo")
    axes[0].set_ylabel("ΔRMSE ao adicionar clima (kg/ha)")
    figure.suptitle(
        "Contribuição do clima sobre ano e município (negativo indica melhora)",
        fontsize=15,
    )
    figure.tight_layout()
    figure.savefig(
        figure_dir / "contribuicao_clima_delta_rmse.png",
        bbox_inches="tight",
    )
    plt.close(figure)


def markdown_table(headers: list[str], rows: list[list[str]]) -> list[str]:
    return [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
        *("| " + " | ".join(row) + " |" for row in rows),
    ]


def write_report(
    metrics: pd.DataFrame,
    contribution: pd.DataFrame,
    tuning: pd.DataFrame,
    report_dir: Path = DEFAULT_REPORT_DIR,
    data_description: str = str(EVALUATION_SOURCES["inicial"]["description"]),
    report_title: str = "Avaliação inicial dos modelos climáticos",
) -> None:
    best_overall = metrics.sort_values("rmse_kg_ha").groupby("cenario").first()
    climate_metrics = metrics.loc[
        metrics["configuracao"].isin(["somente_clima", "clima_ano_municipio"])
    ]
    best_climate = (
        climate_metrics.sort_values("rmse_kg_ha").groupby("cenario").first()
    )
    best_overall_rows: list[list[str]] = []
    best_climate_rows: list[list[str]] = []
    for scenario in SCENARIO_NAMES:
        overall_row = best_overall.loc[scenario]
        best_overall_rows.append(
            [
                SCENARIO_NAMES[scenario],
                CONFIGURATION_NAMES[str(overall_row["configuracao"])],
                MODEL_NAMES[str(overall_row["modelo"])],
                f"{float(overall_row['rmse_kg_ha']):.2f}",
                f"{float(overall_row['r2']):.4f}",
            ]
        )
        climate_row = best_climate.loc[scenario]
        best_climate_rows.append(
            [
                SCENARIO_NAMES[scenario],
                CONFIGURATION_NAMES[str(climate_row["configuracao"])],
                MODEL_NAMES[str(climate_row["modelo"])],
                f"{float(climate_row['rmse_kg_ha']):.2f}",
                f"{float(climate_row['r2']):.4f}",
                f"{float(climate_row['delta_rmse_vs_baseline_kg_ha']):+.2f}",
            ]
        )

    contribution_indexed = contribution.set_index(["cenario", "modelo"])
    contribution_rows: list[list[str]] = []
    for scenario in SCENARIO_NAMES:
        for model in MODEL_ORDER:
            row = contribution_indexed.loc[(scenario, model)]
            contribution_rows.append(
                [
                    SCENARIO_NAMES[scenario],
                    MODEL_NAMES[model],
                    f"{float(row['delta_rmse_clima_kg_ha']):+.2f}",
                    f"{float(row['delta_r2_clima']):+.4f}",
                ]
            )

    all_metric_rows: list[list[str]] = []
    for scenario in SCENARIO_NAMES:
        subset = metrics.loc[metrics["cenario"] == scenario].sort_values("rmse_kg_ha")
        for row in subset.itertuples(index=False):
            all_metric_rows.append(
                [
                    SCENARIO_NAMES[scenario],
                    CONFIGURATION_NAMES[str(row.configuracao)],
                    MODEL_NAMES[str(row.modelo)],
                    f"{float(row.rmse_kg_ha):.2f}",
                    f"{float(row.r2):.4f}",
                ]
            )

    best_result = metrics.loc[metrics["rmse_kg_ha"].idxmin()]
    best_context = metrics.loc[
        metrics["configuracao"] == "somente_ano_municipio"
    ].sort_values("rmse_kg_ha").iloc[0]
    improvement_percent = (
        -float(best_result["delta_rmse_vs_baseline_kg_ha"])
        / float(best_result["rmse_baseline_municipal_kg_ha"])
        * 100
    )
    climate_improvements = int((contribution["delta_rmse_clima_kg_ha"] < 0).sum())
    non_improvements = contribution.loc[
        contribution["delta_rmse_clima_kg_ha"] >= 0
    ].sort_values(["cenario", "modelo"])
    if non_improvements.empty:
        contribution_summary = "Não houve exceção nessa comparação."
    else:
        exceptions = "; ".join(
            f"{MODEL_NAMES[str(row.modelo)]} em "
            f"{SCENARIO_NAMES[str(row.cenario)].lower()} "
            f"({float(row.delta_rmse_clima_kg_ha):+.2f} kg/ha)"
            for row in non_improvements.itertuples(index=False)
        )
        contribution_summary = f"Combinações sem melhora: {exceptions}."

    best_scenario = str(best_result["cenario"])
    full_season_best = best_overall.loc["safra_completa"]
    window_summary = (
        f"O cenário {SCENARIO_NAMES[best_scenario].lower()} apresentou o menor RMSE "
        "entre as melhores combinações de cada janela. O melhor resultado da safra "
        f"completa foi {float(full_season_best['rmse_kg_ha']):.2f} kg/ha."
    )

    lines = [
        f"# {report_title}",
        "",
        "Foram avaliados Ridge, SVR com kernel RBF, Random Forest e Gradient "
        f"Boosting usando {data_description}.",
        "",
        "## Desenho da avaliação",
        "",
        "Cada combinação utilizou os mesmos 12 folds externos dos baselines. Em "
        "cada fold, os hiperparâmetros foram escolhidos por quatro validações "
        "anuais internas expansivas, formadas pelos quatro últimos anos disponíveis "
        "no treinamento externo. Como cada ano contém 14 municípios, minimizar a "
        "média do erro quadrático das quatro validações equivale a minimizar o RMSE "
        "conjunto de suas 56 previsões.",
        "",
        "A padronização dos atributos numéricos e a codificação one-hot do município "
        "foram incluídas no pipeline e reajustadas em cada treinamento interno. O "
        "município foi representado por 13 colunas indicadoras, usando uma categoria "
        "como referência. Os modelos estocásticos usaram a semente 42.",
        "",
        "Foram comparadas três composições: somente clima; somente ano e município; "
        "e clima, ano e município. A comparação entre as duas últimas permite medir "
        "se o clima acrescentou informação ao mesmo algoritmo além do contexto "
        "temporal e municipal.",
        "",
        "## Melhores combinações por cenário",
        "",
        *markdown_table(
            ["Cenário", "Configuração", "Modelo", "RMSE (kg/ha)", "R²"],
            best_overall_rows,
        ),
        "",
        "## Melhores combinações que utilizam clima",
        "",
        *markdown_table(
            [
                "Cenário",
                "Configuração",
                "Modelo",
                "RMSE (kg/ha)",
                "R²",
                "ΔRMSE vs. média municipal",
            ],
            best_climate_rows,
        ),
        "",
        "Um ΔRMSE negativo indica melhora em relação à média histórica municipal, "
        "cujo RMSE é 1.130,50 kg/ha.",
        "",
        f"O menor erro da rodada foi obtido por {MODEL_NAMES[str(best_result['modelo'])]} "
        f"com {CONFIGURATION_NAMES[str(best_result['configuracao'])].lower()} no "
        f"cenário {SCENARIO_NAMES[str(best_result['cenario'])].lower()}: RMSE de "
        f"{float(best_result['rmse_kg_ha']):.2f} kg/ha e R² de "
        f"{float(best_result['r2']):.4f}. A redução do RMSE em relação à média "
        f"municipal foi de {-float(best_result['delta_rmse_vs_baseline_kg_ha']):.2f} "
        f"kg/ha ({improvement_percent:.2f}%).",
        "",
        f"Entre as configurações sem clima, o menor RMSE foi "
        f"{float(best_context['rmse_kg_ha']):.2f} kg/ha, obtido pelo "
        f"{MODEL_NAMES[str(best_context['modelo'])]}. A diferença de "
        f"{float(best_context['delta_rmse_vs_baseline_kg_ha']):+.2f} kg/ha em "
        "relação à média municipal foi pequena, reforçando a necessidade de uma "
        "comparação explícita com os atributos climáticos.",
        "",
        "![Comparação do RMSE](figures/comparacao_rmse_modelos_climaticos.png)",
        "",
        "![Observado versus previsto](figures/observado_vs_previsto_modelos_climaticos.png)",
        "",
        "## Contribuição incremental do clima",
        "",
        *markdown_table(
            ["Cenário", "Modelo", "ΔRMSE do clima", "ΔR² do clima"],
            contribution_rows,
        ),
        "",
        "Nesta tabela, valores negativos de ΔRMSE e positivos de ΔR² indicam que "
        "adicionar clima a ano e município melhorou o modelo.",
        "",
        f"O clima reduziu o RMSE em {climate_improvements} das "
        f"{len(contribution)} comparações com a configuração de ano e município. "
        f"{contribution_summary} {window_summary}",
        "",
        "![Contribuição do clima](figures/contribuicao_clima_delta_rmse.png)",
        "",
        "## Todas as combinações",
        "",
        *markdown_table(
            [
                "Cenário",
                "Configuração",
                "Modelo",
                "RMSE (kg/ha)",
                "R²",
            ],
            all_metric_rows,
        ),
        "",
        "Foram produzidas 168 previsões externas por combinação. Os parâmetros "
        f"escolhidos nos {len(tuning)} ajustes externos e as métricas anuais estão "
        "nos arquivos CSV complementares. Os anos externos foram usados para comparar "
        "as configurações apresentadas, sem participar da seleção interna dos "
        "hiperparâmetros.",
        "",
    ]
    (report_dir / "relatorio_modelos_climaticos.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )


def write_csv(path: Path, frame: pd.DataFrame) -> None:
    frame.to_csv(path, index=False, encoding="utf-8", float_format="%.6f")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Avalia os modelos climáticos com validação temporal aninhada."
    )
    parser.add_argument(
        "--fonte-climatica",
        choices=tuple(EVALUATION_SOURCES),
        default="inicial",
        help="Conjunto de datasets processados usado na avaliação.",
    )
    return parser.parse_args()


def run_evaluation(source_name: str) -> None:
    source = EVALUATION_SOURCES[source_name]
    dataset_dir = Path(source["dataset_dir"])
    report_dir = Path(source["report_dir"])
    frames = load_frames(dataset_dir)
    predictions, tuning = evaluate_models(frames)
    metrics = add_baseline_comparison(summarize_metrics(predictions, by_year=False))
    annual_metrics = summarize_metrics(predictions, by_year=True)
    contribution = climate_contribution(metrics)
    validate_outputs(predictions, tuning, metrics, annual_metrics)

    report_dir.mkdir(parents=True, exist_ok=True)
    write_csv(report_dir / "climate_model_predictions.csv", predictions)
    write_csv(report_dir / "climate_model_tuning.csv", tuning)
    write_csv(report_dir / "climate_model_metrics.csv", metrics)
    write_csv(report_dir / "climate_model_metrics_by_year.csv", annual_metrics)
    write_csv(report_dir / "climate_contribution.csv", contribution)
    generate_figures(predictions, metrics, contribution, report_dir / "figures")
    write_report(
        metrics,
        contribution,
        tuning,
        report_dir=report_dir,
        data_description=str(source["description"]),
        report_title=f"Avaliação dos modelos climáticos — {source['title_suffix']}",
    )

    print(
        f"Avaliação concluída para {source_name}: {len(predictions)} previsões, "
        f"{len(tuning)} ajustes externos e {len(metrics)} resultados agregados."
    )
    for scenario, row in metrics.sort_values("rmse_kg_ha").groupby("cenario").first().iterrows():
        print(
            f"{scenario}: {row['modelo']} / {row['configuracao']} | "
            f"RMSE={float(row['rmse_kg_ha']):.2f} kg/ha | "
            f"R²={float(row['r2']):.4f}"
        )


def main() -> None:
    args = parse_args()
    run_evaluation(args.fonte_climatica)


if __name__ == "__main__":
    try:
        main()
    except ModelingValidationError as error:
        raise SystemExit(f"Erro de validação: {error}") from error

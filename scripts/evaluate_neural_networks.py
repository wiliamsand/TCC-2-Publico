"""Avalia MLP e LSTM com validação temporal e controle de aleatoriedade."""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import tempfile
import time
from pathlib import Path

os.environ.setdefault(
    "MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "tcc-passo-a-passo-matplotlib")
)

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from torch import nn

from evaluate_baselines import (
    EXPECTED_MUNICIPALITIES,
    EXPECTED_YEARS,
    FIRST_TEST_YEAR,
    REPORT_DIR as MODELING_REPORT_DIR,
    SCENARIO_NAMES,
    TARGET,
    r2_score,
    root_mean_squared_error,
)
from evaluate_climate_models import load_frames, make_inner_splits


DATASET_DIR = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "processed"
    / "ecofisiologia"
    / "centroides"
    / "outubro"
    / "radiacao_solar"
)
REPORT_DIR = MODELING_REPORT_DIR / "redes_neurais"
FIGURE_DIR = REPORT_DIR / "figures"
RIDGE_METRICS_PATH = (
    MODELING_REPORT_DIR
    / "ecofisiologia"
    / "radiacao_solar"
    / "climate_model_metrics.csv"
)
RIDGE_PREDICTIONS_PATH = (
    MODELING_REPORT_DIR
    / "ecofisiologia"
    / "radiacao_solar"
    / "climate_model_predictions.csv"
)
BASELINE_METRICS_PATH = MODELING_REPORT_DIR / "baseline_metrics.csv"

MONTHS_BY_SCENARIO = {
    "ate_janeiro": ("out", "nov", "dez", "jan"),
    "ate_fevereiro": ("out", "nov", "dez", "jan", "fev"),
    "safra_completa": ("out", "nov", "dez", "jan", "fev", "mar", "abr"),
}
MONTHLY_VARIABLES = (
    "t2m_media",
    "t2m_max_media",
    "t2m_min_media",
    "precipitacao_total",
    "umidade_relativa_media",
    "radiacao_solar_media",
)
STATIC_CLIMATE_COLUMNS = (
    "radiacao_acumulada_janela_mj_m2",
    "radiacao_acumulada_dez_jan_mj_m2",
)
CONFIGURATIONS = {
    "somente_clima": False,
    "clima_ano_municipio": True,
}
CONFIGURATION_NAMES = {
    "somente_clima": "Somente clima",
    "clima_ano_municipio": "Clima, ano e município",
}
MODEL_NAMES = {"mlp": "MLP", "lstm": "LSTM"}
MODEL_ORDER = tuple(MODEL_NAMES)

TUNING_SEED = 42
STABILITY_SEEDS = (7, 42, 2026, 27182, 31415)
PRIMARY_SEED = 42
LEARNING_RATE = 0.01
DEFAULT_EPOCHS = 300

PARAMETER_GRIDS = {
    "mlp": (
        {"hidden_layers": [32], "weight_decay": 0.0001},
        {"hidden_layers": [32], "weight_decay": 0.01},
        {"hidden_layers": [64, 32], "weight_decay": 0.0001},
        {"hidden_layers": [64, 32], "weight_decay": 0.01},
    ),
    "lstm": (
        {"hidden_size": 16, "weight_decay": 0.0001},
        {"hidden_size": 16, "weight_decay": 0.01},
        {"hidden_size": 32, "weight_decay": 0.0001},
        {"hidden_size": 32, "weight_decay": 0.01},
    ),
}


class NeuralEvaluationError(ValueError):
    """Indica inconsistência nos dados ou resultados das redes neurais."""


class MLPRegressor(nn.Module):
    def __init__(
        self, sequence_length: int, static_size: int, hidden_layers: list[int]
    ) -> None:
        super().__init__()
        input_size = sequence_length * len(MONTHLY_VARIABLES) + static_size
        layers: list[nn.Module] = []
        previous_size = input_size
        for hidden_size in hidden_layers:
            layers.extend([nn.Linear(previous_size, hidden_size), nn.ReLU()])
            previous_size = hidden_size
        layers.append(nn.Linear(previous_size, 1))
        self.network = nn.Sequential(*layers)

    def forward(self, sequence: torch.Tensor, static: torch.Tensor) -> torch.Tensor:
        flattened = sequence.flatten(start_dim=1)
        return self.network(torch.cat([flattened, static], dim=1)).squeeze(1)


class LSTMRegressor(nn.Module):
    def __init__(self, static_size: int, hidden_size: int) -> None:
        super().__init__()
        self.lstm = nn.LSTM(
            input_size=len(MONTHLY_VARIABLES),
            hidden_size=hidden_size,
            num_layers=1,
            batch_first=True,
        )
        self.output = nn.Linear(hidden_size + static_size, 1)

    def forward(self, sequence: torch.Tensor, static: torch.Tensor) -> torch.Tensor:
        _, (hidden, _) = self.lstm(sequence)
        representation = torch.cat([hidden[-1], static], dim=1)
        return self.output(representation).squeeze(1)


def set_reproducibility(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True)


def sequence_columns(scenario: str) -> list[list[str]]:
    return [
        [f"{variable}_{month}" for variable in MONTHLY_VARIABLES]
        for month in MONTHS_BY_SCENARIO[scenario]
    ]


def sequence_array(frame: pd.DataFrame, scenario: str) -> np.ndarray:
    columns = sequence_columns(scenario)
    missing = {column for month in columns for column in month}.difference(frame.columns)
    if missing:
        raise NeuralEvaluationError(
            f"Colunas mensais ausentes em {scenario}: {sorted(missing)}."
        )
    return np.stack(
        [frame[month].to_numpy(dtype=np.float32) for month in columns], axis=1
    )


def standardize(
    training: np.ndarray, evaluation: np.ndarray, axes: tuple[int, ...]
) -> tuple[np.ndarray, np.ndarray]:
    mean = training.mean(axis=axes, keepdims=True)
    standard_deviation = training.std(axis=axes, keepdims=True)
    if not np.isfinite(standard_deviation).all():
        raise NeuralEvaluationError("Desvio inválido no treino.")
    standard_deviation = np.where(standard_deviation == 0, 1, standard_deviation)
    return (
        ((training - mean) / standard_deviation).astype(np.float32),
        ((evaluation - mean) / standard_deviation).astype(np.float32),
    )


def municipality_indicators(
    training: pd.DataFrame, evaluation: pd.DataFrame
) -> tuple[np.ndarray, np.ndarray]:
    municipalities = sorted(training["municipio"].unique().tolist())
    if len(municipalities) != EXPECTED_MUNICIPALITIES:
        raise NeuralEvaluationError("Municípios incompletos no treinamento.")
    encoded = {name: index for index, name in enumerate(municipalities[1:])}

    def transform(frame: pd.DataFrame) -> np.ndarray:
        values = np.zeros((len(frame), EXPECTED_MUNICIPALITIES - 1), dtype=np.float32)
        for row_index, municipality in enumerate(frame["municipio"]):
            if municipality == municipalities[0]:
                continue
            if municipality not in encoded:
                raise NeuralEvaluationError(
                    f"Município não observado no treino: {municipality}."
                )
            values[row_index, encoded[municipality]] = 1.0
        return values

    return transform(training), transform(evaluation)


def prepare_arrays(
    training: pd.DataFrame,
    evaluation: pd.DataFrame,
    scenario: str,
    configuration: str,
    static_climate_columns: tuple[str, ...] = STATIC_CLIMATE_COLUMNS,
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor, float, float]:
    training_sequence = sequence_array(training, scenario)
    evaluation_sequence = sequence_array(evaluation, scenario)
    training_sequence, evaluation_sequence = standardize(
        training_sequence, evaluation_sequence, axes=(0, 1)
    )

    numeric_columns = list(static_climate_columns)
    include_context = CONFIGURATIONS[configuration]
    if include_context:
        numeric_columns.append("ano")
    missing = set(numeric_columns).difference(training.columns)
    if missing:
        raise NeuralEvaluationError(f"Atributos estáticos ausentes: {sorted(missing)}.")

    training_numeric = training[numeric_columns].to_numpy(dtype=np.float32)
    evaluation_numeric = evaluation[numeric_columns].to_numpy(dtype=np.float32)
    training_numeric, evaluation_numeric = standardize(
        training_numeric, evaluation_numeric, axes=(0,)
    )
    if include_context:
        training_municipality, evaluation_municipality = municipality_indicators(
            training, evaluation
        )
        training_static = np.concatenate(
            [training_numeric, training_municipality], axis=1
        )
        evaluation_static = np.concatenate(
            [evaluation_numeric, evaluation_municipality], axis=1
        )
    else:
        training_static = training_numeric
        evaluation_static = evaluation_numeric

    training_target = training[TARGET].to_numpy(dtype=np.float32)
    target_mean = float(training_target.mean())
    target_standard_deviation = float(training_target.std())
    if target_standard_deviation <= 0 or not math.isfinite(target_standard_deviation):
        raise NeuralEvaluationError("Desvio do alvo inválido no treinamento.")
    standardized_target = (
        (training_target - target_mean) / target_standard_deviation
    ).astype(np.float32)

    arrays = (
        training_sequence,
        training_static.astype(np.float32),
        standardized_target,
        evaluation_sequence,
        evaluation_static.astype(np.float32),
    )
    if not all(np.isfinite(array).all() for array in arrays):
        raise NeuralEvaluationError("Valor não finito após a padronização.")
    return (
        torch.from_numpy(training_sequence),
        torch.from_numpy(training_static.astype(np.float32)),
        torch.from_numpy(standardized_target),
        torch.from_numpy(evaluation_sequence),
        torch.from_numpy(evaluation_static.astype(np.float32)),
        target_mean,
        target_standard_deviation,
    )


def build_model(
    model_name: str,
    sequence_length: int,
    static_size: int,
    parameters: dict[str, object],
) -> nn.Module:
    if model_name == "mlp":
        return MLPRegressor(
            sequence_length,
            static_size,
            [int(value) for value in parameters["hidden_layers"]],
        )
    if model_name == "lstm":
        return LSTMRegressor(static_size, int(parameters["hidden_size"]))
    raise NeuralEvaluationError(f"Rede desconhecida: {model_name}.")


def fit_and_predict(
    training: pd.DataFrame,
    evaluation: pd.DataFrame,
    scenario: str,
    configuration: str,
    model_name: str,
    parameters: dict[str, object],
    seed: int,
    epochs: int,
    static_climate_columns: tuple[str, ...] = STATIC_CLIMATE_COLUMNS,
) -> tuple[np.ndarray, float]:
    set_reproducibility(seed)
    (
        training_sequence,
        training_static,
        training_target,
        evaluation_sequence,
        evaluation_static,
        target_mean,
        target_standard_deviation,
    ) = prepare_arrays(
        training,
        evaluation,
        scenario,
        configuration,
        static_climate_columns,
    )
    model = build_model(
        model_name,
        training_sequence.shape[1],
        training_static.shape[1],
        parameters,
    )
    optimizer = torch.optim.Adam(
        model.parameters(),
        lr=LEARNING_RATE,
        weight_decay=float(parameters["weight_decay"]),
    )
    loss_function = nn.MSELoss()

    model.train()
    final_loss = math.nan
    for _ in range(epochs):
        optimizer.zero_grad(set_to_none=True)
        prediction = model(training_sequence, training_static)
        loss = loss_function(prediction, training_target)
        if not torch.isfinite(loss):
            raise NeuralEvaluationError(
                f"Perda não finita em {scenario}, {configuration}, {model_name}."
            )
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
        optimizer.step()
        final_loss = float(loss.detach())

    model.eval()
    with torch.no_grad():
        standardized_prediction = model(
            evaluation_sequence, evaluation_static
        ).numpy()
    prediction = (
        standardized_prediction * target_standard_deviation + target_mean
    ).astype(float)
    if not np.isfinite(prediction).all():
        raise NeuralEvaluationError("Previsão não finita produzida pela rede.")
    return prediction, final_loss


def tune_parameters(
    training: pd.DataFrame,
    scenario: str,
    configuration: str,
    model_name: str,
    epochs: int,
    static_climate_columns: tuple[str, ...] = STATIC_CLIMATE_COLUMNS,
) -> tuple[dict[str, object], float, list[int], list[dict[str, object]]]:
    splits, validation_years = make_inner_splits(training)
    candidate_results: list[dict[str, object]] = []
    for candidate_index, parameters in enumerate(PARAMETER_GRIDS[model_name], start=1):
        observed_values: list[float] = []
        predicted_values: list[float] = []
        for training_indices, validation_indices in splits:
            inner_training = training.iloc[training_indices]
            inner_validation = training.iloc[validation_indices]
            predicted, _ = fit_and_predict(
                inner_training,
                inner_validation,
                scenario,
                configuration,
                model_name,
                parameters,
                TUNING_SEED,
                epochs,
                static_climate_columns,
            )
            observed_values.extend(inner_validation[TARGET].astype(float).tolist())
            predicted_values.extend(predicted.tolist())
        rmse = root_mean_squared_error(observed_values, predicted_values)
        candidate_results.append(
            {
                "candidato": candidate_index,
                "parametros": parameters,
                "rmse_validacao_interna_kg_ha": rmse,
            }
        )
    best = min(
        candidate_results,
        key=lambda result: (float(result["rmse_validacao_interna_kg_ha"]), int(result["candidato"])),
    )
    return (
        dict(best["parametros"]),
        float(best["rmse_validacao_interna_kg_ha"]),
        validation_years,
        candidate_results,
    )


def evaluate_networks(
    frames: dict[str, pd.DataFrame], epochs: int
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    prediction_records: list[dict[str, object]] = []
    tuning_records: list[dict[str, object]] = []
    training_records: list[dict[str, object]] = []
    started = time.monotonic()

    for scenario, frame in frames.items():
        for fold, test_year in enumerate(
            range(FIRST_TEST_YEAR, EXPECTED_YEARS[-1] + 1), start=1
        ):
            training = frame.loc[frame["ano"] < test_year].copy()
            testing = frame.loc[frame["ano"] == test_year].copy()
            if len(testing) != EXPECTED_MUNICIPALITIES:
                raise NeuralEvaluationError(
                    f"Teste externo inválido em {scenario}, {test_year}."
                )
            for configuration in CONFIGURATIONS:
                for model_name in MODEL_ORDER:
                    parameters, internal_rmse, validation_years, candidates = (
                        tune_parameters(
                            training,
                            scenario,
                            configuration,
                            model_name,
                            epochs,
                        )
                    )
                    tuning_records.append(
                        {
                            "cenario": scenario,
                            "configuracao": configuration,
                            "modelo": model_name,
                            "fold": fold,
                            "ano_teste": test_year,
                            "anos_validacao_interna": ",".join(
                                str(year) for year in validation_years
                            ),
                            "semente_ajuste": TUNING_SEED,
                            "n_candidatos": len(candidates),
                            "rmse_validacao_interna_kg_ha": internal_rmse,
                            "melhores_parametros": json.dumps(
                                parameters, ensure_ascii=False, sort_keys=True
                            ),
                            "resultados_candidatos": json.dumps(
                                candidates, ensure_ascii=False, sort_keys=True
                            ),
                        }
                    )
                    for seed in STABILITY_SEEDS:
                        predicted, final_loss = fit_and_predict(
                            training,
                            testing,
                            scenario,
                            configuration,
                            model_name,
                            parameters,
                            seed,
                            epochs,
                        )
                        training_records.append(
                            {
                                "cenario": scenario,
                                "configuracao": configuration,
                                "modelo": model_name,
                                "fold": fold,
                                "ano_teste": test_year,
                                "semente": seed,
                                "epocas": epochs,
                                "taxa_aprendizado": LEARNING_RATE,
                                "perda_final_padronizada": final_loss,
                                "parametros": json.dumps(
                                    parameters, ensure_ascii=False, sort_keys=True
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
                                    "configuracao": configuration,
                                    "modelo": model_name,
                                    "semente": seed,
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
                    elapsed = time.monotonic() - started
                    print(
                        f"Concluído: {scenario}, teste {test_year}, "
                        f"{configuration}, {model_name} ({elapsed:.1f}s)",
                        flush=True,
                    )

    return (
        pd.DataFrame(prediction_records),
        pd.DataFrame(tuning_records),
        pd.DataFrame(training_records),
    )


def calculate_metrics(predictions: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    group_columns = ["cenario", "configuracao", "modelo", "semente"]
    rows = []
    for keys, frame in predictions.groupby(group_columns, sort=True):
        observed = frame["observado"].astype(float).tolist()
        predicted = frame["predito"].astype(float).tolist()
        rows.append(
            {
                **dict(zip(group_columns, keys, strict=True)),
                "n_previsoes": len(frame),
                "rmse_kg_ha": root_mean_squared_error(observed, predicted),
                "r2": r2_score(observed, predicted),
            }
        )
    metrics = pd.DataFrame(rows)

    annual_rows = []
    annual_columns = [*group_columns, "ano"]
    for keys, frame in predictions.groupby(annual_columns, sort=True):
        observed = frame["observado"].astype(float).tolist()
        predicted = frame["predito"].astype(float).tolist()
        annual_rows.append(
            {
                **dict(zip(annual_columns, keys, strict=True)),
                "n_previsoes": len(frame),
                "rmse_kg_ha": root_mean_squared_error(observed, predicted),
                "r2": r2_score(observed, predicted),
            }
        )
    return metrics, pd.DataFrame(annual_rows)


def summarize_stability(metrics: pd.DataFrame) -> pd.DataFrame:
    rows = []
    keys = ["cenario", "configuracao", "modelo"]
    for values, frame in metrics.groupby(keys, sort=True):
        primary = frame.loc[frame["semente"] == PRIMARY_SEED]
        if len(primary) != 1 or len(frame) != len(STABILITY_SEEDS):
            raise NeuralEvaluationError("Conjunto de sementes incompleto nas métricas.")
        row = primary.iloc[0]
        rows.append(
            {
                **dict(zip(keys, values, strict=True)),
                "semente_principal": PRIMARY_SEED,
                "rmse_principal_kg_ha": row["rmse_kg_ha"],
                "r2_principal": row["r2"],
                "rmse_medio_kg_ha": frame["rmse_kg_ha"].mean(),
                "rmse_desvio_padrao_kg_ha": frame["rmse_kg_ha"].std(ddof=1),
                "rmse_minimo_kg_ha": frame["rmse_kg_ha"].min(),
                "rmse_maximo_kg_ha": frame["rmse_kg_ha"].max(),
                "r2_medio": frame["r2"].mean(),
                "r2_desvio_padrao": frame["r2"].std(ddof=1),
            }
        )
    return pd.DataFrame(rows)


def compare_with_ridge(summary: pd.DataFrame) -> pd.DataFrame:
    ridge = pd.read_csv(RIDGE_METRICS_PATH)
    ridge = ridge.loc[
        (ridge["modelo"] == "ridge")
        & ridge["configuracao"].isin(CONFIGURATIONS)
    ][["cenario", "configuracao", "rmse_kg_ha", "r2"]]
    comparison = summary.merge(
        ridge,
        on=["cenario", "configuracao"],
        how="left",
        validate="many_to_one",
        suffixes=("_rede", "_ridge"),
    )
    if comparison[["rmse_kg_ha", "r2"]].isna().any().any():
        raise NeuralEvaluationError("Métrica Ridge ausente na comparação.")
    comparison = comparison.rename(
        columns={"rmse_kg_ha": "rmse_ridge_kg_ha", "r2": "r2_ridge"}
    )
    comparison["delta_rmse_rede_menos_ridge_kg_ha"] = (
        comparison["rmse_principal_kg_ha"] - comparison["rmse_ridge_kg_ha"]
    )
    comparison["delta_r2_rede_menos_ridge"] = (
        comparison["r2_principal"] - comparison["r2_ridge"]
    )
    return comparison


def sensitivity_of_primary_winner(
    predictions: pd.DataFrame, comparison: pd.DataFrame
) -> tuple[pd.DataFrame, int]:
    winner = comparison.loc[comparison["rmse_principal_kg_ha"].idxmin()]
    neural = predictions.loc[
        (predictions["cenario"] == winner["cenario"])
        & (predictions["configuracao"] == winner["configuracao"])
        & (predictions["modelo"] == winner["modelo"])
        & (predictions["semente"] == PRIMARY_SEED)
    ][["ano", "municipio", "observado", "predito"]]
    ridge = pd.read_csv(RIDGE_PREDICTIONS_PATH)
    ridge = ridge.loc[
        (ridge["cenario"] == winner["cenario"])
        & (ridge["configuracao"] == winner["configuracao"])
        & (ridge["modelo"] == "ridge")
    ][["ano", "municipio", "observado", "predito"]]
    paired = neural.merge(
        ridge,
        on=["ano", "municipio"],
        how="inner",
        validate="one_to_one",
        suffixes=("_rede", "_ridge"),
    )
    if len(paired) != 168 or not np.array_equal(
        paired["observado_rede"].to_numpy(), paired["observado_ridge"].to_numpy()
    ):
        raise NeuralEvaluationError(
            "Previsões incompletas ou observações divergentes na sensibilidade."
        )

    periods = {
        "2013-2023": paired["ano"] < 2024,
        "2024": paired["ano"] == 2024,
        "2013-2024": paired["ano"] >= 2013,
    }
    rows = []
    for period, mask in periods.items():
        subset = paired.loc[mask]
        rmse_neural = root_mean_squared_error(
            subset["observado_rede"].tolist(), subset["predito_rede"].tolist()
        )
        rmse_ridge = root_mean_squared_error(
            subset["observado_ridge"].tolist(), subset["predito_ridge"].tolist()
        )
        rows.append(
            {
                "periodo": period,
                "cenario": winner["cenario"],
                "configuracao": winner["configuracao"],
                "modelo_rede": winner["modelo"],
                "semente": PRIMARY_SEED,
                "n_previsoes": len(subset),
                "rmse_rede_kg_ha": rmse_neural,
                "rmse_ridge_kg_ha": rmse_ridge,
                "delta_rmse_rede_menos_ridge_kg_ha": rmse_neural - rmse_ridge,
            }
        )

    annual_wins = 0
    for _, frame in paired.groupby("ano"):
        neural_rmse = root_mean_squared_error(
            frame["observado_rede"].tolist(), frame["predito_rede"].tolist()
        )
        ridge_rmse = root_mean_squared_error(
            frame["observado_ridge"].tolist(), frame["predito_ridge"].tolist()
        )
        annual_wins += int(neural_rmse < ridge_rmse)
    return pd.DataFrame(rows), annual_wins


def validate_outputs(
    predictions: pd.DataFrame,
    tuning: pd.DataFrame,
    training_runs: pd.DataFrame,
    metrics: pd.DataFrame,
    annual_metrics: pd.DataFrame,
) -> None:
    expected_predictions = (
        3 * len(CONFIGURATIONS) * len(MODEL_ORDER) * 12 * EXPECTED_MUNICIPALITIES
        * len(STABILITY_SEEDS)
    )
    expected_tuning = 3 * len(CONFIGURATIONS) * len(MODEL_ORDER) * 12
    expected_training = expected_tuning * len(STABILITY_SEEDS)
    expected_metrics = 3 * len(CONFIGURATIONS) * len(MODEL_ORDER) * len(STABILITY_SEEDS)
    expected_annual = expected_metrics * 12
    actual = (
        len(predictions),
        len(tuning),
        len(training_runs),
        len(metrics),
        len(annual_metrics),
    )
    expected = (
        expected_predictions,
        expected_tuning,
        expected_training,
        expected_metrics,
        expected_annual,
    )
    if actual != expected:
        raise NeuralEvaluationError(
            f"Contagens inesperadas: {actual}; esperado: {expected}."
        )
    prediction_keys = [
        "cenario",
        "configuracao",
        "modelo",
        "semente",
        "ano",
        "municipio",
    ]
    if predictions.duplicated(prediction_keys).any():
        raise NeuralEvaluationError("Previsões duplicadas.")
    if not (predictions["treino_fim"] < predictions["ano"]).all():
        raise NeuralEvaluationError("Vazamento temporal nas previsões.")
    if predictions.isna().any().any() or not np.isfinite(
        predictions[["observado", "predito", "erro"]].to_numpy(dtype=float)
    ).all():
        raise NeuralEvaluationError("Valor ausente ou não finito nas previsões.")
    if (metrics["n_previsoes"] != 168).any() or (
        annual_metrics["n_previsoes"] != EXPECTED_MUNICIPALITIES
    ).any():
        raise NeuralEvaluationError("Quantidade de previsões incorreta nas métricas.")


def generate_figures(comparison: pd.DataFrame) -> None:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    for configuration in CONFIGURATIONS:
        subset = comparison.loc[comparison["configuracao"] == configuration]
        labels = [SCENARIO_NAMES[scenario] for scenario in MONTHS_BY_SCENARIO]
        x = np.arange(len(labels))
        width = 0.25
        figure, axis = plt.subplots(figsize=(11, 6))
        ridge = (
            subset.drop_duplicates("cenario")
            .set_index("cenario")
            .loc[list(MONTHS_BY_SCENARIO), "rmse_ridge_kg_ha"]
            .to_numpy()
        )
        axis.bar(x - width, ridge, width, label="Ridge", color="#777777")
        for offset, model_name in enumerate(MODEL_ORDER):
            model = (
                subset.loc[subset["modelo"] == model_name]
                .set_index("cenario")
                .loc[list(MONTHS_BY_SCENARIO)]
            )
            position = x + offset * width
            axis.bar(
                position,
                model["rmse_medio_kg_ha"],
                width,
                yerr=model["rmse_desvio_padrao_kg_ha"],
                capsize=4,
                label=f"{MODEL_NAMES[model_name]} — média de 5 sementes",
            )
            axis.scatter(
                position,
                model["rmse_principal_kg_ha"],
                marker="D",
                color="#111111",
                s=28,
                zorder=3,
            )
        axis.set_xticks(x, labels)
        axis.set_ylabel("RMSE (kg/ha)")
        axis.set_title(
            f"Redes neurais e Ridge — {CONFIGURATION_NAMES[configuration]}\n"
            "Barras das redes: média ± desvio-padrão; losango: semente 42"
        )
        axis.grid(axis="y", alpha=0.3)
        axis.legend()
        figure.tight_layout()
        figure.savefig(
            FIGURE_DIR / f"comparacao_redes_ridge_{configuration}.png",
            dpi=180,
            bbox_inches="tight",
        )
        plt.close(figure)


def format_decimal(value: float, places: int = 2) -> str:
    return f"{value:.{places}f}".replace(".", ",")


def write_report(
    comparison: pd.DataFrame,
    sensitivity: pd.DataFrame,
    annual_wins: int,
    epochs: int,
) -> None:
    primary_winner = comparison.loc[comparison["rmse_principal_kg_ha"].idxmin()]
    stable_winner = comparison.loc[comparison["rmse_medio_kg_ha"].idxmin()]
    baseline = pd.read_csv(BASELINE_METRICS_PATH)
    municipal_rmse = float(
        baseline.loc[baseline["modelo"] == "media_municipal", "rmse_kg_ha"].iloc[0]
    )
    sensitivity = sensitivity.set_index("periodo")
    rows = []
    scenario_order = {name: index for index, name in enumerate(MONTHS_BY_SCENARIO)}
    ordered_comparison = comparison.assign(
        _ordem_cenario=comparison["cenario"].map(scenario_order)
    ).sort_values(["_ordem_cenario", "configuracao", "modelo"])
    for _, row in ordered_comparison.iterrows():
        rows.append(
            "| "
            + " | ".join(
                [
                    SCENARIO_NAMES[str(row["cenario"])],
                    CONFIGURATION_NAMES[str(row["configuracao"])],
                    MODEL_NAMES[str(row["modelo"])],
                    format_decimal(float(row["rmse_principal_kg_ha"])),
                    format_decimal(float(row["r2_principal"]), 3),
                    format_decimal(float(row["rmse_medio_kg_ha"])),
                    format_decimal(float(row["rmse_desvio_padrao_kg_ha"])),
                    format_decimal(float(row["rmse_ridge_kg_ha"])),
                    format_decimal(
                        float(row["delta_rmse_rede_menos_ridge_kg_ha"])
                    ),
                ]
            )
            + " |"
        )

    report = f"""# Avaliação das redes neurais MLP e LSTM

## Protocolo

MLP e LSTM receberam a mesma informação climática do conjunto de radiação solar. Cada mês possui as seis variáveis básicas. A MLP recebeu a sequência achatada; a LSTM recebeu matrizes com 4, 5 ou 7 passos mensais. Os dois atributos de radiação acumulada foram concatenados à saída climática das duas redes. Na composição combinada, ano padronizado e 13 indicadores municipais também foram concatenados.

Todas as padronizações foram ajustadas somente no treinamento de cada fold. As seis variáveis sequenciais foram padronizadas por canal usando todas as observações e meses disponíveis no treinamento. O alvo também foi padronizado no treinamento e convertido novamente para kg/ha nas previsões.

Foram mantidos os 12 folds externos e os quatro anos de validação interna expansiva. A validação escolheu entre quatro candidatos de cada arquitetura usando a semente 42 e o RMSE conjunto das 56 previsões internas. Cada candidato e modelo final foi treinado por {epochs} épocas completas, com Adam, taxa de aprendizado {LEARNING_RATE}, MSE e recorte da norma do gradiente em 1,0. Não foi aplicada parada antecipada, evitando reservar ou reutilizar um ano externo para definir a duração do treinamento.

Depois da escolha interna, cada modelo foi reajustado com cinco sementes previamente fixadas: {', '.join(str(seed) for seed in STABILITY_SEEDS)}. A semente 42 constitui a comparação principal com o Ridge; média e desvio-padrão das cinco execuções descrevem a estabilidade. O processamento foi feito em CPU com PyTorch {torch.__version__} e algoritmos determinísticos habilitados.

## Resultados

| Cenário | Entrada | Rede | RMSE semente 42 | R² semente 42 | RMSE médio | DP do RMSE | RMSE Ridge | ΔRMSE rede − Ridge |
|---|---|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

O menor RMSE principal foi obtido por **{MODEL_NAMES[str(primary_winner['modelo'])]}**, no cenário **{SCENARIO_NAMES[str(primary_winner['cenario'])]}**, com entrada **{CONFIGURATION_NAMES[str(primary_winner['configuracao'])]}**: **{format_decimal(float(primary_winner['rmse_principal_kg_ha']))} kg/ha** e R² **{format_decimal(float(primary_winner['r2_principal']), 3)}**. O Ridge pareado apresentou {format_decimal(float(primary_winner['rmse_ridge_kg_ha']))} kg/ha, uma diferença de {format_decimal(float(primary_winner['delta_rmse_rede_menos_ridge_kg_ha']))} kg/ha. Em relação à média histórica municipal, a redução foi {format_decimal(municipal_rmse - float(primary_winner['rmse_principal_kg_ha']))} kg/ha.

Ao considerar a média das cinco sementes, o menor RMSE foi **{format_decimal(float(stable_winner['rmse_medio_kg_ha']))} ± {format_decimal(float(stable_winner['rmse_desvio_padrao_kg_ha']))} kg/ha**, obtido por **{MODEL_NAMES[str(stable_winner['modelo'])]}** em **{SCENARIO_NAMES[str(stable_winner['cenario'])]}** com **{CONFIGURATION_NAMES[str(stable_winner['configuracao'])]}**.

A arquitetura vencedora depende, portanto, do critério: MLP na execução principal com semente 42 e LSTM quando se considera o RMSE médio das cinco sementes. Essa diferença impede selecionar uma das redes apenas pelo menor valor pontual.

## Sensibilidade temporal do melhor resultado principal

Mantendo a MLP, o cenário, a entrada e a semente do melhor resultado principal, o período 2013–2023 apresentou RMSE de **{format_decimal(float(sensitivity.loc['2013-2023', 'rmse_rede_kg_ha']))} kg/ha** para a rede e **{format_decimal(float(sensitivity.loc['2013-2023', 'rmse_ridge_kg_ha']))} kg/ha** para o Ridge. Em 2024, os valores foram **{format_decimal(float(sensitivity.loc['2024', 'rmse_rede_kg_ha']))} kg/ha** e **{format_decimal(float(sensitivity.loc['2024', 'rmse_ridge_kg_ha']))} kg/ha**, respectivamente. A rede apresentou menor RMSE em **{annual_wins} dos 12 anos externos**.

Essa separação verifica se o ganho agregado depende do último ano e não altera a avaliação principal de 2013–2024.

## Limitações

O conjunto possui somente 336 observações, e o primeiro fold treina com 168. Redes neurais podem apresentar maior variância e sobreajuste nesse tamanho amostral. As sementes adicionais quantificam parte dessa instabilidade, mas não representam incerteza estatística completa. A comparação principal usa a mesma semente 42 adotada anteriormente; os resultados médios não são tratados como um ensemble de previsões.

MLP e LSTM usam a mesma informação, porém a arquitetura impõe representações diferentes. A LSTM compartilha parâmetros entre passos temporais e preserva a ordem dos meses; a MLP possui uma entrada distinta para cada variável–mês. Como os atributos de radiação acumulada podem ser derivados dos valores mensais, eles reorganizam informação existente.

"""
    (REPORT_DIR / "relatorio_redes_neurais.md").write_text(report, encoding="utf-8")


def run_quick_check(frames: dict[str, pd.DataFrame]) -> None:
    scenario = "ate_fevereiro"
    frame = frames[scenario]
    training = frame.loc[frame["ano"] < FIRST_TEST_YEAR]
    evaluation = frame.loc[frame["ano"] == FIRST_TEST_YEAR]
    for model_name in MODEL_ORDER:
        started = time.monotonic()
        prediction, loss = fit_and_predict(
            training,
            evaluation,
            scenario,
            "clima_ano_municipio",
            model_name,
            PARAMETER_GRIDS[model_name][0],
            PRIMARY_SEED,
            3,
        )
        print(
            f"{model_name}: {len(prediction)} previsões, perda={loss:.6f}, "
            f"tempo={time.monotonic() - started:.3f}s"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--quick-check",
        action="store_true",
        help="Executa três épocas de uma MLP e uma LSTM sem gravar resultados.",
    )
    parser.add_argument(
        "--epochs",
        type=int,
        default=DEFAULT_EPOCHS,
        help=f"Épocas completas por treinamento (padrão: {DEFAULT_EPOCHS}).",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Regenera comparação, figuras e relatório a partir dos CSVs existentes.",
    )
    arguments = parser.parse_args()
    if arguments.epochs <= 0:
        raise NeuralEvaluationError("O número de épocas deve ser positivo.")

    torch.set_num_threads(1)
    frames = load_frames(DATASET_DIR)
    if arguments.quick_check:
        run_quick_check(frames)
        return
    if arguments.report_only:
        predictions = pd.read_csv(REPORT_DIR / "neural_predictions.csv")
        metrics = pd.read_csv(REPORT_DIR / "neural_metrics_by_seed.csv")
        summary = summarize_stability(metrics)
        comparison = compare_with_ridge(summary)
        sensitivity, annual_wins = sensitivity_of_primary_winner(
            predictions, comparison
        )
        summary.to_csv(REPORT_DIR / "neural_stability_summary.csv", index=False)
        comparison.to_csv(REPORT_DIR / "neural_vs_ridge.csv", index=False)
        sensitivity.to_csv(REPORT_DIR / "neural_sensitivity.csv", index=False)
        generate_figures(comparison)
        write_report(comparison, sensitivity, annual_wins, arguments.epochs)
        print(f"Relatório regenerado em: {REPORT_DIR}")
        return

    started = time.monotonic()
    predictions, tuning, training_runs = evaluate_networks(frames, arguments.epochs)
    metrics, annual_metrics = calculate_metrics(predictions)
    validate_outputs(predictions, tuning, training_runs, metrics, annual_metrics)
    summary = summarize_stability(metrics)
    comparison = compare_with_ridge(summary)
    sensitivity, annual_wins = sensitivity_of_primary_winner(
        predictions, comparison
    )
    elapsed = time.monotonic() - started

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(REPORT_DIR / "neural_predictions.csv", index=False)
    tuning.to_csv(REPORT_DIR / "neural_tuning.csv", index=False)
    training_runs.to_csv(REPORT_DIR / "neural_training_runs.csv", index=False)
    metrics.to_csv(REPORT_DIR / "neural_metrics_by_seed.csv", index=False)
    annual_metrics.to_csv(REPORT_DIR / "neural_metrics_by_year.csv", index=False)
    summary.to_csv(REPORT_DIR / "neural_stability_summary.csv", index=False)
    comparison.to_csv(REPORT_DIR / "neural_vs_ridge.csv", index=False)
    sensitivity.to_csv(REPORT_DIR / "neural_sensitivity.csv", index=False)
    generate_figures(comparison)
    write_report(comparison, sensitivity, annual_wins, arguments.epochs)

    print(f"Previsões: {len(predictions)}")
    print(f"Ajustes internos: {len(tuning)}")
    print(f"Treinamentos externos: {len(training_runs)}")
    print(f"Métricas por semente: {len(metrics)}")
    print(f"Tempo: {elapsed / 60:.1f} minutos")
    print(f"Saída: {REPORT_DIR}")


if __name__ == "__main__":
    main()

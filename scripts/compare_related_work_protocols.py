"""Compara divisões de dados dos trabalhos correlatos no conjunto do TCC."""

from __future__ import annotations

import argparse
import math
import os
import tempfile
import time
from dataclasses import dataclass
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
from sklearn.model_selection import KFold, train_test_split
from torch import nn

from evaluate_baselines import (
    EXPECTED_MUNICIPALITIES,
    EXPECTED_YEARS,
    FIRST_TEST_YEAR,
    TARGET,
    r2_score,
    root_mean_squared_error,
)
from evaluate_neural_networks import (
    DEFAULT_EPOCHS,
    LEARNING_RATE,
    LSTMRegressor,
    PRIMARY_SEED,
    STABILITY_SEEDS,
    STATIC_CLIMATE_COLUMNS,
    sequence_array,
    set_reproducibility,
    standardize,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATASET_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "ecofisiologia"
    / "centroides"
    / "outubro"
    / "radiacao_solar"
    / "dataset_ate_fevereiro.csv"
)
REPORT_DIR = PROJECT_ROOT / "reports" / "modeling" / "comparacao_trabalhos_correlatos"
FIGURE_DIR = REPORT_DIR / "figures"
PREVIOUS_SELECTION_PATH = (
    PROJECT_ROOT
    / "reports"
    / "modeling"
    / "redes_neurais"
    / "comparacao_ecofisiologica"
    / "selection_protocol.csv"
)

SCENARIO = "ate_fevereiro"
MODEL_NAME = "lstm"
FIXED_PARAMETERS = {"hidden_size": 32, "weight_decay": 0.0001}
PEREIRA_APPLICATION_RANDOM_STATE = 49
PEREIRA_REPETITION_SEEDS = tuple(range(20))
UNDISCLOSED_SPLIT_RANDOM_STATE = 42

PROTOCOLS = {
    "temporal_expansivo": {
        "nome": "Temporal expansivo (referência controlada)",
        "trabalho": "Este TCC",
        "papel": "teste externo",
        "entrada": "clima_ano_municipio",
    },
    "temporal_expansivo_sem_municipio": {
        "nome": "Temporal expansivo sem município",
        "trabalho": "Este TCC — controle espacial",
        "papel": "teste externo",
        "entrada": "clima_ano",
    },
    "pereira_aplicacao_80_20": {
        "nome": "Aleatório 80/20 (semente 49)",
        "trabalho": "Pereira, Beker e Schmoeller (2024)",
        "papel": "teste",
        "entrada": "clima_ano_municipio",
    },
    "pereira_tese_2_3_1_3": {
        "nome": "Aleatório 2/3–1/3 (20 repetições)",
        "trabalho": "Pereira (2024) — primeira análise",
        "papel": "teste",
        "entrada": "clima_ano_municipio",
    },
    "pereira_tese_validacao_70_30": {
        "nome": "Aleatório 70/30 em 2001–2023",
        "trabalho": "Pereira (2024) — segunda análise",
        "papel": "validação",
        "entrada": "clima_ano_municipio",
    },
    "pereira_tese_cv10": {
        "nome": "Validação cruzada aleatória 10-fold em 2001–2023",
        "trabalho": "Pereira (2024) — segunda análise",
        "papel": "validação cruzada",
        "entrada": "clima_ano_municipio",
    },
    "pereira_tese_ultima_safra": {
        "nome": "Última safra reservada (2024)",
        "trabalho": "Pereira (2024) — adaptação de 1/7",
        "papel": "predição final",
        "entrada": "clima_ano_municipio",
    },
    "guimaraes_municipio_fora": {
        "nome": "Município inteiro fora (14 folds)",
        "trabalho": "Guimarães (2019) — generalização espacial",
        "papel": "teste",
        "entrada": "clima_ano",
    },
    "guimaraes_celula_2024": {
        "nome": "Uma célula município–2024 por execução",
        "trabalho": "Guimarães (2019) — adaptação de 2018",
        "papel": "teste",
        "entrada": "clima_ano_municipio",
    },
}


class RelatedWorkProtocolError(ValueError):
    """Indica uma inconsistência na reprodução das divisões."""


@dataclass(frozen=True)
class SplitSpec:
    protocolo: str
    fold: int
    treino: np.ndarray
    teste: np.ndarray


def load_dataset() -> pd.DataFrame:
    frame = pd.read_csv(DATASET_PATH)
    required = {"ano", "municipio", TARGET, *STATIC_CLIMATE_COLUMNS}
    missing = required.difference(frame.columns)
    if missing:
        raise RelatedWorkProtocolError(f"Colunas ausentes: {sorted(missing)}.")
    frame = frame.sort_values(["ano", "municipio"], kind="stable").reset_index(drop=True)
    expected_rows = len(EXPECTED_YEARS) * EXPECTED_MUNICIPALITIES
    if len(frame) != expected_rows:
        raise RelatedWorkProtocolError(
            f"O conjunto possui {len(frame)} linhas; esperado: {expected_rows}."
        )
    if tuple(sorted(frame["ano"].unique())) != EXPECTED_YEARS:
        raise RelatedWorkProtocolError("Período diferente de 2001–2024.")
    if frame["municipio"].nunique() != EXPECTED_MUNICIPALITIES:
        raise RelatedWorkProtocolError("Quantidade inesperada de municípios.")
    if frame.duplicated(["ano", "municipio"]).any():
        raise RelatedWorkProtocolError("Existem chaves município–safra duplicadas.")
    numeric = frame.select_dtypes(include=[np.number])
    if frame.isna().any().any() or not np.isfinite(numeric.to_numpy(dtype=float)).all():
        raise RelatedWorkProtocolError("O conjunto contém valores ausentes ou não finitos.")
    if (frame[TARGET] <= 0).any():
        raise RelatedWorkProtocolError("MAPE requer rendimentos observados positivos.")
    return frame


def _split_randomly(
    positions: np.ndarray, test_size: float, random_state: int
) -> tuple[np.ndarray, np.ndarray]:
    training, testing = train_test_split(
        positions,
        test_size=test_size,
        random_state=random_state,
        shuffle=True,
    )
    return np.sort(training), np.sort(testing)


def build_splits(frame: pd.DataFrame) -> list[SplitSpec]:
    positions = np.arange(len(frame), dtype=int)
    splits: list[SplitSpec] = []

    for protocol in ("temporal_expansivo", "temporal_expansivo_sem_municipio"):
        for fold, test_year in enumerate(
            range(FIRST_TEST_YEAR, EXPECTED_YEARS[-1] + 1), start=1
        ):
            splits.append(
                SplitSpec(
                    protocol,
                    fold,
                    positions[frame["ano"].to_numpy() < test_year],
                    positions[frame["ano"].to_numpy() == test_year],
                )
            )

    training, testing = _split_randomly(
        positions, 0.20, PEREIRA_APPLICATION_RANDOM_STATE
    )
    splits.append(SplitSpec("pereira_aplicacao_80_20", 1, training, testing))

    for fold, random_state in enumerate(PEREIRA_REPETITION_SEEDS, start=1):
        training, testing = _split_randomly(positions, 1 / 3, random_state)
        splits.append(SplitSpec("pereira_tese_2_3_1_3", fold, training, testing))

    modeling_positions = positions[frame["ano"].to_numpy() <= 2023]
    training, testing = _split_randomly(
        modeling_positions, 0.30, UNDISCLOSED_SPLIT_RANDOM_STATE
    )
    splits.append(SplitSpec("pereira_tese_validacao_70_30", 1, training, testing))

    kfold = KFold(
        n_splits=10,
        shuffle=True,
        random_state=UNDISCLOSED_SPLIT_RANDOM_STATE,
    )
    for fold, (training_local, testing_local) in enumerate(
        kfold.split(modeling_positions), start=1
    ):
        splits.append(
            SplitSpec(
                "pereira_tese_cv10",
                fold,
                modeling_positions[training_local],
                modeling_positions[testing_local],
            )
        )

    splits.append(
        SplitSpec(
            "pereira_tese_ultima_safra",
            1,
            positions[frame["ano"].to_numpy() <= 2023],
            positions[frame["ano"].to_numpy() == 2024],
        )
    )

    municipalities = sorted(frame["municipio"].unique())
    for fold, municipality in enumerate(municipalities, start=1):
        is_test = frame["municipio"].eq(municipality).to_numpy()
        splits.append(
            SplitSpec(
                "guimaraes_municipio_fora",
                fold,
                positions[~is_test],
                positions[is_test],
            )
        )

    is_2024 = frame["ano"].eq(2024).to_numpy()
    for fold, municipality in enumerate(municipalities, start=1):
        is_test = is_2024 & frame["municipio"].eq(municipality).to_numpy()
        splits.append(
            SplitSpec(
                "guimaraes_celula_2024",
                fold,
                positions[~is_test],
                positions[is_test],
            )
        )

    validate_splits(frame, splits)
    return splits


def validate_splits(frame: pd.DataFrame, splits: list[SplitSpec]) -> None:
    expected_folds = {
        "temporal_expansivo": 12,
        "temporal_expansivo_sem_municipio": 12,
        "pereira_aplicacao_80_20": 1,
        "pereira_tese_2_3_1_3": 20,
        "pereira_tese_validacao_70_30": 1,
        "pereira_tese_cv10": 10,
        "pereira_tese_ultima_safra": 1,
        "guimaraes_municipio_fora": 14,
        "guimaraes_celula_2024": 14,
    }
    actual = pd.Series([split.protocolo for split in splits]).value_counts().to_dict()
    if actual != expected_folds:
        raise RelatedWorkProtocolError(
            f"Quantidade de folds inesperada: {actual}; esperado: {expected_folds}."
        )
    for split in splits:
        if len(split.treino) == 0 or len(split.teste) == 0:
            raise RelatedWorkProtocolError("Divisão vazia.")
        if np.intersect1d(split.treino, split.teste).size:
            raise RelatedWorkProtocolError("Treino e teste possuem linhas em comum.")
        if len(np.unique(split.treino)) != len(split.treino) or len(
            np.unique(split.teste)
        ) != len(split.teste):
            raise RelatedWorkProtocolError("Posições duplicadas em uma divisão.")

    for protocol in ("temporal_expansivo", "temporal_expansivo_sem_municipio"):
        for split in (item for item in splits if item.protocolo == protocol):
            if frame.iloc[split.treino]["ano"].max() >= frame.iloc[split.teste]["ano"].min():
                raise RelatedWorkProtocolError("Vazamento no protocolo temporal.")
    last = next(item for item in splits if item.protocolo == "pereira_tese_ultima_safra")
    if set(frame.iloc[last.teste]["ano"]) != {2024}:
        raise RelatedWorkProtocolError("A última safra não foi reservada corretamente.")


def municipality_arrays(
    training: pd.DataFrame,
    evaluation: pd.DataFrame,
    all_municipalities: tuple[str, ...],
) -> tuple[np.ndarray, np.ndarray]:
    encoded = {municipality: index for index, municipality in enumerate(all_municipalities[1:])}

    def transform(values: pd.Series) -> np.ndarray:
        result = np.zeros((len(values), len(all_municipalities) - 1), dtype=np.float32)
        for row_index, municipality in enumerate(values):
            if municipality == all_municipalities[0]:
                continue
            result[row_index, encoded[municipality]] = 1.0
        return result

    return transform(training["municipio"]), transform(evaluation["municipio"])


def prepare_arrays(
    training: pd.DataFrame,
    evaluation: pd.DataFrame,
    include_municipality: bool,
    all_municipalities: tuple[str, ...],
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor, float, float]:
    training_sequence = sequence_array(training, SCENARIO)
    evaluation_sequence = sequence_array(evaluation, SCENARIO)
    training_sequence, evaluation_sequence = standardize(
        training_sequence, evaluation_sequence, axes=(0, 1)
    )

    numeric_columns = [*STATIC_CLIMATE_COLUMNS, "ano"]
    training_numeric = training[numeric_columns].to_numpy(dtype=np.float32)
    evaluation_numeric = evaluation[numeric_columns].to_numpy(dtype=np.float32)
    training_numeric, evaluation_numeric = standardize(
        training_numeric, evaluation_numeric, axes=(0,)
    )
    if include_municipality:
        training_municipality, evaluation_municipality = municipality_arrays(
            training, evaluation, all_municipalities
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
        raise RelatedWorkProtocolError("Desvio inválido do alvo no treinamento.")
    standardized_target = (
        (training_target - target_mean) / target_standard_deviation
    ).astype(np.float32)

    arrays = (
        training_sequence,
        training_static,
        standardized_target,
        evaluation_sequence,
        evaluation_static,
    )
    if not all(np.isfinite(array).all() for array in arrays):
        raise RelatedWorkProtocolError("Valor não finito após a padronização.")
    return (
        torch.from_numpy(training_sequence),
        torch.from_numpy(training_static.astype(np.float32)),
        torch.from_numpy(standardized_target),
        torch.from_numpy(evaluation_sequence),
        torch.from_numpy(evaluation_static.astype(np.float32)),
        target_mean,
        target_standard_deviation,
    )


def fit_and_predict(
    training: pd.DataFrame,
    evaluation: pd.DataFrame,
    include_municipality: bool,
    all_municipalities: tuple[str, ...],
    seed: int,
    epochs: int,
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
    ) = prepare_arrays(training, evaluation, include_municipality, all_municipalities)
    model = LSTMRegressor(
        static_size=training_static.shape[1],
        hidden_size=int(FIXED_PARAMETERS["hidden_size"]),
    )
    optimizer = torch.optim.Adam(
        model.parameters(),
        lr=LEARNING_RATE,
        weight_decay=float(FIXED_PARAMETERS["weight_decay"]),
    )
    loss_function = nn.MSELoss()
    model.train()
    final_loss = math.nan
    for _ in range(epochs):
        optimizer.zero_grad(set_to_none=True)
        predicted = model(training_sequence, training_static)
        loss = loss_function(predicted, training_target)
        if not torch.isfinite(loss):
            raise RelatedWorkProtocolError("A rede produziu perda não finita.")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
        optimizer.step()
        final_loss = float(loss.detach())

    model.eval()
    with torch.no_grad():
        standardized = model(evaluation_sequence, evaluation_static).numpy()
    prediction = standardized * target_standard_deviation + target_mean
    if not np.isfinite(prediction).all():
        raise RelatedWorkProtocolError("A rede produziu previsão não finita.")
    return prediction.astype(float), final_loss


def evaluate(
    frame: pd.DataFrame, splits: list[SplitSpec], epochs: int
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    predictions: list[dict[str, object]] = []
    training_runs: list[dict[str, object]] = []
    split_rows: list[dict[str, object]] = []
    all_municipalities = tuple(sorted(frame["municipio"].unique()))
    started = time.monotonic()

    for split_index, split in enumerate(splits, start=1):
        metadata = PROTOCOLS[split.protocolo]
        training = frame.iloc[split.treino].copy()
        testing = frame.iloc[split.teste].copy()
        include_municipality = metadata["entrada"] == "clima_ano_municipio"
        training_years = set(training["ano"])
        testing_years = set(testing["ano"])
        training_municipalities = set(training["municipio"])
        testing_municipalities = set(testing["municipio"])
        split_rows.append(
            {
                "protocolo": split.protocolo,
                "nome_protocolo": metadata["nome"],
                "fold": split.fold,
                "n_treino": len(training),
                "n_teste": len(testing),
                "treino_ano_min": int(training["ano"].min()),
                "treino_ano_max": int(training["ano"].max()),
                "teste_ano_min": int(testing["ano"].min()),
                "teste_ano_max": int(testing["ano"].max()),
                "n_anos_em_treino_e_teste": len(training_years & testing_years),
                "n_municipios_em_treino_e_teste": len(
                    training_municipalities & testing_municipalities
                ),
                "teste_estritamente_futuro": max(training_years) < min(testing_years),
                "entrada": metadata["entrada"],
            }
        )

        for seed in STABILITY_SEEDS:
            estimates, final_loss = fit_and_predict(
                training,
                testing,
                include_municipality,
                all_municipalities,
                seed,
                epochs,
            )
            training_runs.append(
                {
                    "protocolo": split.protocolo,
                    "fold": split.fold,
                    "semente_rede": seed,
                    "epocas": epochs,
                    "taxa_aprendizado": LEARNING_RATE,
                    "hidden_size": FIXED_PARAMETERS["hidden_size"],
                    "weight_decay": FIXED_PARAMETERS["weight_decay"],
                    "perda_final_padronizada": final_loss,
                    "n_treino": len(training),
                    "n_teste": len(testing),
                }
            )
            for row, estimate in zip(testing.itertuples(index=False), estimates, strict=True):
                observed = float(getattr(row, TARGET))
                predictions.append(
                    {
                        "protocolo": split.protocolo,
                        "nome_protocolo": metadata["nome"],
                        "trabalho": metadata["trabalho"],
                        "papel": metadata["papel"],
                        "entrada": metadata["entrada"],
                        "fold": split.fold,
                        "semente_rede": seed,
                        "ano": int(row.ano),
                        "municipio": row.municipio,
                        "observado": observed,
                        "predito": float(estimate),
                        "erro": observed - float(estimate),
                        "erro_absoluto_percentual": abs(observed - float(estimate))
                        / observed
                        * 100,
                    }
                )
        print(
            f"Concluído {split_index}/{len(splits)}: {metadata['nome']}, "
            f"fold {split.fold} ({time.monotonic() - started:.1f}s)",
            flush=True,
        )

    return (
        pd.DataFrame(predictions),
        pd.DataFrame(training_runs),
        pd.DataFrame(split_rows),
    )


def metric_values(frame: pd.DataFrame) -> dict[str, float]:
    observed = frame["observado"].astype(float).tolist()
    predicted = frame["predito"].astype(float).tolist()
    r2 = math.nan
    if len(observed) >= 2 and len(set(observed)) > 1:
        r2 = r2_score(observed, predicted)
    return {
        "rmse_kg_ha": root_mean_squared_error(observed, predicted),
        "r2": r2,
        "mape_percentual": float(frame["erro_absoluto_percentual"].mean()),
    }


def calculate_metrics(
    predictions: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    split_metrics: list[dict[str, object]] = []
    split_keys = [
        "protocolo",
        "nome_protocolo",
        "trabalho",
        "papel",
        "entrada",
        "fold",
        "semente_rede",
    ]
    for keys, group in predictions.groupby(split_keys, sort=False):
        split_metrics.append(
            {
                **dict(zip(split_keys, keys, strict=True)),
                "n_previsoes": len(group),
                **metric_values(group),
            }
        )
    by_split = pd.DataFrame(split_metrics)

    seed_metrics: list[dict[str, object]] = []
    seed_keys = [
        "protocolo",
        "nome_protocolo",
        "trabalho",
        "papel",
        "entrada",
        "semente_rede",
    ]
    for keys, group in predictions.groupby(seed_keys, sort=False):
        key_values = dict(zip(seed_keys, keys, strict=True))
        split_group = by_split.loc[
            (by_split["protocolo"] == key_values["protocolo"])
            & (by_split["semente_rede"] == key_values["semente_rede"])
        ]
        seed_metrics.append(
            {
                **key_values,
                "n_divisoes": split_group["fold"].nunique(),
                "n_previsoes_incluindo_repeticoes": len(group),
                "rmse_pooled_kg_ha": metric_values(group)["rmse_kg_ha"],
                "r2_pooled": metric_values(group)["r2"],
                "mape_pooled_percentual": metric_values(group)["mape_percentual"],
                "rmse_medio_entre_divisoes_kg_ha": split_group["rmse_kg_ha"].mean(),
                "rmse_dp_entre_divisoes_kg_ha": split_group["rmse_kg_ha"].std(ddof=1),
                "r2_medio_entre_divisoes": split_group["r2"].mean(),
                "mape_medio_entre_divisoes_percentual": split_group[
                    "mape_percentual"
                ].mean(),
            }
        )
    by_seed = pd.DataFrame(seed_metrics)

    summaries: list[dict[str, object]] = []
    protocol_keys = ["protocolo", "nome_protocolo", "trabalho", "papel", "entrada"]
    for keys, group in by_seed.groupby(protocol_keys, sort=False):
        primary = group.loc[group["semente_rede"] == PRIMARY_SEED]
        if len(group) != len(STABILITY_SEEDS) or len(primary) != 1:
            raise RelatedWorkProtocolError("Conjunto incompleto de sementes.")
        summaries.append(
            {
                **dict(zip(protocol_keys, keys, strict=True)),
                "n_divisoes": int(group["n_divisoes"].iloc[0]),
                "n_previsoes_por_semente": int(
                    group["n_previsoes_incluindo_repeticoes"].iloc[0]
                ),
                "rmse_semente_42_kg_ha": float(primary.iloc[0]["rmse_pooled_kg_ha"]),
                "r2_semente_42": float(primary.iloc[0]["r2_pooled"]),
                "mape_semente_42_percentual": float(
                    primary.iloc[0]["mape_pooled_percentual"]
                ),
                "rmse_medio_sementes_kg_ha": group["rmse_pooled_kg_ha"].mean(),
                "rmse_dp_sementes_kg_ha": group["rmse_pooled_kg_ha"].std(ddof=1),
                "r2_medio_sementes": group["r2_pooled"].mean(),
                "mape_medio_sementes_percentual": group[
                    "mape_pooled_percentual"
                ].mean(),
                "rmse_medio_divisoes_e_sementes_kg_ha": group[
                    "rmse_medio_entre_divisoes_kg_ha"
                ].mean(),
                "r2_medio_divisoes_e_sementes": group[
                    "r2_medio_entre_divisoes"
                ].mean(),
                "mape_medio_divisoes_e_sementes_percentual": group[
                    "mape_medio_entre_divisoes_percentual"
                ].mean(),
            }
        )
    return by_split, by_seed, pd.DataFrame(summaries)


def validate_outputs(
    frame: pd.DataFrame,
    splits: list[SplitSpec],
    predictions: pd.DataFrame,
    training_runs: pd.DataFrame,
    split_summary: pd.DataFrame,
    protocol_summary: pd.DataFrame,
) -> None:
    expected_predictions = sum(len(split.teste) for split in splits) * len(STABILITY_SEEDS)
    if len(predictions) != expected_predictions:
        raise RelatedWorkProtocolError(
            f"Foram geradas {len(predictions)} previsões; esperado: {expected_predictions}."
        )
    if len(training_runs) != len(splits) * len(STABILITY_SEEDS):
        raise RelatedWorkProtocolError("Quantidade inesperada de treinamentos.")
    if len(split_summary) != len(splits) or len(protocol_summary) != len(PROTOCOLS):
        raise RelatedWorkProtocolError("Quantidade inesperada de resumos.")
    keys = ["protocolo", "fold", "semente_rede", "ano", "municipio"]
    if predictions.duplicated(keys).any():
        raise RelatedWorkProtocolError("Previsões duplicadas dentro de uma divisão.")
    if predictions.isna().any().any() or not np.isfinite(
        predictions[
            ["observado", "predito", "erro", "erro_absoluto_percentual"]
        ].to_numpy(dtype=float)
    ).all():
        raise RelatedWorkProtocolError("Previsão ausente ou não finita.")

    observed_lookup = frame.set_index(["ano", "municipio"])[TARGET]
    expected_observed = [
        observed_lookup.loc[(row.ano, row.municipio)]
        for row in predictions.itertuples(index=False)
    ]
    if not np.array_equal(
        predictions["observado"].to_numpy(dtype=float),
        np.asarray(expected_observed, dtype=float),
    ):
        raise RelatedWorkProtocolError("Valores observados divergiram do conjunto de entrada.")

    temporal_2024 = predictions.loc[
        (predictions["protocolo"] == "temporal_expansivo")
        & (predictions["ano"] == 2024),
        ["semente_rede", "ano", "municipio", "predito"],
    ]
    final_year = predictions.loc[
        predictions["protocolo"] == "pereira_tese_ultima_safra",
        ["semente_rede", "ano", "municipio", "predito"],
    ]
    paired = temporal_2024.merge(
        final_year,
        on=["semente_rede", "ano", "municipio"],
        suffixes=("_temporal", "_ultima_safra"),
        validate="one_to_one",
    )
    if len(paired) != len(temporal_2024) or not np.array_equal(
        paired["predito_temporal"].to_numpy(),
        paired["predito_ultima_safra"].to_numpy(),
    ):
        raise RelatedWorkProtocolError(
            "A divisão da última safra divergiu do fold temporal equivalente."
        )


def literature_comparison() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "trabalho": "Guimarães (2019)",
                "area_periodo": "27 municípios de Mato Grosso; 2010–2018",
                "unidade_amostral": "município–safra após agregação",
                "divisao": (
                    "um município inteiro em teste; ou uma célula município–ano em "
                    "teste, repetida para os 27 municípios de 2018; validação de 25%"
                ),
                "melhor_modelo": "XGBoost",
                "resultado_publicado": "MAPE 4,46% (acurácia declarada 95,54%) em 2018",
                "fonte_local": "context/correlatos/guimaraes2019aprendizado.pdf",
            },
            {
                "trabalho": "Pereira, Beker e Schmoeller (2024)",
                "area_periodo": "47 municípios do oeste do Paraná; 2008–2022",
                "unidade_amostral": "registros agrometeorológicos associados ao rendimento anual",
                "divisao": "80% treino e 20% teste aleatórios; random_state=49",
                "melhor_modelo": "Random Forest",
                "resultado_publicado": "RMSE 410,18 kg/ha; R² de teste 0,81",
                "fonte_local": "context/correlatos/pereira2024aplicaccao.pdf",
            },
            {
                "trabalho": "Pereira (2024) — primeira análise",
                "area_periodo": "uma área agrícola; amostras espaciais e sete safras",
                "unidade_amostral": "ponto amostral–safra",
                "divisao": "20 repetições aleatórias; 2/3 treino e 1/3 teste",
                "melhor_modelo": "depende do conjunto de atributos analisado",
                "resultado_publicado": "médias de RMSE e R² nas 20 repetições",
                "fonte_local": "context/correlatos/pereira2024modelagem.pdf",
            },
            {
                "trabalho": "Pereira (2024) — segunda análise",
                "area_periodo": "uma área agrícola; 102 pontos em sete safras (714 observações)",
                "unidade_amostral": "ponto amostral–safra",
                "divisao": (
                    "última safra reservada (1/7); 6/7 para modelagem, com 70/30; "
                    "validação cruzada 10-fold"
                ),
                "melhor_modelo": "Random Forest ajustado",
                "resultado_publicado": "RMSE 0,407 t/ha (407 kg/ha); R² 0,837",
                "fonte_local": "context/correlatos/pereira2024modelagem.pdf",
            },
        ]
    )


def format_number(value: float, decimals: int = 2) -> str:
    if not math.isfinite(value):
        return "—"
    return f"{value:.{decimals}f}".replace(".", ",")


def generate_figure(summary: pd.DataFrame) -> None:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    ordered = summary.sort_values("rmse_medio_sementes_kg_ha", ascending=True)
    y = np.arange(len(ordered))
    colors = [
        "#8a5a44" if entry == "clima_ano" else "#2b6f9f"
        for entry in ordered["entrada"]
    ]
    figure, axis = plt.subplots(figsize=(12, 7.5))
    axis.barh(
        y,
        ordered["rmse_medio_sementes_kg_ha"],
        xerr=ordered["rmse_dp_sementes_kg_ha"],
        capsize=4,
        color=colors,
    )
    axis.set_yticks(y, ordered["nome_protocolo"])
    axis.set_xlabel("RMSE agrupado (kg/ha)")
    axis.set_title(
        "Sensibilidade da LSTM à divisão dos dados\n"
        "média ± desvio-padrão entre cinco sementes da rede"
    )
    axis.grid(axis="x", alpha=0.3)
    figure.tight_layout()
    figure.savefig(
        FIGURE_DIR / "comparacao_rmse_protocolos.png",
        dpi=180,
        bbox_inches="tight",
    )
    plt.close(figure)


def write_report(
    literature: pd.DataFrame,
    summary: pd.DataFrame,
    predictions: pd.DataFrame,
    split_summary: pd.DataFrame,
    previous_selection: pd.Series,
    epochs: int,
) -> None:
    literature_rows = []
    for row in literature.itertuples(index=False):
        literature_rows.append(
            f"| {row.trabalho} | {row.area_periodo} | {row.divisao} | "
            f"{row.melhor_modelo} | {row.resultado_publicado} |"
        )

    result_rows = []
    for row in summary.sort_values("rmse_medio_sementes_kg_ha").itertuples(index=False):
        result_rows.append(
            "| "
            + " | ".join(
                [
                    row.nome_protocolo,
                    row.papel,
                    str(row.n_divisoes),
                    row.entrada.replace("_", ", "),
                    format_number(row.rmse_medio_sementes_kg_ha),
                    format_number(row.rmse_medio_divisoes_e_sementes_kg_ha),
                    format_number(row.rmse_dp_sementes_kg_ha),
                    format_number(row.r2_medio_sementes, 3),
                    format_number(row.mape_medio_sementes_percentual),
                ]
            )
            + " |"
        )

    temporal = summary.loc[summary["protocolo"] == "temporal_expansivo"].iloc[0]
    random_80 = summary.loc[
        summary["protocolo"] == "pereira_aplicacao_80_20"
    ].iloc[0]
    repeated = summary.loc[
        summary["protocolo"] == "pereira_tese_2_3_1_3"
    ].iloc[0]
    last_year = summary.loc[
        summary["protocolo"] == "pereira_tese_ultima_safra"
    ].iloc[0]
    cell = summary.loc[summary["protocolo"] == "guimaraes_celula_2024"].iloc[0]

    temporal_2024_rows = predictions.loc[
        (predictions["protocolo"] == "temporal_expansivo")
        & (predictions["ano"] == 2024)
    ]
    temporal_2024_metrics = []
    for _, group in temporal_2024_rows.groupby("semente_rede"):
        temporal_2024_metrics.append(metric_values(group))
    temporal_2024_rmse = float(
        np.mean([values["rmse_kg_ha"] for values in temporal_2024_metrics])
    )
    temporal_2024_mape = float(
        np.mean([values["mape_percentual"] for values in temporal_2024_metrics])
    )

    random_gain = (
        (float(temporal["rmse_medio_sementes_kg_ha"]) - float(random_80["rmse_medio_sementes_kg_ha"]))
        / float(temporal["rmse_medio_sementes_kg_ha"])
        * 100
    )
    repeated_gain = (
        (
            float(temporal["rmse_medio_sementes_kg_ha"])
            - float(repeated["rmse_medio_divisoes_e_sementes_kg_ha"])
        )
        / float(temporal["rmse_medio_sementes_kg_ha"])
        * 100
    )
    cell_gain = (
        (temporal_2024_rmse - float(cell["rmse_medio_sementes_kg_ha"]))
        / temporal_2024_rmse
        * 100
    )
    mixed_80 = split_summary.loc[
        split_summary["protocolo"] == "pereira_aplicacao_80_20",
        "n_anos_em_treino_e_teste",
    ].iloc[0]

    report = f"""# Comparação com os trabalhos correlatos e sensibilidade à divisão dos dados

## Escopo da comparação

Este relatório compara os resultados publicados nos três trabalhos correlatos com o presente estudo e reproduz somente suas **estratégias de divisão** no conjunto de dados deste TCC. Trata-se de uma análise de sensibilidade: os dados, a região, a unidade amostral, as variáveis e a LSTM continuam sendo os deste trabalho. Portanto, o experimento não é uma replicação dos modelos publicados.

## Resultados informados pelos trabalhos correlatos

| Trabalho | Área e período | Divisão dos dados | Melhor modelo | Resultado informado |
|---|---|---|---|---|
{chr(10).join(literature_rows)}

Esses números não formam um ranking direto. Guimarães utiliza municípios de Mato Grosso, clima e solo e reporta principalmente MAPE. O artigo de Pereira, Beker e Schmoeller utiliza 47 municípios do oeste do Paraná. A tese de Pereira trabalha com pontos de uma área agrícola e inclui atributos químicos do solo. RMSE também depende da escala e da dispersão dos rendimentos, enquanto R² depende da variância do alvo no conjunto avaliado.

## Protocolo aplicado ao conjunto deste TCC

Foi fixada a configuração neural escolhida antes deste experimento: LSTM com cinco passos mensais de outubro a fevereiro, seis variáveis meteorológicas por mês, dois atributos de radiação acumulada, ano e município. A rede possui 32 unidades ocultas e `weight_decay=0.0001`, combinação selecionada em 9 dos 12 ajustes temporais anteriores. Foram mantidas {epochs} épocas, Adam com taxa {LEARNING_RATE}, recorte de gradiente em 1,0 e as sementes {', '.join(str(seed) for seed in STABILITY_SEEDS)}. Fixar o modelo permite observar a sensibilidade às divisões sem escolher novos hiperparâmetros a partir dos testes.

O resultado de referência selecionado em D16 permanece **{format_number(float(previous_selection['rmse_medio_selecao_kg_ha']))} ± {format_number(float(previous_selection['rmse_desvio_padrao_selecao_kg_ha']))} kg/ha**, com R² médio de {format_number(float(previous_selection['r2_medio_selecao']), 3)}. Ele usou ajuste interno em cada fold, que escolheu `weight_decay=0.0001` em nove folds e `0.01` em três. O novo controle temporal fixo deve ser usado para comparar as divisões deste relatório; ele não substitui silenciosamente o resultado selecionado em D16.

Na generalização para um município totalmente ausente, o identificador municipal foi retirado porque a rede não possui uma categoria aprendida para o novo município. Uma segunda referência temporal também foi executada sem esse identificador. O teste 1/7 da tese foi adaptado para a sua ideia operacional — reservar a última safra, 2024 — porque este TCC possui 24 safras, e não sete. Pereira (2024) não informa as sementes das 20 repetições nem do 10-fold; foram adotadas, respectivamente, 0 a 19 e 42. O corte 70/30 é apresentado como validação, de acordo com sua função no trabalho original.

## Resultados no conjunto deste TCC

| Divisão | Papel original | Folds | Entradas | RMSE agrupado | RMSE médio entre divisões | DP entre sementes | R² agrupado | MAPE agrupado |
|---|---|---:|---|---:|---:|---:|---:|---:|
{chr(10).join(result_rows)}

O RMSE da referência temporal controlada foi **{format_number(float(temporal['rmse_medio_sementes_kg_ha']))} ± {format_number(float(temporal['rmse_dp_sementes_kg_ha']))} kg/ha**. A divisão aleatória 80/20 produziu {format_number(float(random_80['rmse_medio_sementes_kg_ha']))} kg/ha, diferença relativa de {format_number(random_gain)}%. Nas 20 repetições de 2/3–1/3, o RMSE agrupado foi {format_number(float(repeated['rmse_medio_sementes_kg_ha']))} kg/ha e a média dos RMSEs das divisões foi **{format_number(float(repeated['rmse_medio_divisoes_e_sementes_kg_ha']))} kg/ha**, forma correspondente à descrição de Pereira (2024). Esta última representa uma redução de {format_number(repeated_gain)}% em relação à referência temporal agrupada.

No 80/20, treino e teste compartilham **{int(mixed_80)} safras**. Assim, a rede pode aprender com outros municípios do mesmo ano que está tentando estimar e também com anos posteriores a algumas observações de teste. Essa condição explica por que uma melhora nessa divisão não demonstra maior capacidade de antecipar uma safra futura.

Reservar somente 2024 gerou {format_number(float(last_year['rmse_medio_sementes_kg_ha']))} kg/ha e MAPE de {format_number(float(last_year['mape_medio_sementes_percentual']))}%. Esse resultado coincide exatamente com o último fold da referência temporal, como esperado. Quando cada célula município–2024 foi retirada separadamente, mantendo os outros 13 municípios de 2024 no treinamento, o RMSE foi {format_number(float(cell['rmse_medio_sementes_kg_ha']))} kg/ha, variação de {format_number(cell_gain)}% frente ao mesmo conjunto de 14 alvos previsto sem observar nenhuma informação de rendimento de 2024. O MAPE temporal de 2024 foi {format_number(temporal_2024_mape)}%.

O teste com um município inteiro fora obteve RMSE agrupado de {format_number(float(summary.loc[summary['protocolo'] == 'guimaraes_municipio_fora', 'rmse_medio_sementes_kg_ha'].iloc[0]))} kg/ha. Embora nenhum histórico do município testado entre no treinamento, os 24 anos aparecem simultaneamente em treino e teste: os demais 13 municípios informam à rede o comportamento regional de cada safra. O resultado mede transferência espacial com o ano conhecido, e não antecipação temporal.

## Comparação numérica aproximada com os resultados publicados

| Referência e divisão aproximada | Resultado publicado | Resultado deste TCC com a divisão correspondente | Leitura literal |
|---|---|---|---|
| Guimarães (2019), uma célula município–ano | XGBoost: MAPE 4,46% | LSTM: MAPE {format_number(float(cell['mape_medio_sementes_percentual']))}% | MAPE {format_number(float(cell['mape_medio_sementes_percentual']) - 4.46)} ponto percentual maior |
| Pereira, Beker e Schmoeller (2024), 80/20 | RF: RMSE 410,18 kg/ha; R² 0,81 | LSTM: RMSE {format_number(float(random_80['rmse_medio_sementes_kg_ha']))} kg/ha; R² {format_number(float(random_80['r2_medio_sementes']), 3)} | RMSE {format_number(410.18 - float(random_80['rmse_medio_sementes_kg_ha']))} kg/ha menor |
| Pereira (2024), 10-fold | RF: RMSE 407 kg/ha; R² 0,837 | LSTM: média dos folds com RMSE {format_number(float(summary.loc[summary['protocolo'] == 'pereira_tese_cv10', 'rmse_medio_divisoes_e_sementes_kg_ha'].iloc[0]))} kg/ha e R² {format_number(float(summary.loc[summary['protocolo'] == 'pereira_tese_cv10', 'r2_medio_divisoes_e_sementes'].iloc[0]), 3)} | RMSE {format_number(407 - float(summary.loc[summary['protocolo'] == 'pereira_tese_cv10', 'rmse_medio_divisoes_e_sementes_kg_ha'].iloc[0]))} kg/ha menor |

Essa leitura apenas informa a posição numérica das métricas. Ela não permite concluir que a LSTM deste TCC supera os algoritmos publicados: cada linha usa outra região, população, distribuição de rendimento e conjunto de atributos. Em especial, a tese inclui solo e amostras dentro de uma área, enquanto este estudo prevê médias municipais.

## Interpretação metodológica

As divisões respondem a perguntas diferentes. O protocolo temporal estima o desempenho para uma safra futura, usando somente anos anteriores. O 80/20 aleatório e o 2/3–1/3 avaliam a interpolação entre registros de anos e municípios já representados nos dois conjuntos. O 10-fold aleatório tem interpretação semelhante. O município inteiro fora mede transferência espacial para uma localidade sem histórico de rendimento no treinamento. A célula município–ano mede a capacidade de completar um painel parcialmente conhecido, pois os rendimentos do mesmo ano em outros municípios já estão disponíveis.

Por esse motivo, uma métrica menor nas divisões aleatórias deve ser descrita como **sensibilidade ao protocolo de avaliação**, e não como evolução do modelo de previsão antecipada. Para a pergunta principal deste TCC, a validação temporal continua sendo a estimativa mais coerente. Os resultados dos trabalhos correlatos servem para contextualizar as ordens de erro, desde que as diferenças de dados e objetivos permaneçam explícitas.

## Arquivos de auditoria

`protocol_splits.csv` registra tamanho, período e sobreposição temporal e espacial de cada divisão. `protocol_predictions.csv` mantém todas as previsões individualizadas. `protocol_metrics_by_split.csv`, `protocol_metrics_by_seed.csv` e `protocol_summary.csv` apresentam os níveis sucessivos de agregação. A média das 20 repetições pode ser consultada pela coluna `rmse_medio_entre_divisoes_kg_ha`; o RMSE agrupado preserva a forma de cálculo usada anteriormente neste TCC.
"""
    (REPORT_DIR / "relatorio_comparacao_trabalhos_correlatos.md").write_text(
        report, encoding="utf-8"
    )


def save_outputs(
    literature: pd.DataFrame,
    predictions: pd.DataFrame,
    training_runs: pd.DataFrame,
    split_summary: pd.DataFrame,
    split_metrics: pd.DataFrame,
    seed_metrics: pd.DataFrame,
    protocol_summary: pd.DataFrame,
) -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    literature.to_csv(REPORT_DIR / "literature_comparison.csv", index=False)
    predictions.to_csv(REPORT_DIR / "protocol_predictions.csv", index=False)
    training_runs.to_csv(REPORT_DIR / "protocol_training_runs.csv", index=False)
    split_summary.to_csv(REPORT_DIR / "protocol_splits.csv", index=False)
    split_metrics.to_csv(REPORT_DIR / "protocol_metrics_by_split.csv", index=False)
    seed_metrics.to_csv(REPORT_DIR / "protocol_metrics_by_seed.csv", index=False)
    protocol_summary.to_csv(REPORT_DIR / "protocol_summary.csv", index=False)


def load_previous_selection() -> pd.Series:
    if not PREVIOUS_SELECTION_PATH.exists():
        raise FileNotFoundError(
            f"Protocolo neural anterior não encontrado: {PREVIOUS_SELECTION_PATH}"
        )
    table = pd.read_csv(PREVIOUS_SELECTION_PATH)
    if len(table) != 1:
        raise RelatedWorkProtocolError("Protocolo neural anterior inválido.")
    return table.iloc[0]


def run_quick_check(frame: pd.DataFrame, epochs: int) -> None:
    splits = build_splits(frame)
    split = next(item for item in splits if item.protocolo == "pereira_aplicacao_80_20")
    municipalities = tuple(sorted(frame["municipio"].unique()))
    prediction, loss = fit_and_predict(
        frame.iloc[split.treino],
        frame.iloc[split.teste],
        True,
        municipalities,
        PRIMARY_SEED,
        epochs,
    )
    print(
        f"Verificação rápida: {len(prediction)} previsões, perda={loss:.6f}, "
        f"treino={len(split.treino)}, teste={len(split.teste)}."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--epochs",
        type=int,
        default=DEFAULT_EPOCHS,
        help=f"Épocas por treinamento (padrão: {DEFAULT_EPOCHS}).",
    )
    parser.add_argument(
        "--quick-check",
        action="store_true",
        help="Executa somente um treinamento curto e não grava resultados.",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Recria relatório e figura a partir dos CSVs já calculados.",
    )
    args = parser.parse_args()
    if args.epochs <= 0:
        raise SystemExit("--epochs deve ser positivo.")

    frame = load_dataset()
    if args.quick_check:
        run_quick_check(frame, min(args.epochs, 3))
        return
    if args.report_only:
        literature = pd.read_csv(REPORT_DIR / "literature_comparison.csv")
        predictions = pd.read_csv(REPORT_DIR / "protocol_predictions.csv")
        split_summary = pd.read_csv(REPORT_DIR / "protocol_splits.csv")
        split_metrics, seed_metrics, protocol_summary = calculate_metrics(predictions)
        split_metrics.to_csv(REPORT_DIR / "protocol_metrics_by_split.csv", index=False)
        seed_metrics.to_csv(REPORT_DIR / "protocol_metrics_by_seed.csv", index=False)
        protocol_summary.to_csv(REPORT_DIR / "protocol_summary.csv", index=False)
        generate_figure(protocol_summary)
        write_report(
            literature,
            protocol_summary,
            predictions,
            split_summary,
            load_previous_selection(),
            args.epochs,
        )
        print("Relatório e figura recriados a partir dos resultados existentes.")
        return

    splits = build_splits(frame)
    predictions, training_runs, split_summary = evaluate(frame, splits, args.epochs)
    split_metrics, seed_metrics, protocol_summary = calculate_metrics(predictions)
    validate_outputs(
        frame,
        splits,
        predictions,
        training_runs,
        split_summary,
        protocol_summary,
    )
    literature = literature_comparison()
    previous_selection = load_previous_selection()
    save_outputs(
        literature,
        predictions,
        training_runs,
        split_summary,
        split_metrics,
        seed_metrics,
        protocol_summary,
    )
    generate_figure(protocol_summary)
    write_report(
        literature,
        protocol_summary,
        predictions,
        split_summary,
        previous_selection,
        args.epochs,
    )
    print(
        f"Comparação concluída: {len(predictions)} previsões, "
        f"{len(splits)} divisões e {len(PROTOCOLS)} protocolos."
    )


if __name__ == "__main__":
    main()

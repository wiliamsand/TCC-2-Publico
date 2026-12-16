"""Compara grupos ecofisiológicos com a configuração neural mais estável."""

from __future__ import annotations

import argparse
import json
import os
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

from evaluate_baselines import (
    EXPECTED_MUNICIPALITIES,
    EXPECTED_YEARS,
    FIRST_TEST_YEAR,
    TARGET,
    r2_score,
    root_mean_squared_error,
)
from evaluate_climate_models import SCENARIO_FILES, load_frames
from evaluate_neural_networks import (
    CONFIGURATION_NAMES,
    DEFAULT_EPOCHS,
    LEARNING_RATE,
    MODEL_NAMES,
    MONTHS_BY_SCENARIO,
    PARAMETER_GRIDS,
    PRIMARY_SEED,
    SCENARIO_NAMES,
    STABILITY_SEEDS,
    TUNING_SEED,
    fit_and_predict,
    format_decimal,
    sequence_columns,
    tune_parameters,
)


PROJECT_ROOT = Path(".")
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
BASIC_DATASET_DIR = PROCESSED_DIR / "comparacao_janelas" / "centroides" / "outubro"
ECOPHYSIOLOGICAL_DIR = PROCESSED_DIR / "ecofisiologia" / "centroides" / "outubro"
REPORT_DIR = Path("reports") / "modeling" / "redes_neurais" / "comparacao_ecofisiologica"
FIGURE_DIR = REPORT_DIR / "figures"
CHECKPOINT_DIR = Path(tempfile.gettempdir()) / "tcc-neural-eco-checkpoints-20260908"
SELECTION_SOURCE = Path("reports") / "modeling" / "redes_neurais" / "neural_stability_summary.csv"
PREVIOUS_NEURAL_DIR = Path("reports") / "modeling" / "redes_neurais"

GROUP_NAMES = {
    "basico": "Clima mensal básico",
    "precipitacao": "Precipitação",
    "deficiencia_hidrica": "Deficiência hídrica",
    "excesso_hidrico": "Excesso hídrico",
    "temperatura": "Temperatura",
    "radiacao_solar": "Radiação solar",
    "coeficiente_fototermico": "Coeficiente fototérmico",
    "todos": "Todos os grupos",
}
EXPECTED_DERIVED_COLUMNS = {
    "basico": 0,
    "precipitacao": 4,
    "deficiencia_hidrica": 2,
    "excesso_hidrico": 8,
    "temperatura": 6,
    "radiacao_solar": 2,
    "coeficiente_fototermico": 2,
    "todos": 24,
}


class NeuralEcophysiologicalComparisonError(ValueError):
    """Indica inconsistência na comparação neural dos grupos."""


def select_stable_protocol() -> dict[str, object]:
    if not SELECTION_SOURCE.exists():
        raise FileNotFoundError(f"Resumo neural não encontrado: {SELECTION_SOURCE}")
    summary = pd.read_csv(SELECTION_SOURCE)
    required = {
        "cenario",
        "configuracao",
        "modelo",
        "rmse_medio_kg_ha",
        "rmse_desvio_padrao_kg_ha",
        "r2_medio",
    }
    missing = required.difference(summary.columns)
    if missing:
        raise NeuralEcophysiologicalComparisonError(
            f"Colunas ausentes no resumo neural: {sorted(missing)}."
        )
    if summary.empty or not np.isfinite(
        summary[
            ["rmse_medio_kg_ha", "rmse_desvio_padrao_kg_ha", "r2_medio"]
        ].to_numpy(dtype=float)
    ).all():
        raise NeuralEcophysiologicalComparisonError("Resumo neural vazio ou inválido.")

    ordered = summary.sort_values(
        ["rmse_medio_kg_ha", "rmse_desvio_padrao_kg_ha", "r2_medio"],
        ascending=[True, True, False],
        kind="stable",
    )
    winner = ordered.iloc[0]
    return {
        "criterio_primario": "menor_rmse_medio_cinco_sementes",
        "desempate_1": "menor_desvio_padrao_rmse",
        "desempate_2": "maior_r2_medio",
        "cenario": str(winner["cenario"]),
        "configuracao": str(winner["configuracao"]),
        "modelo": str(winner["modelo"]),
        "rmse_medio_selecao_kg_ha": float(winner["rmse_medio_kg_ha"]),
        "rmse_desvio_padrao_selecao_kg_ha": float(
            winner["rmse_desvio_padrao_kg_ha"]
        ),
        "r2_medio_selecao": float(winner["r2_medio"]),
    }


def dataset_directory(group: str) -> Path:
    if group == "basico":
        return BASIC_DATASET_DIR
    return ECOPHYSIOLOGICAL_DIR / group


def load_group_data(
    scenario: str,
) -> tuple[dict[str, pd.DataFrame], dict[str, tuple[str, ...]]]:
    if scenario not in SCENARIO_FILES or scenario not in MONTHS_BY_SCENARIO:
        raise NeuralEcophysiologicalComparisonError(f"Cenário desconhecido: {scenario}.")

    frames: dict[str, pd.DataFrame] = {}
    static_columns: dict[str, tuple[str, ...]] = {}
    monthly = {
        column for month_columns in sequence_columns(scenario) for column in month_columns
    }
    reserved = {"ano", "municipio", TARGET, *monthly}
    reference: pd.DataFrame | None = None

    for group in GROUP_NAMES:
        frame = load_frames(dataset_directory(group))[scenario]
        derived = tuple(column for column in frame.columns if column not in reserved)
        if len(derived) != EXPECTED_DERIVED_COLUMNS[group]:
            raise NeuralEcophysiologicalComparisonError(
                f"O grupo {group} possui {len(derived)} atributos derivados; "
                f"esperado: {EXPECTED_DERIVED_COLUMNS[group]}."
            )
        if frame[list(derived)].isna().any().any() or (
            derived
            and not np.isfinite(frame[list(derived)].to_numpy(dtype=float)).all()
        ):
            raise NeuralEcophysiologicalComparisonError(
                f"Atributo derivado ausente ou não finito em {group}."
            )

        comparison_columns = ["ano", "municipio", TARGET, *sorted(monthly)]
        if reference is None:
            reference = frame[comparison_columns]
        elif not frame[comparison_columns].equals(reference):
            raise NeuralEcophysiologicalComparisonError(
                f"Chaves, alvo ou clima mensal de {group} divergem do conjunto básico."
            )
        frames[group] = frame
        static_columns[group] = derived

    return frames, static_columns


def evaluate_groups(
    frames: dict[str, pd.DataFrame],
    static_columns: dict[str, tuple[str, ...]],
    protocol: dict[str, object],
    epochs: int,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    scenario = str(protocol["cenario"])
    configuration = str(protocol["configuracao"])
    model_name = str(protocol["modelo"])
    prediction_records: list[dict[str, object]] = []
    tuning_records: list[dict[str, object]] = []
    training_records: list[dict[str, object]] = []
    started = time.monotonic()

    for group, frame in frames.items():
        for fold, test_year in enumerate(
            range(FIRST_TEST_YEAR, EXPECTED_YEARS[-1] + 1), start=1
        ):
            training = frame.loc[frame["ano"] < test_year].copy()
            testing = frame.loc[frame["ano"] == test_year].copy()
            parameters, internal_rmse, validation_years, candidates = tune_parameters(
                training,
                scenario,
                configuration,
                model_name,
                epochs,
                static_columns[group],
            )
            tuning_records.append(
                {
                    "grupo": group,
                    "nome_grupo": GROUP_NAMES[group],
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
                    "n_atributos_derivados": len(static_columns[group]),
                    "atributos_derivados": ",".join(static_columns[group]),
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
                    static_columns[group],
                )
                training_records.append(
                    {
                        "grupo": group,
                        "nome_grupo": GROUP_NAMES[group],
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
                            "grupo": group,
                            "nome_grupo": GROUP_NAMES[group],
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
            print(
                f"Concluído: {GROUP_NAMES[group]}, teste {test_year} "
                f"({time.monotonic() - started:.1f}s)",
                flush=True,
            )

    return (
        pd.DataFrame(prediction_records),
        pd.DataFrame(tuning_records),
        pd.DataFrame(training_records),
    )


def calculate_metrics(predictions: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    group_columns = [
        "grupo",
        "nome_grupo",
        "cenario",
        "configuracao",
        "modelo",
        "semente",
    ]
    metric_rows = []
    for keys, frame in predictions.groupby(group_columns, sort=False):
        observed = frame["observado"].astype(float).tolist()
        predicted = frame["predito"].astype(float).tolist()
        metric_rows.append(
            {
                **dict(zip(group_columns, keys, strict=True)),
                "n_previsoes": len(frame),
                "rmse_kg_ha": root_mean_squared_error(observed, predicted),
                "r2": r2_score(observed, predicted),
            }
        )

    annual_rows = []
    annual_columns = [*group_columns, "ano"]
    for keys, frame in predictions.groupby(annual_columns, sort=False):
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
    return pd.DataFrame(metric_rows), pd.DataFrame(annual_rows)


def summarize_groups(metrics: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (group, name), frame in metrics.groupby(
        ["grupo", "nome_grupo"], sort=False
    ):
        primary = frame.loc[frame["semente"] == PRIMARY_SEED]
        if len(frame) != len(STABILITY_SEEDS) or len(primary) != 1:
            raise NeuralEcophysiologicalComparisonError(
                f"Sementes incompletas no grupo {group}."
            )
        rows.append(
            {
                "grupo": group,
                "nome_grupo": name,
                "n_sementes": len(frame),
                "rmse_principal_kg_ha": float(primary.iloc[0]["rmse_kg_ha"]),
                "r2_principal": float(primary.iloc[0]["r2"]),
                "rmse_medio_kg_ha": frame["rmse_kg_ha"].mean(),
                "rmse_desvio_padrao_kg_ha": frame["rmse_kg_ha"].std(ddof=1),
                "rmse_minimo_kg_ha": frame["rmse_kg_ha"].min(),
                "rmse_maximo_kg_ha": frame["rmse_kg_ha"].max(),
                "r2_medio": frame["r2"].mean(),
                "r2_desvio_padrao": frame["r2"].std(ddof=1),
            }
        )
    summary = pd.DataFrame(rows)
    basic = summary.loc[summary["grupo"] == "basico"].iloc[0]
    summary["delta_rmse_medio_menos_basico_kg_ha"] = (
        summary["rmse_medio_kg_ha"] - float(basic["rmse_medio_kg_ha"])
    )
    summary["variacao_rmse_medio_vs_basico_percentual"] = (
        summary["delta_rmse_medio_menos_basico_kg_ha"]
        / float(basic["rmse_medio_kg_ha"])
        * 100
    )
    summary["delta_r2_medio_menos_basico"] = (
        summary["r2_medio"] - float(basic["r2_medio"])
    )
    summary["resultado_vs_basico"] = np.select(
        [
            summary["delta_rmse_medio_menos_basico_kg_ha"] < -1e-9,
            summary["delta_rmse_medio_menos_basico_kg_ha"] > 1e-9,
        ],
        ["melhora", "piora"],
        default="referencia",
    )
    ranked = summary.sort_values(
        ["rmse_medio_kg_ha", "rmse_desvio_padrao_kg_ha", "r2_medio"],
        ascending=[True, True, False],
        kind="stable",
    ).copy()
    ranked.insert(0, "posicao", range(1, len(ranked) + 1))
    return ranked


def compare_annual_metrics(annual_metrics: pd.DataFrame) -> pd.DataFrame:
    by_group_year = (
        annual_metrics.groupby(["grupo", "nome_grupo", "ano"], sort=False)
        .agg(
            rmse_medio_kg_ha=("rmse_kg_ha", "mean"),
            rmse_desvio_padrao_kg_ha=("rmse_kg_ha", lambda values: values.std(ddof=1)),
            r2_medio=("r2", "mean"),
        )
        .reset_index()
    )
    basic = by_group_year.loc[by_group_year["grupo"] == "basico", [
        "ano",
        "rmse_medio_kg_ha",
        "r2_medio",
    ]].rename(
        columns={
            "rmse_medio_kg_ha": "rmse_medio_basico_kg_ha",
            "r2_medio": "r2_medio_basico",
        }
    )
    comparison = by_group_year.merge(
        basic, on="ano", how="left", validate="many_to_one"
    )
    comparison["delta_rmse_medio_menos_basico_kg_ha"] = (
        comparison["rmse_medio_kg_ha"] - comparison["rmse_medio_basico_kg_ha"]
    )
    comparison["delta_r2_medio_menos_basico"] = (
        comparison["r2_medio"] - comparison["r2_medio_basico"]
    )
    return comparison


def validate_outputs(
    predictions: pd.DataFrame,
    tuning: pd.DataFrame,
    training_runs: pd.DataFrame,
    metrics: pd.DataFrame,
    annual_metrics: pd.DataFrame,
) -> None:
    n_groups = len(GROUP_NAMES)
    n_years = EXPECTED_YEARS[-1] - FIRST_TEST_YEAR + 1
    expected = (
        n_groups * n_years * EXPECTED_MUNICIPALITIES * len(STABILITY_SEEDS),
        n_groups * n_years,
        n_groups * n_years * len(STABILITY_SEEDS),
        n_groups * len(STABILITY_SEEDS),
        n_groups * len(STABILITY_SEEDS) * n_years,
    )
    actual = (
        len(predictions),
        len(tuning),
        len(training_runs),
        len(metrics),
        len(annual_metrics),
    )
    if actual != expected:
        raise NeuralEcophysiologicalComparisonError(
            f"Contagens inesperadas: {actual}; esperado: {expected}."
        )
    keys = ["grupo", "semente", "ano", "municipio"]
    if predictions.duplicated(keys).any():
        raise NeuralEcophysiologicalComparisonError("Previsões duplicadas.")
    if not (predictions["treino_fim"] < predictions["ano"]).all():
        raise NeuralEcophysiologicalComparisonError("Vazamento temporal detectado.")
    if predictions.isna().any().any() or not np.isfinite(
        predictions[["observado", "predito", "erro"]].to_numpy(dtype=float)
    ).all():
        raise NeuralEcophysiologicalComparisonError(
            "Valor ausente ou não finito nas previsões."
        )
    if tuning["n_candidatos"].ne(4).any():
        raise NeuralEcophysiologicalComparisonError(
            "Quantidade inesperada de candidatos na validação interna."
        )
    if (metrics["n_previsoes"] != n_years * EXPECTED_MUNICIPALITIES).any():
        raise NeuralEcophysiologicalComparisonError(
            "Quantidade incorreta de previsões agregadas."
        )
    if (annual_metrics["n_previsoes"] != EXPECTED_MUNICIPALITIES).any():
        raise NeuralEcophysiologicalComparisonError(
            "Quantidade incorreta de previsões anuais."
        )

    reference = predictions.loc[predictions["grupo"] == "basico", [
        "semente",
        "ano",
        "municipio",
        "observado",
    ]]
    for group in list(GROUP_NAMES)[1:]:
        current = predictions.loc[predictions["grupo"] == group, [
            "semente",
            "ano",
            "municipio",
            "observado",
        ]]
        paired = reference.merge(
            current,
            on=["semente", "ano", "municipio"],
            suffixes=("_basico", "_grupo"),
            validate="one_to_one",
        )
        if len(paired) != len(reference) or not np.array_equal(
            paired["observado_basico"].to_numpy(), paired["observado_grupo"].to_numpy()
        ):
            raise NeuralEcophysiologicalComparisonError(
                f"Observações divergentes no grupo {group}."
            )


def validate_radiation_reproduction(predictions: pd.DataFrame) -> None:
    previous_path = PREVIOUS_NEURAL_DIR / "neural_predictions.csv"
    if not previous_path.exists():
        raise FileNotFoundError(f"Previsões anteriores não encontradas: {previous_path}")
    previous = pd.read_csv(previous_path)
    previous = previous.loc[
        (previous["cenario"] == "ate_fevereiro")
        & (previous["configuracao"] == "clima_ano_municipio")
        & (previous["modelo"] == "lstm")
    ]
    current = predictions.loc[predictions["grupo"] == "radiacao_solar"]
    keys = ["semente", "ano", "municipio"]
    paired = previous.merge(
        current,
        on=keys,
        how="inner",
        suffixes=("_anterior", "_nova"),
        validate="one_to_one",
    )
    if len(paired) != len(current):
        raise NeuralEcophysiologicalComparisonError(
            "A reexecução da radiação possui quantidade diferente da rodada anterior."
        )
    previous_values = paired["predito_anterior"].to_numpy()
    current_values = paired["predito_nova"].to_numpy()
    if not np.array_equal(previous_values, current_values):
        differences = np.abs(previous_values - current_values)
        position = int(np.argmax(differences))
        key = paired.iloc[position][keys].to_dict()
        raise NeuralEcophysiologicalComparisonError(
            "A reexecução da radiação divergiu da rodada anterior: "
            f"diferença máxima={differences[position]:.12f}, chave={key}."
        )


def generate_figure(summary: pd.DataFrame) -> None:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    ordered = summary.sort_values("rmse_medio_kg_ha", ascending=True)
    y = np.arange(len(ordered))
    colors = ["#777777" if group == "basico" else "#2b6f9f" for group in ordered["grupo"]]
    figure, axis = plt.subplots(figsize=(11, 6.5))
    axis.barh(
        y,
        ordered["rmse_medio_kg_ha"],
        xerr=ordered["rmse_desvio_padrao_kg_ha"],
        capsize=4,
        color=colors,
    )
    axis.scatter(
        ordered["rmse_principal_kg_ha"],
        y,
        marker="D",
        color="#111111",
        s=30,
        label=f"Semente {PRIMARY_SEED}",
        zorder=3,
    )
    axis.set_yticks(y, ordered["nome_grupo"])
    axis.set_xlabel("RMSE (kg/ha)")
    axis.set_title(
        "LSTM até fevereiro com clima, ano e município\n"
        "Barras: média ± desvio-padrão entre cinco sementes"
    )
    axis.grid(axis="x", alpha=0.3)
    axis.legend()
    figure.tight_layout()
    figure.savefig(
        FIGURE_DIR / "comparacao_lstm_atributos_ecofisiologicos.png",
        dpi=180,
        bbox_inches="tight",
    )
    plt.close(figure)


def write_report(
    summary: pd.DataFrame,
    annual_comparison: pd.DataFrame,
    protocol: dict[str, object],
    epochs: int,
) -> None:
    rows = []
    for _, row in summary.sort_values("posicao").iterrows():
        rows.append(
            "| "
            + " | ".join(
                [
                    str(int(row["posicao"])),
                    str(row["nome_grupo"]),
                    format_decimal(float(row["rmse_principal_kg_ha"])),
                    format_decimal(float(row["rmse_medio_kg_ha"])),
                    format_decimal(float(row["rmse_desvio_padrao_kg_ha"])),
                    format_decimal(float(row["r2_medio"]), 3),
                    format_decimal(
                        float(row["delta_rmse_medio_menos_basico_kg_ha"])
                    ),
                    format_decimal(
                        float(row["variacao_rmse_medio_vs_basico_percentual"])
                    )
                    + "%",
                ]
            )
            + " |"
        )

    winner = summary.iloc[0]
    basic = summary.loc[summary["grupo"] == "basico"].iloc[0]
    winner_annual = annual_comparison.loc[
        annual_comparison["grupo"] == winner["grupo"]
    ]
    annual_wins = int(
        (winner_annual["delta_rmse_medio_menos_basico_kg_ha"] < 0).sum()
    )
    improved_groups = int(
        ((summary["grupo"] != "basico") & (summary["resultado_vs_basico"] == "melhora")).sum()
    )

    report = f"""# Comparação neural dos atributos ecofisiológicos

## Critério de seleção da rede

A configuração neural foi escolhida a partir da avaliação anterior pelo menor RMSE médio entre as cinco sementes. Em caso de igualdade, os desempates definidos são o menor desvio-padrão do RMSE e o maior R² médio, nessa ordem. O protocolo selecionou **{MODEL_NAMES[str(protocol['modelo'])]}**, cenário **{SCENARIO_NAMES[str(protocol['cenario'])]}**, com entrada **{CONFIGURATION_NAMES[str(protocol['configuracao'])]}**. Na etapa de seleção, essa combinação obteve RMSE médio de {format_decimal(float(protocol['rmse_medio_selecao_kg_ha']))} ± {format_decimal(float(protocol['rmse_desvio_padrao_selecao_kg_ha']))} kg/ha e R² médio de {format_decimal(float(protocol['r2_medio_selecao']), 3)}.

## Protocolo da comparação

A arquitetura, o cenário e a composição selecionados foram fixados. A sequência da LSTM contém outubro, novembro, dezembro, janeiro e fevereiro, com as seis variáveis climáticas mensais em cada passo. Os atributos de cada grupo ecofisiológico foram padronizados no treinamento e concatenados como entradas estáticas, juntamente com ano e indicadores municipais. O conjunto básico contém somente a sequência mensal, ano e município.

Foram avaliados o conjunto básico, seis grupos ecofisiológicos e a união dos 24 atributos. Para cada grupo, foram mantidos 12 folds externos expansivos, quatro validações internas anuais, quatro candidatos da LSTM, a semente 42 na escolha interna, {epochs} épocas e as cinco sementes {', '.join(str(seed) for seed in STABILITY_SEEDS)} no reajuste externo. As previsões das sementes permaneceram separadas; a média abaixo é a média dos cinco RMSEs, e não o resultado de um ensemble.

Quando um atributo derivado apresentou desvio-padrão nulo no treinamento de um fold, o divisor foi substituído por 1. Nesse caso, o atributo padronizado fica igual a zero no treinamento. A média e a identificação do desvio nulo usam somente os anos de treinamento, sem consultar o teste externo.

## Resultados

| Posição | Grupo | RMSE semente 42 | RMSE médio | DP do RMSE | R² médio | ΔRMSE médio vs. básico | Variação vs. básico |
|---:|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

O menor RMSE médio foi obtido por **{winner['nome_grupo']}**, com **{format_decimal(float(winner['rmse_medio_kg_ha']))} ± {format_decimal(float(winner['rmse_desvio_padrao_kg_ha']))} kg/ha** e R² médio de **{format_decimal(float(winner['r2_medio']), 3)}**. O conjunto básico apresentou {format_decimal(float(basic['rmse_medio_kg_ha']))} ± {format_decimal(float(basic['rmse_desvio_padrao_kg_ha']))} kg/ha. A diferença foi de {format_decimal(float(winner['delta_rmse_medio_menos_basico_kg_ha']))} kg/ha, ou {format_decimal(float(winner['variacao_rmse_medio_vs_basico_percentual']))}%.

Dos sete conjuntos com atributos derivados, **{improved_groups}** apresentaram RMSE médio inferior ao básico. O grupo vencedor superou o básico em **{annual_wins} dos 12 anos externos**, considerando em cada ano a média dos RMSEs das cinco sementes.

## Interpretação e limite da seleção

O experimento permite verificar se cada representação ecofisiológica ajuda a LSTM selecionada sob o mesmo protocolo temporal. Diferenças de desempenho são associações preditivas neste conjunto; não demonstram efeito causal dos fatores ambientais.

Os anos externos de 2013 a 2024 já foram consultados nas comparações anteriores que motivaram a escolha da arquitetura, do cenário e da composição. Portanto, esta rodada é uma comparação exploratória e não fornece uma estimativa final em um teste intocado. A escolha de um grupo a partir desta tabela também deve ser registrada como seleção de modelo. Uma avaliação futura totalmente independente exigiria novas safras ainda não usadas ou um protocolo externo adicional que incluísse todas as escolhas.

A configuração neural de partida foi escolhida em uma avaliação que já usava os atributos de radiação. Isso pode favorecer a compatibilidade entre a LSTM selecionada e esse grupo. O experimento responde como a configuração neural escolhida se comporta ao trocar os atributos estáticos; uma comparação conjunta e simétrica exigiria incluir arquitetura, cenário, composição e grupo no mesmo nível interno de seleção.

"""
    (REPORT_DIR / "relatorio_comparacao_neural_ecofisiologica.md").write_text(
        report, encoding="utf-8"
    )


def save_outputs(
    predictions: pd.DataFrame,
    tuning: pd.DataFrame,
    training_runs: pd.DataFrame,
    metrics: pd.DataFrame,
    annual_metrics: pd.DataFrame,
    summary: pd.DataFrame,
    annual_comparison: pd.DataFrame,
    protocol: dict[str, object],
) -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(REPORT_DIR / "neural_predictions.csv", index=False)
    tuning.to_csv(REPORT_DIR / "neural_tuning.csv", index=False)
    training_runs.to_csv(REPORT_DIR / "neural_training_runs.csv", index=False)
    metrics.to_csv(REPORT_DIR / "neural_metrics_by_seed.csv", index=False)
    annual_metrics.to_csv(REPORT_DIR / "neural_metrics_by_year.csv", index=False)
    summary.to_csv(REPORT_DIR / "neural_group_summary.csv", index=False)
    annual_comparison.to_csv(
        REPORT_DIR / "neural_group_comparison_by_year.csv", index=False
    )
    pd.DataFrame([protocol]).to_csv(
        REPORT_DIR / "selection_protocol.csv", index=False
    )


def save_checkpoint(
    group: str,
    predictions: pd.DataFrame,
    tuning: pd.DataFrame,
    training_runs: pd.DataFrame,
) -> None:
    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(CHECKPOINT_DIR / f"{group}_predictions.csv", index=False)
    tuning.to_csv(CHECKPOINT_DIR / f"{group}_tuning.csv", index=False)
    training_runs.to_csv(CHECKPOINT_DIR / f"{group}_training_runs.csv", index=False)


def load_checkpoints() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    tables: dict[str, list[pd.DataFrame]] = {
        "predictions": [],
        "tuning": [],
        "training_runs": [],
    }
    for group in GROUP_NAMES:
        for kind in tables:
            path = CHECKPOINT_DIR / f"{group}_{kind}.csv"
            if not path.exists():
                raise FileNotFoundError(f"Checkpoint ausente: {path}")
            frame = pd.read_csv(path)
            if frame.empty or set(frame["grupo"]) != {group}:
                raise NeuralEcophysiologicalComparisonError(
                    f"Checkpoint vazio ou incompatível: {path}."
                )
            tables[kind].append(frame)
    return tuple(
        pd.concat(tables[kind], ignore_index=True)
        for kind in ("predictions", "tuning", "training_runs")
    )


def run_quick_check(
    frames: dict[str, pd.DataFrame],
    static_columns: dict[str, tuple[str, ...]],
    protocol: dict[str, object],
) -> None:
    scenario = str(protocol["cenario"])
    frame = frames["todos"]
    training = frame.loc[frame["ano"] < FIRST_TEST_YEAR]
    testing = frame.loc[frame["ano"] == FIRST_TEST_YEAR]
    predicted, loss = fit_and_predict(
        training,
        testing,
        scenario,
        str(protocol["configuracao"]),
        str(protocol["modelo"]),
        PARAMETER_GRIDS[str(protocol["modelo"])][0],
        PRIMARY_SEED,
        3,
        static_columns["todos"],
    )
    print(
        f"Verificação rápida: {len(predicted)} previsões, perda={loss:.6f}, "
        f"atributos derivados={len(static_columns['todos'])}."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--epochs",
        type=int,
        default=DEFAULT_EPOCHS,
        help=f"Épocas completas por treinamento (padrão: {DEFAULT_EPOCHS}).",
    )
    parser.add_argument(
        "--quick-check",
        action="store_true",
        help="Executa três épocas em um fold, sem gravar resultados.",
    )
    parser.add_argument(
        "--group",
        choices=tuple(GROUP_NAMES),
        help="Executa somente um grupo e grava seu checkpoint.",
    )
    parser.add_argument(
        "--assemble-only",
        action="store_true",
        help="Agrega checkpoints existentes, valida e gera os resultados finais.",
    )
    arguments = parser.parse_args()
    if arguments.epochs <= 0:
        raise NeuralEcophysiologicalComparisonError(
            "O número de épocas deve ser positivo."
        )

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(1)
    protocol = select_stable_protocol()
    if arguments.assemble_only:
        predictions, tuning, training_runs = load_checkpoints()
    else:
        frames, static_columns = load_group_data(str(protocol["cenario"]))
        if arguments.quick_check:
            run_quick_check(frames, static_columns, protocol)
            return
        if arguments.group:
            group_frames = {arguments.group: frames[arguments.group]}
            predictions, tuning, training_runs = evaluate_groups(
                group_frames, static_columns, protocol, arguments.epochs
            )
            save_checkpoint(arguments.group, predictions, tuning, training_runs)
            print(f"Checkpoint gravado para {GROUP_NAMES[arguments.group]}.")
            return

        predictions, tuning, training_runs = evaluate_groups(
            frames, static_columns, protocol, arguments.epochs
        )
    metrics, annual_metrics = calculate_metrics(predictions)
    validate_outputs(predictions, tuning, training_runs, metrics, annual_metrics)
    summary = summarize_groups(metrics)
    annual_comparison = compare_annual_metrics(annual_metrics)
    save_outputs(
        predictions,
        tuning,
        training_runs,
        metrics,
        annual_metrics,
        summary,
        annual_comparison,
        protocol,
    )
    validate_radiation_reproduction(predictions)
    generate_figure(summary)
    write_report(summary, annual_comparison, protocol, arguments.epochs)
    print(f"Resultados gravados em {REPORT_DIR}.")


if __name__ == "__main__":
    main()

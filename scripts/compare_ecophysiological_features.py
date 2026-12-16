"""Compara grupos de atributos ecofisiológicos com o clima mensal básico."""

from __future__ import annotations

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

from evaluate_baselines import REPORT_DIR
from evaluate_climate_models import CONFIGURATION_NAMES, MODEL_NAMES, SCENARIO_NAMES


REFERENCE_DIR = REPORT_DIR / "comparacao_janelas" / "centroides" / "outubro"
COMPARISON_DIR = REPORT_DIR / "ecofisiologia"
FIGURE_DIR = COMPARISON_DIR / "figures"
BASELINE_METRICS_PATH = REPORT_DIR / "baseline_metrics.csv"

GROUP_NAMES = {
    "precipitacao": "Precipitação",
    "deficiencia_hidrica": "Deficiência hídrica",
    "excesso_hidrico": "Excesso hídrico",
    "temperatura": "Temperatura",
    "radiacao_solar": "Radiação solar",
    "coeficiente_fototermico": "Coeficiente fototérmico",
    "todos": "Todos os grupos",
}

METRICS_FILE = "climate_model_metrics.csv"
ANNUAL_METRICS_FILE = "climate_model_metrics_by_year.csv"
PREDICTIONS_FILE = "climate_model_predictions.csv"
TUNING_FILE = "climate_model_tuning.csv"

EXPECTED_METRICS_PER_GROUP = 36
EXPECTED_ANNUAL_PER_GROUP = 432
EXPECTED_PREDICTIONS_PER_GROUP = 6_048
EXPECTED_TUNING_PER_GROUP = 432


class EcophysiologicalComparisonError(ValueError):
    """Indica inconsistência entre o conjunto básico e um grupo derivado."""


def load_result(directory: Path, filename: str) -> pd.DataFrame:
    path = directory / filename
    if not path.exists():
        raise FileNotFoundError(f"Resultado não encontrado: {path}")
    return pd.read_csv(path)


def compare_metric_tables(
    basic: pd.DataFrame,
    ecophysiological: pd.DataFrame,
    group: str,
    *,
    by_year: bool,
) -> pd.DataFrame:
    keys = ["cenario", "configuracao", "modelo"]
    expected = EXPECTED_METRICS_PER_GROUP
    if by_year:
        keys.append("ano")
        expected = EXPECTED_ANNUAL_PER_GROUP
    columns = [*keys, "n_previsoes", "rmse_kg_ha", "r2"]

    for source, frame in (("básico", basic), (group, ecophysiological)):
        missing = set(columns).difference(frame.columns)
        if missing:
            raise EcophysiologicalComparisonError(
                f"Colunas ausentes nas métricas de {source}: {sorted(missing)}."
            )
        if frame.duplicated(keys).any():
            raise EcophysiologicalComparisonError(
                f"Chaves duplicadas nas métricas de {source}."
            )

    comparison = basic[columns].merge(
        ecophysiological[columns],
        on=keys,
        how="inner",
        suffixes=("_basico", "_ecofisiologico"),
        validate="one_to_one",
    )
    if len(comparison) != expected:
        raise EcophysiologicalComparisonError(
            f"Quantidade inesperada de métricas pareadas em {group}: "
            f"{len(comparison)}."
        )
    if not (
        comparison["n_previsoes_basico"]
        == comparison["n_previsoes_ecofisiologico"]
    ).all():
        raise EcophysiologicalComparisonError(
            f"Quantidade de previsões divergente no grupo {group}."
        )

    comparison.insert(0, "grupo", group)
    comparison.insert(1, "nome_grupo", GROUP_NAMES[group])
    comparison["delta_rmse_ecofisiologico_menos_basico_kg_ha"] = (
        comparison["rmse_kg_ha_ecofisiologico"]
        - comparison["rmse_kg_ha_basico"]
    )
    comparison["delta_r2_ecofisiologico_menos_basico"] = (
        comparison["r2_ecofisiologico"] - comparison["r2_basico"]
    )
    delta = comparison["delta_rmse_ecofisiologico_menos_basico_kg_ha"]
    comparison["resultado_rmse_ecofisiologico"] = np.select(
        [delta < -1e-9, delta > 1e-9],
        ["melhora", "piora"],
        default="sem_alteracao",
    )
    return comparison


def compare_predictions(
    basic: pd.DataFrame, ecophysiological: pd.DataFrame, group: str
) -> pd.DataFrame:
    keys = ["cenario", "configuracao", "modelo", "ano", "municipio"]
    audit_columns = ["fold", "treino_inicio", "treino_fim"]
    columns = [*keys, *audit_columns, "observado", "predito"]
    for source, frame in (("básico", basic), (group, ecophysiological)):
        missing = set(columns).difference(frame.columns)
        if missing:
            raise EcophysiologicalComparisonError(
                f"Colunas ausentes nas previsões de {source}: {sorted(missing)}."
            )
        if frame.duplicated(keys).any():
            raise EcophysiologicalComparisonError(
                f"Chaves duplicadas nas previsões de {source}."
            )

    comparison = basic[columns].merge(
        ecophysiological[columns],
        on=keys,
        how="inner",
        suffixes=("_basico", "_ecofisiologico"),
        validate="one_to_one",
    )
    if len(comparison) != EXPECTED_PREDICTIONS_PER_GROUP:
        raise EcophysiologicalComparisonError(
            f"Quantidade inesperada de previsões pareadas em {group}: "
            f"{len(comparison)}."
        )
    for column in [*audit_columns, "observado"]:
        if not np.array_equal(
            comparison[f"{column}_basico"].to_numpy(),
            comparison[f"{column}_ecofisiologico"].to_numpy(),
        ):
            raise EcophysiologicalComparisonError(
                f"A coluna {column} diverge no grupo {group}."
            )

    context = comparison.loc[
        comparison["configuracao"] == "somente_ano_municipio"
    ]
    if not np.array_equal(
        context["predito_basico"].to_numpy(),
        context["predito_ecofisiologico"].to_numpy(),
    ):
        raise EcophysiologicalComparisonError(
            f"As previsões sem clima mudaram no grupo {group}."
        )

    comparison.insert(0, "grupo", group)
    comparison.insert(1, "nome_grupo", GROUP_NAMES[group])
    comparison["erro_absoluto_basico"] = (
        comparison["observado_basico"] - comparison["predito_basico"]
    ).abs()
    comparison["erro_absoluto_ecofisiologico"] = (
        comparison["observado_ecofisiologico"]
        - comparison["predito_ecofisiologico"]
    ).abs()
    comparison["delta_erro_absoluto_ecofisiologico_menos_basico"] = (
        comparison["erro_absoluto_ecofisiologico"]
        - comparison["erro_absoluto_basico"]
    )
    return comparison


def compare_tuning(
    basic: pd.DataFrame, ecophysiological: pd.DataFrame, group: str
) -> pd.DataFrame:
    keys = ["cenario", "configuracao", "modelo", "ano_teste"]
    columns = [
        *keys,
        "fold",
        "anos_validacao_interna",
        "n_candidatos",
        "rmse_validacao_interna_kg_ha",
        "melhores_parametros",
    ]
    for source, frame in (("básico", basic), (group, ecophysiological)):
        missing = set(columns).difference(frame.columns)
        if missing:
            raise EcophysiologicalComparisonError(
                f"Colunas ausentes nos ajustes de {source}: {sorted(missing)}."
            )
        if frame.duplicated(keys).any():
            raise EcophysiologicalComparisonError(
                f"Chaves duplicadas nos ajustes de {source}."
            )

    comparison = basic[columns].merge(
        ecophysiological[columns],
        on=keys,
        how="inner",
        suffixes=("_basico", "_ecofisiologico"),
        validate="one_to_one",
    )
    if len(comparison) != EXPECTED_TUNING_PER_GROUP:
        raise EcophysiologicalComparisonError(
            f"Quantidade inesperada de ajustes pareados em {group}: "
            f"{len(comparison)}."
        )
    for column in ["fold", "anos_validacao_interna", "n_candidatos"]:
        if not np.array_equal(
            comparison[f"{column}_basico"].to_numpy(),
            comparison[f"{column}_ecofisiologico"].to_numpy(),
        ):
            raise EcophysiologicalComparisonError(
                f"A estrutura de ajuste ({column}) diverge em {group}."
            )
    comparison.insert(0, "grupo", group)
    comparison.insert(1, "nome_grupo", GROUP_NAMES[group])
    return comparison


def best_by_scenario(metrics: pd.DataFrame, rmse_column: str) -> pd.DataFrame:
    indices = metrics.groupby("cenario")[rmse_column].idxmin()
    return metrics.loc[indices].sort_values("cenario").reset_index(drop=True)


def rmse_from_predictions(
    frame: pd.DataFrame, observed_column: str, predicted_column: str
) -> float:
    observed = frame[observed_column].to_numpy(dtype=float)
    predicted = frame[predicted_column].to_numpy(dtype=float)
    return float(np.sqrt(np.mean((observed - predicted) ** 2)))


def create_summary(metrics: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    climate = metrics.loc[metrics["configuracao"] != "somente_ano_municipio"]
    for group in GROUP_NAMES:
        subset = climate.loc[climate["grupo"] == group]
        winner = subset.loc[subset["rmse_kg_ha_ecofisiologico"].idxmin()]
        counts = subset["resultado_rmse_ecofisiologico"].value_counts()
        rows.append(
            {
                "grupo": group,
                "nome_grupo": GROUP_NAMES[group],
                "melhor_cenario": winner["cenario"],
                "melhor_configuracao": winner["configuracao"],
                "melhor_modelo": winner["modelo"],
                "rmse_basico_pareado_kg_ha": winner["rmse_kg_ha_basico"],
                "rmse_ecofisiologico_kg_ha": winner[
                    "rmse_kg_ha_ecofisiologico"
                ],
                "r2_ecofisiologico": winner["r2_ecofisiologico"],
                "delta_rmse_pareado_kg_ha": winner[
                    "delta_rmse_ecofisiologico_menos_basico_kg_ha"
                ],
                "comparacoes_com_melhora": int(counts.get("melhora", 0)),
                "comparacoes_com_piora": int(counts.get("piora", 0)),
                "comparacoes_sem_alteracao": int(counts.get("sem_alteracao", 0)),
            }
        )
    return pd.DataFrame(rows)


def generate_figure(metrics: pd.DataFrame) -> None:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    climate = metrics.loc[metrics["configuracao"] != "somente_ano_municipio"]
    scenarios = list(SCENARIO_NAMES)
    x = np.arange(len(GROUP_NAMES))
    width = 0.24

    figure, axis = plt.subplots(figsize=(15, 7))
    for offset, scenario in enumerate(scenarios):
        values = []
        for group in GROUP_NAMES:
            subset = climate.loc[
                (climate["grupo"] == group) & (climate["cenario"] == scenario)
            ]
            best_basic = float(subset["rmse_kg_ha_basico"].min())
            best_eco = float(subset["rmse_kg_ha_ecofisiologico"].min())
            values.append(best_eco - best_basic)
        positions = x + (offset - 1) * width
        axis.bar(
            positions,
            values,
            width,
            label=SCENARIO_NAMES[scenario],
        )

    axis.axhline(0, color="#333333", linewidth=1)
    axis.set_xticks(x, list(GROUP_NAMES.values()), rotation=25, ha="right")
    axis.set_ylabel("ΔRMSE do melhor resultado do cenário (kg/ha)")
    axis.set_title(
        "Atributos ecofisiológicos comparados ao clima mensal básico\n"
        "Valores negativos indicam menor erro"
    )
    axis.legend(title="Cenário")
    axis.grid(axis="y", alpha=0.3)
    figure.tight_layout()
    figure.savefig(
        FIGURE_DIR / "delta_rmse_grupos_ecofisiologicos.png",
        dpi=180,
        bbox_inches="tight",
    )
    plt.close(figure)


def format_decimal(value: float, places: int = 2) -> str:
    return f"{value:.{places}f}".replace(".", ",")


def municipal_baseline_rmse() -> float:
    baseline = pd.read_csv(BASELINE_METRICS_PATH)
    values = baseline.loc[baseline["modelo"] == "media_municipal", "rmse_kg_ha"]
    if len(values) != 3 or values.nunique() != 1:
        raise EcophysiologicalComparisonError(
            "O RMSE da média histórica municipal não é único nos três cenários."
        )
    return float(values.iloc[0])


def write_report(
    metrics: pd.DataFrame,
    predictions: pd.DataFrame,
    summary: pd.DataFrame,
) -> None:
    climate = metrics.loc[metrics["configuracao"] != "somente_ano_municipio"]
    table_rows: list[str] = []
    for group in GROUP_NAMES:
        group_rows = climate.loc[climate["grupo"] == group]
        eco_best = best_by_scenario(group_rows, "rmse_kg_ha_ecofisiologico")
        for _, row in eco_best.iterrows():
            scenario_rows = group_rows.loc[group_rows["cenario"] == row["cenario"]]
            basic_best = scenario_rows.loc[
                scenario_rows["rmse_kg_ha_basico"].idxmin()
            ]
            delta_minimum = (
                float(row["rmse_kg_ha_ecofisiologico"])
                - float(basic_best["rmse_kg_ha_basico"])
            )
            table_rows.append(
                "| "
                + " | ".join(
                    [
                        GROUP_NAMES[group],
                        SCENARIO_NAMES[str(row["cenario"])],
                        CONFIGURATION_NAMES[str(row["configuracao"])],
                        MODEL_NAMES[str(row["modelo"])],
                        format_decimal(float(row["rmse_kg_ha_ecofisiologico"])),
                        format_decimal(float(row["r2_ecofisiologico"]), 3),
                        format_decimal(float(basic_best["rmse_kg_ha_basico"])),
                        format_decimal(delta_minimum),
                    ]
                )
                + " |"
            )

    winner = climate.loc[climate["rmse_kg_ha_ecofisiologico"].idxmin()]
    winner_predictions = predictions.loc[
        (predictions["grupo"] == winner["grupo"])
        & (predictions["cenario"] == winner["cenario"])
        & (predictions["configuracao"] == winner["configuracao"])
        & (predictions["modelo"] == winner["modelo"])
    ]
    through_2023 = winner_predictions.loc[winner_predictions["ano"] < 2024]
    year_2024 = winner_predictions.loc[winner_predictions["ano"] == 2024]
    if len(through_2023) != 154 or len(year_2024) != 14:
        raise EcophysiologicalComparisonError(
            "O diagnóstico temporal do melhor resultado está incompleto."
        )
    rmse_basic_2023 = rmse_from_predictions(
        through_2023, "observado_basico", "predito_basico"
    )
    rmse_eco_2023 = rmse_from_predictions(
        through_2023, "observado_ecofisiologico", "predito_ecofisiologico"
    )
    rmse_basic_2024 = rmse_from_predictions(
        year_2024, "observado_basico", "predito_basico"
    )
    rmse_eco_2024 = rmse_from_predictions(
        year_2024, "observado_ecofisiologico", "predito_ecofisiologico"
    )
    annual_wins = 0
    for _, frame in winner_predictions.groupby("ano"):
        rmse_basic_year = rmse_from_predictions(
            frame, "observado_basico", "predito_basico"
        )
        rmse_eco_year = rmse_from_predictions(
            frame, "observado_ecofisiologico", "predito_ecofisiologico"
        )
        annual_wins += int(rmse_eco_year < rmse_basic_year)
    baseline_rmse = municipal_baseline_rmse()
    winner_rmse = float(winner["rmse_kg_ha_ecofisiologico"])

    summary_rows = []
    for _, row in summary.iterrows():
        summary_rows.append(
            "| "
            + " | ".join(
                [
                    str(row["nome_grupo"]),
                    SCENARIO_NAMES[str(row["melhor_cenario"])],
                    MODEL_NAMES[str(row["melhor_modelo"])],
                    format_decimal(float(row["rmse_ecofisiologico_kg_ha"])),
                    format_decimal(float(row["delta_rmse_pareado_kg_ha"])),
                    str(int(row["comparacoes_com_melhora"])),
                    str(int(row["comparacoes_com_piora"])),
                ]
            )
            + " |"
        )

    report = f"""# Comparação dos atributos ecofisiológicos

## Objetivo

Esta análise compara cada grupo de atributos derivados com o conjunto climático mensal básico obtido nos centroides municipais e com janela iniciada em outubro. Todos os grupos usam exatamente os mesmos municípios, anos, cenários, divisões temporais, modelos, grades de hiperparâmetros e métricas. Assim, a única diferença em cada par é a inclusão dos atributos do grupo avaliado.

Os atributos derivados são acrescentados às variáveis mensais básicas. A avaliação por grupos permite observar se cada família de atributos trouxe informação útil aos modelos. O conjunto `todos` verifica o efeito da inclusão simultânea das 24 variáveis criadas.

## Melhor resultado de cada grupo

| Grupo | Cenário | Modelo | RMSE (kg/ha) | ΔRMSE pareado (kg/ha) | Pares com melhora | Pares com piora |
|---|---|---|---:|---:|---:|---:|
{chr(10).join(summary_rows)}

As contagens consideram as 24 combinações que usam clima em cada grupo: três cenários, duas composições de entrada e quatro modelos. As 12 combinações de ano e município foram usadas como controle e produziram previsões idênticas em todos os conjuntos.

## Melhor resultado por cenário

| Grupo | Cenário | Entrada | Modelo | RMSE eco (kg/ha) | R² eco | Melhor RMSE básico (kg/ha) | Δ entre mínimos (kg/ha) |
|---|---|---|---|---:|---:|---:|---:|
{chr(10).join(table_rows)}

O melhor resultado ecofisiológico foi **{GROUP_NAMES[str(winner['grupo'])]}**, cenário **{SCENARIO_NAMES[str(winner['cenario'])]}**, entrada **{CONFIGURATION_NAMES[str(winner['configuracao'])]}** e modelo **{MODEL_NAMES[str(winner['modelo'])]}**: RMSE de **{format_decimal(winner_rmse)} kg/ha** e R² de **{format_decimal(float(winner['r2_ecofisiologico']), 3)}**. Para a mesma combinação de cenário, entrada e modelo, o conjunto básico obteve **{format_decimal(float(winner['rmse_kg_ha_basico']))} kg/ha**, resultando em ΔRMSE de **{format_decimal(float(winner['delta_rmse_ecofisiologico_menos_basico_kg_ha']))} kg/ha**.

Em relação à média histórica municipal (RMSE de {format_decimal(baseline_rmse)} kg/ha), o melhor resultado reduziu o erro em **{format_decimal(baseline_rmse - winner_rmse)} kg/ha**.

As duas somas de radiação são derivadas da mesma série usada para calcular as médias mensais básicas e podem ser reconstruídas, salvo o arredondamento, ponderando essas médias pela quantidade de dias. Elas reorganizam informação já disponível. No Ridge, acrescentar essas combinações lineares depois da padronização modifica a geometria dos atributos e o efeito da penalização L2. A melhora observada pode decorrer dessa nova representação e não demonstra que uma nova condição ambiental foi incorporada.

## Diagnóstico temporal do melhor resultado

Mantendo exatamente o grupo, cenário, entrada e modelo vencedores, o período de 2013 a 2023 apresentou RMSE de **{format_decimal(rmse_eco_2023)} kg/ha** com os atributos ecofisiológicos e **{format_decimal(rmse_basic_2023)} kg/ha** com o conjunto básico. Em 2024, os valores foram **{format_decimal(rmse_eco_2024)} kg/ha** e **{format_decimal(rmse_basic_2024)} kg/ha**, respectivamente. O grupo derivado teve menor RMSE em **{annual_wins} dos 12 anos** externos.

Essa separação verifica se o resultado agregado depende de 2024, ano que já havia alterado comparações anteriores. Ela não muda o protocolo nem remove o ano da avaliação principal.

## Interpretação metodológica

Os resultados por grupo são comparações exploratórias previamente definidas a partir dos temas do capítulo 2 do livro *Ecofisiologia da Soja*. Não foi montado posteriormente um subconjunto escolhendo variáveis individuais conforme o desempenho nos anos externos, pois isso usaria o conjunto de teste para selecionar atributos e tornaria a estimativa otimista. Uma futura seleção de atributos deverá ocorrer apenas dentro de cada conjunto de treinamento, em validação interna.

Valores negativos de ΔRMSE indicam melhora com os atributos derivados. A figura `figures/delta_rmse_grupos_ecofisiologicos.png` compara, em cada cenário, o menor RMSE de cada grupo com o menor RMSE do conjunto básico.
"""
    (COMPARISON_DIR / "relatorio_comparacao_ecofisiologica.md").write_text(
        report, encoding="utf-8"
    )


def main() -> None:
    basic = {
        METRICS_FILE: load_result(REFERENCE_DIR, METRICS_FILE),
        ANNUAL_METRICS_FILE: load_result(REFERENCE_DIR, ANNUAL_METRICS_FILE),
        PREDICTIONS_FILE: load_result(REFERENCE_DIR, PREDICTIONS_FILE),
        TUNING_FILE: load_result(REFERENCE_DIR, TUNING_FILE),
    }
    metric_frames = []
    annual_frames = []
    prediction_frames = []
    tuning_frames = []

    for group in GROUP_NAMES:
        directory = COMPARISON_DIR / group
        metric_frames.append(
            compare_metric_tables(
                basic[METRICS_FILE],
                load_result(directory, METRICS_FILE),
                group,
                by_year=False,
            )
        )
        annual_frames.append(
            compare_metric_tables(
                basic[ANNUAL_METRICS_FILE],
                load_result(directory, ANNUAL_METRICS_FILE),
                group,
                by_year=True,
            )
        )
        prediction_frames.append(
            compare_predictions(
                basic[PREDICTIONS_FILE],
                load_result(directory, PREDICTIONS_FILE),
                group,
            )
        )
        tuning_frames.append(
            compare_tuning(
                basic[TUNING_FILE],
                load_result(directory, TUNING_FILE),
                group,
            )
        )

    metrics = pd.concat(metric_frames, ignore_index=True)
    annual = pd.concat(annual_frames, ignore_index=True)
    predictions = pd.concat(prediction_frames, ignore_index=True)
    tuning = pd.concat(tuning_frames, ignore_index=True)
    summary = create_summary(metrics)

    COMPARISON_DIR.mkdir(parents=True, exist_ok=True)
    metrics.to_csv(COMPARISON_DIR / "comparacao_metricas.csv", index=False)
    annual.to_csv(COMPARISON_DIR / "comparacao_metricas_por_ano.csv", index=False)
    predictions.to_csv(COMPARISON_DIR / "comparacao_previsoes.csv", index=False)
    tuning.to_csv(COMPARISON_DIR / "comparacao_ajustes.csv", index=False)
    summary.to_csv(COMPARISON_DIR / "resumo_grupos.csv", index=False)
    generate_figure(metrics)
    write_report(metrics, predictions, summary)

    print(f"Comparações agregadas: {len(metrics)}")
    print(f"Comparações anuais: {len(annual)}")
    print(f"Previsões pareadas: {len(predictions)}")
    print(f"Ajustes pareados: {len(tuning)}")
    print(f"Saída: {COMPARISON_DIR}")


if __name__ == "__main__":
    main()

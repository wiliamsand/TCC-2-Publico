"""Compara resultados dos modelos com pontos manuais e centroides municipais."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile

os.environ.setdefault(
    "MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "tcc-passo-a-passo-matplotlib")
)

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from evaluate_baselines import REPORT_DIR
from evaluate_climate_models import (
    CONFIGURATION_NAMES,
    MODEL_NAMES,
    MODEL_ORDER,
    SCENARIO_NAMES,
)


COMPARISON_DIR = REPORT_DIR / "comparacao_espacial"
MANUAL_DIR = COMPARISON_DIR / "pontos_manuais"
CENTROID_DIR = COMPARISON_DIR / "centroides"
FIGURE_DIR = COMPARISON_DIR / "figures"

METRICS_FILE = "climate_model_metrics.csv"
ANNUAL_METRICS_FILE = "climate_model_metrics_by_year.csv"
PREDICTIONS_FILE = "climate_model_predictions.csv"
TUNING_FILE = "climate_model_tuning.csv"


class SpatialModelComparisonError(ValueError):
    """Indica inconsistência entre as avaliações espaciais."""


def load_result(directory: Path, filename: str) -> pd.DataFrame:
    path = directory / filename
    if not path.exists():
        raise FileNotFoundError(f"Resultado não encontrado: {path}")
    return pd.read_csv(path)


def compare_metric_tables(
    manual: pd.DataFrame,
    centroid: pd.DataFrame,
    by_year: bool,
) -> pd.DataFrame:
    keys = ["cenario", "configuracao", "modelo"]
    if by_year:
        keys.append("ano")
    required = {*keys, "n_previsoes", "rmse_kg_ha", "r2"}
    for source, frame in (("manual", manual), ("centroide", centroid)):
        missing = required.difference(frame.columns)
        if missing:
            raise SpatialModelComparisonError(
                f"Colunas ausentes nas métricas {source}: {sorted(missing)}."
            )
        if frame.duplicated(keys).any():
            raise SpatialModelComparisonError(
                f"Chaves duplicadas nas métricas {source}."
            )

    columns = [*keys, "n_previsoes", "rmse_kg_ha", "r2"]
    comparison = manual[columns].merge(
        centroid[columns],
        on=keys,
        how="inner",
        suffixes=("_manual", "_centroide"),
        validate="one_to_one",
    )
    if len(comparison) != len(manual) or len(comparison) != len(centroid):
        raise SpatialModelComparisonError("As tabelas de métricas não possuem as mesmas chaves.")
    if not (
        comparison["n_previsoes_manual"] == comparison["n_previsoes_centroide"]
    ).all():
        raise SpatialModelComparisonError("Quantidade de previsões divergente.")

    comparison["delta_rmse_centroide_menos_manual_kg_ha"] = (
        comparison["rmse_kg_ha_centroide"] - comparison["rmse_kg_ha_manual"]
    )
    comparison["delta_r2_centroide_menos_manual"] = (
        comparison["r2_centroide"] - comparison["r2_manual"]
    )
    tolerance = 1e-9
    delta = comparison["delta_rmse_centroide_menos_manual_kg_ha"]
    comparison["resultado_rmse_centroide"] = np.select(
        [delta < -tolerance, delta > tolerance],
        ["melhora", "piora"],
        default="sem_alteracao",
    )
    return comparison.sort_values(keys).reset_index(drop=True)


def compare_predictions(
    manual: pd.DataFrame,
    centroid: pd.DataFrame,
) -> pd.DataFrame:
    keys = ["cenario", "configuracao", "modelo", "ano", "municipio"]
    required = {*keys, "observado", "predito"}
    for source, frame in (("manual", manual), ("centroide", centroid)):
        missing = required.difference(frame.columns)
        if missing:
            raise SpatialModelComparisonError(
                f"Colunas ausentes nas previsões {source}: {sorted(missing)}."
            )
        if frame.duplicated(keys).any():
            raise SpatialModelComparisonError(
                f"Chaves duplicadas nas previsões {source}."
            )

    columns = [*keys, "observado", "predito"]
    comparison = manual[columns].merge(
        centroid[columns],
        on=keys,
        how="inner",
        suffixes=("_manual", "_centroide"),
        validate="one_to_one",
    )
    if len(comparison) != 6_048:
        raise SpatialModelComparisonError(
            f"Quantidade inesperada de previsões pareadas: {len(comparison)}."
        )
    if not np.array_equal(
        comparison["observado_manual"].to_numpy(),
        comparison["observado_centroide"].to_numpy(),
    ):
        raise SpatialModelComparisonError("Os valores observados divergem entre as fontes.")

    context = comparison.loc[
        comparison["configuracao"] == "somente_ano_municipio"
    ]
    if not np.array_equal(
        context["predito_manual"].to_numpy(),
        context["predito_centroide"].to_numpy(),
    ):
        raise SpatialModelComparisonError(
            "As previsões da configuração sem clima mudaram entre as fontes."
        )

    comparison["erro_absoluto_manual"] = (
        comparison["observado_manual"] - comparison["predito_manual"]
    ).abs()
    comparison["erro_absoluto_centroide"] = (
        comparison["observado_centroide"] - comparison["predito_centroide"]
    ).abs()
    comparison["delta_erro_absoluto_centroide_menos_manual"] = (
        comparison["erro_absoluto_centroide"]
        - comparison["erro_absoluto_manual"]
    )
    return comparison.sort_values(keys).reset_index(drop=True)


def best_by_scenario(metrics: pd.DataFrame, suffix: str) -> pd.DataFrame:
    renamed = metrics.rename(
        columns={
            f"rmse_kg_ha_{suffix}": "rmse_kg_ha",
            f"r2_{suffix}": "r2",
        }
    )
    return (
        renamed.sort_values("rmse_kg_ha")
        .groupby("cenario", as_index=False)
        .first()[["cenario", "configuracao", "modelo", "rmse_kg_ha", "r2"]]
    )


def generate_figure(metrics: pd.DataFrame) -> None:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    climate = metrics.loc[metrics["configuracao"] != "somente_ano_municipio"].copy()
    configurations = ["somente_clima", "clima_ano_municipio"]
    labels = [
        f"{MODEL_NAMES[model]}\n{CONFIGURATION_NAMES[configuration]}"
        for configuration in configurations
        for model in MODEL_ORDER
    ]
    x = np.arange(len(labels))

    figure, axes = plt.subplots(1, 3, figsize=(20, 6), sharey=True)
    for axis, scenario in zip(axes, SCENARIO_NAMES, strict=True):
        indexed = climate.loc[climate["cenario"] == scenario].set_index(
            ["configuracao", "modelo"]
        )
        values = np.array(
            [
                indexed.loc[
                    (configuration, model),
                    "delta_rmse_centroide_menos_manual_kg_ha",
                ]
                for configuration in configurations
                for model in MODEL_ORDER
            ],
            dtype=float,
        )
        colors = np.where(values < 0, "#3a7d44", np.where(values > 0, "#b44d4d", "#777777"))
        axis.bar(x, values, color=colors)
        axis.axhline(0, color="#333333", linewidth=1)
        axis.set_title(SCENARIO_NAMES[scenario], fontweight="bold")
        axis.set_xticks(x, labels, rotation=55, ha="right")
        axis.set_xlabel("Modelo e composição")
        axis.grid(axis="y", alpha=0.3)
    axes[0].set_ylabel("ΔRMSE centroide − manual (kg/ha)")
    figure.suptitle(
        "Efeito dos centroides nas combinações que utilizam clima\n"
        "Valores negativos indicam menor erro com centroides",
        fontsize=15,
    )
    figure.tight_layout()
    figure.savefig(
        FIGURE_DIR / "delta_rmse_centroides_vs_pontos_manuais.png",
        dpi=180,
        bbox_inches="tight",
    )
    plt.close(figure)


def format_decimal(value: float, places: int) -> str:
    return f"{value:.{places}f}".replace(".", ",")


def rmse_from_predictions(frame: pd.DataFrame, source: str) -> float:
    observed = frame[f"observado_{source}"].to_numpy(dtype=float)
    predicted = frame[f"predito_{source}"].to_numpy(dtype=float)
    return float(np.sqrt(np.mean((observed - predicted) ** 2)))


def sensitivity_diagnostic(
    predictions: pd.DataFrame,
    tuning: pd.DataFrame,
    scenario: str,
    configuration: str,
    model: str,
) -> dict[str, float | str]:
    subset = predictions.loc[
        (predictions["cenario"] == scenario)
        & (predictions["configuracao"] == configuration)
        & (predictions["modelo"] == model)
    ]
    through_2023 = subset.loc[subset["ano"] < 2024]
    year_2024 = subset.loc[subset["ano"] == 2024]
    if len(through_2023) != 154 or len(year_2024) != 14:
        raise SpatialModelComparisonError(
            f"Diagnóstico temporal incompleto para {scenario}, {configuration}, {model}."
        )
    selected = tuning.loc[
        (tuning["cenario"] == scenario)
        & (tuning["configuracao"] == configuration)
        & (tuning["modelo"] == model)
        & (tuning["ano_teste"] == 2024)
    ]
    if len(selected) != 1:
        raise SpatialModelComparisonError("Ajuste de 2024 ausente no diagnóstico.")
    row = selected.iloc[0]
    return {
        "rmse_manual_ate_2023": rmse_from_predictions(through_2023, "manual"),
        "rmse_centroide_ate_2023": rmse_from_predictions(through_2023, "centroide"),
        "rmse_manual_2024": rmse_from_predictions(year_2024, "manual"),
        "rmse_centroide_2024": rmse_from_predictions(year_2024, "centroide"),
        "parametros_manual_2024": str(row["melhores_parametros_manual"]),
        "parametros_centroide_2024": str(row["melhores_parametros_centroide"]),
    }


def write_report(
    metrics: pd.DataFrame,
    predictions: pd.DataFrame,
    tuning: pd.DataFrame,
) -> None:
    best_manual = best_by_scenario(metrics, "manual").set_index("cenario")
    best_centroid = best_by_scenario(metrics, "centroide").set_index("cenario")
    climate = metrics.loc[metrics["configuracao"] != "somente_ano_municipio"]
    counts = climate["resultado_rmse_centroide"].value_counts()
    improved = int(counts.get("melhora", 0))
    worsened = int(counts.get("piora", 0))
    unchanged = int(counts.get("sem_alteracao", 0))

    best_manual_overall = best_manual.loc[best_manual["rmse_kg_ha"].idxmin()]
    best_centroid_overall = best_centroid.loc[best_centroid["rmse_kg_ha"].idxmin()]
    overall_delta = (
        float(best_centroid_overall["rmse_kg_ha"])
        - float(best_manual_overall["rmse_kg_ha"])
    )
    overall_improvement_percent = -overall_delta / float(
        best_manual_overall["rmse_kg_ha"]
    ) * 100

    best_centroid_scenario = str(best_centroid["rmse_kg_ha"].idxmin())
    best_centroid_row = best_centroid.loc[best_centroid_scenario]
    best_diagnostic = sensitivity_diagnostic(
        predictions,
        tuning,
        best_centroid_scenario,
        str(best_centroid_row["configuracao"]),
        str(best_centroid_row["modelo"]),
    )
    largest_gain = climate.loc[
        climate["delta_rmse_centroide_menos_manual_kg_ha"].idxmin()
    ]
    largest_gain_diagnostic = sensitivity_diagnostic(
        predictions,
        tuning,
        str(largest_gain["cenario"]),
        str(largest_gain["configuracao"]),
        str(largest_gain["modelo"]),
    )

    lines = [
        "# Comparação dos modelos: pontos manuais e centroides",
        "",
        "Os mesmos quatro modelos, três composições de entrada, grades de "
        "hiperparâmetros, 12 folds externos, quatro validações internas, métricas e "
        "semente foram aplicados aos dois conjuntos. A única diferença entre os "
        "datasets é a série climática associada a Boa Vista do Incra e Quinze de "
        "Novembro.",
        "",
        "## Melhores resultados de cada fonte",
        "",
        "| Cenário | Ponto manual: modelo e composição | RMSE | R² | "
        "Centroide: modelo e composição | RMSE | R² | ΔRMSE |",
        "|---|---|---:|---:|---|---:|---:|---:|",
    ]
    for scenario in SCENARIO_NAMES:
        manual = best_manual.loc[scenario]
        centroid = best_centroid.loc[scenario]
        delta = float(centroid["rmse_kg_ha"]) - float(manual["rmse_kg_ha"])
        lines.append(
            f"| {SCENARIO_NAMES[scenario]} | {MODEL_NAMES[str(manual['modelo'])]} — "
            f"{CONFIGURATION_NAMES[str(manual['configuracao'])]} | "
            f"{format_decimal(float(manual['rmse_kg_ha']), 2)} | "
            f"{format_decimal(float(manual['r2']), 4)} | "
            f"{MODEL_NAMES[str(centroid['modelo'])]} — "
            f"{CONFIGURATION_NAMES[str(centroid['configuracao'])]} | "
            f"{format_decimal(float(centroid['rmse_kg_ha']), 2)} | "
            f"{format_decimal(float(centroid['r2']), 4)} | "
            f"{format_decimal(delta, 2)} |"
        )

    lines.extend(
        [
            "",
            "O ΔRMSE é calculado como centroide menos ponto manual; valores negativos "
            "indicam melhora com os centroides.",
            "",
            f"Entre as 24 combinações que usam clima, os centroides reduziram o RMSE "
            f"em {improved}, aumentaram em {worsened} e não alteraram em {unchanged}. "
            "As 12 combinações de ano e município produziram previsões exatamente "
            "iguais, conforme esperado.",
            "",
            "Como houve mais pioras que melhoras entre as combinações climáticas, a "
            "mudança para centroides não produziu um ganho preditivo consistente entre "
            "modelos e cenários.",
            "",
            "O melhor resultado geral dos pontos manuais teve RMSE de "
            f"{format_decimal(float(best_manual_overall['rmse_kg_ha']), 2)} kg/ha; "
            "o melhor resultado geral dos centroides teve RMSE de "
            f"{format_decimal(float(best_centroid_overall['rmse_kg_ha']), 2)} kg/ha. "
            f"A diferença entre esses dois mínimos foi {format_decimal(overall_delta, 2)} "
            f"kg/ha, equivalente a {format_decimal(overall_improvement_percent, 2)}% "
            "de redução.",
            "",
            "![Diferença de RMSE](figures/delta_rmse_centroides_vs_pontos_manuais.png)",
            "",
            "## Sensibilidade ao ano de 2024",
            "",
            "No melhor resultado geral dos centroides, a avaliação de 2013–2023 "
            "produziu RMSE de "
            f"{format_decimal(float(best_diagnostic['rmse_manual_ate_2023']), 2)} kg/ha "
            "com pontos manuais e "
            f"{format_decimal(float(best_diagnostic['rmse_centroide_ate_2023']), 2)} "
            "kg/ha com centroides. Em 2024, os valores foram "
            f"{format_decimal(float(best_diagnostic['rmse_manual_2024']), 2)} e "
            f"{format_decimal(float(best_diagnostic['rmse_centroide_2024']), 2)} kg/ha, "
            "respectivamente. Portanto, a pequena melhora agregada de 2013–2024 "
            "depende do resultado favorável do último ano.",
            "",
            "A maior melhora pareada ocorreu no Ridge com clima, ano e município na "
            "safra completa. No fold de 2024, os parâmetros escolhidos mudaram de "
            f"`{largest_gain_diagnostic['parametros_manual_2024']}` para "
            f"`{largest_gain_diagnostic['parametros_centroide_2024']}`. O RMSE anual "
            "passou de "
            f"{format_decimal(float(largest_gain_diagnostic['rmse_manual_2024']), 2)} "
            "para "
            f"{format_decimal(float(largest_gain_diagnostic['rmse_centroide_2024']), 2)} "
            "kg/ha. Considerando somente 2013–2023 como diagnóstico, os valores são "
            f"{format_decimal(float(largest_gain_diagnostic['rmse_manual_ate_2023']), 2)} "
            "e "
            f"{format_decimal(float(largest_gain_diagnostic['rmse_centroide_ate_2023']), 2)} "
            "kg/ha; nesse recorte, os centroides são piores.",
            "",
            "A retirada de 2024 é uma análise posterior de sensibilidade e não "
            "substitui as métricas principais calculadas sobre 2013–2024. Ela mostra "
            "que a escolha interna da regularização pode amplificar uma pequena "
            "alteração nas entradas climáticas.",
            "",
            "## Interpretação",
            "",
            "A tabela `comparacao_metricas.csv` contém a comparação pareada de todas "
            "as 36 combinações. As métricas anuais e as 6.048 previsões alinhadas estão "
            "nos arquivos complementares. A escolha espacial será fundamentada pelo "
            "conjunto dessas diferenças e pela reprodutibilidade da coordenada, sem "
            "interpretar uma variação pequena de uma única combinação isoladamente.",
            "",
        ]
    )
    (COMPARISON_DIR / "relatorio_comparacao_modelos_espaciais.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )


def write_csv(path: Path, frame: pd.DataFrame) -> None:
    frame.to_csv(path, index=False, encoding="utf-8", float_format="%.6f")


def main() -> None:
    manual_metrics = load_result(MANUAL_DIR, METRICS_FILE)
    centroid_metrics = load_result(CENTROID_DIR, METRICS_FILE)
    manual_annual = load_result(MANUAL_DIR, ANNUAL_METRICS_FILE)
    centroid_annual = load_result(CENTROID_DIR, ANNUAL_METRICS_FILE)
    manual_predictions = load_result(MANUAL_DIR, PREDICTIONS_FILE)
    centroid_predictions = load_result(CENTROID_DIR, PREDICTIONS_FILE)
    manual_tuning = load_result(MANUAL_DIR, TUNING_FILE)
    centroid_tuning = load_result(CENTROID_DIR, TUNING_FILE)

    metrics = compare_metric_tables(manual_metrics, centroid_metrics, by_year=False)
    annual = compare_metric_tables(manual_annual, centroid_annual, by_year=True)
    predictions = compare_predictions(manual_predictions, centroid_predictions)
    tuning_keys = ["cenario", "configuracao", "modelo", "ano_teste"]
    tuning = manual_tuning[
        [*tuning_keys, "melhores_parametros"]
    ].merge(
        centroid_tuning[[*tuning_keys, "melhores_parametros"]],
        on=tuning_keys,
        suffixes=("_manual", "_centroide"),
        validate="one_to_one",
    )
    if len(tuning) != 432:
        raise SpatialModelComparisonError("Comparação de hiperparâmetros incompleta.")

    COMPARISON_DIR.mkdir(parents=True, exist_ok=True)
    write_csv(COMPARISON_DIR / "comparacao_metricas.csv", metrics)
    write_csv(COMPARISON_DIR / "comparacao_metricas_por_ano.csv", annual)
    write_csv(COMPARISON_DIR / "comparacao_previsoes.csv", predictions)
    generate_figure(metrics)
    write_report(metrics, predictions, tuning)

    climate = metrics.loc[metrics["configuracao"] != "somente_ano_municipio"]
    print(f"Combinações climáticas comparadas: {len(climate)}")
    print(climate["resultado_rmse_centroide"].value_counts().to_dict())
    print(f"Relatório: {COMPARISON_DIR / 'relatorio_comparacao_modelos_espaciais.md'}")


if __name__ == "__main__":
    try:
        main()
    except SpatialModelComparisonError as error:
        raise SystemExit(f"Erro de validação: {error}") from error

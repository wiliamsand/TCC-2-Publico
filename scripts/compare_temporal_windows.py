"""Compara as janelas climáticas iniciadas em maio e outubro."""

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


MAY_DIR = REPORT_DIR / "comparacao_espacial" / "centroides"
OCTOBER_DIR = REPORT_DIR / "comparacao_janelas" / "centroides" / "outubro"
COMPARISON_DIR = REPORT_DIR / "comparacao_janelas"
FIGURE_DIR = COMPARISON_DIR / "figures"

METRICS_FILE = "climate_model_metrics.csv"
ANNUAL_METRICS_FILE = "climate_model_metrics_by_year.csv"
PREDICTIONS_FILE = "climate_model_predictions.csv"
TUNING_FILE = "climate_model_tuning.csv"
BASELINE_METRICS_PATH = REPORT_DIR / "baseline_metrics.csv"

EXPECTED_METRICS = 36
EXPECTED_ANNUAL_METRICS = 432
EXPECTED_PREDICTIONS = 6_048
EXPECTED_TUNING = 432


class TemporalWindowComparisonError(ValueError):
    """Indica inconsistência entre as avaliações das janelas."""


def load_result(directory: Path, filename: str) -> pd.DataFrame:
    path = directory / filename
    if not path.exists():
        raise FileNotFoundError(f"Resultado não encontrado: {path}")
    return pd.read_csv(path)


def compare_metric_tables(
    may: pd.DataFrame,
    october: pd.DataFrame,
    *,
    by_year: bool,
) -> pd.DataFrame:
    keys = ["cenario", "configuracao", "modelo"]
    if by_year:
        keys.append("ano")
    required = {*keys, "n_previsoes", "rmse_kg_ha", "r2"}
    for window, frame in (("maio", may), ("outubro", october)):
        missing = required.difference(frame.columns)
        if missing:
            raise TemporalWindowComparisonError(
                f"Colunas ausentes nas métricas de {window}: {sorted(missing)}."
            )
        if frame.duplicated(keys).any():
            raise TemporalWindowComparisonError(
                f"Chaves duplicadas nas métricas de {window}."
            )

    columns = [*keys, "n_previsoes", "rmse_kg_ha", "r2"]
    comparison = may[columns].merge(
        october[columns],
        on=keys,
        how="inner",
        suffixes=("_maio", "_outubro"),
        validate="one_to_one",
    )
    if len(comparison) != len(may) or len(comparison) != len(october):
        raise TemporalWindowComparisonError(
            "As tabelas de métricas não possuem as mesmas chaves."
        )
    if not (
        comparison["n_previsoes_maio"] == comparison["n_previsoes_outubro"]
    ).all():
        raise TemporalWindowComparisonError("Quantidade de previsões divergente.")

    comparison["delta_rmse_outubro_menos_maio_kg_ha"] = (
        comparison["rmse_kg_ha_outubro"] - comparison["rmse_kg_ha_maio"]
    )
    comparison["delta_r2_outubro_menos_maio"] = (
        comparison["r2_outubro"] - comparison["r2_maio"]
    )
    tolerance = 1e-9
    delta = comparison["delta_rmse_outubro_menos_maio_kg_ha"]
    comparison["resultado_rmse_outubro"] = np.select(
        [delta < -tolerance, delta > tolerance],
        ["melhora", "piora"],
        default="sem_alteracao",
    )
    return comparison.sort_values(keys).reset_index(drop=True)


def compare_predictions(may: pd.DataFrame, october: pd.DataFrame) -> pd.DataFrame:
    keys = ["cenario", "configuracao", "modelo", "ano", "municipio"]
    required = {*keys, "observado", "predito"}
    for window, frame in (("maio", may), ("outubro", october)):
        missing = required.difference(frame.columns)
        if missing:
            raise TemporalWindowComparisonError(
                f"Colunas ausentes nas previsões de {window}: {sorted(missing)}."
            )
        if frame.duplicated(keys).any():
            raise TemporalWindowComparisonError(
                f"Chaves duplicadas nas previsões de {window}."
            )

    columns = [*keys, "observado", "predito"]
    comparison = may[columns].merge(
        october[columns],
        on=keys,
        how="inner",
        suffixes=("_maio", "_outubro"),
        validate="one_to_one",
    )
    if len(comparison) != EXPECTED_PREDICTIONS:
        raise TemporalWindowComparisonError(
            f"Quantidade inesperada de previsões pareadas: {len(comparison)}."
        )
    if not np.array_equal(
        comparison["observado_maio"].to_numpy(),
        comparison["observado_outubro"].to_numpy(),
    ):
        raise TemporalWindowComparisonError(
            "Os valores observados divergem entre as janelas."
        )

    context = comparison.loc[
        comparison["configuracao"] == "somente_ano_municipio"
    ]
    if not np.array_equal(
        context["predito_maio"].to_numpy(),
        context["predito_outubro"].to_numpy(),
    ):
        raise TemporalWindowComparisonError(
            "As previsões da configuração sem clima mudaram entre as janelas."
        )

    comparison["erro_absoluto_maio"] = (
        comparison["observado_maio"] - comparison["predito_maio"]
    ).abs()
    comparison["erro_absoluto_outubro"] = (
        comparison["observado_outubro"] - comparison["predito_outubro"]
    ).abs()
    comparison["delta_erro_absoluto_outubro_menos_maio"] = (
        comparison["erro_absoluto_outubro"] - comparison["erro_absoluto_maio"]
    )
    return comparison.sort_values(keys).reset_index(drop=True)


def compare_tuning(may: pd.DataFrame, october: pd.DataFrame) -> pd.DataFrame:
    keys = ["cenario", "configuracao", "modelo", "ano_teste"]
    columns = [
        *keys,
        "anos_validacao_interna",
        "n_candidatos",
        "rmse_validacao_interna_kg_ha",
        "melhores_parametros",
    ]
    for window, frame in (("maio", may), ("outubro", october)):
        missing = set(columns).difference(frame.columns)
        if missing:
            raise TemporalWindowComparisonError(
                f"Colunas ausentes nos ajustes de {window}: {sorted(missing)}."
            )
        if frame.duplicated(keys).any():
            raise TemporalWindowComparisonError(
                f"Chaves duplicadas nos ajustes de {window}."
            )
    comparison = may[columns].merge(
        october[columns],
        on=keys,
        how="inner",
        suffixes=("_maio", "_outubro"),
        validate="one_to_one",
    )
    if len(comparison) != EXPECTED_TUNING:
        raise TemporalWindowComparisonError(
            f"Quantidade inesperada de ajustes pareados: {len(comparison)}."
        )
    if not (
        comparison["anos_validacao_interna_maio"]
        == comparison["anos_validacao_interna_outubro"]
    ).all():
        raise TemporalWindowComparisonError(
            "Os anos das validações internas divergem entre as janelas."
        )
    if not (
        comparison["n_candidatos_maio"] == comparison["n_candidatos_outubro"]
    ).all():
        raise TemporalWindowComparisonError(
            "As quantidades de hiperparâmetros divergem entre as janelas."
        )
    return comparison.sort_values(keys).reset_index(drop=True)


def best_by_scenario(metrics: pd.DataFrame, suffix: str) -> pd.DataFrame:
    renamed = metrics.rename(
        columns={f"rmse_kg_ha_{suffix}": "rmse_kg_ha", f"r2_{suffix}": "r2"}
    )
    return (
        renamed.sort_values("rmse_kg_ha")
        .groupby("cenario", as_index=False)
        .first()[["cenario", "configuracao", "modelo", "rmse_kg_ha", "r2"]]
    )


def rmse_from_predictions(frame: pd.DataFrame, suffix: str) -> float:
    observed = frame[f"observado_{suffix}"].to_numpy(dtype=float)
    predicted = frame[f"predito_{suffix}"].to_numpy(dtype=float)
    return float(np.sqrt(np.mean((observed - predicted) ** 2)))


def generate_figure(metrics: pd.DataFrame) -> None:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    climate = metrics.loc[metrics["configuracao"] != "somente_ano_municipio"]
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
                    "delta_rmse_outubro_menos_maio_kg_ha",
                ]
                for configuration in configurations
                for model in MODEL_ORDER
            ],
            dtype=float,
        )
        colors = np.where(
            values < 0,
            "#3a7d44",
            np.where(values > 0, "#b44d4d", "#777777"),
        )
        axis.bar(x, values, color=colors)
        axis.axhline(0, color="#333333", linewidth=1)
        axis.set_title(SCENARIO_NAMES[scenario], fontweight="bold")
        axis.set_xticks(x, labels, rotation=55, ha="right")
        axis.set_xlabel("Modelo e composição")
        axis.grid(axis="y", alpha=0.3)
    axes[0].set_ylabel("ΔRMSE outubro − maio (kg/ha)")
    figure.suptitle(
        "Efeito da retirada dos meses de maio a setembro\n"
        "Valores negativos indicam menor erro com início em outubro",
        fontsize=15,
    )
    figure.tight_layout()
    figure.savefig(
        FIGURE_DIR / "delta_rmse_outubro_vs_maio.png",
        dpi=180,
        bbox_inches="tight",
    )
    plt.close(figure)


def format_decimal(value: float, places: int) -> str:
    return f"{value:.{places}f}".replace(".", ",")


def load_municipal_baseline_rmse() -> float:
    baseline = pd.read_csv(BASELINE_METRICS_PATH)
    rows = baseline.loc[baseline["modelo"] == "media_municipal", "rmse_kg_ha"]
    if len(rows) != 3 or rows.nunique() != 1:
        raise TemporalWindowComparisonError(
            "O RMSE da média histórica municipal não é único nos três cenários."
        )
    return float(rows.iloc[0])


def write_report(metrics: pd.DataFrame, predictions: pd.DataFrame) -> None:
    best_may = best_by_scenario(metrics, "maio").set_index("cenario")
    best_october = best_by_scenario(metrics, "outubro").set_index("cenario")
    climate = metrics.loc[metrics["configuracao"] != "somente_ano_municipio"]
    counts = climate["resultado_rmse_outubro"].value_counts()
    improved = int(counts.get("melhora", 0))
    worsened = int(counts.get("piora", 0))
    unchanged = int(counts.get("sem_alteracao", 0))

    best_october_scenario = str(best_october["rmse_kg_ha"].idxmin())
    best_october_row = best_october.loc[best_october_scenario]
    paired_best = metrics.loc[
        (metrics["cenario"] == best_october_scenario)
        & (metrics["configuracao"] == best_october_row["configuracao"])
        & (metrics["modelo"] == best_october_row["modelo"])
    ].iloc[0]
    best_delta = float(paired_best["delta_rmse_outubro_menos_maio_kg_ha"])
    best_improvement_percent = -best_delta / float(
        paired_best["rmse_kg_ha_maio"]
    ) * 100
    baseline_rmse = load_municipal_baseline_rmse()
    baseline_reduction = baseline_rmse - float(paired_best["rmse_kg_ha_outubro"])
    baseline_reduction_percent = baseline_reduction / baseline_rmse * 100

    best_predictions = predictions.loc[
        (predictions["cenario"] == best_october_scenario)
        & (predictions["configuracao"] == best_october_row["configuracao"])
        & (predictions["modelo"] == best_october_row["modelo"])
    ]
    through_2023 = best_predictions.loc[best_predictions["ano"] < 2024]
    year_2024 = best_predictions.loc[best_predictions["ano"] == 2024]
    if len(through_2023) != 154 or len(year_2024) != 14:
        raise TemporalWindowComparisonError(
            "Diagnóstico temporal incompleto para o melhor resultado de outubro."
        )
    may_through_2023 = rmse_from_predictions(through_2023, "maio")
    october_through_2023 = rmse_from_predictions(through_2023, "outubro")
    may_2024 = rmse_from_predictions(year_2024, "maio")
    october_2024 = rmse_from_predictions(year_2024, "outubro")

    annual_best = (
        best_predictions.groupby("ano", sort=True)
        .apply(
            lambda frame: pd.Series(
                {
                    "rmse_maio": rmse_from_predictions(frame, "maio"),
                    "rmse_outubro": rmse_from_predictions(frame, "outubro"),
                }
            ),
            include_groups=False,
        )
        .reset_index()
    )
    annual_best["delta"] = annual_best["rmse_outubro"] - annual_best["rmse_maio"]
    annual_improvements = int((annual_best["delta"] < -1e-9).sum())
    annual_worsenings = int((annual_best["delta"] > 1e-9).sum())

    worsened_rows = climate.loc[climate["resultado_rmse_outubro"] == "piora"]

    lines = [
        "# Comparação das janelas climáticas iniciadas em maio e outubro",
        "",
        "Foram usados os dados dos centroides municipais nas duas janelas. A "
        "janela de outubro remove maio, junho, julho, agosto e setembro e preserva "
        "as mesmas observações município–safra, os cortes finais, os quatro modelos, "
        "as três composições de entrada, as grades de hiperparâmetros, os 12 folds "
        "externos, as quatro validações internas, a semente e as métricas. Neste "
        "experimento, o nome `safra completa` identifica o corte final em abril; "
        "para a janela de outubro, a entrada desse cenário cobre outubro–abril.",
        "",
        "## Melhores resultados por cenário",
        "",
        "| Cenário | Maio: modelo e composição | RMSE | R² | "
        "Outubro: modelo e composição | RMSE | R² | ΔRMSE entre os mínimos |",
        "|---|---|---:|---:|---|---:|---:|---:|",
    ]
    for scenario in SCENARIO_NAMES:
        may = best_may.loc[scenario]
        october = best_october.loc[scenario]
        delta = float(october["rmse_kg_ha"]) - float(may["rmse_kg_ha"])
        lines.append(
            f"| {SCENARIO_NAMES[scenario]} | {MODEL_NAMES[str(may['modelo'])]} — "
            f"{CONFIGURATION_NAMES[str(may['configuracao'])]} | "
            f"{format_decimal(float(may['rmse_kg_ha']), 2)} | "
            f"{format_decimal(float(may['r2']), 4)} | "
            f"{MODEL_NAMES[str(october['modelo'])]} — "
            f"{CONFIGURATION_NAMES[str(october['configuracao'])]} | "
            f"{format_decimal(float(october['rmse_kg_ha']), 2)} | "
            f"{format_decimal(float(october['r2']), 4)} | "
            f"{format_decimal(delta, 2)} |"
        )

    lines.extend(
        [
            "",
            "O ΔRMSE da tabela compara o menor erro de cada janela. A comparação "
            "pareada abaixo mantém cenário, composição e algoritmo.",
            "",
            f"Entre as 24 combinações que usam clima, iniciar em outubro reduziu o "
            f"RMSE em {improved}, aumentou em {worsened} e não alterou em {unchanged}. "
            "As 12 combinações de ano e município produziram previsões exatamente "
            "iguais, pois não usam os meses climáticos.",
            "",
            "![Diferença de RMSE](figures/delta_rmse_outubro_vs_maio.png)",
            "",
            "## Melhor resultado e sensibilidade temporal",
            "",
            f"O melhor resultado de outubro foi {MODEL_NAMES[str(best_october_row['modelo'])]} "
            f"com {CONFIGURATION_NAMES[str(best_october_row['configuracao'])].lower()} "
            f"no cenário {SCENARIO_NAMES[best_october_scenario].lower()}: RMSE de "
            f"{format_decimal(float(paired_best['rmse_kg_ha_outubro']), 2)} kg/ha e "
            f"R² de {format_decimal(float(paired_best['r2_outubro']), 4)}. A mesma "
            "combinação iniciada em maio apresentou RMSE de "
            f"{format_decimal(float(paired_best['rmse_kg_ha_maio']), 2)} kg/ha e R² "
            f"de {format_decimal(float(paired_best['r2_maio']), 4)}. A redução foi de "
            f"{format_decimal(-best_delta, 2)} kg/ha, equivalente a "
            f"{format_decimal(best_improvement_percent, 2)}%.",
            "",
            "Em relação à média histórica municipal, cujo RMSE é "
            f"{format_decimal(baseline_rmse, 2)} kg/ha, "
            f"o melhor resultado de outubro reduziu o erro em "
            f"{format_decimal(baseline_reduction, 2)} kg/ha ou "
            f"{format_decimal(baseline_reduction_percent, 2)}%.",
            "",
            "Como diagnóstico de sensibilidade, ao retirar 2024 a mesma combinação "
            "obteve RMSE de "
            f"{format_decimal(may_through_2023, 2)} kg/ha com início em maio e "
            f"{format_decimal(october_through_2023, 2)} kg/ha com início em outubro, "
            "uma redução de "
            f"{format_decimal(may_through_2023 - october_through_2023, 2)} kg/ha. "
            "Em 2024, os RMSEs foram "
            f"{format_decimal(may_2024, 2)} e {format_decimal(october_2024, 2)} kg/ha, "
            "respectivamente. Outubro melhorou o RMSE anual em "
            f"{annual_improvements} dos 12 anos e piorou em {annual_worsenings}. "
            "Assim, o ganho agregado não depende somente de 2024, embora varie "
            "entre as safras.",
            "",
            "## Exceções e decisão",
            "",
        ]
    )
    if worsened_rows.empty:
        lines.append("Nenhuma combinação climática apresentou piora com outubro.")
    else:
        for _, row in worsened_rows.iterrows():
            lines.append(
                f"A exceção foi {MODEL_NAMES[str(row['modelo'])]} com "
                f"{CONFIGURATION_NAMES[str(row['configuracao'])].lower()} no cenário "
                f"{SCENARIO_NAMES[str(row['cenario'])].lower()}: o RMSE aumentou de "
                f"{format_decimal(float(row['rmse_kg_ha_maio']), 2)} para "
                f"{format_decimal(float(row['rmse_kg_ha_outubro']), 2)} kg/ha."
            )
    lines.extend(
        [
            "",
            "A janela iniciada em outubro será a referência para a etapa de "
            f"indicadores ecofisiológicos. A decisão se apoia na melhora de "
            f"{improved} das {len(climate)} "
            "comparações climáticas, no menor resultado agregado e na persistência "
            "do ganho quando 2024 é retirado do diagnóstico. Essa escolha não define "
            "o modelo final.",
            "",
            "As 36 métricas pareadas, as 432 métricas anuais, as 6.048 previsões e "
            "os 432 registros de ajuste alinhados estão nos arquivos CSV deste "
            "diretório.",
            "",
        ]
    )
    (COMPARISON_DIR / "relatorio_comparacao_janelas.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )


def write_csv(path: Path, frame: pd.DataFrame) -> None:
    frame.to_csv(path, index=False, encoding="utf-8", float_format="%.6f")


def main() -> None:
    may_metrics = load_result(MAY_DIR, METRICS_FILE)
    october_metrics = load_result(OCTOBER_DIR, METRICS_FILE)
    may_annual = load_result(MAY_DIR, ANNUAL_METRICS_FILE)
    october_annual = load_result(OCTOBER_DIR, ANNUAL_METRICS_FILE)
    may_predictions = load_result(MAY_DIR, PREDICTIONS_FILE)
    october_predictions = load_result(OCTOBER_DIR, PREDICTIONS_FILE)
    may_tuning = load_result(MAY_DIR, TUNING_FILE)
    october_tuning = load_result(OCTOBER_DIR, TUNING_FILE)

    metrics = compare_metric_tables(may_metrics, october_metrics, by_year=False)
    annual = compare_metric_tables(may_annual, october_annual, by_year=True)
    predictions = compare_predictions(may_predictions, october_predictions)
    tuning = compare_tuning(may_tuning, october_tuning)
    if len(metrics) != EXPECTED_METRICS:
        raise TemporalWindowComparisonError(
            f"Quantidade inesperada de métricas agregadas: {len(metrics)}."
        )
    if len(annual) != EXPECTED_ANNUAL_METRICS:
        raise TemporalWindowComparisonError(
            f"Quantidade inesperada de métricas anuais: {len(annual)}."
        )

    COMPARISON_DIR.mkdir(parents=True, exist_ok=True)
    write_csv(COMPARISON_DIR / "comparacao_metricas_maio_outubro.csv", metrics)
    write_csv(
        COMPARISON_DIR / "comparacao_metricas_por_ano_maio_outubro.csv", annual
    )
    write_csv(COMPARISON_DIR / "comparacao_previsoes_maio_outubro.csv", predictions)
    write_csv(COMPARISON_DIR / "comparacao_ajustes_maio_outubro.csv", tuning)
    generate_figure(metrics)
    write_report(metrics, predictions)

    climate = metrics.loc[metrics["configuracao"] != "somente_ano_municipio"]
    print(f"Combinações climáticas comparadas: {len(climate)}")
    print(climate["resultado_rmse_outubro"].value_counts().to_dict())
    print(f"Relatório: {COMPARISON_DIR / 'relatorio_comparacao_janelas.md'}")


if __name__ == "__main__":
    try:
        main()
    except TemporalWindowComparisonError as error:
        raise SystemExit(f"Erro de validação: {error}") from error

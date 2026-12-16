"""Aplica o protocolo temporal e avalia baselines históricos."""

from __future__ import annotations

import csv
import math
from collections import defaultdict
from collections.abc import Mapping
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
REPORT_DIR = PROJECT_ROOT / "reports" / "modeling"

SCENARIOS = {
    "ate_janeiro": PROCESSED_DIR / "dataset_ate_janeiro.csv",
    "ate_fevereiro": PROCESSED_DIR / "dataset_ate_fevereiro.csv",
    "safra_completa": PROCESSED_DIR / "dataset_safra_completa.csv",
}
SCENARIO_NAMES = {
    "ate_janeiro": "Até janeiro",
    "ate_fevereiro": "Até fevereiro",
    "safra_completa": "Safra completa",
}
MODEL_NAMES = {
    "media_regional": "Média histórica regional",
    "media_municipal": "Média histórica municipal",
    "tendencia_regional": "Tendência linear regional",
    "tendencia_municipal": "Tendência linear com efeito municipal",
}

TARGET = "rendimento_medio_kg_ha"
INITIAL_TRAIN_END = 2012
FIRST_TEST_YEAR = INITIAL_TRAIN_END + 1
EXPECTED_YEARS = tuple(range(2001, 2025))
EXPECTED_MUNICIPALITIES = 14


class DataValidationError(ValueError):
    """Indica inconsistência nos datasets processados."""


def load_datasets(
    scenario_paths: Mapping[str, Path] | None = None,
) -> dict[str, list[dict[str, str]]]:
    datasets: dict[str, list[dict[str, str]]] = {}
    reference_keys: list[tuple[int, str]] | None = None
    reference_targets: dict[tuple[int, str], float] | None = None

    paths = SCENARIOS if scenario_paths is None else scenario_paths
    if set(paths) != set(SCENARIOS):
        raise DataValidationError(
            f"Cenários inesperados: {sorted(paths)}. "
            f"Esperados: {sorted(SCENARIOS)}."
        )

    for scenario, path in paths.items():
        with path.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames is None:
                raise DataValidationError(f"Arquivo sem cabeçalho: {path}")
            required = {"ano", "municipio", TARGET}
            if not required.issubset(reader.fieldnames):
                raise DataValidationError(
                    f"Colunas obrigatórias ausentes em {path}: "
                    f"{sorted(required - set(reader.fieldnames))}"
                )
            rows = list(reader)

        keys: list[tuple[int, str]] = []
        targets: dict[tuple[int, str], float] = {}
        for line_number, row in enumerate(rows, start=2):
            try:
                year = int(row["ano"])
                observed = float(row[TARGET])
            except (TypeError, ValueError) as error:
                raise DataValidationError(
                    f"Ano ou alvo inválido em {path}, linha {line_number}."
                ) from error
            municipality = row["municipio"].strip()
            key = (year, municipality)
            if key in targets:
                raise DataValidationError(f"Chave duplicada em {path}: {key}")
            if not math.isfinite(observed):
                raise DataValidationError(f"Alvo não finito em {path}: {key}")
            keys.append(key)
            targets[key] = observed

        years = tuple(sorted({year for year, _ in keys}))
        municipality_count = len({municipality for _, municipality in keys})
        if years != EXPECTED_YEARS or municipality_count != EXPECTED_MUNICIPALITIES:
            raise DataValidationError(
                f"Painel inesperado em {path}: anos={years}, "
                f"municípios={municipality_count}."
            )
        if len(keys) != len(EXPECTED_YEARS) * EXPECTED_MUNICIPALITIES:
            raise DataValidationError(f"Painel incompleto em {path}: {len(keys)} linhas.")

        if reference_keys is None:
            reference_keys = keys
            reference_targets = targets
        elif keys != reference_keys or targets != reference_targets:
            raise DataValidationError(
                f"Chaves ou alvos de {path} divergem dos demais cenários."
            )

        datasets[scenario] = rows

    return datasets


def root_mean_squared_error(observed: list[float], predicted: list[float]) -> float:
    if len(observed) != len(predicted) or not observed:
        raise ValueError("RMSE requer vetores não vazios de mesmo tamanho.")
    return math.sqrt(
        sum((actual - estimate) ** 2 for actual, estimate in zip(observed, predicted))
        / len(observed)
    )


def r2_score(observed: list[float], predicted: list[float]) -> float:
    if len(observed) != len(predicted) or len(observed) < 2:
        raise ValueError("R² requer ao menos duas observações e vetores de mesmo tamanho.")
    mean_observed = sum(observed) / len(observed)
    denominator = sum((actual - mean_observed) ** 2 for actual in observed)
    if denominator == 0:
        raise ValueError("R² não é definido quando todos os valores observados são iguais.")
    numerator = sum(
        (actual - estimate) ** 2 for actual, estimate in zip(observed, predicted)
    )
    return 1 - numerator / denominator


def build_folds() -> list[dict[str, int]]:
    folds: list[dict[str, int]] = []
    for fold_number, test_year in enumerate(
        range(FIRST_TEST_YEAR, EXPECTED_YEARS[-1] + 1), start=1
    ):
        training_years = test_year - EXPECTED_YEARS[0]
        folds.append(
            {
                "fold": fold_number,
                "treino_inicio": EXPECTED_YEARS[0],
                "treino_fim": test_year - 1,
                "ano_teste": test_year,
                "n_treino": training_years * EXPECTED_MUNICIPALITIES,
                "n_teste": EXPECTED_MUNICIPALITIES,
            }
        )
    return folds


def fit_regional_trend(
    training: list[dict[str, str]],
) -> tuple[float, float]:
    """Ajusta uma reta com intercepto e inclinação temporal comuns à região."""
    years = [float(row["ano"]) for row in training]
    targets = [float(row[TARGET]) for row in training]
    mean_year = sum(years) / len(years)
    mean_target = sum(targets) / len(targets)
    denominator = sum((year - mean_year) ** 2 for year in years)
    if denominator == 0:
        raise DataValidationError("Não há variação de anos para ajustar a tendência.")
    slope = sum(
        (year - mean_year) * (target - mean_target)
        for year, target in zip(years, targets)
    ) / denominator
    intercept = mean_target - slope * mean_year
    return intercept, slope


def fit_municipal_trend(
    training: list[dict[str, str]],
) -> tuple[dict[str, float], float]:
    """Ajusta interceptos municipais e uma inclinação temporal comum."""
    by_municipality: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for row in training:
        by_municipality[row["municipio"]].append(
            (float(row["ano"]), float(row[TARGET]))
        )
    if len(by_municipality) != EXPECTED_MUNICIPALITIES:
        raise DataValidationError(
            "Painel de treinamento incompleto para a tendência municipal."
        )

    centered: list[tuple[float, float]] = []
    means: dict[str, tuple[float, float]] = {}
    for municipality, values in by_municipality.items():
        mean_year = sum(year for year, _ in values) / len(values)
        mean_target = sum(target for _, target in values) / len(values)
        means[municipality] = (mean_year, mean_target)
        centered.extend(
            (year - mean_year, target - mean_target) for year, target in values
        )

    denominator = sum(year_centered**2 for year_centered, _ in centered)
    if denominator == 0:
        raise DataValidationError(
            "Não há variação de anos para ajustar a tendência municipal."
        )
    slope = sum(
        year_centered * target_centered
        for year_centered, target_centered in centered
    ) / denominator
    intercepts = {
        municipality: mean_target - slope * mean_year
        for municipality, (mean_year, mean_target) in means.items()
    }
    return intercepts, slope


def evaluate(
    datasets: dict[str, list[dict[str, str]]], folds: list[dict[str, int]]
) -> list[dict[str, int | float | str]]:
    predictions: list[dict[str, int | float | str]] = []

    for scenario, rows in datasets.items():
        for fold in folds:
            test_year = fold["ano_teste"]
            training = [row for row in rows if int(row["ano"]) < test_year]
            testing = [row for row in rows if int(row["ano"]) == test_year]
            if len(training) != fold["n_treino"] or len(testing) != fold["n_teste"]:
                raise DataValidationError(
                    f"Partição incorreta em {scenario}, teste {test_year}."
                )

            regional_mean = sum(float(row[TARGET]) for row in training) / len(training)
            municipal_values: dict[str, list[float]] = defaultdict(list)
            for row in training:
                municipal_values[row["municipio"]].append(float(row[TARGET]))
            municipal_means = {
                municipality: sum(values) / len(values)
                for municipality, values in municipal_values.items()
            }
            regional_intercept, regional_slope = fit_regional_trend(training)
            municipal_intercepts, municipal_slope = fit_municipal_trend(training)

            for row in testing:
                observed = float(row[TARGET])
                year = float(row["ano"])
                municipality = row["municipio"]
                estimates = {
                    "media_regional": regional_mean,
                    "media_municipal": municipal_means[municipality],
                    "tendencia_regional": regional_intercept
                    + regional_slope * year,
                    "tendencia_municipal": municipal_intercepts[municipality]
                    + municipal_slope * year,
                }
                for model, estimate in estimates.items():
                    predictions.append(
                        {
                            "cenario": scenario,
                            "fold": fold["fold"],
                            "treino_fim": fold["treino_fim"],
                            "ano": test_year,
                            "municipio": row["municipio"],
                            "modelo": model,
                            "observado": observed,
                            "predito": round(estimate, 6),
                            "erro": round(observed - estimate, 6),
                        }
                    )

    return predictions


def calculate_metrics(
    predictions: list[dict[str, int | float | str]], by_year: bool
) -> list[dict[str, int | float | str]]:
    groups: dict[tuple[str, ...], list[dict[str, int | float | str]]] = defaultdict(list)
    for row in predictions:
        key_parts = [str(row["cenario"]), str(row["modelo"])]
        if by_year:
            key_parts.append(str(row["ano"]))
        groups[tuple(key_parts)].append(row)

    metrics: list[dict[str, int | float | str]] = []
    for key, rows in sorted(groups.items()):
        observed = [float(row["observado"]) for row in rows]
        predicted = [float(row["predito"]) for row in rows]
        result: dict[str, int | float | str] = {
            "cenario": key[0],
            "modelo": key[1],
        }
        if by_year:
            result["ano"] = int(key[2])
        result.update(
            {
                "n_previsoes": len(rows),
                "rmse_kg_ha": round(root_mean_squared_error(observed, predicted), 6),
                "r2": round(r2_score(observed, predicted), 6),
            }
        )
        metrics.append(result)
    return metrics


def write_csv(path: Path, rows: list[dict[str, int | float | str]]) -> None:
    if not rows:
        raise ValueError(f"Nenhum registro para gravar em {path}.")
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_report(
    path: Path,
    folds: list[dict[str, int]],
    metrics: list[dict[str, int | float | str]],
) -> None:
    reference_metrics = {
        str(row["modelo"]): row
        for row in metrics
        if row["cenario"] == "ate_janeiro"
    }
    municipal_delta = float(
        reference_metrics["tendencia_municipal"]["rmse_kg_ha"]
    ) - float(reference_metrics["media_municipal"]["rmse_kg_ha"])
    regional_delta = float(
        reference_metrics["tendencia_regional"]["rmse_kg_ha"]
    ) - float(reference_metrics["media_regional"]["rmse_kg_ha"])

    lines = [
        "# Baselines e protocolo de validação temporal",
        "",
        "A avaliação utiliza janela expansiva. O primeiro fold treina com as safras "
        "de 2001 a 2012 e prevê 2013. Cada fold seguinte incorpora a safra anterior "
        "ao treinamento e prevê o próximo ano, até 2024. Os 14 municípios do ano "
        "avaliado permanecem juntos fora do treinamento.",
        "",
        "As métricas principais são calculadas conjuntamente sobre as 168 previsões "
        "fora da amostra. As métricas anuais são diagnósticas e não são usadas para "
        "formar uma média de folds.",
        "",
        "Foram avaliadas duas referências constantes e duas tendências lineares. "
        "A tendência regional possui um único intercepto e uma única inclinação. "
        "A tendência com efeito municipal possui interceptos próprios para os 14 "
        "municípios e uma inclinação temporal comum. Todos os parâmetros são "
        "recalculados somente com os anos de treinamento de cada fold.",
        "",
        "## Partições",
        "",
        "| Fold | Treino | Teste | N treino | N teste |",
        "|---:|---|---:|---:|---:|",
    ]
    for fold in folds:
        lines.append(
            f"| {fold['fold']} | {fold['treino_inicio']}–{fold['treino_fim']} | "
            f"{fold['ano_teste']} | {fold['n_treino']} | {fold['n_teste']} |"
        )

    lines.extend(
        [
            "",
            "## Resultados agregados",
            "",
            "| Cenário | Baseline | RMSE (kg/ha) | R² |",
            "|---|---|---:|---:|",
        ]
    )
    for row in metrics:
        lines.append(
            f"| {SCENARIO_NAMES[str(row['cenario'])]} | "
            f"{MODEL_NAMES[str(row['modelo'])]} | "
            f"{float(row['rmse_kg_ha']):.2f} | {float(row['r2']):.4f} |"
        )

    lines.extend(
        [
            "",
            "Os baselines não usam atributos climáticos. Por isso, seus resultados "
            "são iguais nos três cenários; a repetição mantém o mesmo formato que será "
            "usado nas comparações posteriores.",
            "",
            "A inclusão da tendência linear não melhorou as referências constantes. "
            f"O RMSE da tendência com efeito municipal foi {municipal_delta:.2f} kg/ha "
            "maior que o da média municipal, e o RMSE da tendência regional foi "
            f"{regional_delta:.2f} kg/ha maior que o da média regional. Isso indica "
            "que uma extrapolação temporal linear simples não representou melhor as "
            "oscilações das safras de 2013 a 2024.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    datasets = load_datasets()
    folds = build_folds()
    predictions = evaluate(datasets, folds)
    metrics = calculate_metrics(predictions, by_year=False)
    metrics_by_year = calculate_metrics(predictions, by_year=True)

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    write_csv(REPORT_DIR / "validation_folds.csv", folds)
    write_csv(REPORT_DIR / "baseline_predictions.csv", predictions)
    write_csv(REPORT_DIR / "baseline_metrics.csv", metrics)
    write_csv(REPORT_DIR / "baseline_metrics_by_year.csv", metrics_by_year)
    write_report(REPORT_DIR / "relatorio_baselines.md", folds, metrics)

    print(
        f"Protocolo gerado: {len(folds)} folds, "
        f"{len(predictions)} previsões de baseline."
    )
    for row in metrics:
        print(
            f"{row['cenario']} | {row['modelo']} | "
            f"RMSE={float(row['rmse_kg_ha']):.2f} kg/ha | "
            f"R²={float(row['r2']):.4f}"
        )


if __name__ == "__main__":
    try:
        main()
    except DataValidationError as error:
        raise SystemExit(f"Erro de validação: {error}") from error

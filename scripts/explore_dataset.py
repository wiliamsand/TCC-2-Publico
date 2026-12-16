"""Gera a análise exploratória reproduzível dos datasets básicos."""

from __future__ import annotations

import hashlib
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
import seaborn as sns


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
NASA_DIR = PROJECT_ROOT / "data" / "raw" / "nasa"
REPORT_DIR = PROJECT_ROOT / "reports" / "eda"
FIGURE_DIR = REPORT_DIR / "figures"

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
TARGET = "rendimento_medio_kg_ha"
KEY_COLUMNS = ["ano", "municipio"]
EXPECTED_YEARS = list(range(2001, 2025))
EXPECTED_MUNICIPALITIES = 14
MUNICIPALITY_NAMES = {
    "boa_vista_do_cadeado": "Boa Vista do Cadeado",
    "boa_vista_do_incra": "Boa Vista do Incra",
    "colorado": "Colorado",
    "cruz_alta": "Cruz Alta",
    "fortaleza_dos_valos": "Fortaleza dos Valos",
    "ibiruba": "Ibirubá",
    "lagoa_dos_tres_cantos": "Lagoa dos Três Cantos",
    "nao_me_toque": "Não-Me-Toque",
    "quinze_de_novembro": "Quinze de Novembro",
    "saldanha_marinho": "Saldanha Marinho",
    "salto_do_jacui": "Salto do Jacuí",
    "santa_barbara_do_sul": "Santa Bárbara do Sul",
    "selbach": "Selbach",
    "tapera": "Tapera",
}
NASA_COLUMNS = [
    "data",
    "T2M",
    "T2M_MAX",
    "T2M_MIN",
    "PRECTOTCORR",
    "RH2M",
    "ALLSKY_SFC_SW_DWN",
]
HIGH_CORRELATION_THRESHOLD = 0.95
TOP_CORRELATIONS = 12


class DataValidationError(ValueError):
    """Indica inconsistência em uma entrada da análise exploratória."""


def format_number(value: float, decimals: int = 2) -> str:
    """Formata números no padrão usado no relatório em português."""
    formatted = f"{value:,.{decimals}f}"
    return formatted.replace(",", "X").replace(".", ",").replace("X", ".")


def load_datasets() -> dict[str, pd.DataFrame]:
    datasets: dict[str, pd.DataFrame] = {}
    reference: pd.DataFrame | None = None

    for scenario, path in SCENARIOS.items():
        if not path.exists():
            raise DataValidationError(f"Dataset não encontrado: {path}")
        frame = pd.read_csv(path)
        required = set(KEY_COLUMNS + [TARGET])
        if not required.issubset(frame.columns):
            missing = sorted(required - set(frame.columns))
            raise DataValidationError(f"Colunas ausentes em {path}: {missing}")
        if frame.columns.duplicated().any():
            raise DataValidationError(f"Há colunas duplicadas em {path}.")
        if frame.isna().any().any():
            raise DataValidationError(f"Há valores ausentes em {path}.")
        if frame.duplicated(KEY_COLUMNS).any():
            raise DataValidationError(f"Há chaves município–ano duplicadas em {path}.")

        years = sorted(frame["ano"].unique().tolist())
        municipalities = sorted(frame["municipio"].unique().tolist())
        if years != EXPECTED_YEARS or len(municipalities) != EXPECTED_MUNICIPALITIES:
            raise DataValidationError(
                f"Painel inesperado em {path}: anos={years}; "
                f"municípios={len(municipalities)}."
            )
        if len(frame) != len(EXPECTED_YEARS) * EXPECTED_MUNICIPALITIES:
            raise DataValidationError(f"Painel incompleto em {path}: {len(frame)} linhas.")

        numeric_columns = [column for column in frame.columns if column != "municipio"]
        if not all(pd.api.types.is_numeric_dtype(frame[column]) for column in numeric_columns):
            raise DataValidationError(f"Há atributo não numérico inesperado em {path}.")
        if not np.isfinite(frame[numeric_columns].to_numpy(dtype=float)).all():
            raise DataValidationError(f"Há valor não finito em {path}.")

        keys_and_target = frame[KEY_COLUMNS + [TARGET]].sort_values(KEY_COLUMNS)
        keys_and_target = keys_and_target.reset_index(drop=True)
        if reference is None:
            reference = keys_and_target
        elif not reference.equals(keys_and_target):
            raise DataValidationError(
                f"Chaves ou rendimentos de {path} divergem dos demais cenários."
            )
        datasets[scenario] = frame.sort_values(KEY_COLUMNS).reset_index(drop=True)

    return datasets


def target_summaries(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    overall = frame[TARGET].describe(percentiles=[0.25, 0.5, 0.75]).to_frame().T
    overall.insert(0, "grupo", "todos_os_municipios_e_anos")
    overall = overall.rename(
        columns={
            "count": "n",
            "mean": "media_kg_ha",
            "std": "desvio_padrao_kg_ha",
            "min": "minimo_kg_ha",
            "25%": "q1_kg_ha",
            "50%": "mediana_kg_ha",
            "75%": "q3_kg_ha",
            "max": "maximo_kg_ha",
        }
    )

    by_year = (
        frame.groupby("ano", as_index=False)[TARGET]
        .agg(
            n="count",
            media_kg_ha="mean",
            desvio_padrao_kg_ha="std",
            minimo_kg_ha="min",
            mediana_kg_ha="median",
            maximo_kg_ha="max",
        )
        .sort_values("ano")
    )
    by_municipality = (
        frame.groupby("municipio", as_index=False)[TARGET]
        .agg(
            n="count",
            media_kg_ha="mean",
            desvio_padrao_kg_ha="std",
            minimo_kg_ha="min",
            mediana_kg_ha="median",
            maximo_kg_ha="max",
        )
        .sort_values("media_kg_ha", ascending=False)
    )
    return overall, by_year, by_municipality


def find_iqr_observations(frame: pd.DataFrame) -> tuple[pd.DataFrame, float, float]:
    q1 = float(frame[TARGET].quantile(0.25))
    q3 = float(frame[TARGET].quantile(0.75))
    iqr = q3 - q1
    lower = q1 - 1.5 * iqr
    upper = q3 + 1.5 * iqr
    mask = (frame[TARGET] < lower) | (frame[TARGET] > upper)
    observations = frame.loc[mask, KEY_COLUMNS + [TARGET]].copy()
    observations["limite_inferior_kg_ha"] = lower
    observations["limite_superior_kg_ha"] = upper
    observations["classificacao"] = np.where(
        observations[TARGET] < lower, "abaixo_do_limite", "acima_do_limite"
    )
    return observations.sort_values(TARGET), lower, upper


def target_correlations(datasets: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows: list[dict[str, str | float]] = []
    for scenario, frame in datasets.items():
        feature_columns = [
            column for column in frame.columns if column not in KEY_COLUMNS + [TARGET]
        ]
        correlations = frame[feature_columns].corrwith(frame[TARGET], method="pearson")
        for feature, correlation in correlations.items():
            rows.append(
                {
                    "cenario": scenario,
                    "atributo": feature,
                    "correlacao_pearson": float(correlation),
                    "correlacao_absoluta": abs(float(correlation)),
                }
            )
    result = pd.DataFrame(rows)
    return result.sort_values(
        ["cenario", "correlacao_absoluta"], ascending=[True, False]
    ).reset_index(drop=True)


def high_feature_correlations(datasets: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows: list[dict[str, str | float]] = []
    for scenario, frame in datasets.items():
        features = frame.drop(columns=KEY_COLUMNS + [TARGET])
        matrix = features.corr(method="pearson")
        for left_index, left in enumerate(matrix.columns):
            for right in matrix.columns[left_index + 1 :]:
                correlation = float(matrix.at[left, right])
                if abs(correlation) >= HIGH_CORRELATION_THRESHOLD:
                    rows.append(
                        {
                            "cenario": scenario,
                            "atributo_1": left,
                            "atributo_2": right,
                            "correlacao_pearson": correlation,
                            "correlacao_absoluta": abs(correlation),
                        }
                    )
    result = pd.DataFrame(
        rows,
        columns=[
            "cenario",
            "atributo_1",
            "atributo_2",
            "correlacao_pearson",
            "correlacao_absoluta",
        ],
    )
    if not result.empty:
        result = result.sort_values(
            ["cenario", "correlacao_absoluta"], ascending=[True, False]
        ).reset_index(drop=True)
    return result


def identical_climate_series() -> pd.DataFrame:
    files = sorted(NASA_DIR.glob("*.csv"))
    if len(files) != EXPECTED_MUNICIPALITIES:
        raise DataValidationError(
            f"Esperados {EXPECTED_MUNICIPALITIES} CSVs da NASA; encontrados {len(files)}."
        )

    signatures: dict[str, list[str]] = {}
    for path in files:
        frame = pd.read_csv(path, dtype=str)
        if frame.columns.tolist() != NASA_COLUMNS:
            raise DataValidationError(f"Cabeçalho inesperado em {path}.")
        dates = pd.to_datetime(frame["data"], format="%Y-%m-%d", errors="raise")
        required = frame.loc[
            (dates >= "2000-05-01") & (dates <= "2024-04-30"), NASA_COLUMNS
        ]
        if len(required) != 8766:
            raise DataValidationError(
                f"Cobertura climática inesperada em {path}: {len(required)} dias."
            )
        payload = required.to_csv(index=False, lineterminator="\n").encode("utf-8")
        digest = hashlib.sha256(payload).hexdigest()
        signatures.setdefault(digest, []).append(path.stem)

    ordered_groups = sorted(signatures.values(), key=lambda group: (-len(group), group))
    rows: list[dict[str, str | int | bool]] = []
    for group_number, municipalities in enumerate(ordered_groups, start=1):
        members = "; ".join(municipalities)
        for municipality in municipalities:
            rows.append(
                {
                    "grupo": group_number,
                    "municipio": municipality,
                    "quantidade_no_grupo": len(municipalities),
                    "municipios_com_serie_identica": members,
                    "compartilha_serie": len(municipalities) > 1,
                }
            )
    return pd.DataFrame(rows).sort_values(["grupo", "municipio"]).reset_index(drop=True)


def configure_plots() -> None:
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams.update(
        {
            "figure.dpi": 120,
            "savefig.dpi": 180,
            "axes.titleweight": "bold",
            "axes.titlesize": 13,
            "font.family": "DejaVu Sans",
        }
    )


def save_target_figures(frame: pd.DataFrame, by_year: pd.DataFrame) -> None:
    figure, axis = plt.subplots(figsize=(11, 5.5))
    axis.fill_between(
        by_year["ano"],
        by_year["minimo_kg_ha"],
        by_year["maximo_kg_ha"],
        alpha=0.16,
        color="#3a7d44",
        label="Intervalo municipal (mín.–máx.)",
    )
    axis.plot(
        by_year["ano"],
        by_year["media_kg_ha"],
        marker="o",
        linewidth=2,
        color="#276437",
        label="Média dos 14 municípios",
    )
    axis.set(title="Evolução anual do rendimento da soja", xlabel="Safra", ylabel="Rendimento (kg/ha)")
    axis.legend(frameon=True)
    figure.tight_layout()
    figure.savefig(FIGURE_DIR / "rendimento_evolucao_anual.png", bbox_inches="tight")
    plt.close(figure)

    figure, axis = plt.subplots(figsize=(8, 5.5))
    sns.histplot(frame, x=TARGET, bins=18, kde=True, color="#3a7d44", ax=axis)
    axis.set(
        title="Distribuição dos rendimentos municipais",
        xlabel="Rendimento (kg/ha)",
        ylabel="Número de observações",
    )
    figure.tight_layout()
    figure.savefig(FIGURE_DIR / "rendimento_distribuicao.png", bbox_inches="tight")
    plt.close(figure)

    municipality_order_ids = (
        frame.groupby("municipio")[TARGET].median().sort_values(ascending=True).index
    )
    municipality_order = [MUNICIPALITY_NAMES[name] for name in municipality_order_ids]
    plot_frame = frame.assign(
        municipio_exibicao=frame["municipio"].map(MUNICIPALITY_NAMES)
    )
    figure, axis = plt.subplots(figsize=(10, 7))
    sns.boxplot(
        plot_frame,
        y="municipio_exibicao",
        x=TARGET,
        order=municipality_order,
        color="#91c89b",
        fliersize=3,
        ax=axis,
    )
    axis.set(
        title="Rendimento por município (2001–2024)",
        xlabel="Rendimento (kg/ha)",
        ylabel="Município",
    )
    figure.tight_layout()
    figure.savefig(FIGURE_DIR / "rendimento_por_municipio.png", bbox_inches="tight")
    plt.close(figure)


def save_correlation_figures(correlations: pd.DataFrame) -> None:
    for scenario in SCENARIOS:
        selected = (
            correlations.loc[correlations["cenario"] == scenario]
            .nlargest(TOP_CORRELATIONS, "correlacao_absoluta")
            .sort_values("correlacao_pearson")
        )
        colors = np.where(selected["correlacao_pearson"] >= 0, "#3a7d44", "#b44d4d")
        figure, axis = plt.subplots(figsize=(10, 6.5))
        axis.barh(selected["atributo"], selected["correlacao_pearson"], color=colors)
        axis.axvline(0, color="#333333", linewidth=0.8)
        axis.set(
            title=f"Maiores correlações absolutas — {SCENARIO_NAMES[scenario]}",
            xlabel="Correlação de Pearson com o rendimento",
            ylabel="Atributo climático mensal",
            xlim=(-1, 1),
        )
        figure.tight_layout()
        figure.savefig(
            FIGURE_DIR / f"correlacoes_{scenario}.png", bbox_inches="tight"
        )
        plt.close(figure)


def write_csv(path: Path, frame: pd.DataFrame, decimals: int = 6) -> None:
    frame.to_csv(path, index=False, encoding="utf-8", float_format=f"%.{decimals}f")


def write_report(
    overall: pd.DataFrame,
    by_year: pd.DataFrame,
    by_municipality: pd.DataFrame,
    iqr_observations: pd.DataFrame,
    lower_iqr: float,
    upper_iqr: float,
    correlations: pd.DataFrame,
    high_correlations: pd.DataFrame,
    identical_series: pd.DataFrame,
) -> None:
    summary = overall.iloc[0]
    lowest_year = by_year.loc[by_year["media_kg_ha"].idxmin()]
    highest_year = by_year.loc[by_year["media_kg_ha"].idxmax()]
    top_municipality = by_municipality.iloc[0]
    bottom_municipality = by_municipality.iloc[-1]

    shared_groups = (
        identical_series.loc[identical_series["compartilha_serie"]]
        .drop_duplicates("grupo")
        .sort_values("grupo")
    )

    lines = [
        "# Análise exploratória dos datasets básicos",
        "",
        "A análise considera as 336 observações município–safra de 2001 a 2024. "
        "Os três cenários têm as mesmas chaves e o mesmo rendimento; por isso, "
        "as estatísticas do alvo são apresentadas uma única vez.",
        "",
        "## Rendimento da soja",
        "",
        f"A média geral foi {format_number(float(summary['media_kg_ha']))} kg/ha, "
        f"com mediana de {format_number(float(summary['mediana_kg_ha']))} kg/ha, "
        f"mínimo de {format_number(float(summary['minimo_kg_ha']), 0)} kg/ha e "
        f"máximo de {format_number(float(summary['maximo_kg_ha']), 0)} kg/ha.",
        "",
        f"A menor média entre os 14 municípios ocorreu em {int(lowest_year['ano'])} "
        f"({format_number(float(lowest_year['media_kg_ha']))} kg/ha), e a maior em "
        f"{int(highest_year['ano'])} "
        f"({format_number(float(highest_year['media_kg_ha']))} kg/ha).",
        "",
        f"Na comparação descritiva por município, "
        f"{MUNICIPALITY_NAMES[str(top_municipality['municipio'])]} "
        f"teve a maior média no período ({format_number(float(top_municipality['media_kg_ha']))} kg/ha), "
        f"enquanto {MUNICIPALITY_NAMES[str(bottom_municipality['municipio'])]} teve a menor "
        f"({format_number(float(bottom_municipality['media_kg_ha']))} kg/ha).",
        "",
        "![Evolução anual](figures/rendimento_evolucao_anual.png)",
        "",
        "![Distribuição do rendimento](figures/rendimento_distribuicao.png)",
        "",
        "![Rendimento por município](figures/rendimento_por_municipio.png)",
        "",
        "## Triagem de valores extremos",
        "",
        "Foi aplicada ao rendimento uma triagem descritiva pela regra de 1,5 vezes "
        "o intervalo interquartil (IQR), usando conjuntamente as 336 observações. "
        f"Os limites calculados foram {format_number(lower_iqr)} e "
        f"{format_number(upper_iqr)} kg/ha. Foram sinalizadas "
        f"{len(iqr_observations)} observações.",
        "",
        "A sinalização não implica erro e nenhuma linha foi removida. Eventos "
        "climáticos severos podem produzir rendimentos legítimos nos extremos; "
        "eventuais exclusões exigiriam evidência de erro na fonte.",
        "",
        "## Relações entre clima e rendimento",
        "",
        "Foram calculadas correlações de Pearson entre cada atributo climático mensal "
        "e o rendimento. Elas descrevem associações lineares no conjunto completo e "
        "não demonstram causalidade nem desempenho preditivo fora da amostra.",
        "",
        "| Cenário | Atributo com maior correlação absoluta | Correlação |",
        "|---|---|---:|",
    ]
    for scenario in SCENARIOS:
        row = correlations.loc[correlations["cenario"] == scenario].iloc[0]
        lines.append(
            f"| {SCENARIO_NAMES[scenario]} | `{row['atributo']}` | "
            f"{float(row['correlacao_pearson']):.4f} |"
        )

    lines.extend(["", "Os doze maiores valores absolutos de cada cenário são mostrados nas figuras:", ""])
    for scenario in SCENARIOS:
        lines.extend(
            [
                f"![Correlações — {SCENARIO_NAMES[scenario]}]"
                f"(figures/correlacoes_{scenario}.png)",
                "",
            ]
        )

    lines.extend(
        [
            "Também foi feita uma triagem de redundância entre os próprios atributos. "
            f"O limiar operacional |r| ≥ {HIGH_CORRELATION_THRESHOLD:.2f} sinalizou "
            f"{len(high_correlations)} pares considerando separadamente os três cenários. "
            "Esse limiar é apenas um diagnóstico definido para o estudo e não determina "
            "a exclusão automática de atributos.",
            "",
            "## Resolução espacial observada",
            "",
            "A comparação exata dos registros diários de 01/05/2000 a 30/04/2024 "
            f"encontrou {len(shared_groups)} grupos com séries climáticas compartilhadas "
            "por mais de um município:",
            "",
        ]
    )
    for _, row in shared_groups.iterrows():
        identifiers = str(row["municipios_com_serie_identica"]).split("; ")
        names = "; ".join(MUNICIPALITY_NAMES[identifier] for identifier in identifiers)
        lines.append(f"- {names}")

    lines.extend(
        [
            "",
            "Isso mostra que alguns pontos manuais consultaram a mesma célula espacial "
            "do produto NASA POWER. O resultado será considerado na comparação posterior "
            "com centroides calculados; ele não justifica alterar os dados desta configuração inicial.",
            "",
            "## Limite de uso desta exploração",
            "",
            "As tabelas e correlações desta análise usam todo o período apenas para "
            "descrição e verificação. Elas não serão usadas para selecionar atributos "
            "ou ajustar modelos. Dentro do backtesting, imputação, padronização, seleção "
            "e ajuste de hiperparâmetros deverão ser aprendidos somente com o treinamento "
            "disponível em cada fold.",
            "",
        ]
    )
    (REPORT_DIR / "relatorio_eda.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    datasets = load_datasets()
    reference = datasets["safra_completa"]
    overall, by_year, by_municipality = target_summaries(reference)
    iqr_observations, lower_iqr, upper_iqr = find_iqr_observations(reference)
    correlations = target_correlations(datasets)
    high_correlations = high_feature_correlations(datasets)
    identical_series = identical_climate_series()

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    configure_plots()
    save_target_figures(reference, by_year)
    save_correlation_figures(correlations)

    write_csv(REPORT_DIR / "rendimento_resumo.csv", overall)
    write_csv(REPORT_DIR / "rendimento_por_ano.csv", by_year)
    write_csv(REPORT_DIR / "rendimento_por_municipio.csv", by_municipality)
    write_csv(REPORT_DIR / "observacoes_sinalizadas_iqr.csv", iqr_observations)
    write_csv(REPORT_DIR / "correlacao_clima_rendimento.csv", correlations)
    write_csv(REPORT_DIR / "pares_atributos_alta_correlacao.csv", high_correlations)
    write_csv(REPORT_DIR / "series_climaticas_identicas.csv", identical_series)
    write_report(
        overall,
        by_year,
        by_municipality,
        iqr_observations,
        lower_iqr,
        upper_iqr,
        correlations,
        high_correlations,
        identical_series,
    )

    shared_groups = identical_series.loc[
        identical_series["compartilha_serie"], "grupo"
    ].nunique()
    print(f"Análise concluída: {len(reference)} observações município–safra.")
    print(
        f"Triagem IQR: {len(iqr_observations)} observações; "
        f"limites {lower_iqr:.2f} a {upper_iqr:.2f} kg/ha."
    )
    print(
        f"Redundância: {len(high_correlations)} pares com "
        f"|r| >= {HIGH_CORRELATION_THRESHOLD:.2f}."
    )
    print(f"Séries diárias idênticas: {shared_groups} grupos compartilhados.")
    print(f"Relatório: {REPORT_DIR / 'relatorio_eda.md'}")


if __name__ == "__main__":
    try:
        main()
    except DataValidationError as error:
        raise SystemExit(f"Erro de validação: {error}") from error

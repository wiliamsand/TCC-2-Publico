"""Cria atributos ecofisiológicos a partir dos dados diários da NASA POWER."""

from __future__ import annotations

import calendar
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from preprocess_dataset import CLIMATE_COLUMNS, MUNICIPIOS, NASA_COLUMNS


PROJECT_ROOT = Path(__file__).resolve().parents[1]
NASA_DIR = PROJECT_ROOT / "data" / "raw" / "nasa_comparacao" / "centroides"
BASE_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "comparacao_janelas"
    / "centroides"
    / "outubro"
)
OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "ecofisiologia"
    / "centroides"
    / "outubro"
)
REPORT_DIR = PROJECT_ROOT / "reports" / "ecofisiologia"

TARGET = "rendimento_medio_kg_ha"
KEYS = ["ano", "municipio"]
EXPECTED_YEARS = tuple(range(2001, 2025))
EXPECTED_ROWS = len(MUNICIPIOS) * len(EXPECTED_YEARS)
WET_DAY_THRESHOLD_MM = 1.0
HEAVY_RAIN_THRESHOLD_MM = 20.0

SCENARIOS = {
    "ate_janeiro": ("dataset_ate_janeiro.csv", 1),
    "ate_fevereiro": ("dataset_ate_fevereiro.csv", 2),
    "safra_completa": ("dataset_safra_completa.csv", 4),
}

GROUP_ORDER = (
    "precipitacao",
    "deficiencia_hidrica",
    "excesso_hidrico",
    "temperatura",
    "radiacao_solar",
    "coeficiente_fototermico",
)


class EcophysiologyValidationError(ValueError):
    """Indica inconsistência nas entradas ou nos atributos produzidos."""


@dataclass(frozen=True)
class FeatureDefinition:
    grupo: str
    atributo: str
    natureza: str
    formula: str
    unidade: str
    periodo: str
    interpretacao: str
    limitacao: str
    fonte: str


FEATURE_CATALOG = (
    FeatureDefinition(
        "precipitacao",
        "dias_chuvosos_janela",
        "direto",
        "contagem(PRECTOTCORR >= 1 mm)",
        "dias",
        "janela disponível",
        "Frequência de dias com chuva na informação disponível.",
        "Não representa a água armazenada no solo.",
        "Zanon et al. (2018), p. 92–95; ETCCDI/Climdex",
    ),
    FeatureDefinition(
        "precipitacao",
        "sdii_janela_mm_dia",
        "direto",
        "soma da chuva nos dias com P >= 1 mm / número desses dias",
        "mm/dia chuvoso",
        "janela disponível",
        "Intensidade média da precipitação nos dias chuvosos.",
        "Resume a intensidade e não descreve sozinho a regularidade temporal.",
        "Zanon et al. (2018), p. 92–95; ETCCDI/Climdex",
    ),
    FeatureDefinition(
        "precipitacao",
        "dias_chuvosos_dez_jan",
        "direto",
        "contagem(PRECTOTCORR >= 1 mm)",
        "dias",
        "dezembro–janeiro",
        "Frequência de chuva no período de maior demanda hídrica aproximado.",
        "O período é uma aproximação de calendário, sem estádios observados.",
        "Zanon et al. (2018), p. 92 e 95; ETCCDI/Climdex",
    ),
    FeatureDefinition(
        "precipitacao",
        "sdii_dez_jan_mm_dia",
        "direto",
        "soma da chuva nos dias com P >= 1 mm / número desses dias",
        "mm/dia chuvoso",
        "dezembro–janeiro",
        "Intensidade média das chuvas no período hídrico crítico aproximado.",
        "O período é uma aproximação de calendário, sem estádios observados.",
        "Zanon et al. (2018), p. 92 e 95; ETCCDI/Climdex",
    ),
    FeatureDefinition(
        "deficiencia_hidrica",
        "cdd_janela_dias",
        "proxy",
        "maior sequência de dias com PRECTOTCORR < 1 mm",
        "dias",
        "janela disponível",
        "Representa a duração da maior estiagem meteorológica da janela.",
        "É proxy de deficiência hídrica; não inclui solo nem evapotranspiração.",
        "Zanon et al. (2018), p. 94–97; ETCCDI/Climdex",
    ),
    FeatureDefinition(
        "deficiencia_hidrica",
        "cdd_dez_jan_dias",
        "proxy",
        "maior sequência de dias com PRECTOTCORR < 1 mm",
        "dias",
        "dezembro–janeiro",
        "Representa a maior estiagem no período hídrico crítico aproximado.",
        "É proxy de deficiência hídrica e usa um período de calendário.",
        "Zanon et al. (2018), p. 94–97; ETCCDI/Climdex",
    ),
    FeatureDefinition(
        "excesso_hidrico",
        "cwd_janela_dias",
        "proxy",
        "maior sequência de dias com PRECTOTCORR >= 1 mm",
        "dias",
        "janela disponível",
        "Representa persistência de condições chuvosas.",
        "É proxy de excesso hídrico; não inclui infiltração nem drenagem do solo.",
        "Zanon et al. (2018), p. 98–100; ETCCDI/Climdex",
    ),
    FeatureDefinition(
        "excesso_hidrico",
        "rx1day_janela_mm",
        "proxy",
        "máximo(PRECTOTCORR diário)",
        "mm",
        "janela disponível",
        "Representa o maior evento diário de precipitação.",
        "Chuva intensa não confirma saturação do solo.",
        "Zanon et al. (2018), p. 98–100; ETCCDI/Climdex",
    ),
    FeatureDefinition(
        "excesso_hidrico",
        "rx5day_janela_mm",
        "proxy",
        "máximo da soma móvel de PRECTOTCORR em 5 dias",
        "mm",
        "janela disponível",
        "Representa a maior concentração de chuva em cinco dias.",
        "Chuva acumulada não confirma saturação do solo.",
        "Zanon et al. (2018), p. 98–100; ETCCDI/Climdex",
    ),
    FeatureDefinition(
        "excesso_hidrico",
        "r20mm_janela_dias",
        "proxy",
        "contagem(PRECTOTCORR >= 20 mm)",
        "dias",
        "janela disponível",
        "Representa a frequência de dias com chuva intensa.",
        "O limiar descreve precipitação e não o estado hídrico do solo.",
        "Zanon et al. (2018), p. 98–100; ETCCDI/Climdex",
    ),
    FeatureDefinition(
        "excesso_hidrico",
        "cwd_dez_jan_dias",
        "proxy",
        "maior sequência de dias com PRECTOTCORR >= 1 mm",
        "dias",
        "dezembro–janeiro",
        "Representa persistência de chuva no período crítico aproximado.",
        "É proxy de excesso hídrico e usa um período de calendário.",
        "Zanon et al. (2018), p. 98–100; ETCCDI/Climdex",
    ),
    FeatureDefinition(
        "excesso_hidrico",
        "rx1day_dez_jan_mm",
        "proxy",
        "máximo(PRECTOTCORR diário)",
        "mm",
        "dezembro–janeiro",
        "Representa o maior evento diário no período crítico aproximado.",
        "Chuva intensa não confirma saturação do solo.",
        "Zanon et al. (2018), p. 98–100; ETCCDI/Climdex",
    ),
    FeatureDefinition(
        "excesso_hidrico",
        "rx5day_dez_jan_mm",
        "proxy",
        "máximo da soma móvel de PRECTOTCORR em 5 dias",
        "mm",
        "dezembro–janeiro",
        "Representa concentração de chuva no período crítico aproximado.",
        "Chuva acumulada não confirma saturação do solo.",
        "Zanon et al. (2018), p. 98–100; ETCCDI/Climdex",
    ),
    FeatureDefinition(
        "excesso_hidrico",
        "r20mm_dez_jan_dias",
        "proxy",
        "contagem(PRECTOTCORR >= 20 mm)",
        "dias",
        "dezembro–janeiro",
        "Representa frequência de chuva intensa no período crítico aproximado.",
        "O limiar descreve precipitação e não o estado hídrico do solo.",
        "Zanon et al. (2018), p. 98–100; ETCCDI/Climdex",
    ),
    FeatureDefinition(
        "temperatura",
        "graus_dia_out_nov_tb7_6_c_dia",
        "direto",
        "soma(max(T2M - 7,6 °C; 0))",
        "°C dia",
        "outubro–novembro",
        "Acúmulo térmico acima da temperatura-base vegetativa indicada no livro.",
        "Outubro–novembro aproxima o período vegetativo sem data de semeadura.",
        "Zanon et al. (2018), p. 100–102",
    ),
    FeatureDefinition(
        "temperatura",
        "desvio_termico_dez_jan_25_c",
        "direto",
        "média(abs(T2M - 25 °C))",
        "°C",
        "dezembro–janeiro",
        "Distância média da temperatura ótima reprodutiva indicada no livro.",
        "Dezembro–janeiro aproxima o período reprodutivo.",
        "Zanon et al. (2018), p. 102",
    ),
    FeatureDefinition(
        "temperatura",
        "dias_tmax_acima_40_dez_jan",
        "direto",
        "contagem(T2M_MAX > 40 °C)",
        "dias",
        "dezembro–janeiro",
        "Frequência de calor extremo associado a danos reprodutivos no livro.",
        "Dezembro–janeiro aproxima o florescimento e não são estádios observados.",
        "Zanon et al. (2018), p. 102",
    ),
    FeatureDefinition(
        "temperatura",
        "amplitude_termica_media_janela_c",
        "direto",
        "média(T2M_MAX - T2M_MIN)",
        "°C",
        "janela disponível",
        "Representa a oscilação térmica média diária.",
        "É um resumo da janela e não separa os estádios da cultura.",
        "Zanon et al. (2018), p. 100–102",
    ),
    FeatureDefinition(
        "temperatura",
        "tmax_absoluta_janela_c",
        "direto",
        "máximo(T2M_MAX)",
        "°C",
        "janela disponível",
        "Representa a maior temperatura máxima diária disponível.",
        "A ocorrência pode estar fora de um estádio sensível.",
        "Zanon et al. (2018), p. 100–102",
    ),
    FeatureDefinition(
        "temperatura",
        "tmin_absoluta_janela_c",
        "direto",
        "mínimo(T2M_MIN)",
        "°C",
        "janela disponível",
        "Representa a menor temperatura mínima diária disponível.",
        "A ocorrência pode estar fora de um estádio sensível.",
        "Zanon et al. (2018), p. 100–102",
    ),
    FeatureDefinition(
        "radiacao_solar",
        "radiacao_acumulada_janela_mj_m2",
        "direto",
        "soma(ALLSKY_SFC_SW_DWN)",
        "MJ/m²",
        "janela disponível",
        "Energia solar incidente acumulada na informação disponível.",
        "É radiação incidente total, não a fração absorvida pela cultura.",
        "Zanon et al. (2018), p. 103–104; NASA POWER",
    ),
    FeatureDefinition(
        "radiacao_solar",
        "radiacao_acumulada_dez_jan_mj_m2",
        "direto",
        "soma(ALLSKY_SFC_SW_DWN)",
        "MJ/m²",
        "dezembro–janeiro",
        "Energia solar incidente acumulada no período crítico aproximado.",
        "Dezembro–janeiro é uma aproximação de calendário.",
        "Zanon et al. (2018), p. 103–104; NASA POWER",
    ),
    FeatureDefinition(
        "coeficiente_fototermico",
        "coef_fototermico_out_nov_tb7_6_mj_m2_dia_c",
        "proxy",
        "média(Rs) / (média(T2M) - 7,6 °C)",
        "MJ m⁻² dia⁻¹ °C⁻¹",
        "outubro–novembro",
        "Combina radiação e temperatura no período vegetativo aproximado.",
        "O livro define Q por estádio; aqui o estádio é substituído pelo calendário.",
        "Zanon et al. (2018), p. 110–112",
    ),
    FeatureDefinition(
        "coeficiente_fototermico",
        "coef_fototermico_dez_jan_tb0_mj_m2_dia_c",
        "proxy",
        "média(Rs) / (média(T2M) - 0 °C)",
        "MJ m⁻² dia⁻¹ °C⁻¹",
        "dezembro–janeiro",
        "Combina radiação e temperatura no período reprodutivo aproximado.",
        "O livro aplica Q a estádios; dezembro–janeiro é proxy de calendário.",
        "Zanon et al. (2018), p. 110–112",
    ),
)


def longest_run(condition: pd.Series) -> int:
    longest = 0
    current = 0
    for value in condition.to_numpy(dtype=bool):
        if value:
            current += 1
            longest = max(longest, current)
        else:
            current = 0
    return longest


def sdii(precipitation: pd.Series) -> float:
    wet = precipitation.loc[precipitation >= WET_DAY_THRESHOLD_MM]
    return 0.0 if wet.empty else float(wet.sum() / len(wet))


def rx5day(precipitation: pd.Series) -> float:
    if len(precipitation) < 5:
        raise EcophysiologyValidationError("Período menor que cinco dias para RX5day.")
    return float(precipitation.rolling(window=5, min_periods=5).sum().max())


def load_daily_data() -> dict[str, pd.DataFrame]:
    actual_files = {path.stem for path in NASA_DIR.glob("*.csv")}
    if actual_files != set(MUNICIPIOS):
        raise EcophysiologyValidationError(
            "Arquivos NASA divergentes para os centroides."
        )

    expected_dates = pd.date_range("2000-05-01", "2024-04-30", freq="D")
    daily: dict[str, pd.DataFrame] = {}
    for municipality in MUNICIPIOS:
        path = NASA_DIR / f"{municipality}.csv"
        frame = pd.read_csv(path)
        if list(frame.columns) != list(NASA_COLUMNS):
            raise EcophysiologyValidationError(f"Cabeçalho inesperado em {path}.")
        frame["data"] = pd.to_datetime(frame["data"], format="%Y-%m-%d", errors="raise")
        if frame["data"].duplicated().any():
            raise EcophysiologyValidationError(f"Datas duplicadas em {path}.")
        if not frame["data"].reset_index(drop=True).equals(pd.Series(expected_dates)):
            raise EcophysiologyValidationError(f"Cobertura diária incompleta em {path}.")

        frame[list(CLIMATE_COLUMNS)] = frame[list(CLIMATE_COLUMNS)].apply(
            pd.to_numeric, errors="raise"
        )
        values = frame[list(CLIMATE_COLUMNS)].to_numpy(dtype=float)
        if not np.isfinite(values).all() or (values <= -900).any():
            raise EcophysiologyValidationError(f"Valor ausente ou inválido em {path}.")
        if (frame["PRECTOTCORR"] < 0).any() or (
            frame["ALLSKY_SFC_SW_DWN"] < 0
        ).any():
            raise EcophysiologyValidationError(
                f"Precipitação ou radiação negativa em {path}."
            )
        if not (
            (frame["T2M_MIN"] <= frame["T2M"])
            & (frame["T2M"] <= frame["T2M_MAX"])
        ).all():
            raise EcophysiologyValidationError(f"Temperaturas incoerentes em {path}.")
        daily[municipality] = frame.set_index("data")
    return daily


def scenario_end(year: int, end_month: int) -> pd.Timestamp:
    return pd.Timestamp(date(year, end_month, calendar.monthrange(year, end_month)[1]))


def select_period(
    frame: pd.DataFrame,
    start: date,
    end: date | pd.Timestamp,
    label: str,
) -> pd.DataFrame:
    selected = frame.loc[pd.Timestamp(start) : pd.Timestamp(end)]
    expected_days = len(pd.date_range(start, end, freq="D"))
    if len(selected) != expected_days:
        raise EcophysiologyValidationError(
            f"Período incompleto em {label}: {len(selected)} de {expected_days} dias."
        )
    return selected


def precipitation_features(
    window: pd.DataFrame, critical: pd.DataFrame
) -> dict[str, float | int]:
    result: dict[str, float | int] = {}
    for suffix, period in (("janela", window), ("dez_jan", critical)):
        precipitation = period["PRECTOTCORR"]
        wet = precipitation >= WET_DAY_THRESHOLD_MM
        result[f"dias_chuvosos_{suffix}"] = int(wet.sum())
        result[f"sdii_{suffix}_mm_dia"] = round(sdii(precipitation), 6)
    return result


def water_deficit_features(
    window: pd.DataFrame, critical: pd.DataFrame
) -> dict[str, int]:
    return {
        "cdd_janela_dias": longest_run(
            window["PRECTOTCORR"] < WET_DAY_THRESHOLD_MM
        ),
        "cdd_dez_jan_dias": longest_run(
            critical["PRECTOTCORR"] < WET_DAY_THRESHOLD_MM
        ),
    }


def water_excess_features(
    window: pd.DataFrame, critical: pd.DataFrame
) -> dict[str, float | int]:
    result: dict[str, float | int] = {}
    for suffix, period in (("janela", window), ("dez_jan", critical)):
        precipitation = period["PRECTOTCORR"]
        result[f"cwd_{suffix}_dias"] = longest_run(
            precipitation >= WET_DAY_THRESHOLD_MM
        )
        result[f"rx1day_{suffix}_mm"] = round(float(precipitation.max()), 6)
        result[f"rx5day_{suffix}_mm"] = round(rx5day(precipitation), 6)
        result[f"r20mm_{suffix}_dias"] = int(
            (precipitation >= HEAVY_RAIN_THRESHOLD_MM).sum()
        )
    return result


def temperature_features(
    window: pd.DataFrame,
    initial: pd.DataFrame,
    critical: pd.DataFrame,
) -> dict[str, float | int]:
    return {
        "graus_dia_out_nov_tb7_6_c_dia": round(
            float((initial["T2M"] - 7.6).clip(lower=0).sum()), 6
        ),
        "desvio_termico_dez_jan_25_c": round(
            float((critical["T2M"] - 25.0).abs().mean()), 6
        ),
        "dias_tmax_acima_40_dez_jan": int((critical["T2M_MAX"] > 40.0).sum()),
        "amplitude_termica_media_janela_c": round(
            float((window["T2M_MAX"] - window["T2M_MIN"]).mean()), 6
        ),
        "tmax_absoluta_janela_c": round(float(window["T2M_MAX"].max()), 6),
        "tmin_absoluta_janela_c": round(float(window["T2M_MIN"].min()), 6),
    }


def radiation_features(
    window: pd.DataFrame, critical: pd.DataFrame
) -> dict[str, float]:
    return {
        "radiacao_acumulada_janela_mj_m2": round(
            float(window["ALLSKY_SFC_SW_DWN"].sum()), 6
        ),
        "radiacao_acumulada_dez_jan_mj_m2": round(
            float(critical["ALLSKY_SFC_SW_DWN"].sum()), 6
        ),
    }


def photothermal_features(
    initial: pd.DataFrame, critical: pd.DataFrame
) -> dict[str, float]:
    initial_denominator = float(initial["T2M"].mean() - 7.6)
    critical_denominator = float(critical["T2M"].mean())
    if initial_denominator <= 0 or critical_denominator <= 0:
        raise EcophysiologyValidationError(
            "Denominador não positivo no coeficiente fototérmico."
        )
    return {
        "coef_fototermico_out_nov_tb7_6_mj_m2_dia_c": round(
            float(initial["ALLSKY_SFC_SW_DWN"].mean()) / initial_denominator,
            6,
        ),
        "coef_fototermico_dez_jan_tb0_mj_m2_dia_c": round(
            float(critical["ALLSKY_SFC_SW_DWN"].mean()) / critical_denominator,
            6,
        ),
    }


def calculate_group_features(
    daily: dict[str, pd.DataFrame], scenario: str, end_month: int
) -> dict[str, pd.DataFrame]:
    group_rows: dict[str, list[dict[str, float | int | str]]] = {
        group: [] for group in GROUP_ORDER
    }
    for year in EXPECTED_YEARS:
        for municipality in MUNICIPIOS:
            frame = daily[municipality]
            initial = select_period(
                frame,
                date(year - 1, 10, 1),
                date(year - 1, 11, 30),
                f"{municipality}, {year}, outubro–novembro",
            )
            critical = select_period(
                frame,
                date(year - 1, 12, 1),
                date(year, 1, 31),
                f"{municipality}, {year}, dezembro–janeiro",
            )
            window = select_period(
                frame,
                date(year - 1, 10, 1),
                scenario_end(year, end_month),
                f"{municipality}, {year}, {scenario}",
            )
            values_by_group = {
                "precipitacao": precipitation_features(window, critical),
                "deficiencia_hidrica": water_deficit_features(window, critical),
                "excesso_hidrico": water_excess_features(window, critical),
                "temperatura": temperature_features(window, initial, critical),
                "radiacao_solar": radiation_features(window, critical),
                "coeficiente_fototermico": photothermal_features(initial, critical),
            }
            for group, values in values_by_group.items():
                group_rows[group].append(
                    {"ano": year, "municipio": municipality, **values}
                )

    frames = {group: pd.DataFrame(rows) for group, rows in group_rows.items()}
    expected_columns = {
        group: [item.atributo for item in FEATURE_CATALOG if item.grupo == group]
        for group in GROUP_ORDER
    }
    for group, frame in frames.items():
        if len(frame) != EXPECTED_ROWS or frame[KEYS].duplicated().any():
            raise EcophysiologyValidationError(
                f"Painel ecofisiológico incompleto no grupo {group}."
            )
        actual = [column for column in frame.columns if column not in KEYS]
        if actual != expected_columns[group]:
            raise EcophysiologyValidationError(
                f"Colunas divergentes no grupo {group}: {actual}."
            )
        if not np.isfinite(frame[actual].to_numpy(dtype=float)).all():
            raise EcophysiologyValidationError(
                f"Valor não finito no grupo {group}."
            )
    return frames


def load_base_dataset(filename: str) -> pd.DataFrame:
    path = BASE_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Dataset básico não encontrado: {path}")
    frame = pd.read_csv(path)
    if len(frame) != EXPECTED_ROWS or frame[KEYS].duplicated().any():
        raise EcophysiologyValidationError(f"Painel básico inválido em {path}.")
    if TARGET not in frame or frame.isna().any().any():
        raise EcophysiologyValidationError(f"Dataset básico incompleto em {path}.")
    return frame


def merge_features(
    base: pd.DataFrame, groups: dict[str, pd.DataFrame], selected: tuple[str, ...]
) -> pd.DataFrame:
    result = base.drop(columns=[TARGET]).copy()
    for group in selected:
        result = result.merge(
            groups[group], on=KEYS, how="left", validate="one_to_one"
        )
    result[TARGET] = base[TARGET].to_numpy()
    if len(result) != EXPECTED_ROWS or result.isna().any().any():
        raise EcophysiologyValidationError(
            f"Dataset integrado inválido para os grupos {selected}."
        )
    return result


def write_catalog() -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    catalog = pd.DataFrame(asdict(item) for item in FEATURE_CATALOG)
    catalog.to_csv(REPORT_DIR / "catalogo_atributos.csv", index=False, encoding="utf-8")


def write_report(summary: pd.DataFrame) -> None:
    group_counts = {
        group: sum(item.grupo == group for item in FEATURE_CATALOG)
        for group in GROUP_ORDER
    }
    lines = [
        "# Catálogo de atributos ecofisiológicos",
        "",
        "Os atributos foram derivados exclusivamente das séries diárias dos "
        "centroides da NASA POWER. Eles serão acrescentados ao dataset básico com "
        "janela iniciada em outubro. Nenhum atributo utiliza o rendimento observado.",
        "",
        "## Variáveis diretas e proxies",
        "",
        "Um atributo direto resume uma variável efetivamente presente na fonte, "
        "como chuva, temperatura ou radiação. Um proxy é calculado de forma exata, "
        "mas representa apenas uma parte do fenômeno ecofisiológico. Por exemplo, "
        "a sequência de dias secos descreve estiagem meteorológica, enquanto a "
        "deficiência hídrica da planta também depende de evapotranspiração, solo e "
        "sistema radicular.",
        "",
        "As medidas de excesso hídrico têm a mesma restrição: chuva persistente ou "
        "intensa pode favorecer saturação, mas os dados não informam infiltração, "
        "relevo nem drenagem. Os nomes e a interpretação preservam essa distinção.",
        "",
        "## Proxies de calendário",
        "",
        "O estudo não possui datas históricas de semeadura, estádios fenológicos, "
        "cultivar, grupo de maturidade relativa ou propriedades do solo. Por isso, "
        "outubro–novembro aproxima o estabelecimento e o desenvolvimento vegetativo, "
        "enquanto dezembro–janeiro aproxima o período de maior demanda hídrica e o "
        "desenvolvimento reprodutivo. A escolha de dezembro–janeiro é apoiada pela "
        "discussão do livro sobre os meses mais críticos para a cultura no Rio "
        "Grande do Sul. Outubro–novembro decorre do início de janela adotado no "
        "experimento e antecede esse período crítico.",
        "",
        "Esses intervalos são aproximações fixas para todas as safras e municípios. "
        "Eles não afirmam que uma lavoura específica estava em determinado estádio. "
        "A expressão `janela disponível` significa outubro até o corte do cenário: "
        "31 de janeiro, último dia de fevereiro ou 30 de abril.",
        "",
        "## Grupos produzidos",
        "",
        "| Grupo | Novos atributos | Natureza principal |",
        "|---|---:|---|",
        f"| Precipitação | {group_counts['precipitacao']} | Direta |",
        f"| Deficiência hídrica | {group_counts['deficiencia_hidrica']} | Proxy meteorológico |",
        f"| Excesso hídrico | {group_counts['excesso_hidrico']} | Proxy pluviométrico |",
        f"| Temperatura | {group_counts['temperatura']} | Direta, com períodos aproximados |",
        f"| Radiação solar | {group_counts['radiacao_solar']} | Direta, com períodos aproximados |",
        f"| Coeficiente fototérmico | {group_counts['coeficiente_fototermico']} | Proxy de calendário |",
        f"| Todos os grupos | {len(FEATURE_CATALOG)} | Combinação dos anteriores |",
        "",
        "Os índices de precipitação adotam 1 mm para separar dias secos e chuvosos. "
        "Foram usados CDD, CWD, SDII, RX1day, RX5day e R20mm conforme as definições "
        "do ETCCDI/Climdex. O livro fundamenta a importância da quantidade e da "
        "distribuição da precipitação; a padronização fornece as fórmulas operacionais.",
        "",
        "A temperatura-base de 7,6 °C, as temperaturas ótimas de 31,5 °C e 25 °C "
        "e o limite superior de 40 °C vêm das temperaturas cardinais apresentadas "
        "no Capítulo 2. O coeficiente fototérmico usa base 7,6 °C em outubro–novembro "
        "e 0 °C em dezembro–janeiro. A NASA POWER informou "
        "`ALLSKY_SFC_SW_DWN` em MJ/m²/dia na consulta da comunidade `AG`; portanto, "
        "não foi aplicada conversão de unidade.",
        "",
        "O afastamento da temperatura ótima inicial de 31,5 °C foi considerado e "
        "retirado antes da modelagem. Nos dados de outubro–novembro, `T2M` variou "
        "de 9,98 °C a 28,31 °C; por isso, esse afastamento apresentou relação linear "
        "exata com os graus-dia de base 7,6 °C no período fixo de 61 dias. A exclusão "
        "evita duas colunas com a mesma informação.",
        "",
        "Fotoperíodo, limites fotoperiódicos e juvenilidade foram excluídos por "
        "decisão do pesquisador devido à ausência de datas fenológicas e informações "
        "de cultivar. O catálogo detalhado registra fórmula, unidade, período, "
        "interpretação, limitação e fonte para cada atributo incluído.",
        "",
        "## Datasets gerados",
        "",
        "| Grupo | Cenário | Linhas | Atributos básicos | Novos | Total climático |",
        "|---|---|---:|---:|---:|---:|",
    ]
    scenario_names = {
        "ate_janeiro": "Até janeiro",
        "ate_fevereiro": "Até fevereiro",
        "safra_completa": "Até abril",
    }
    for row in summary.itertuples(index=False):
        lines.append(
            f"| {row.grupo} | {scenario_names[row.cenario]} | {row.linhas} | "
            f"{row.atributos_basicos} | {row.novos_atributos} | "
            f"{row.total_atributos_climaticos} |"
        )
    lines.extend(
        [
            "",
            "O grupo `todos` é a união exata dos seis grupos individuais. Os três "
            "cenários preservam as 336 chaves município–safra, os rendimentos e os "
            "atributos básicos da comparação de outubro.",
            "",
        ]
    )
    (REPORT_DIR / "relatorio_atributos_ecofisiologicos.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )


def main() -> None:
    daily = load_daily_data()
    summary_rows: list[dict[str, int | str]] = []
    critical_reference: pd.DataFrame | None = None
    for scenario, (filename, end_month) in SCENARIOS.items():
        base = load_base_dataset(filename)
        groups = calculate_group_features(daily, scenario, end_month)

        critical_columns = [
            item.atributo
            for item in FEATURE_CATALOG
            if item.periodo in {"outubro–novembro", "dezembro–janeiro"}
        ]
        current_critical = merge_features(base[KEYS + [TARGET]], groups, GROUP_ORDER)
        current_critical = current_critical[KEYS + critical_columns]
        if critical_reference is None:
            critical_reference = current_critical
        else:
            pd.testing.assert_frame_equal(
                critical_reference, current_critical, check_exact=True
            )

        configurations = {group: (group,) for group in GROUP_ORDER}
        configurations["todos"] = GROUP_ORDER
        basic_features = len(base.columns) - len(KEYS) - 1
        for output_group, selected in configurations.items():
            dataset = merge_features(base, groups, selected)
            output_path = OUTPUT_DIR / output_group / filename
            output_path.parent.mkdir(parents=True, exist_ok=True)
            dataset.to_csv(
                output_path,
                index=False,
                encoding="utf-8",
                float_format="%.6f",
            )
            new_features = len(dataset.columns) - len(base.columns)
            summary_rows.append(
                {
                    "grupo": output_group,
                    "cenario": scenario,
                    "linhas": len(dataset),
                    "atributos_basicos": basic_features,
                    "novos_atributos": new_features,
                    "total_atributos_climaticos": basic_features + new_features,
                }
            )
            print(
                f"Gerado: {output_path} — {len(dataset)} linhas, "
                f"{new_features} novos atributos."
            )

    summary = pd.DataFrame(summary_rows)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    summary.to_csv(
        REPORT_DIR / "resumo_datasets.csv", index=False, encoding="utf-8"
    )
    write_catalog()
    write_report(summary)
    print(f"Catálogo: {REPORT_DIR / 'catalogo_atributos.csv'}")
    print(f"Relatório: {REPORT_DIR / 'relatorio_atributos_ecofisiologicos.md'}")


if __name__ == "__main__":
    try:
        main()
    except (EcophysiologyValidationError, AssertionError) as error:
        raise SystemExit(f"Erro de validação: {error}") from error

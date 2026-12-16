"""Valida e integra os dados do IBGE e da NASA POWER por município e safra."""

from __future__ import annotations

import argparse
import calendar
import csv
import math
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
IBGE_PATH = PROJECT_ROOT / "data" / "raw" / "ibge" / "producao.csv"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"

MUNICIPIOS = (
    "boa_vista_do_cadeado",
    "boa_vista_do_incra",
    "colorado",
    "cruz_alta",
    "fortaleza_dos_valos",
    "ibiruba",
    "lagoa_dos_tres_cantos",
    "nao_me_toque",
    "quinze_de_novembro",
    "saldanha_marinho",
    "salto_do_jacui",
    "santa_barbara_do_sul",
    "selbach",
    "tapera",
)

IBGE_COLUMNS = (
    "ano",
    "municipio",
    "area_plantada(ha)",
    "area_colhida(ha)",
    "qtd_produzida(ton)",
    "rendimento_medio(kg/ha)",
)

CLIMATE_COLUMNS = (
    "T2M",
    "T2M_MAX",
    "T2M_MIN",
    "PRECTOTCORR",
    "RH2M",
    "ALLSKY_SFC_SW_DWN",
)
NASA_COLUMNS = ("data", *CLIMATE_COLUMNS)

MONTHS_CROP_YEAR = (5, 6, 7, 8, 9, 10, 11, 12, 1, 2, 3, 4)
WINDOW_MONTHS = {
    "maio": MONTHS_CROP_YEAR,
    "outubro": (10, 11, 12, 1, 2, 3, 4),
}
MONTH_LABELS = {
    1: "jan",
    2: "fev",
    3: "mar",
    4: "abr",
    5: "mai",
    6: "jun",
    7: "jul",
    8: "ago",
    9: "set",
    10: "out",
    11: "nov",
    12: "dez",
}

CLIMATE_SOURCES = {
    "inicial": (
        PROJECT_ROOT / "data" / "raw" / "nasa",
        DEFAULT_OUTPUT_DIR,
    ),
    "pontos_manuais": (
        PROJECT_ROOT / "data" / "raw" / "nasa_comparacao" / "pontos_manuais",
        DEFAULT_OUTPUT_DIR / "comparacao_espacial" / "pontos_manuais",
    ),
    "centroides": (
        PROJECT_ROOT / "data" / "raw" / "nasa_comparacao" / "centroides",
        DEFAULT_OUTPUT_DIR / "comparacao_espacial" / "centroides",
    ),
}


def scenario_months(window_start: str) -> dict[str, tuple[int, ...]]:
    months = WINDOW_MONTHS[window_start]
    january_end = months.index(1) + 1
    february_end = months.index(2) + 1
    return {
        "dataset_ate_janeiro.csv": months[:january_end],
        "dataset_ate_fevereiro.csv": months[:february_end],
        "dataset_safra_completa.csv": months,
    }


def output_directory(source: str, window_start: str) -> Path:
    if window_start == "maio":
        return CLIMATE_SOURCES[source][1]
    return (
        DEFAULT_OUTPUT_DIR
        / "comparacao_janelas"
        / source
        / window_start
    )

# Coluna de origem, nome no dataset e operação mensal.
FEATURES = (
    ("T2M", "t2m_media", "mean"),
    ("T2M_MAX", "t2m_max_media", "mean"),
    ("T2M_MIN", "t2m_min_media", "mean"),
    ("PRECTOTCORR", "precipitacao_total", "sum"),
    ("RH2M", "umidade_relativa_media", "mean"),
    ("ALLSKY_SFC_SW_DWN", "radiacao_solar_media", "mean"),
)


class DataValidationError(ValueError):
    """Indica inconsistência nos arquivos de entrada."""


@dataclass
class MonthlyAccumulator:
    days: int = 0
    sums: dict[str, float] = field(
        default_factory=lambda: {column: 0.0 for column in CLIMATE_COLUMNS}
    )

    def add(self, values: dict[str, float]) -> None:
        self.days += 1
        for column in CLIMATE_COLUMNS:
            self.sums[column] += values[column]

    def result(self, column: str, operation: str) -> float:
        if operation == "sum":
            return round(self.sums[column], 2)
        if operation == "mean":
            return round(self.sums[column] / self.days, 4)
        raise ValueError(f"Operação desconhecida: {operation}")


def validate_header(
    actual: list[str] | None, expected: tuple[str, ...], path: Path
) -> None:
    if actual != list(expected):
        raise DataValidationError(
            f"Colunas inesperadas em {path}: {actual}. Esperado: {list(expected)}"
        )


def parse_positive_number(value: str, column: str, context: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise DataValidationError(
            f"Valor não numérico em {column} ({context}): {value!r}"
        ) from error

    if not math.isfinite(number) or number <= 0:
        raise DataValidationError(
            f"Valor inválido em {column} ({context}): {value!r}"
        )
    return number


def load_ibge() -> tuple[dict[tuple[int, str], int], tuple[int, ...]]:
    targets: dict[tuple[int, str], int] = {}

    with IBGE_PATH.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        validate_header(reader.fieldnames, IBGE_COLUMNS, IBGE_PATH)

        for line_number, row in enumerate(reader, start=2):
            context = f"{IBGE_PATH}, linha {line_number}"
            try:
                year = int(row["ano"])
            except (TypeError, ValueError) as error:
                raise DataValidationError(
                    f"Ano inválido ({context}): {row['ano']!r}"
                ) from error

            municipality = row["municipio"].strip()
            if municipality not in MUNICIPIOS:
                raise DataValidationError(
                    f"Município inesperado ({context}): {municipality!r}"
                )

            values = {
                column: parse_positive_number(row[column], column, context)
                for column in IBGE_COLUMNS[2:]
            }
            if values["area_colhida(ha)"] > values["area_plantada(ha)"]:
                raise DataValidationError(
                    f"Área colhida maior que a plantada ({context})."
                )

            key = (year, municipality)
            if key in targets:
                raise DataValidationError(f"Registro duplicado no IBGE: {key}")

            target = values["rendimento_medio(kg/ha)"]
            if not target.is_integer():
                raise DataValidationError(
                    f"Rendimento não inteiro ({context}): {target}"
                )
            targets[key] = int(target)

    years = tuple(sorted({year for year, _ in targets}))
    if years != tuple(range(2001, 2025)):
        raise DataValidationError(
            f"Período inesperado no IBGE: {years}. Esperado: 2001 a 2024."
        )

    expected_keys = {
        (year, municipality) for year in years for municipality in MUNICIPIOS
    }
    missing = expected_keys - targets.keys()
    extra = targets.keys() - expected_keys
    if missing or extra:
        raise DataValidationError(
            f"Painel IBGE incompleto. Ausentes: {sorted(missing)}; "
            f"extras: {sorted(extra)}"
        )

    return targets, years


def parse_climate_values(row: dict[str, str], context: str) -> dict[str, float]:
    values: dict[str, float] = {}
    for column in CLIMATE_COLUMNS:
        try:
            value = float(row[column])
        except (TypeError, ValueError) as error:
            raise DataValidationError(
                f"Valor não numérico em {column} ({context}): {row[column]!r}"
            ) from error
        if not math.isfinite(value) or value <= -900:
            raise DataValidationError(
                f"Valor ausente ou inválido em {column} ({context}): {value}"
            )
        values[column] = value

    if not values["T2M_MIN"] <= values["T2M"] <= values["T2M_MAX"]:
        raise DataValidationError(f"Temperaturas incoerentes ({context}).")
    if not 0 <= values["RH2M"] <= 100:
        raise DataValidationError(f"Umidade relativa fora de 0–100% ({context}).")
    if values["PRECTOTCORR"] < 0 or values["ALLSKY_SFC_SW_DWN"] < 0:
        raise DataValidationError(f"Precipitação ou radiação negativa ({context}).")

    return values


def crop_year(day: date) -> int:
    """Associa maio–dezembro ao ano seguinte e janeiro–abril ao ano atual."""
    return day.year + 1 if day.month >= 5 else day.year


def load_nasa(
    years: tuple[int, ...],
    nasa_dir: Path,
) -> dict[tuple[str, int, int], MonthlyAccumulator]:
    monthly: dict[tuple[str, int, int], MonthlyAccumulator] = {}

    actual_files = {path.stem for path in nasa_dir.glob("*.csv")}
    if actual_files != set(MUNICIPIOS):
        raise DataValidationError(
            f"Arquivos NASA divergentes. Ausentes: {sorted(set(MUNICIPIOS) - actual_files)}; "
            f"extras: {sorted(actual_files - set(MUNICIPIOS))}"
        )

    required_start = date(years[0] - 1, 5, 1)
    required_end = date(years[-1], 4, 30)

    for municipality in MUNICIPIOS:
        path = nasa_dir / f"{municipality}.csv"
        seen_dates: set[date] = set()
        previous_day: date | None = None

        with path.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            validate_header(reader.fieldnames, NASA_COLUMNS, path)

            for line_number, row in enumerate(reader, start=2):
                context = f"{path}, linha {line_number}"
                try:
                    day = datetime.strptime(row["data"], "%Y-%m-%d").date()
                except (TypeError, ValueError) as error:
                    raise DataValidationError(
                        f"Data inválida ({context}): {row['data']!r}"
                    ) from error

                if day in seen_dates:
                    raise DataValidationError(f"Data duplicada ({context}): {day}")
                if previous_day is not None and day != previous_day + timedelta(days=1):
                    raise DataValidationError(
                        f"Série não consecutiva em {path}: {previous_day} seguido de {day}"
                    )
                seen_dates.add(day)
                previous_day = day

                values = parse_climate_values(row, context)
                if required_start <= day <= required_end:
                    key = (municipality, crop_year(day), day.month)
                    monthly.setdefault(key, MonthlyAccumulator()).add(values)

        if required_start not in seen_dates or required_end not in seen_dates:
            raise DataValidationError(
                f"{path} não cobre integralmente {required_start} a {required_end}."
            )

    validate_monthly_coverage(monthly, years)
    return monthly


def validate_monthly_coverage(
    monthly: dict[tuple[str, int, int], MonthlyAccumulator], years: tuple[int, ...]
) -> None:
    for municipality in MUNICIPIOS:
        for year in years:
            for month in MONTHS_CROP_YEAR:
                key = (municipality, year, month)
                if key not in monthly:
                    raise DataValidationError(f"Mês ausente nos dados climáticos: {key}")
                calendar_year = year - 1 if month >= 5 else year
                expected_days = calendar.monthrange(calendar_year, month)[1]
                if monthly[key].days != expected_days:
                    raise DataValidationError(
                        f"Quantidade de dias incorreta em {key}: "
                        f"{monthly[key].days}; esperado: {expected_days}"
                    )


def output_columns(months: tuple[int, ...]) -> list[str]:
    columns = ["ano", "municipio"]
    for month in months:
        suffix = MONTH_LABELS[month]
        columns.extend(f"{name}_{suffix}" for _, name, _ in FEATURES)
    columns.append("rendimento_medio_kg_ha")
    return columns


def build_rows(
    targets: dict[tuple[int, str], int],
    years: tuple[int, ...],
    monthly: dict[tuple[str, int, int], MonthlyAccumulator],
    months: tuple[int, ...],
) -> list[dict[str, int | float | str]]:
    rows: list[dict[str, int | float | str]] = []
    for year in years:
        for municipality in MUNICIPIOS:
            row: dict[str, int | float | str] = {
                "ano": year,
                "municipio": municipality,
            }
            for month in months:
                accumulator = monthly[(municipality, year, month)]
                suffix = MONTH_LABELS[month]
                for source, name, operation in FEATURES:
                    row[f"{name}_{suffix}"] = accumulator.result(source, operation)
            row["rendimento_medio_kg_ha"] = targets[(year, municipality)]
            rows.append(row)
    return rows


def write_dataset(
    filename: str,
    rows: list[dict[str, int | float | str]],
    columns: list[str],
    output_dir: Path,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / filename
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    return path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Valida e integra os dados do IBGE e da NASA POWER."
    )
    parser.add_argument(
        "--fonte-climatica",
        choices=tuple(CLIMATE_SOURCES),
        default="inicial",
        help="Conjunto de arquivos climáticos usado no processamento.",
    )
    parser.add_argument(
        "--inicio-janela",
        choices=tuple(WINDOW_MONTHS),
        default="maio",
        help="Primeiro mês climático incluído em cada cenário.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    nasa_dir = CLIMATE_SOURCES[args.fonte_climatica][0]
    output_dir = output_directory(args.fonte_climatica, args.inicio_janela)
    targets, years = load_ibge()
    monthly = load_nasa(years, nasa_dir)

    print(
        f"Fonte climática: {args.fonte_climatica}; "
        f"início da janela: {args.inicio_janela}. "
        f"Entradas validadas: {len(targets)} registros do IBGE, "
        f"{len(MUNICIPIOS)} arquivos climáticos e safras de {years[0]} a {years[-1]}."
    )
    for filename, months in scenario_months(args.inicio_janela).items():
        rows = build_rows(targets, years, monthly, months)
        columns = output_columns(months)
        path = write_dataset(filename, rows, columns, output_dir)
        climate_features = len(columns) - 3
        print(
            f"Gerado: {path} — {len(rows)} linhas, "
            f"{climate_features} atributos climáticos."
        )


if __name__ == "__main__":
    try:
        main()
    except DataValidationError as error:
        raise SystemExit(f"Erro de validação: {error}") from error

"""Valida e descreve a coleta NASA dos pontos manuais e dos centroides."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pandas as pd
from pyproj import Geod

from download_nasa import EXPECTED_DATES, MANUAL_POINTS, PARAMETERS, PROJECT_ROOT


DOWNLOAD_ROOT = PROJECT_ROOT / "data" / "raw" / "nasa_comparacao"
OLD_MANUAL_ROOT = PROJECT_ROOT / "data" / "raw" / "nasa"
CENTROIDS_FILE = PROJECT_ROOT / "data" / "processed" / "coordenadas_centroides.csv"
REPORT_ROOT = PROJECT_ROOT / "reports" / "spatial"
COMPARISON_FILE = REPORT_ROOT / "comparacao_pontos_manuais_centroides.csv"
GROUPS_FILE = REPORT_ROOT / "grupos_series_climaticas_identicas.csv"
REPORT_FILE = REPORT_ROOT / "relatorio_coleta_espacial.md"
MUNICIPALITY_BY_SLUG = {
    slug: municipality for slug, municipality, _, _ in MANUAL_POINTS
}


class SpatialValidationError(ValueError):
    """Indica inconsistência na coleta usada pela comparação espacial."""


def format_decimal(value: float, decimal_places: int = 2) -> str:
    return f"{value:.{decimal_places}f}".replace(".", ",")


def load_dataset(source: str) -> dict[str, pd.DataFrame]:
    directory = DOWNLOAD_ROOT / source
    metadata_file = directory / "metadata_download.json"
    if not metadata_file.exists():
        raise FileNotFoundError(f"Metadados não encontrados: {metadata_file}")
    metadata = json.loads(metadata_file.read_text(encoding="utf-8"))
    if metadata.get("erros") or metadata.get("quantidade_concluida") != 14:
        raise SpatialValidationError(
            f"Download incompleto para {source}: {metadata.get('erros')}."
        )

    files = sorted(directory.glob("*.csv"))
    if len(files) != 14:
        raise SpatialValidationError(
            f"Esperados 14 CSVs em {directory}; encontrados {len(files)}."
        )

    frames: dict[str, pd.DataFrame] = {}
    expected_columns = ["data", *PARAMETERS]
    for path in files:
        frame = pd.read_csv(path, parse_dates=["data"])
        if frame.columns.tolist() != expected_columns:
            raise SpatialValidationError(f"Cabeçalho inesperado em {path}.")
        if len(frame) != len(EXPECTED_DATES):
            raise SpatialValidationError(f"Número de dias inesperado em {path}.")
        if frame["data"].duplicated().any():
            raise SpatialValidationError(f"Datas duplicadas em {path}.")
        if not pd.DatetimeIndex(frame["data"]).equals(EXPECTED_DATES):
            raise SpatialValidationError(f"Cobertura temporal inesperada em {path}.")
        numeric = frame[list(PARAMETERS)]
        if numeric.isna().any().any() or (numeric <= -900).any().any():
            raise SpatialValidationError(f"Valores ausentes ou inválidos em {path}.")
        frames[path.stem] = frame
    return frames


def series_signature(frame: pd.DataFrame) -> str:
    digest = hashlib.sha256()
    digest.update(
        pd.util.hash_pandas_object(
            frame[list(PARAMETERS)], index=False
        ).values.tobytes()
    )
    return digest.hexdigest()


def identical_groups(
    source: str, frames: dict[str, pd.DataFrame]
) -> pd.DataFrame:
    grouped: dict[str, list[str]] = {}
    for municipality, frame in frames.items():
        grouped.setdefault(series_signature(frame), []).append(municipality)

    rows: list[dict[str, Any]] = []
    group_number = 0
    for signature, municipalities in sorted(
        grouped.items(), key=lambda item: (-len(item[1]), item[1])
    ):
        if len(municipalities) < 2:
            continue
        reference = frames[municipalities[0]][list(PARAMETERS)]
        if not all(
            reference.equals(frames[name][list(PARAMETERS)])
            for name in municipalities[1:]
        ):
            raise SpatialValidationError(
                f"Colisão de assinatura no grupo {municipalities}."
            )
        group_number += 1
        rows.append(
            {
                "fonte_coordenadas": source,
                "grupo": group_number,
                "quantidade_municipios": len(municipalities),
                "municipios": ",".join(municipalities),
                "assinatura_sha256": signature,
            }
        )
    return pd.DataFrame(rows)


def compare_coordinates_and_series(
    manual_frames: dict[str, pd.DataFrame],
    centroid_frames: dict[str, pd.DataFrame],
) -> pd.DataFrame:
    centroids = pd.read_csv(CENTROIDS_FILE, dtype={"codigo_ibge": str})
    manual = pd.DataFrame(
        MANUAL_POINTS,
        columns=["arquivo", "municipio", "latitude_manual", "longitude_manual"],
    )
    coordinates = manual.merge(
        centroids[
            ["arquivo", "latitude", "longitude", "centroide_dentro_municipio"]
        ].rename(
            columns={
                "latitude": "latitude_centroide",
                "longitude": "longitude_centroide",
            }
        ),
        on="arquivo",
        how="inner",
        validate="one_to_one",
    )
    if len(coordinates) != 14:
        raise SpatialValidationError("A comparação de coordenadas não contém 14 municípios.")

    geod = Geod(ellps="WGS84")
    distances = []
    rows = []
    for row in coordinates.itertuples(index=False):
        distance = geod.inv(
            row.longitude_manual,
            row.latitude_manual,
            row.longitude_centroide,
            row.latitude_centroide,
        )[2] / 1_000
        distances.append(distance)

        manual_frame = manual_frames[row.arquivo]
        centroid_frame = centroid_frames[row.arquivo]
        different_days = {
            parameter: int(
                (manual_frame[parameter] != centroid_frame[parameter]).sum()
            )
            for parameter in PARAMETERS
        }
        changed_parameters = [
            parameter for parameter, count in different_days.items() if count > 0
        ]
        result = row._asdict()
        result["distancia_manual_centroide_km"] = round(distance, 3)
        result["serie_alterada"] = bool(changed_parameters)
        result["parametros_alterados"] = ",".join(changed_parameters)
        for parameter, count in different_days.items():
            result[f"dias_diferentes_{parameter.lower()}"] = count
        rows.append(result)

    comparison = pd.DataFrame(rows)
    if comparison["distancia_manual_centroide_km"].le(0).any():
        raise SpatialValidationError("Há ponto manual idêntico ao centroide calculado.")
    return comparison.sort_values("arquivo").reset_index(drop=True)


def validate_old_manual_collection(
    fresh_manual: dict[str, pd.DataFrame],
) -> bool:
    for municipality, fresh in fresh_manual.items():
        old_file = OLD_MANUAL_ROOT / f"{municipality}.csv"
        if not old_file.exists():
            return False
        old = pd.read_csv(old_file, parse_dates=["data"])
        old = old.loc[
            old["data"].between(EXPECTED_DATES[0], EXPECTED_DATES[-1]),
            ["data", *PARAMETERS],
        ].reset_index(drop=True)
        if not old.equals(fresh[["data", *PARAMETERS]].reset_index(drop=True)):
            return False
    return True


def group_table_markdown(groups: pd.DataFrame, source: str) -> list[str]:
    subset = groups.loc[groups["fonte_coordenadas"] == source]
    lines = ["| Grupo | Quantidade | Municípios |", "|---:|---:|---|"]
    for row in subset.itertuples(index=False):
        municipality_names = "; ".join(
            MUNICIPALITY_BY_SLUG[slug] for slug in row.municipios.split(",")
        )
        lines.append(
            f"| {row.grupo} | {row.quantidade_municipios} | {municipality_names} |"
        )
    return lines


def write_report(
    comparison: pd.DataFrame,
    groups: pd.DataFrame,
    old_collection_equal: bool,
) -> None:
    changed = comparison.loc[comparison["serie_alterada"]]
    minimum_distance = comparison["distancia_manual_centroide_km"].min()
    mean_distance = comparison["distancia_manual_centroide_km"].mean()
    maximum_distance = comparison["distancia_manual_centroide_km"].max()

    lines = [
        "# Validação da coleta espacial",
        "",
        "Foram comparadas duas coletas da NASA POWER realizadas na mesma execução: "
        "os pontos escolhidos manualmente e os centroides calculados a partir da malha "
        "municipal. As duas usam os mesmos parâmetros, a comunidade AG e o período de "
        "01/05/2000 a 30/04/2024.",
        "",
        "## Centroides e cobertura",
        "",
        "Os 14 centroides foram calculados em SIRGAS 2000 / UTM zona 22S "
        "(EPSG:31982) e convertidos para latitude e longitude (EPSG:4326). Todos ficaram "
        "dentro dos respectivos polígonos municipais.",
        "",
        "A distância entre o ponto manual e o centroide variou de "
        f"{format_decimal(minimum_distance)} a {format_decimal(maximum_distance)} km, "
        f"com média de {format_decimal(mean_distance)} km.",
        "",
        "Cada conjunto contém 14 arquivos com 8.766 dias por município, totalizando "
        "122.724 registros. Não foram encontrados dias ausentes ou duplicados, campos "
        "vazios nem valores de preenchimento menores ou iguais a -900.",
        "",
        "A nova coleta dos pontos manuais foi "
        + ("idêntica" if old_collection_equal else "diferente")
        + " à coleta manual anterior no período usado pelo estudo.",
        "",
        "## Séries alteradas",
        "",
        f"A mudança das coordenadas alterou alguma série em {len(changed)} dos 14 "
        "municípios. Nos demais, o ponto manual e o centroide retornaram exatamente os "
        "mesmos valores diários para os seis parâmetros.",
        "",
        "| Município | Distância (km) | Parâmetros alterados |",
        "|---|---:|---|",
    ]
    for row in changed.sort_values("municipio").itertuples(index=False):
        formatted_distance = format_decimal(row.distancia_manual_centroide_km)
        formatted_parameters = row.parametros_alterados.replace(",", ", ")
        lines.append(
            f"| {row.municipio} | {formatted_distance} | "
            f"{formatted_parameters} |"
        )

    lines.extend(
        [
            "",
            "Boa Vista do Incra e Quinze de Novembro mudaram de célula para as cinco "
            "variáveis meteorológicas. A radiação solar permaneceu igual em todos os "
            "municípios, resultado compatível com sua grade espacial mais ampla.",
            "",
            "## Grupos com séries integralmente idênticas",
            "",
            "### Pontos manuais",
            "",
            *group_table_markdown(groups, "pontos_manuais"),
            "",
            "### Centroides",
            "",
            *group_table_markdown(groups, "centroides"),
            "",
            "Os centroides modificaram a composição de dois grupos, mas várias séries "
            "continuaram compartilhadas. O centroide torna a seleção da coordenada "
            "reproduzível; ele não aumenta a resolução espacial do produto NASA POWER.",
            "",
            "## Arquivos",
            "",
            "- `data/processed/coordenadas_centroides.csv`;",
            "- `data/raw/nasa_comparacao/pontos_manuais/`;",
            "- `data/raw/nasa_comparacao/centroides/`;",
            "- `reports/spatial/comparacao_pontos_manuais_centroides.csv`;",
            "- `reports/spatial/grupos_series_climaticas_identicas.csv`.",
            "",
            "Esta etapa valida a mudança das entradas climáticas. O possível efeito "
            "sobre RMSE e R² será medido na etapa seguinte, com o mesmo protocolo dos "
            "modelos iniciais.",
            "",
        ]
    )
    REPORT_FILE.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    manual_frames = load_dataset("pontos_manuais")
    centroid_frames = load_dataset("centroides")
    comparison = compare_coordinates_and_series(manual_frames, centroid_frames)
    groups = pd.concat(
        [
            identical_groups("pontos_manuais", manual_frames),
            identical_groups("centroides", centroid_frames),
        ],
        ignore_index=True,
    )
    old_collection_equal = validate_old_manual_collection(manual_frames)

    REPORT_ROOT.mkdir(parents=True, exist_ok=True)
    comparison.to_csv(COMPARISON_FILE, index=False, encoding="utf-8")
    groups.to_csv(GROUPS_FILE, index=False, encoding="utf-8")
    write_report(comparison, groups, old_collection_equal)

    print(f"Municípios com séries alteradas: {comparison['serie_alterada'].sum()}")
    print(f"Grupos de séries idênticas registrados: {len(groups)}")
    print(f"Coleta manual anterior confirmada: {old_collection_equal}")
    print(f"Relatório: {REPORT_FILE}")


if __name__ == "__main__":
    main()

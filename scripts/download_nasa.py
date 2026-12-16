"""Baixa séries diárias da NASA POWER para pontos manuais e centroides."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
from typing import Any

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CENTROIDS_FILE = PROJECT_ROOT / "data" / "processed" / "coordenadas_centroides.csv"
OUTPUT_ROOT = PROJECT_ROOT / "data" / "raw" / "nasa_comparacao"

ENDPOINT = "https://power.larc.nasa.gov/api/temporal/daily/point"
START_DATE = "20000501"
END_DATE = "20240430"
COMMUNITY = "AG"
PARAMETERS = (
    "T2M",
    "T2M_MAX",
    "T2M_MIN",
    "PRECTOTCORR",
    "RH2M",
    "ALLSKY_SFC_SW_DWN",
)
EXPECTED_DATES = pd.date_range("2000-05-01", "2024-04-30", freq="D")

MANUAL_POINTS = (
    ("boa_vista_do_cadeado", "Boa Vista do Cadeado", -28.57637500, -53.81458611),
    ("boa_vista_do_incra", "Boa Vista do Incra", -28.81894722, -53.38716944),
    ("colorado", "Colorado", -28.52640278, -52.99345278),
    ("cruz_alta", "Cruz Alta", -28.64527222, -53.60525556),
    ("fortaleza_dos_valos", "Fortaleza dos Valos", -28.79621389, -53.22650000),
    ("ibiruba", "Ibirubá", -28.63082778, -53.09566389),
    ("lagoa_dos_tres_cantos", "Lagoa dos Três Cantos", -28.56840278, -52.85877222),
    ("nao_me_toque", "Não-Me-Toque", -28.46006944, -52.82096111),
    ("quinze_de_novembro", "Quinze de Novembro", -28.74193611, -53.09346944),
    ("saldanha_marinho", "Saldanha Marinho", -28.39610833, -53.09524444),
    ("salto_do_jacui", "Salto do Jacuí", -29.08938611, -53.21144167),
    ("santa_barbara_do_sul", "Santa Bárbara do Sul", -28.36715556, -53.25298056),
    ("selbach", "Selbach", -28.63132778, -52.95197222),
    ("tapera", "Tapera", -28.62303889, -52.87118889),
)


class DownloadValidationError(ValueError):
    """Indica resposta incompleta ou inválida da NASA POWER."""


def create_session() -> requests.Session:
    retry = Retry(
        total=4,
        connect=4,
        read=4,
        status=4,
        backoff_factor=2,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset({"GET"}),
        respect_retry_after_header=True,
    )
    session = requests.Session()
    session.headers.update({"User-Agent": "tcc-soja-alto-jacui/1.0"})
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def manual_points() -> list[dict[str, Any]]:
    return [
        {
            "arquivo": slug,
            "municipio": municipality,
            "latitude": latitude,
            "longitude": longitude,
        }
        for slug, municipality, latitude, longitude in MANUAL_POINTS
    ]


def centroid_points() -> list[dict[str, Any]]:
    if not CENTROIDS_FILE.exists():
        raise FileNotFoundError(
            f"Centroides não encontrados: {CENTROIDS_FILE}. "
            "Execute scripts/calculate_centroids.py primeiro."
        )
    frame = pd.read_csv(CENTROIDS_FILE, dtype={"codigo_ibge": str})
    required = {
        "municipio",
        "arquivo",
        "latitude",
        "longitude",
        "centroide_dentro_municipio",
    }
    missing = required.difference(frame.columns)
    if missing:
        raise DownloadValidationError(
            f"Campos ausentes no arquivo de centroides: {sorted(missing)}."
        )
    expected_slugs = {row[0] for row in MANUAL_POINTS}
    actual_slugs = set(frame["arquivo"])
    if actual_slugs != expected_slugs or len(frame) != len(expected_slugs):
        raise DownloadValidationError(
            "O arquivo de centroides não contém exatamente os 14 municípios esperados."
        )
    inside_values = frame["centroide_dentro_municipio"]
    if inside_values.dtype != bool:
        inside_values = inside_values.astype(str).str.casefold().map(
            {"true": True, "false": False}
        )
    if inside_values.isna().any() or not inside_values.all():
        raise DownloadValidationError("Há centroide situado fora do município.")
    if frame[["latitude", "longitude"]].isna().any().any():
        raise DownloadValidationError("Há coordenadas de centroides ausentes.")
    return frame[
        ["arquivo", "municipio", "latitude", "longitude"]
    ].to_dict("records")


def parse_response(payload: dict[str, Any], municipality: str) -> pd.DataFrame:
    try:
        parameters = payload["properties"]["parameter"]
    except (KeyError, TypeError) as error:
        messages = payload.get("messages", []) if isinstance(payload, dict) else []
        raise DownloadValidationError(
            f"Resposta sem parâmetros para {municipality}. Mensagens: {messages}"
        ) from error

    missing_parameters = set(PARAMETERS).difference(parameters)
    if missing_parameters:
        raise DownloadValidationError(
            f"Parâmetros ausentes para {municipality}: {sorted(missing_parameters)}."
        )

    frame = pd.DataFrame(
        {parameter: parameters[parameter] for parameter in PARAMETERS}
    )
    try:
        frame.index = pd.to_datetime(frame.index, format="%Y%m%d")
    except ValueError as error:
        raise DownloadValidationError(
            f"Datas inválidas na resposta de {municipality}."
        ) from error
    frame.index.name = "data"
    frame = frame.sort_index()

    if frame.index.duplicated().any():
        raise DownloadValidationError(
            f"Datas duplicadas na resposta de {municipality}."
        )
    if not frame.index.equals(EXPECTED_DATES):
        missing_dates = EXPECTED_DATES.difference(frame.index)
        extra_dates = frame.index.difference(EXPECTED_DATES)
        raise DownloadValidationError(
            f"Cobertura temporal divergente para {municipality}: "
            f"{len(missing_dates)} ausentes e {len(extra_dates)} excedentes."
        )

    numeric = frame.apply(pd.to_numeric, errors="coerce")
    if numeric.isna().any().any():
        invalid_columns = numeric.columns[numeric.isna().any()].tolist()
        raise DownloadValidationError(
            f"Valores ausentes ou não numéricos para {municipality}: {invalid_columns}."
        )
    if (numeric <= -900).any().any():
        invalid_columns = numeric.columns[(numeric <= -900).any()].tolist()
        raise DownloadValidationError(
            "Valores de preenchimento NASA encontrados para "
            f"{municipality}: {invalid_columns}."
        )
    return numeric.reset_index()


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_point(
    session: requests.Session,
    point: dict[str, Any],
    output_directory: Path,
) -> dict[str, Any]:
    params = {
        "parameters": ",".join(PARAMETERS),
        "community": COMMUNITY,
        "longitude": f"{float(point['longitude']):.8f}",
        "latitude": f"{float(point['latitude']):.8f}",
        "start": START_DATE,
        "end": END_DATE,
        "format": "JSON",
    }
    print(f"Baixando {point['municipio']}...")
    response = session.get(ENDPOINT, params=params, timeout=(15, 180))
    response.raise_for_status()
    payload = response.json()
    frame = parse_response(payload, str(point["municipio"]))

    output_file = output_directory / f"{point['arquivo']}.csv"
    temporary_file = output_file.with_suffix(".csv.tmp")
    frame.to_csv(temporary_file, index=False, date_format="%Y-%m-%d")
    temporary_file.replace(output_file)

    geometry = payload.get("geometry", {})
    header = payload.get("header", {})
    return {
        "arquivo": output_file.name,
        "municipio": point["municipio"],
        "latitude_solicitada": float(point["latitude"]),
        "longitude_solicitada": float(point["longitude"]),
        "geometria_retornada": geometry.get("coordinates"),
        "titulo_resposta": header.get("title"),
        "linhas": len(frame),
        "sha256": file_sha256(output_file),
    }


def download_set(source_name: str, points: list[dict[str, Any]]) -> None:
    output_directory = OUTPUT_ROOT / source_name
    output_directory.mkdir(parents=True, exist_ok=True)
    session = create_session()
    started_at = datetime.now(timezone.utc)
    records: list[dict[str, Any]] = []
    errors: list[str] = []

    try:
        for position, point in enumerate(points):
            try:
                records.append(download_point(session, point, output_directory))
            except (requests.RequestException, ValueError, KeyError) as error:
                message = f"{point['municipio']}: {error}"
                errors.append(message)
                print(f"ERRO — {message}")
            if position < len(points) - 1:
                time.sleep(1)
    finally:
        session.close()

    metadata = {
        "fonte_coordenadas": source_name,
        "endpoint": ENDPOINT,
        "comunidade": COMMUNITY,
        "parametros": list(PARAMETERS),
        "data_inicial": START_DATE,
        "data_final": END_DATE,
        "inicio_download_utc": started_at.isoformat(),
        "fim_download_utc": datetime.now(timezone.utc).isoformat(),
        "quantidade_esperada": len(points),
        "quantidade_concluida": len(records),
        "erros": errors,
        "arquivos": records,
    }
    metadata_file = output_directory / "metadata_download.json"
    metadata_file.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    if errors:
        raise DownloadValidationError(
            f"A coleta de {source_name} terminou com {len(errors)} erro(s). "
            f"Consulte {metadata_file}."
        )
    print(f"Conjunto concluído: {source_name} ({len(records)} municípios).")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Baixa séries NASA POWER para uma comparação espacial controlada."
        )
    )
    parser.add_argument(
        "--coordenadas",
        choices=("manuais", "centroides", "ambas"),
        required=True,
        help="Conjunto de coordenadas que será consultado.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    sources: list[tuple[str, list[dict[str, Any]]]] = []
    if args.coordenadas in {"manuais", "ambas"}:
        sources.append(("pontos_manuais", manual_points()))
    if args.coordenadas in {"centroides", "ambas"}:
        sources.append(("centroides", centroid_points()))

    for source_name, points in sources:
        download_set(source_name, points)


if __name__ == "__main__":
    main()

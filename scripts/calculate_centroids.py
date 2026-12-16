"""Calcula centroides municipais reproduzíveis a partir da malha do IBGE."""

from __future__ import annotations

from pathlib import Path
import unicodedata

import geopandas as gpd
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SHAPEFILE = PROJECT_ROOT / "data" / "raw" / "ibge" / "municipios_aj.shp"
OUTPUT_FILE = PROJECT_ROOT / "data" / "processed" / "coordenadas_centroides.csv"

GEOGRAPHIC_CRS = "EPSG:4326"
PROJECTED_CRS = "EPSG:31982"  # SIRGAS 2000 / UTM zona 22S

MUNICIPALITY_SLUGS = {
    "Boa Vista do Cadeado": "boa_vista_do_cadeado",
    "Boa Vista do Incra": "boa_vista_do_incra",
    "Colorado": "colorado",
    "Cruz Alta": "cruz_alta",
    "Fortaleza dos Valos": "fortaleza_dos_valos",
    "Ibirubá": "ibiruba",
    "Lagoa dos Três Cantos": "lagoa_dos_tres_cantos",
    "Não-Me-Toque": "nao_me_toque",
    "Quinze de Novembro": "quinze_de_novembro",
    "Saldanha Marinho": "saldanha_marinho",
    "Salto do Jacuí": "salto_do_jacui",
    "Santa Bárbara do Sul": "santa_barbara_do_sul",
    "Selbach": "selbach",
    "Tapera": "tapera",
}


class CentroidValidationError(ValueError):
    """Indica que a malha ou os centroides não atendem ao protocolo."""


def normalize_name(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", str(value))
    return "".join(
        character
        for character in normalized
        if not unicodedata.combining(character)
    ).casefold()


def load_and_validate_boundaries() -> gpd.GeoDataFrame:
    if not SHAPEFILE.exists():
        raise FileNotFoundError(f"Malha municipal não encontrada: {SHAPEFILE}")

    boundaries = gpd.read_file(SHAPEFILE)
    required_columns = {"CD_MUN", "NM_MUN", "AREA_KM2", "geometry"}
    missing_columns = required_columns.difference(boundaries.columns)
    if missing_columns:
        raise CentroidValidationError(
            f"Campos ausentes na malha: {sorted(missing_columns)}."
        )
    if boundaries.crs is None:
        raise CentroidValidationError("A malha não informa seu sistema de referência.")
    if boundaries.crs.to_epsg() != 4326:
        raise CentroidValidationError(
            f"CRS inesperado: {boundaries.crs}. Esperado EPSG:4326."
        )
    if boundaries["CD_MUN"].astype(str).duplicated().any():
        raise CentroidValidationError("Há códigos municipais duplicados na malha.")
    if boundaries.geometry.is_empty.any() or boundaries.geometry.isna().any():
        raise CentroidValidationError("Há geometrias municipais vazias ou ausentes.")
    if not boundaries.geometry.is_valid.all():
        invalid = boundaries.loc[
            ~boundaries.geometry.is_valid, "NM_MUN"
        ].tolist()
        raise CentroidValidationError(f"Geometrias inválidas: {invalid}.")
    if not boundaries.geometry.geom_type.isin({"Polygon", "MultiPolygon"}).all():
        raise CentroidValidationError(
            "A malha contém geometrias que não são polígonos municipais."
        )

    expected_by_normalized = {
        normalize_name(name): name for name in MUNICIPALITY_SLUGS
    }
    actual_by_normalized = {
        normalize_name(name): name for name in boundaries["NM_MUN"].astype(str)
    }
    missing = sorted(set(expected_by_normalized).difference(actual_by_normalized))
    unexpected = sorted(set(actual_by_normalized).difference(expected_by_normalized))
    if missing or unexpected or len(boundaries) != len(MUNICIPALITY_SLUGS):
        raise CentroidValidationError(
            "Municípios divergentes na malha. "
            f"Ausentes: {[expected_by_normalized[name] for name in missing]}; "
            f"inesperados: {[actual_by_normalized[name] for name in unexpected]}."
        )

    canonical_names = boundaries["NM_MUN"].map(
        lambda value: expected_by_normalized[normalize_name(value)]
    )
    validated = boundaries.copy()
    validated["municipio"] = canonical_names
    validated["arquivo"] = validated["municipio"].map(MUNICIPALITY_SLUGS)
    return validated.sort_values("arquivo").reset_index(drop=True)


def calculate_centroids(boundaries: gpd.GeoDataFrame) -> pd.DataFrame:
    projected = boundaries.to_crs(PROJECTED_CRS)
    projected_centroids = projected.geometry.centroid
    geographic_centroids = gpd.GeoSeries(
        projected_centroids,
        index=projected.index,
        crs=PROJECTED_CRS,
    ).to_crs(GEOGRAPHIC_CRS)

    inside = [
        bool(boundary.covers(centroid))
        for boundary, centroid in zip(boundaries.geometry, geographic_centroids)
    ]
    if not all(inside):
        outside = boundaries.loc[
            [not value for value in inside], "municipio"
        ].tolist()
        raise CentroidValidationError(
            f"Centroides fora do respectivo município: {outside}."
        )

    result = pd.DataFrame(
        {
            "codigo_ibge": boundaries["CD_MUN"].astype(str),
            "municipio": boundaries["municipio"],
            "arquivo": boundaries["arquivo"],
            "latitude": geographic_centroids.y.round(8),
            "longitude": geographic_centroids.x.round(8),
            "centroide_dentro_municipio": inside,
            "area_ibge_km2": pd.to_numeric(
                boundaries["AREA_KM2"], errors="raise"
            ),
            "area_calculada_km2": (
                projected.geometry.area / 1_000_000
            ).round(3),
            "crs_origem": GEOGRAPHIC_CRS,
            "crs_calculo": PROJECTED_CRS,
        }
    )

    if result[["latitude", "longitude"]].duplicated().any():
        raise CentroidValidationError("Dois municípios produziram centroides idênticos.")
    if not result["latitude"].between(-34, -27).all():
        raise CentroidValidationError("Há latitude fora dos limites esperados para o RS.")
    if not result["longitude"].between(-58, -49).all():
        raise CentroidValidationError("Há longitude fora dos limites esperados para o RS.")
    return result


def main() -> None:
    boundaries = load_and_validate_boundaries()
    centroids = calculate_centroids(boundaries)
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    centroids.to_csv(OUTPUT_FILE, index=False, encoding="utf-8")

    maximum_area_difference = (
        (centroids["area_calculada_km2"] - centroids["area_ibge_km2"]).abs()
        / centroids["area_ibge_km2"]
        * 100
    ).max()
    print(f"Centroides calculados: {len(centroids)}")
    print(
        "Centroides dentro dos municípios: "
        f"{centroids['centroide_dentro_municipio'].sum()}"
    )
    print(f"Maior diferença relativa de área: {maximum_area_difference:.3f}%")
    print(f"Arquivo: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: Generador determinista del país sintético «Cuadrícula» (fixture de pruebas, sin datos reales)
VERSIÓN: 1.0.0
FECHA: 2026-12-18
FUNCIÓN: escribir en una carpeta, con los mismos bytes en cada ejecución (sin reloj, sin azar no sembrado, sin red), un país
  INVENTADO con estructura no española: 3 regiones (nivel 1) x 4 distritos administrativos (nivel 2) x 20 celdas cuadradas
  (unidad base) en rejilla, con coordenadas métricas en un CRS proyectado, población con semilla fija y una clave de unidad de
  7 caracteres con niveles 1+2+4 y letras y cifras (p. ej. «A01C005»). Escribe también el contrato de territorio, el catálogo y el
  manifiesto de fuentes que pide la admisión de producción, y las salidas que el motor debería producir (valores de verdad por
  construcción de la rejilla, no calculados con el motor).
AVISO: TODO ES INVENTADO. «Cuadrícula» no existe; sus regiones, distritos, celdas y habitantes son datos sintéticos de prueba, sin
  relación con ningún territorio real, y no sirven para ningún fin que no sea probar el motor. Cada fichero lo declara: el GeoJSON
  (`sintetico` y la propiedad `ORIGEN` de cada celda), la tabla de población (columna `ORIGEN`), el contrato (`meta.sintetico`), el
  catálogo y el manifiesto (línea de comentario) y la carpeta (LEEME.md).
ESTADO: fixture de pruebas — M-A9GOB-17 (auditoría 18-12)
CAMBIOS: fichero nuevo.
MOTIVO: M-A9GOB-17: ejercitar M01-M06 con un país que no comparte con España ni la anchura ni los niveles de la clave ni los
  nombres de columna, para que cada acoplamiento a España salga como un fallo con fichero y línea (inventario ejecutable).
ANTERIOR: ninguna (fichero nuevo)

Uso: `python generador.py CARPETA [nativa|clave_espanola]`. Regenerar los valores dorados: ver `test_pais_sintetico_m01_m06.py`.
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

SEMILLA = 20261218
CRS = "EPSG:32633"          # proyectado, en metros; elegido solo porque no es el de España
LADO_M = 1000               # lado de cada celda (m)
ESQUINA_M = (500000, 100000)  # esquina inferior izquierda de la rejilla (m)
COLUMNAS, FILAS = 20, 12    # 20 x 12 = 240 celdas
REGIONES = ("A", "B", "C")  # nivel 1: 1 carácter (letra)
DISTRITOS_POR_REGION = 4    # nivel 2: 2 cifras (01..04)
CELDAS_POR_DISTRITO = 20    # nivel 3: 4 caracteres (C001..C020)
ANCHO_CLAVE = 7             # 1 + 2 + 4
NOMBRE_REGION = {"A": "Región Alfa", "B": "Región Beta", "C": "Región Gamma"}
BASE_REGION = {"A": 1000, "B": 1333, "C": 1000}   # habitantes medios por celda
# Peso (%) de cada distrito dentro de su región: reparten la población para que los distritos administrativos no sean todos iguales.
PESO_DISTRITO = {"A": (135, 135, 65, 65), "B": (100, 100, 100, 100), "C": (65, 65, 135, 135)}
AÑO = 2025
# K por región que da Hamilton (mayores restos) con K total 10 sobre las poblaciones de las regiones; el test lo recalcula aparte.
K_TOTAL = 10
AVISO_SINTETICO = "DATOS INVENTADOS: país sintético «Cuadrícula», sin relación con ningún territorio real; solo para probar el motor."

# Nombres de columna del país (distintos de los españoles CUSEC/CPRO/CUMUN/Total/Periodo).
COL_CELDA, COL_REGION, COL_DISTRITO = "CELDA_ID", "REGION", "DISTRITO_ADM"
COL_NOM_REGION, COL_NOM_DISTRITO = "NOM_REGION", "NOM_DISTRITO"
COL_POB_FUENTE, COL_ANIO = "HAB", "ANIO"
COL_ORIGEN, MARCA_FILA = "ORIGEN", "SINTETICO_INVENTADO"   # marca en cada fila de cada fuente (el motor ignora la columna)
COL_POB = "HAB"  # la columna de población que deja M01 (runtime.population_field) se llama como la de la fuente


def _mezcla(x: int) -> int:
    """Hash entero de 32 bits (lowbias32): determinista y sin dependencias; nada de `random`."""
    x &= 0xFFFFFFFF
    x ^= x >> 16
    x = (x * 0x7FEB352D) & 0xFFFFFFFF
    x ^= x >> 15
    x = (x * 0x846CA68B) & 0xFFFFFFFF
    x ^= x >> 16
    return x


def celdas() -> list[dict]:
    """Las 240 celdas, ordenadas por clave. Región r ocupa 4 filas; el distrito d de la región, 5 columnas: bloques rectangulares."""
    out = []
    for r, region in enumerate(REGIONES):
        for d in range(DISTRITOS_POR_REGION):
            for k in range(CELDAS_POR_DISTRITO):
                col = d * 5 + k % 5
                fila = r * 4 + k // 5
                indice = fila * COLUMNAS + col
                ruido = 600 + _mezcla(SEMILLA * 1000003 + indice) % 801          # 600..1400 por mil
                hab = BASE_REGION[region] * PESO_DISTRITO[region][d] * ruido // 100000
                out.append({
                    COL_CELDA: f"{region}{d + 1:02d}C{k + 1:03d}",
                    COL_REGION: region,
                    COL_DISTRITO: f"{region}{d + 1:02d}",
                    COL_NOM_REGION: NOMBRE_REGION[region],
                    COL_NOM_DISTRITO: f"Distrito {region}{d + 1:02d}",
                    "col": col, "fila": fila, "hab": hab,
                })
    out.sort(key=lambda c: c[COL_CELDA])
    return out


def clave_espanola(celda: dict) -> str:
    """Misma celda con una clave de 10 cifras 2+3+5 (forma INE) para el camino «clave española adaptada»: región 01-03, distrito 001-004."""
    r = REGIONES.index(celda[COL_REGION]) + 1
    d = int(celda[COL_DISTRITO][1:])
    k = int(celda[COL_CELDA][-3:])
    return f"{r:02d}{d:03d}{k:05d}"


def _poligono(celda: dict) -> list:
    x0 = ESQUINA_M[0] + celda["col"] * LADO_M
    y0 = ESQUINA_M[1] + celda["fila"] * LADO_M
    x1, y1 = x0 + LADO_M, y0 + LADO_M
    return [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]


def geojson_celdas(variante: str = "nativa") -> bytes:
    """GeoJSON de las celdas (bytes, serialización propia: no depende de GDAL). CRS en el miembro `crs`."""
    feats = []
    for c in celdas():
        props = {COL_CELDA: c[COL_CELDA], COL_REGION: c[COL_REGION], COL_DISTRITO: c[COL_DISTRITO],
                 COL_NOM_REGION: c[COL_NOM_REGION], COL_NOM_DISTRITO: c[COL_NOM_DISTRITO], COL_ORIGEN: MARCA_FILA}
        if variante == "clave_espanola":
            props[COL_CELDA] = clave_espanola(c)
            props[COL_REGION] = f"{REGIONES.index(c[COL_REGION]) + 1:02d}"
            props[COL_DISTRITO] = f"{REGIONES.index(c[COL_REGION]) + 1:02d}{int(c[COL_DISTRITO][1:]):03d}"
        feats.append({"type": "Feature", "properties": props, "geometry": {"type": "Polygon", "coordinates": _poligono(c)}})
    doc = {"type": "FeatureCollection", "name": "celdas_cuadricula_SINTETICO", "sintetico": AVISO_SINTETICO,
           "crs": {"type": "name", "properties": {"name": f"urn:ogc:def:crs:{CRS.replace(':', '::')}"}}, "features": feats}
    return (json.dumps(doc, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def zip_m01_equivalente(variante: str = "nativa") -> bytes:
    """Lo que M01 dejaría (las celdas con la población de 2025 en `HAB`) en un `.geojson.zip` con marcas de tiempo fijas. Valor de
    verdad construido a partir de la rejilla, NO con M01: sirve para alimentar M02-M06 cuando M01 no admite la clave del país."""
    doc = json.loads(geojson_celdas(variante))
    hab = {(clave_espanola(c) if variante == "clave_espanola" else c[COL_CELDA]): c["hab"] for c in celdas()}
    for f in doc["features"]:
        f["properties"][COL_POB] = hab[f["properties"][COL_CELDA]]
    interior = (json.dumps(doc, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        info = zipfile.ZipInfo("m01_celdas_poblacion.geojson", date_time=(1980, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(info, interior)
    return buf.getvalue()


def csv_poblacion(variante: str = "nativa") -> bytes:
    """Tabla larga `CELDA_ID;ANIO;HAB`: el año 2025 (el que vale) y un 2024 distinto que el cargador debe descartar."""
    filas = [f"{COL_CELDA};{COL_ANIO};{COL_POB_FUENTE};{COL_ORIGEN}"]
    for c in celdas():
        clave = clave_espanola(c) if variante == "clave_espanola" else c[COL_CELDA]
        filas.append(f"{clave};{AÑO};{c['hab']};{MARCA_FILA}")
        filas.append(f"{clave};{AÑO - 1};{c['hab'] - 17};{MARCA_FILA}")
    return ("\n".join(filas) + "\n").encode("utf-8")


def poblacion_total() -> int:
    return sum(c["hab"] for c in celdas())


def poblacion_por_region() -> dict:
    out = {r: 0 for r in REGIONES}
    for c in celdas():
        out[c[COL_REGION]] += c["hab"]
    return out


def hamilton(poblaciones: dict, escanos: int) -> dict:
    """Mayores restos en enteros (Fraction no hace falta: productos cruzados), desempate por resto, población y clave."""
    total = sum(poblaciones.values())
    base = {k: escanos * v // total for k, v in poblaciones.items()}
    resto = {k: escanos * v - base[k] * total for k, v in poblaciones.items()}
    faltan = escanos - sum(base.values())
    for k in sorted(poblaciones, key=lambda k: (-resto[k], -poblaciones[k], k))[:faltan]:
        base[k] += 1
    return base


def aristas_esperadas() -> list[tuple[str, str]]:
    """Adyacencia por lado de la rejilla (arriba/abajo/izquierda/derecha), por construcción: 12*19 + 11*20 = 448 pares."""
    por_posicion = {(c["col"], c["fila"]): c[COL_CELDA] for c in celdas()}
    out = []
    for (col, fila), a in por_posicion.items():
        for dc, df in ((1, 0), (0, 1)):
            b = por_posicion.get((col + dc, fila + df))
            if b:
                out.append(tuple(sorted((a, b))))
    return sorted(out)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def contrato_yaml(variante: str = "nativa") -> str:
    """Contrato de territorio del país: misma estructura que el de España (`motor/territorios/nac42/config/nac42_2025.yaml`), con los
    roles y nombres del país. Rutas relativas a la carpeta (`project_root: ..`) para que el texto sea idéntico en cualquier carpeta."""
    espanola = variante == "clave_espanola"
    celda, region, distrito = COL_CELDA, COL_REGION, COL_DISTRITO
    reg_codes = ["01", "02", "03"] if espanola else list(REGIONES)
    k = hamilton(poblacion_por_region(), K_TOTAL)
    k_reg = {(f"{REGIONES.index(r) + 1:02d}" if espanola else r): k[r] for r in REGIONES}
    sufijo = "_ce" if espanola else ""
    tid = f"xx_cuadricula{sufijo}"
    run = f"{tid}_2025"
    cache = f"cache/{run}"
    lineas = f"""# {AVISO_SINTETICO}
meta:
  procedure_name: Diputado de Distrito
  territory_id: {tid}
  territory: Cuadrícula (país sintético, datos inventados)
  run_name: {run}
  year: 2025
  scope: provincial
  schema_version: 1.0.0
  status: generation_ready
  source_population_year: 2025
  source_section_year: 2025
  schema_family: ddd-territory
  contract_level: production_m01_m06
  contract_schema_version: 1.0.0
  production_authorization: AUTHORIZED
  sintetico: true
  aviso: '{AVISO_SINTETICO}'
io:
  project_root:
    path: ..
  input:
    seccionado:
      path: inputs/celdas_2025.geojson
      layer: ''
      section_key_col: {celda}
      container: file
      materialized_format: geojson
      archive_member: ''
    population_cip:
      paths:
      - inputs/poblacion_2025.csv
      sep: ;
      section_key_col: {celda}
      pop_col: {COL_POB_FUENTE}
      filters:
        year_col: {COL_ANIO}
        year_value: 2025
      container: file
      materialized_format: csv
      archive_member: ''
      encoding: utf-8
territory_contract:
  unit_id_role: grid_cell
  admin_level_1_role: region
  admin_level_2_role: administrative_district
  province_codes: &id001
{chr(10).join(f"  - '{c}'" for c in reg_codes)}
  k_districts: {K_TOTAL}
  k_source: decision_propia
  k_rationale: 'País sintético: K total {K_TOTAL} repartido por Hamilton (mayores restos) entre las tres regiones inventadas.'
  k_reference_scope: institutional_or_contractual_reference
  k_reference_source: null
  apportionment_source: ddd_design_policy
  legal_apportionment_reused: false
  legal_apportionment_context: null
  district_apportionment: hamilton
  population_floor_ratio: 0.8
  population_cap_ratio: 1.75
  target_tolerance_ratio: 0.12
  require_graph_contiguity: true
  require_single_admin_level_1_per_district: true
  require_municipality_discipline: true
  oversized_municipality_rule: split_only_above_hard_cap
  municipality_atomicity_limit_ratio: 1.15
  require_auditable_district_catalogue: true
  status: generation_ready
  limits_profile: standard-1.0.0
modulos:
  modulo_01_preparar_base_territorial:
    province_codes: *id001
    drop_missing_population: false
    out_geojson: {cache}/m01_celdas_poblacion.geojson.zip
    out_report: {cache}/m01_informe.json
  modulo_02_construir_adyacencias:
    in_geojson: {cache}/m01_celdas_poblacion.geojson.zip
    id_field: {celda}
    out_edges_jsonl: {cache}/m02_adyacencias.jsonl
    predicate: contact
    working_crs: {CRS}
    min_shared_border_m: 1.0
    max_precision_overlap_area_m2: 1.0
    buffer_m: 0.0
    simplify_m: 0.0
    max_candidates: 0
    log_every: 10000
    topology_bridges: []
  modulo_03_construir_grafo:
    in_geojson: {cache}/m01_celdas_poblacion.geojson.zip
    in_edges_jsonl: {cache}/m02_adyacencias.jsonl
    id_field: {celda}
    pop_field: {COL_POB}
    out_graph_json: {cache}/m03_grafo.json
    out_report: {cache}/m03_informe.json
  modulo_04_generar_semillas:
    in_graph_json: {cache}/m03_grafo.json
    in_geojson: {cache}/m01_celdas_poblacion.geojson.zip
    id_field: {celda}
    pop_field: {COL_POB}
    province_field: {region}
    municipality_field: {distrito}
    municipality_name_field: {COL_NOM_DISTRITO}
    district_apportionment: hamilton
    k_districts: {K_TOTAL}
    municipality_atomicity_limit_ratio: 1.15
    preserve_province_residual_feasibility: true
    seed: 12345
    out_geojson: {cache}/m04_semillas.geojson.zip
    out_report: {cache}/m04_informe.json
  modulo_05_optimizar_distritos:
    in_graph_json: {cache}/m03_grafo.json
    in_geojson: {cache}/m04_semillas.geojson.zip
    id_field: {celda}
    pop_field: {COL_POB}
    district_field: district_id
    province_field: {region}
    municipality_field: {distrito}
    greedy_moves_limit: 1000
    anneal_iters: 2000
    seed: 12345
    anneal_seed_offset: 0
    anneal_outside_penalty: 0.01
    anneal_maxdev_weight: 0.05
    anneal_churn_weight: 0.0016
    anneal_temp_start: 0.02
    anneal_temp_end: 0.0005
    swap_polish_max: 0
    out_geojson: {cache}/m05_distritos_optimizados.geojson.zip
    out_report: {cache}/m05_informe.json
  modulo_06_consolidar_distritos:
    in_geojson: {cache}/m05_distritos_optimizados.geojson.zip
    id_field: {celda}
    district_field: district_id
    pop_field: {COL_POB}
    province_field: {region}
    province_name_field: {COL_NOM_REGION}
    municipality_field: {distrito}
    municipality_name_field: {COL_NOM_DISTRITO}
    metric_crs: {CRS}
    expected_districts: {K_TOTAL}
    strict_expected_k: true
    out_summary_csv: {cache}/m06_resumen_distritos.csv
    out_catalog_csv: {cache}/m06_catalogo_distritos.csv
    out_composition_csv: {cache}/m06_composicion_distritos.csv
    out_geojson: {cache}/m06_celdas.geojson.zip
    out_district_geojson: {cache}/m06_distritos.geojson.zip
validation:
  expected_province_codes: *id001
  require_unique_section_id: true
  require_non_null_population: true
  province_field: {region}
  municipality_field: {distrito}
  municipality_name_field: {COL_NOM_DISTRITO}
  audit_graph_components: true
  audit_admin_level_1_components: true
  audit_admin_level_2_components: true
  require_one_graph_component_per_province: true
  require_connected_municipalities: true
  expected_districts: {K_TOTAL}
  population_floor_ratio: 0.8
  population_cap_ratio: 1.75
  target_tolerance_ratio: 0.12
  province_apportionment: hamilton
  province_districts:
{chr(10).join(f"    '{c}': {n}" for c, n in k_reg.items())}
  require_graph_contiguity: true
  require_single_province_per_district: true
  require_municipality_discipline: true
  municipality_atomicity_limit_ratio: 1.15
  max_mixed_districts_per_split_municipality: 1
  require_m06_population_conservation: true
  require_m06_assignment_identity_with_m05: true
  population_floor_exempt_partitions: []
  partition_apportionment_audit: {{}}
  source_baseline:
    schema: ddd.source-baseline/1.0
    edition: '2025'
    population_year: 2025
    section_year: 2025
    population_total: {poblacion_total()}
    target_section_count: {len(celdas())}
resolved_source_contract:
  runtime:
    section_id_field: {celda}
    population_field: {COL_POB}
"""
    return lineas


def catalogo_yaml(variante: str = "nativa") -> str:
    tid = "xx_cuadricula_ce" if variante == "clave_espanola" else "xx_cuadricula"
    return f"""# {AVISO_SINTETICO}
territories:
- territory_id: {tid}
  contract_level: production_m01_m06
  production_authorization: AUTHORIZED
  k_districts: {K_TOTAL}
  k_source: decision_propia
  k_rationale: 'País sintético: K total {K_TOTAL} repartido por Hamilton (mayores restos) entre las tres regiones inventadas.'
"""


def escribir(destino, variante: str = "nativa") -> dict:
    """Escribe el país en `destino` y devuelve {ruta relativa: sha256}. Determinista: dos llamadas dan los mismos bytes."""
    destino = Path(destino)
    ficheros = {
        "inputs/celdas_2025.geojson": geojson_celdas(variante),
        "inputs/poblacion_2025.csv": csv_poblacion(variante),
        "config/" + ("xx_cuadricula_ce_2025.yaml" if variante == "clave_espanola" else "xx_cuadricula_2025.yaml"):
            contrato_yaml(variante).encode("utf-8"),
        "configuracion/catalogo_territorios_espana_2025.yaml": catalogo_yaml(variante).encode("utf-8"),
    }
    manifiesto = f"# {AVISO_SINTETICO}\n" + "".join(f"{_sha256(ficheros[r])}  {r}\n" for r in sorted(ficheros) if r.startswith("inputs/"))
    ficheros["inputs/MANIFEST.sha256"] = manifiesto.encode("utf-8")
    for rel, datos in ficheros.items():
        p = destino / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(datos)
    return {rel: _sha256(datos) for rel, datos in sorted(ficheros.items())}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    for rel, sha in escribir(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "nativa").items():
        print(f"{sha}  {rel}")

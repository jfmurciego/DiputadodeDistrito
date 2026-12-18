#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: Puerta de admisión de contrato territorial
VERSIÓN: 1.6.0
NOMBRE DE VERSIÓN: Admisión estricta: digest real de las fuentes y contrato M01-M03 cerrado
FECHA: 2026-12-18
ESTADO: vigente — R036
QUÉ HACE: valida el contrato M01-M06 y comunica por separado si está autorizado, bloqueado o limitado a preflight.
CAMBIOS: añade production_authorization coherente entre catálogo y contrato sin confundir validez estructural con permiso de ejecución.
MOTIVO: impedir que un contrato bloqueado o experimental llegue a producción por una comparación textual incompleta.
CAMBIOS 1.3.0: la entrada del catálogo maestro se busca también en pilot_territories (piloto Congreso).
CAMBIOS 1.4.0 (T-214): el territorio solicitado se compara con meta.territory_id por el resolutor único
  (ddd_core/territorio_ids.py): `congreso_alava` y `nac01` admiten el mismo contrato; `madrid` y `nac28`, no.
MOTIVO 1.4.0: corte 5.0.0 paso 1-2 (D-61): leer ambos ids durante la convivencia de alias.
CAMBIOS 1.4.1 (T-220): ids de territorio nuevos de la tabla maestra (aut01…nac52, D-61); el id viejo se lee vía ddd_core.territorio_ids.
CAMBIOS 1.5.0 (T-365, D-125): dimensión de elección en el catálogo: un contrato con `meta.historico_epoca.eleccion` compara
  K, origen y justificación con la provincia del contrato de SU elección (configuracion/historico_epoca/contrato_<AAAA_MM>.json,
  cuyo sha256 debe ser el de `meta.historico_epoca.contrato_sha256`), no con el catálogo maestro 2025; el resto del catálogo
  (nivel y autorización) se sigue leyendo del maestro. La rama exige run_name y fichero `<t>_hAAAA_MM` y meta.year = año de la
  elección (un contrato vigente `<t>_<edición>.yaml` no puede usarla). Sin `historico_epoca` el resultado es idéntico al de 1.4.1.
MOTIVO 1.5.0: decisión del Planificador (16-11): K por elección como dimensión del catálogo, no excepción suelta.
CAMBIOS 1.6.0 (auditoría 18-12, M-A1-02 y M-A2-05): (1) `_manifest_paths` devuelve ruta→digest y, si la fuente del contrato existe,
  su sha256 real debe ser uno de los digests declarados (manifiesto o `generation_state.source_inputs`): FUENTE_DIGEST_DISTINTO;
  con el fichero ausente (la CI solo trae las partes del zip nacional) se admite como antes por checksum declarado; una ruta repetida
  en el manifiesto con digests distintos es MANIFIESTO_RUTA_CONTRADICTORIA. (2) Contrato M01-M03 cerrado: claves de primer nivel y
  de `modulos.modulo_01..03` conocidas (CONTRATO_CLAVE_RAIZ_DESCONOCIDA, MODULO_CLAVE_DESCONOCIDA); M02 exige `working_crs`
  métrico (M02_WORKING_CRS_AUSENTE, M02_CRS_NO_METRICO; aut02 y aut07 no lo declaran y pasan con AVISO
  M02_WORKING_CRS_AUSENTE_LEGADO), `predicate` admitido (M02_PREDICADO_NO_ADMITIDO), `min_shared_border_m` > 0 en modo tierra
  (M02_FRONTERA_MINIMA_INVALIDA) y `max_precision_overlap_area_m2` (M02_SOLAPE_MAXIMO_INVALIDO); `validation.require_non_null_population`
  no puede ser falso (POBLACION_NULA_PERMITIDA); `meta.source_population_year` = `resolved_source_contract.temporal.population_year` =
  `io.input.population_cip.filters.year_value` (ANIO_POBLACION_INCOHERENTE); una plantilla `{x}` sin resolver en `io`, `modulos` o
  `partitioning` (p. ej. `{run_nmae}`: `load_params_yaml` la deja literal) es PLANTILLA_DESCONOCIDA (M-A2-15, parte de admisión: `config.py`
  no se toca, está en el cierre de la huella M05). No cambia ningún umbral ni criterio del motor: solo
  exige que lo que M02 y M01 leen esté declarado, sea del tipo correcto y coherente. Los 224 contratos vivos con `modulos` siguen admitidos.
MOTIVO 1.6.0: H-A1-11 (un manifiesto con digest 000…0 para un fichero existente se admitía) y H-A2-06 (9 de 16 mutaciones del contrato
  de nac42 se admitían en silencio y se descubrían dentro de una ejecución).
ANTERIOR: archivo/legacy/ddd_core/territory_contract_v1.5.0_20261218.py
ANTERIOR (1.5.0): legacy/ddd_core/territory_contract_v1.4.1_20261116.py
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Mapping

from ddd_core.config import load_params_yaml
from ddd_core.territorio_ids import mismo_territorio

MODULES = [
    "modulo_01_preparar_base_territorial",
    "modulo_02_construir_adyacencias",
    "modulo_03_construir_grafo",
    "modulo_04_generar_semillas",
    "modulo_05_optimizar_distritos",
    "modulo_06_consolidar_distritos",
]
CONTRACT_KEYS = (
    "unit_id_role", "admin_level_1_role", "admin_level_2_role",
    "k_districts", "district_apportionment", "population_floor_ratio",
    "population_cap_ratio", "target_tolerance_ratio",
    "require_graph_contiguity", "require_single_admin_level_1_per_district",
    "require_municipality_discipline", "oversized_municipality_rule",
    "municipality_atomicity_limit_ratio", "require_auditable_district_catalogue",
)
SCHEMA_FAMILY = "ddd-territory"
PRODUCTION_SCHEMA_VERSION = "1.0.0"
STANDARD_LIMITS = {
    "population_floor_ratio": 0.80,
    "population_cap_ratio": 1.75,
    "target_tolerance_ratio": 0.12,
}
K_SOURCES = {"norma", "formula", "decision_propia", "historico_no_registrado"}
PRODUCTION_AUTHORIZATIONS = {"AUTHORIZED", "BLOCKED", "PREFLIGHT"}
# Contrato M01-M03 cerrado (1.6.0). Lo que M01-M03 y los materializadores leen o escriben; una clave nueva se añade aquí a propósito.
ROOT_KEYS = frozenset({
    "meta", "io", "territory_contract", "modulos", "validation", "resolved_source_contract", "generation_state", "partitioning",
})
MODULE_KEYS = {
    "modulo_01_preparar_base_territorial": frozenset({
        "province_codes", "drop_missing_population", "out_geojson", "out_report", "tabla_equivalencias_secciones",
    }),
    "modulo_02_construir_adyacencias": frozenset({
        "in_geojson", "id_field", "out_edges_jsonl", "predicate", "working_crs", "min_shared_border_m",
        "max_precision_overlap_area_m2", "buffer_m", "simplify_m", "max_candidates", "log_every", "topology_bridges",
        "bridge_admin_level_1_field", "bridge_admin_level_2_field",
    }),
    "modulo_03_construir_grafo": frozenset({"in_geojson", "in_edges_jsonl", "id_field", "pop_field", "out_graph_json", "out_report"}),
}
M02_PREDICATES = frozenset({"contact"})  # el único que usan los 224 contratos vivos; M02 soporta además touches e intersects
# CRS métricos admitidos como `working_crs`: ETRS89-LAEA (3035), ETRS89/UTM 28N-31N y WGS 84/UTM 28N-31N. Sin pyproj en la puerta
# (la CI de contratos solo instala PyYAML), la lista es cerrada; otro CRS métrico se añade aquí.
METRIC_CRS = frozenset({3035, 25828, 25829, 25830, 25831, 32628, 32629, 32630, 32631})
# Los dos contratos vivos que no declaran `working_crs` (M02 usa EPSG:25830 por defecto): aviso hasta que lo declaren.
CONTRACTS_WITHOUT_WORKING_CRS = frozenset({"aut02", "aut07"})


def _get(data: Mapping[str, Any], dotted: str, errors: list[str]) -> Any:
    value: Any = data
    for part in dotted.split("."):
        if not isinstance(value, Mapping) or part not in value:
            errors.append(f"falta {dotted}")
            return None
        value = value[part]
    if value is None or value == "" or value == []:
        errors.append(f"vacío {dotted}")
    return value


def _same(label: str, values: list[tuple[str, Any]], errors: list[str]) -> None:
    present = [(name, value) for name, value in values if value is not None]
    if present and any(value != present[0][1] for _, value in present[1:]):
        errors.append(f"incoherencia {label}: " + ", ".join(f"{n}={v!r}" for n, v in present))


def _inside(root: Path, raw: Any) -> bool:
    if not isinstance(raw, str) or not raw:
        return False
    path = Path(raw)
    resolved = path.resolve() if path.is_absolute() else (root / path).resolve()
    try:
        resolved.relative_to(root)
        return True
    except ValueError:
        return False


def _display(root: Path, path: Path) -> str:
    return str(path.relative_to(root)) if _inside(root, str(path)) else str(path)


def _manifest_paths(root: Path, errors: list[str] | None = None) -> dict[Path, str]:
    """Ruta resuelta → sha256 declarado en inputs/MANIFEST.sha256 (1.6.0: antes solo devolvía las rutas y descartaba el digest)."""
    manifest = root / "inputs" / "MANIFEST.sha256"
    if not manifest.is_file():
        return {}
    result: dict[Path, str] = {}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        parts = line.strip().split(maxsplit=1)
        if len(parts) == 2 and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            path, digest = (root / parts[1].lstrip("* ")).resolve(), parts[0].lower()
            if result.setdefault(path, digest) != digest and errors is not None:
                errors.append(f"MANIFIESTO_RUTA_CONTRADICTORIA: {_display(root, path)} figura con digests distintos en inputs/MANIFEST.sha256")
    return result


_SHA256_CACHE: dict[tuple[str, int, int], str] = {}


def _sha256_file(path: Path) -> str:
    stat = path.stat()
    key = (str(path), stat.st_size, stat.st_mtime_ns)
    if key not in _SHA256_CACHE:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                digest.update(chunk)
        _SHA256_CACHE[key] = digest.hexdigest()
    return _SHA256_CACHE[key]


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _year(value: Any) -> Any:
    """Año comparable: entero si lo es (2025 y '2025' coinciden), el texto tal cual si no, None si falta."""
    if value is None or value == "":
        return None
    try:
        return int(str(value).strip())
    except ValueError:
        return str(value)


_PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
TEMPLATE_SECTIONS = ("io", "modulos", "partitioning")  # lo que lleva rutas; `load_params_yaml` formatea todo el YAML


def _unresolved_templates(node: Any, known: Any, where: str) -> list[tuple[str, str]]:
    """(campo, nombre) de cada `{nombre}` que `load_params_yaml` dejó literal por no ser una plantilla conocida."""
    found: list[tuple[str, str]] = []
    if isinstance(node, Mapping):
        for key, value in node.items():
            found += _unresolved_templates(value, known, f"{where}.{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            found += _unresolved_templates(value, known, f"{where}[{index}]")
    elif isinstance(node, str):
        found += [(where, name) for name in _PLACEHOLDER.findall(node) if name not in known]
    return found


def _admit_m01_m03(cfg: Mapping[str, Any], m: list[Mapping[str, Any]], errors: list[str], warnings: list[str]) -> None:
    """M-A2-05: lo que M01-M03 leen del contrato ha de estar declarado, ser del tipo correcto y ser coherente (sin tocar umbrales)."""
    for key in sorted(k for k in cfg if k != "_internal" and k not in ROOT_KEYS):
        errors.append(f"CONTRATO_CLAVE_RAIZ_DESCONOCIDA: {key}")
    for name, allowed in MODULE_KEYS.items():
        for key in sorted(str(k) for k in (cfg.get("modulos") or {}).get(name, {}) if k not in allowed):
            errors.append(f"MODULO_CLAVE_DESCONOCIDA: modulos.{name}.{key}")

    known = (cfg.get("_internal") or {}).get("fmt") or {}
    for section in TEMPLATE_SECTIONS:
        for where, name in _unresolved_templates(cfg.get(section), known, section)[:5]:
            errors.append(f"PLANTILLA_DESCONOCIDA: {where} usa {{{name}}}; plantillas conocidas: {sorted(known)}")

    m02, territory = m[1], str((cfg.get("meta") or {}).get("territory_id") or "")
    crs = m02.get("working_crs")
    if crs in (None, ""):
        if territory in CONTRACTS_WITHOUT_WORKING_CRS:
            warnings.append(
                "AVISO M02_WORKING_CRS_AUSENTE_LEGADO: modulos.modulo_02_construir_adyacencias no declara working_crs y M02 usa EPSG:25830 "
                "por defecto; declarar el valor efectivo no cambia ninguna salida"
            )
        else:
            errors.append("M02_WORKING_CRS_AUSENTE: modulos.modulo_02_construir_adyacencias.working_crs debe declararse (EPSG métrico)")
    else:
        code = re.fullmatch(r"EPSG:(\d+)", crs.strip(), re.IGNORECASE) if isinstance(crs, str) else None
        if not code or int(code.group(1)) not in METRIC_CRS:
            errors.append(f"M02_CRS_NO_METRICO: working_crs={crs!r}; admitidos EPSG:{sorted(METRIC_CRS)}")
    predicate = m02.get("predicate")
    if predicate not in (None, "") and predicate not in M02_PREDICATES:
        errors.append(f"M02_PREDICADO_NO_ADMITIDO: predicate={predicate!r}; admitidos {sorted(M02_PREDICATES)}")
    border = m02.get("min_shared_border_m")
    land = str((cfg.get("territory_contract") or {}).get("topology_mode", "land")) == "land"  # igual que M02: «land» o sin declarar
    if "min_shared_border_m" not in m02:
        errors.append("M02_FRONTERA_MINIMA_INVALIDA: falta min_shared_border_m (M02 no tiene valor por defecto)")
    elif not _is_number(border) or border < 0 or (land and border == 0):
        errors.append(f"M02_FRONTERA_MINIMA_INVALIDA: min_shared_border_m={border!r} debe ser numérico {'y > 0' if land else 'y >= 0'}")
    overlap = m02.get("max_precision_overlap_area_m2")
    if not _is_number(overlap) or overlap < 0:
        errors.append(f"M02_SOLAPE_MAXIMO_INVALIDO: max_precision_overlap_area_m2={overlap!r} debe declararse numérico y >= 0 (M02 suplía 1,0 sin decirlo)")

    validation = cfg.get("validation") or {}
    if isinstance(validation, Mapping) and "require_non_null_population" in validation and not validation["require_non_null_population"]:
        errors.append(f"POBLACION_NULA_PERMITIDA: validation.require_non_null_population={validation['require_non_null_population']!r}")
    years = [
        ("meta.source_population_year", (cfg.get("meta") or {}).get("source_population_year")),
        ("resolved_source_contract.temporal.population_year",
         ((cfg.get("resolved_source_contract") or {}).get("temporal") or {}).get("population_year")),
        ("io.input.population_cip.filters.year_value",
         ((((cfg.get("io") or {}).get("input") or {}).get("population_cip") or {}).get("filters") or {}).get("year_value")),
    ]
    if years[0][1] in (None, ""):
        errors.append("ANIO_POBLACION_INCOHERENTE: falta meta.source_population_year (M01 lo exige)")
    elif len({_year(value) for _, value in years if _year(value) is not None}) > 1:
        errors.append("ANIO_POBLACION_INCOHERENTE: " + ", ".join(f"{name}={value!r}" for name, value in years if value is not None))


def _catalogue_entry(root: Path, territory_id: Any, errors: list[str]) -> Mapping[str, Any]:
    path = root / "configuracion" / "catalogo_territorios_espana_2025.yaml"
    if not path.is_file():
        errors.append("falta catálogo territorial canónico")
        return {}
    data = load_params_yaml(str(path))
    entries = (
        list(data.get("territories") or []) + list(data.get("pilot_territories") or [])
    ) if isinstance(data, Mapping) else []
    matches = [item for item in entries if isinstance(item, Mapping) and mismo_territorio(str(item.get("territory_id") or ""), str(territory_id))]
    if len(matches) != 1:
        errors.append(f"el catálogo debe contener exactamente una entrada para {territory_id!r}")
        return {}
    return matches[0]


def _catalogo_eleccion(root: Path, cfg: Mapping[str, Any], territory_id: Any, catalogue: Mapping[str, Any],
                       errors: list[str]) -> Mapping[str, Any]:
    """K de la elección (T-365): sin `meta.historico_epoca` devuelve el catálogo maestro tal cual."""
    epoca = (cfg.get("meta") or {}).get("historico_epoca")
    if not epoca:
        return catalogue
    eleccion = str((epoca or {}).get("eleccion") or "") if isinstance(epoca, Mapping) else ""
    if not re.fullmatch(r"\d{4}-\d{2}", eleccion):
        errors.append("meta.historico_epoca.eleccion debe ser AAAA-MM")
        return {}
    # La rama solo vale para el contrato derivado de la época, nunca para uno vigente (<t>_<edición>.yaml).
    meta = cfg.get("meta") or {}
    run_name = f"{territory_id}_h{eleccion.replace('-', '_')}"
    params_name = Path(str((cfg.get("_internal") or {}).get("params_path") or "")).name
    if meta.get("run_name") != run_name or params_name != f"{run_name}.yaml":
        errors.append(f"meta.historico_epoca exige run_name y fichero {run_name}(.yaml)")
        return {}
    if str(meta.get("year")) != eleccion[:4]:
        errors.append(f"meta.historico_epoca exige meta.year = {eleccion[:4]}")
        return {}
    path = root / "configuracion" / "historico_epoca" / f"contrato_{eleccion.replace('-', '_')}.json"
    if not path.is_file():
        errors.append(f"falta el contrato de la elección {eleccion}")
        return {}
    if hashlib.sha256(path.read_bytes()).hexdigest() != str(epoca.get("contrato_sha256") or ""):
        errors.append(f"el contrato de la elección {eleccion} no coincide con meta.historico_epoca.contrato_sha256")
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    provincias = [p for p in (data.get("provincias") or {}).values()
                  if isinstance(p, Mapping) and mismo_territorio(str(p.get("territorio") or ""), str(territory_id))]
    if len(provincias) != 1:
        errors.append(f"el contrato de la elección {eleccion} debe contener exactamente una provincia para {territory_id!r}")
        return {}
    p = provincias[0]
    return {**catalogue, "k_districts": p.get("K"), "k_source": p.get("k_source"), "k_rationale": p.get("k_rationale")}


def validate_production_contract(params_path: str | Path, *, expected_territory: str | None = None) -> dict[str, Any]:
    """Return an auditable admission report; no territorial module is executed."""
    params = Path(params_path).resolve()
    cfg = load_params_yaml(str(params))
    errors: list[str] = []
    warnings: list[str] = []
    root = Path(cfg["_internal"]["root"]).resolve()

    territory_id = _get(cfg, "meta.territory_id", errors)
    for key in ("procedure_name", "territory", "run_name", "year", "scope", "schema_version", "status"):
        _get(cfg, f"meta.{key}", errors)
    if not isinstance(territory_id, str) or not re.fullmatch(r"[a-z0-9]+(?:_[a-z0-9]+)*", territory_id or ""):
        errors.append("meta.territory_id debe usar minúsculas, números y guiones bajos")
    if expected_territory and not mismo_territorio(str(territory_id or ""), str(expected_territory)):
        errors.append(f"territorio solicitado {expected_territory!r} no coincide con meta.territory_id={territory_id!r}")
    if territory_id and params.name != f"{territory_id}_{cfg.get('meta', {}).get('year')}.yaml":
        warnings.append("el nombre del YAML no sigue <territory_id>_<year>.yaml")
    if (cfg.get("meta") or {}).get("schema_family") != SCHEMA_FAMILY:
        errors.append(f"meta.schema_family debe ser {SCHEMA_FAMILY!r}")
    if (cfg.get("meta") or {}).get("contract_level") != "production_m01_m06":
        errors.append("meta.contract_level debe ser 'production_m01_m06'")
    if (cfg.get("meta") or {}).get("contract_schema_version") != PRODUCTION_SCHEMA_VERSION:
        errors.append(f"meta.contract_schema_version debe ser {PRODUCTION_SCHEMA_VERSION!r}")

    production_authorization = (cfg.get("meta") or {}).get("production_authorization")
    if production_authorization not in PRODUCTION_AUTHORIZATIONS:
        errors.append(
            "meta.production_authorization debe ser uno de "
            f"{sorted(PRODUCTION_AUTHORIZATIONS)}"
        )

    catalogue = _catalogo_eleccion(root, cfg, territory_id, _catalogue_entry(root, territory_id, errors), errors)
    if catalogue and catalogue.get("contract_level") != "production_m01_m06":
        errors.append("el catálogo no declara el territorio como production_m01_m06")
    _same(
        "autorización de producción",
        [("catálogo", catalogue.get("production_authorization")), ("contrato", production_authorization)],
        errors,
    )

    contract = cfg.get("territory_contract") or {}
    if not isinstance(contract, Mapping):
        errors.append("territory_contract debe ser un objeto")
        contract = {}
    for key in CONTRACT_KEYS:
        _get(contract, key, errors)
    provinces = _get(contract, "province_codes", errors)
    if not isinstance(provinces, list) or not provinces or len({str(x) for x in provinces}) != len(provinces):
        errors.append("territory_contract.province_codes debe ser una lista única no vacía")
    k = contract.get("k_districts")
    if not isinstance(k, int) or isinstance(k, bool) or k < 1:
        errors.append("territory_contract.k_districts debe ser entero positivo")
    k_source = _get(contract, "k_source", errors)
    k_rationale = _get(contract, "k_rationale", errors)
    if k_source not in K_SOURCES:
        errors.append(f"territory_contract.k_source debe ser uno de {sorted(K_SOURCES)}")
    if not isinstance(k_rationale, str) or len(k_rationale.strip()) < 12:
        errors.append("territory_contract.k_rationale debe justificar K de forma auditable")
    _same("K catálogo/contrato", [("catálogo", catalogue.get("k_districts")), ("contrato", k)], errors)
    _same("origen de K", [("catálogo", catalogue.get("k_source")), ("contrato", k_source)], errors)
    _same("justificación de K", [("catálogo", catalogue.get("k_rationale")), ("contrato", k_rationale)], errors)
    for key in ("population_floor_ratio", "target_tolerance_ratio", "municipality_atomicity_limit_ratio"):
        value = contract.get(key)
        if not isinstance(value, (int, float)) or isinstance(value, bool) or value <= 0:
            errors.append(f"territory_contract.{key} debe ser numérico positivo")
    cap = contract.get("population_cap_ratio")
    floor = contract.get("population_floor_ratio")
    if not isinstance(cap, (int, float)) or isinstance(cap, bool) or cap <= 1:
        errors.append("territory_contract.population_cap_ratio debe ser mayor que 1")
    if isinstance(floor, (int, float)) and isinstance(cap, (int, float)) and floor >= cap:
        errors.append("el suelo poblacional debe ser menor que el techo")
    limits_profile = _get(contract, "limits_profile", errors)
    deviations = {
        key: contract.get(key) for key, standard in STANDARD_LIMITS.items()
        if contract.get(key) != standard
    }
    if deviations:
        if limits_profile != "exception":
            errors.append("los límites distintos del estándar exigen limits_profile='exception'")
        for key in ("limits_exception_rationale", "limits_exception_evidence", "limits_exception_decided_at"):
            _get(contract, key, errors)
    elif limits_profile != "standard-1.0.0":
        errors.append("los límites comunes exigen limits_profile='standard-1.0.0'")

    modules = cfg.get("modulos") or {}
    if not isinstance(modules, Mapping):
        errors.append("modulos debe ser un objeto")
        modules = {}
    for name in MODULES:
        if not isinstance(modules.get(name), Mapping):
            errors.append(f"falta módulo de producción {name}")
    m = [modules.get(name, {}) if isinstance(modules.get(name), Mapping) else {} for name in MODULES]
    required_by_module = [
        ("province_codes", "out_geojson", "out_report"),
        ("in_geojson", "id_field", "out_edges_jsonl", "predicate"),
        ("in_geojson", "in_edges_jsonl", "id_field", "pop_field", "out_graph_json", "out_report"),
        ("in_graph_json", "in_geojson", "id_field", "pop_field", "province_field", "municipality_field", "district_apportionment", "k_districts", "seed", "out_geojson", "out_report"),
        ("in_graph_json", "in_geojson", "id_field", "pop_field", "district_field", "province_field", "municipality_field", "seed", "out_geojson", "out_report"),
        ("in_geojson", "id_field", "district_field", "pop_field", "province_field", "municipality_field", "expected_districts", "strict_expected_k", "out_summary_csv", "out_catalog_csv", "out_composition_csv", "out_geojson", "out_district_geojson"),
    ]
    for index, keys in enumerate(required_by_module):
        for key in keys:
            if key not in m[index] or m[index].get(key) in (None, "", []):
                errors.append(f"falta modulos.{MODULES[index]}.{key}")
    _admit_m01_m03(cfg, m, errors, warnings)

    chains = [
        ("M01→M02 geometría", m[0].get("out_geojson"), m[1].get("in_geojson")),
        ("M01→M03 geometría", m[0].get("out_geojson"), m[2].get("in_geojson")),
        ("M02→M03 adyacencias", m[1].get("out_edges_jsonl"), m[2].get("in_edges_jsonl")),
        ("M03→M04 grafo", m[2].get("out_graph_json"), m[3].get("in_graph_json")),
        ("M03→M05 grafo", m[2].get("out_graph_json"), m[4].get("in_graph_json")),
        ("M04→M05 asignación", m[3].get("out_geojson"), m[4].get("in_geojson")),
        ("M05→M06 asignación", m[4].get("out_geojson"), m[5].get("in_geojson")),
    ]
    for label, left, right in chains:
        if left is not None and right is not None and left != right:
            errors.append(f"cadena rota {label}")
    _same("K", [("contrato", k), ("M04", m[3].get("k_districts")), ("M06", m[5].get("expected_districts")), ("validación", (cfg.get("validation") or {}).get("expected_districts"))], errors)
    def normalized_codes(value: Any) -> Any:
        return [str(item).zfill(2) for item in value] if isinstance(value, list) else value
    _same("provincias", [("contrato", normalized_codes(provinces)), ("M01", normalized_codes(m[0].get("province_codes"))), ("validación", normalized_codes((cfg.get("validation") or {}).get("expected_province_codes", provinces)))], errors)
    for field, indexes in (("id_field", range(1, 6)), ("pop_field", range(2, 6)), ("province_field", range(3, 6))):
        _same(field, [(f"M{i+1}", m[i].get(field)) for i in indexes], errors)

    partitioning = cfg.get("partitioning") or {}
    partitioning_enabled = bool(
        isinstance(partitioning, Mapping)
        and partitioning.get("enabled") is not False
        and str(partitioning.get("strategy") or "").strip()
    )
    if partitioning_enabled:
        if partitioning.get("strategy") != "connected_internal_units":
            errors.append("partitioning.strategy no soportada por contrato productivo")
        partition_field = partitioning.get("partition_unit_field")
        admin_municipality_field = partitioning.get("municipality_field")
        if not partition_field:
            errors.append("falta partitioning.partition_unit_field")
        if not admin_municipality_field:
            errors.append("falta partitioning.municipality_field")
        if m[3].get("municipality_field") != partition_field:
            errors.append(
                "M04.municipality_field debe coincidir con partitioning.partition_unit_field "
                "cuando hay unidades internas"
            )
        _same(
            "municipality_field M05/M06",
            [("M05", m[4].get("municipality_field")), ("M06", m[5].get("municipality_field"))],
            errors,
        )
        downstream_municipality_field = m[4].get("municipality_field")
        if downstream_municipality_field not in {partition_field, admin_municipality_field}:
            errors.append(
                "M05/M06.municipality_field debe usar el municipio administrativo "
                "o la unidad interna declarada"
            )
        _same(
            "municipio administrativo",
            [
                ("partitioning", admin_municipality_field),
                ("validación", (cfg.get("validation") or {}).get("municipality_field")),
            ],
            errors,
        )
        if partitioning.get("output_geojson") != m[3].get("in_geojson"):
            errors.append("partitioning.output_geojson debe alimentar M04.in_geojson")
        if partitioning.get("input_geojson") != m[0].get("out_geojson"):
            errors.append("partitioning.input_geojson debe partir de M01.out_geojson")
        if partitioning.get("graph") != m[2].get("out_graph_json"):
            errors.append("partitioning.graph debe coincidir con M03.out_graph_json")
    else:
        _same("municipality_field", [(f"M{i+1}", m[i].get("municipality_field")) for i in range(3, 6)], errors)
    _same("district_field", [("M05", m[4].get("district_field")), ("M06", m[5].get("district_field"))], errors)
    _same("reparto", [("contrato", contract.get("district_apportionment")), ("M04", m[3].get("district_apportionment")), ("validación", (cfg.get("validation") or {}).get("province_apportionment"))], errors)

    validation = cfg.get("validation") or {}
    if not isinstance(validation, Mapping):
        errors.append("validation debe ser un objeto")
        validation = {}
    for key in ("population_floor_ratio", "population_cap_ratio", "target_tolerance_ratio", "require_graph_contiguity", "require_single_province_per_district", "require_municipality_discipline", "require_m06_population_conservation", "require_m06_assignment_identity_with_m05"):
        _get(validation, key, errors)
    for key in ("population_floor_ratio", "population_cap_ratio", "target_tolerance_ratio"):
        _same(key, [("contrato", contract.get(key)), ("validación", validation.get(key))], errors)
    _same("contigüidad", [("contrato", contract.get("require_graph_contiguity")), ("validación", validation.get("require_graph_contiguity"))], errors)
    _same("barrera administrativa", [("contrato", contract.get("require_single_admin_level_1_per_district")), ("validación", validation.get("require_single_province_per_district"))], errors)
    _same("disciplina municipal", [("contrato", contract.get("require_municipality_discipline")), ("validación", validation.get("require_municipality_discipline"))], errors)
    if m[5].get("strict_expected_k") is not True:
        errors.append("M06 debe declarar strict_expected_k=true")

    output_keys = {"out_geojson", "out_report", "out_edges_jsonl", "out_graph_json", "out_summary_csv", "out_catalog_csv", "out_composition_csv", "out_district_geojson"}
    outputs: list[str] = []
    for index, module in enumerate(m):
        for key, value in module.items():
            if key in output_keys and isinstance(value, str):
                outputs.append(value)
                if not _inside(root, value):
                    errors.append(f"salida fuera del repositorio: M{index+1}.{key}")
    if len(outputs) != len(set(outputs)):
        errors.append("dos outputs de módulos escriben la misma ruta")

    source_paths = []
    io_input = ((cfg.get("io") or {}).get("input") or {})
    seccionado = (io_input.get("seccionado") or {}).get("path")
    population = (io_input.get("population_cip") or {}).get("paths")
    if not seccionado:
        errors.append("falta io.input.seccionado.path")
    else:
        source_paths.append(Path(str(seccionado)).resolve())
    if not isinstance(population, list) or not population:
        errors.append("falta io.input.population_cip.paths")
    else:
        source_paths.extend(Path(str(x)).resolve() for x in population)
    manifest_digests = _manifest_paths(root, errors)

    dynamic_digests: dict[Path, str] = {}
    generation_state = cfg.get("generation_state") or {}
    source_inputs = generation_state.get("source_inputs") if isinstance(generation_state, Mapping) else None
    if source_inputs not in (None, []):
        if not isinstance(source_inputs, list):
            errors.append("generation_state.source_inputs debe ser una lista")
        else:
            for item in source_inputs:
                if not isinstance(item, Mapping):
                    errors.append("generation_state.source_inputs contiene una entrada no válida")
                    continue
                raw_path = item.get("path")
                digest = str(item.get("sha256") or "").strip().lower()
                if not isinstance(raw_path, str) or not raw_path:
                    errors.append("generation_state.source_inputs contiene una ruta vacía")
                    continue
                if not re.fullmatch(r"[0-9a-f]{64}", digest):
                    errors.append(f"generation_state.source_inputs SHA-256 inválido para {raw_path}")
                    continue
                path = Path(raw_path).resolve()
                if path in dynamic_digests:
                    errors.append(f"generation_state.source_inputs duplica ruta: {raw_path}")
                    continue
                dynamic_digests[path] = digest

    if not manifest_digests and not dynamic_digests:
        errors.append("falta procedencia verificable de fuentes: inputs/MANIFEST.sha256 o generation_state.source_inputs")
    for source in source_paths:
        if source not in manifest_digests and source not in dynamic_digests:
            errors.append(f"fuente sin checksum declarado: {_display(root, source)}")
        elif source.is_file():
            # 1.6.0 (M-A1-02): con el fichero presente, su sha256 real ha de ser uno de los digests declarados. P20 instala en
            # inputs/ el extracto del territorio (su sha va en generation_state.source_inputs) y el manifiesto sigue declarando
            # el fichero nacional: por eso basta que case con uno. Ausente (la CI solo trae las partes del zip), no se compara.
            declared = sorted({d for d in (manifest_digests.get(source), dynamic_digests.get(source)) if d})
            try:
                actual = _sha256_file(source)
            except OSError as exc:
                errors.append(f"FUENTE_ILEGIBLE: {_display(root, source)}: {exc.__class__.__name__}")
                continue
            if actual not in declared:
                errors.append(f"FUENTE_DIGEST_DISTINTO: {_display(root, source)} declara sha256 {' o '.join(declared)} y el fichero tiene {actual}")

    canonical = json.dumps({k: v for k, v in cfg.items() if k != "_internal"}, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return {
        "schema_version": "1.1.0",
        "contract_version": str((cfg.get("meta") or {}).get("schema_version", "")),
        "territory_id": territory_id,
        "level": "M01_M06_PRODUCTION",
        "status": "ADMITTED" if not errors else "REJECTED",
        "production_authorization": production_authorization,
        "production_authorized": not errors and production_authorization == "AUTHORIZED",
        "errors": errors,
        "warnings": warnings,
        "contract_sha256": hashlib.sha256(canonical).hexdigest(),
        "modules": MODULES,
    }

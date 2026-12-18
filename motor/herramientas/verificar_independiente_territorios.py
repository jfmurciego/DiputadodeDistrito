#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
HERRAMIENTA: Verificación independiente de cada territorio con la configuración generada desde su contrato
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Verificador independiente generalizado (M-A4CERT-07)
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS: fichero nuevo (auditoría 18-12, M-A4CERT-07 y -18).
MOTIVO: `verificar_independiente_m03_m06.py` solo cubría tres territorios con una configuración escrita a mano, fuera de CI y sin leer las
  exenciones del contrato (H-A4CERT-10). Aquí la configuración de cada territorio (suelo, techo, tolerancia, atomicidad, K, población,
  nº de secciones, exenciones, mixtos) se LEE de su contrato y el verificador se ejecuta sobre las composiciones versionadas de
  `motor/datos/composicion`; la puerta P40 (`validar_puerta_ejecucion.py`) lo usa para comprobar K y población del producto.
ANTERIOR: ninguna (fichero nuevo)
QUÉ HACE: (1) `spec_desde_contrato`: del contrato YAML a la configuración de `verificar_independiente_m03_m06.verify`; falla CERRADO si
  falta una clave que el verificador necesita (`CLAVE_CONTRATO_AUSENTE`). (2) `verificar_territorios`: para cada territorio toma su
  composición (por defecto la del último run de `MANIFEST_RUNS.json`, el mapa vigente; `--origen raiz`: las `<id>.csv` de la raíz de
  `MANIFEST.json`), comprueba su sha256 contra el manifiesto, localiza su contrato y su grafo M03 si existe y devuelve un informe por
  territorio. (3) CLI: rc 0 si ninguno falla, 1 si falla alguno, 2 si la entrada no es válida; el aviso no bloqueante sale AL INICIO.
CONTRATO DE CADA COMPOSICIÓN: la base congelada `configuracion/historico_epoca/bases_congeladas/<id>_2025.yaml` si existe (es el contrato
  con el que se generó el mapa vigente de cada provincia del Congreso, D-65: su sha256 es el que consta en
  `evidencia/generaciones_m06/*.json`) y, si no, `territorios/<id>/config/<id>_2025.yaml`.
INDEPENDENCIA: este módulo solo LEE el contrato (PyYAML) y delega la verificación en `verificar_independiente_m03_m06` (biblioteca estándar,
  sin importar módulos del motor, `ddd_core` ni el validador de producción). No decide ningún criterio: suelo, techo, K, atomicidad,
  tolerancia y exenciones son los que declara el contrato.
NO HACE: cambiar criterios, escribir fuera de `--salida`/`--config-salida`, lanzar nada ni publicar.

Uso: python motor/herramientas/verificar_independiente_territorios.py [--territorios aut02,nac07|todos] [--origen runs|raiz]
       [--salida informe.json] [--config-salida configuracion.json]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

import yaml

MOTOR = Path(__file__).resolve().parents[1]
if str(MOTOR) not in sys.path:
    sys.path.insert(0, str(MOTOR))
from herramientas import verificar_independiente_m03_m06 as V  # noqa: E402  (biblioteca estándar: el núcleo independiente)

VERSION = "1.0.0"
CLAVE_AUSENTE = "CLAVE_CONTRATO_AUSENTE"
BASES_CONGELADAS = "configuracion/historico_epoca/bases_congeladas"
PARTICIONES = "configuracion/particiones_insulares_2025.json"
ACEPTADAS = ["PASS", "BLOCKED_TARGET_TOLERANCE"]  # la tolerancia se mide y se documenta, no bloquea (criterio del propietario)
# Lo que la puerta P40 exige del producto (integridad del plan frente al contrato): el resto lo juzgan el validador de producción y el lote.
FALLOS_DE_INTEGRIDAD = {"duplicate_sections", "section_count_mismatch", "k_mismatch", "total_population_mismatch",
                        "section_universe_mismatch", "section_population_mismatch"}
AVISOS = (
    "AVISO (no bloqueante): la configuración de cada territorio se LEE de su contrato (suelo, techo, tolerancia, atomicidad, K, población, "
    "secciones y exenciones); este verificador no decide ningún criterio del motor.",
    "AVISO (no bloqueante): la tolerancia del contrato se mide y se informa (`outside_target_tolerance`) pero no bloquea: criterio del "
    "propietario (medir y documentar). Solo bloquean los fallos técnicos (K, población, secciones, suelo, techo, provincia, municipios, contigüidad).",
    "AVISO (no bloqueante): sin grafo M03 versionado del territorio no se comprueban contigüidad, universo de secciones ni población por "
    "sección (`checks_not_run` lo dice por territorio); donde hay grafo, es el del productor.",
)


class ContratoIncompleto(ValueError):
    """El contrato no trae algo que el verificador necesita: falla cerrado, nunca se inventa un valor."""


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _codigo(value, ancho: int) -> str:
    texto = str(value).strip()
    return texto.zfill(ancho) if texto.isdigit() else texto


def _requerido(val: dict, clave: str):
    if val.get(clave) is None:
        raise ContratoIncompleto(f"{CLAVE_AUSENTE}: validation.{clave}")
    return val[clave]


def _atomicidad(cfg: dict, val: dict):
    """municipality_atomicity_limit_ratio donde lo declare el contrato (validation, M04, territory_contract); todos coinciden o fallo."""
    declarados = {
        "validation": val.get("municipality_atomicity_limit_ratio"),
        "modulo_04": ((cfg.get("modulos") or {}).get("modulo_04_generar_semillas") or {}).get("municipality_atomicity_limit_ratio"),
        "territory_contract": (cfg.get("territory_contract") or {}).get("municipality_atomicity_limit_ratio"),
    }
    valores = {k: float(v) for k, v in declarados.items() if v is not None}
    if not valores:  # M04 usa el techo cuando el contrato no declara otra cosa
        return float(_requerido(val, "population_cap_ratio"))
    if len(set(valores.values())) != 1:
        raise ContratoIncompleto(f"CLAVE_CONTRATO_INCOHERENTE: municipality_atomicity_limit_ratio {valores}")
    return next(iter(valores.values()))


def _columnas(composicion: Path, cfg: dict, val: dict) -> dict:
    """Columnas de la composición: la «ligera» de motor/datos/composicion (seccion,distrito,poblacion) o la completa de M06."""
    with Path(composicion).open(encoding="utf-8", newline="") as handle:
        cabecera = csv.DictReader(handle).fieldnames or []
    if "seccion" in cabecera:
        return {"section_field": "seccion", "district_field": "distrito", "population_field": "poblacion"}
    s6 = (cfg.get("modulos") or {}).get("modulo_06_consolidar_distritos") or {}
    poblacion = "section_pop" if "section_pop" in cabecera else str(s6.get("pop_field") or "section_pop")
    return {"section_field": str(s6.get("id_field") or "CUSEC_KEY"), "district_field": "district_id", "population_field": poblacion,
            "province_field": str(val.get("province_field") or "CPRO"), "municipality_field": str(val.get("municipality_field") or "CUMUN")}


def spec_desde_contrato(territorio: str, cfg: dict, *, composicion, grafo=None, motor: Path = MOTOR) -> dict:
    """Configuración de `verificar_independiente_m03_m06.verify` leída del contrato `cfg` (el YAML ya cargado).
    `composicion` y `grafo`: rutas relativas a `motor/` (o absolutas)."""
    val = cfg.get("validation") or {}
    base = val.get("source_baseline")
    if not isinstance(base, dict):
        raise ContratoIncompleto(f"{CLAVE_AUSENTE}: validation.source_baseline")
    for clave in ("population_total", "target_section_count"):
        if base.get(clave) is None:
            raise ContratoIncompleto(f"{CLAVE_AUSENTE}: validation.source_baseline.{clave}")
    for clave in ("require_graph_contiguity", "require_single_province_per_district", "require_municipality_discipline"):
        _requerido(val, clave)
    spec = {
        "territory_id": territorio,
        "composition": str(composicion),
        "expected_k": int(_requerido(val, "expected_districts")),
        "expected_population": int(base["population_total"]),
        "expected_sections": int(base["target_section_count"]),
        "floor_ratio": float(_requerido(val, "population_floor_ratio")),
        "cap_ratio": float(_requerido(val, "population_cap_ratio")),
        "tolerance_ratio": float(_requerido(val, "target_tolerance_ratio")),
        "atomicity_ratio": _atomicidad(cfg, val),
        "max_mixed": int(val.get("max_mixed_districts_per_split_municipality") or 1),
        "accepted_decisions": list(ACEPTADAS),
        "expected_province_districts": {_codigo(k, 2): int(v) for k, v in (val.get("province_districts") or {}).items()},
        "floor_exempt_municipalities": sorted(_codigo(x, 5) for x in val.get("population_floor_exempt_municipalities") or []),
        "floor_exempt_partitions": sorted(_codigo(x, 2) for x in val.get("population_floor_exempt_partitions") or []),
        "cap_exempt_partitions": sorted(_codigo(x, 2) for x in val.get("population_cap_exempt_partitions") or []),
        **_columnas(Path(composicion) if Path(composicion).is_absolute() else Path(motor) / composicion, cfg, val),
    }
    for particion in spec["cap_exempt_partitions"]:  # la exención de techo solo vale para una partición atómica de un distrito
        if spec["expected_province_districts"].get(particion) != 1:
            raise ContratoIncompleto(f"CLAVE_CONTRATO_INVALIDA: exención de techo {particion} sin K=1 en validation.province_districts")
    if bool(val["require_graph_contiguity"]) and grafo:
        spec["graph"] = str(grafo)
    skip = {}
    if not bool(val["require_single_province_per_district"]):
        skip["province_single"] = "no exigida por el contrato (require_single_province_per_district=false)"
    particionado = cfg.get("partitioning") or {}
    if not bool(val["require_municipality_discipline"]):
        skip["municipal_discipline"] = "no exigida por el contrato (require_municipality_discipline=false)"
    elif bool(particionado.get("enabled")) and str(particionado.get("strategy") or "") == "connected_internal_units":
        skip["municipal_discipline"] = (f"el contrato evalúa la disciplina municipal sobre {particionado.get('partition_unit_field')} "
                                       "(unidades internas), columna que la composición no trae")
    if skip:
        spec["skip_checks"] = skip
    if str(val.get("province_field") or "CPRO") == "DDD_PARTITION":  # islas: la partición dura sale de la tabla de particiones insulares
        tabla = (json.loads((Path(motor) / PARTICIONES).read_text(encoding="utf-8")).get("territories") or {}).get(territorio)
        if not tabla:
            raise ContratoIncompleto(f"{CLAVE_AUSENTE}: {PARTICIONES} sin el territorio {territorio}")
        spec["partition_by_municipality"] = dict(tabla.get("municipality_to_partition") or {})
        spec["partition_by_section"] = dict(tabla.get("section_overrides") or {})
    if str(val.get("municipality_field") or "CUMUN") == "DDD_MUNICIPALITY_PARTITION":  # la unidad municipal del contrato es «municipio:partición»
        spec["municipality_with_partition"] = True
    return spec


def contrato_de(territorio: str, motor: Path = MOTOR) -> Path:
    for candidato in (Path(motor) / BASES_CONGELADAS / f"{territorio}_2025.yaml", Path(motor) / "territorios" / territorio / "config" / f"{territorio}_2025.yaml"):
        if candidato.is_file():
            return candidato
    raise ContratoIncompleto(f"sin contrato para {territorio} (ni base congelada ni territorios/{territorio}/config/{territorio}_2025.yaml)")


def grafo_de(territorio: str, motor: Path = MOTOR):
    """Último grafo M03 versionado del territorio (aut02, aut07, aut11); None si no hay: la contigüidad queda sin comprobar."""
    grafos = sorted((Path(motor) / f"territorios/{territorio}/resultados/ejecuciones").glob("*/M03/grafo.json"))
    return grafos[-1] if grafos else None


def _notacion(motor: Path) -> dict:
    lineas = [l for l in (Path(motor) / "configuracion/notacion_territorial.csv").read_text(encoding="utf-8").splitlines() if l and not l.startswith("#")]
    return {r["id_interno"]: r["codigo"].lower() for r in csv.DictReader(lineas)}


def composiciones(motor: Path = MOTOR, origen: str = "runs") -> dict:
    """{territorio: (ruta relativa a motor/, sha256 declarado)}: último run de MANIFEST_RUNS (vigente) o las `<id>.csv` de MANIFEST."""
    base = Path(motor) / "datos/composicion"
    salida = {}
    if origen == "runs":
        filas = json.loads((base / "MANIFEST_RUNS.json").read_text(encoding="utf-8"))["ficheros"]
        for ruta, fila in filas.items():
            t = fila["territorio"]
            if t not in salida or int(fila["run_id"]) > salida[t][2]:
                salida[t] = (f"datos/composicion/{ruta}", fila["sha256_csv"], int(fila["run_id"]))
    elif origen == "raiz":
        notacion = _notacion(motor)
        for legacy, fila in json.loads((base / "MANIFEST.json").read_text(encoding="utf-8"))["territorios"].items():
            salida[notacion.get(legacy, legacy)] = (f"datos/composicion/{legacy}.csv", fila["sha256_csv"], 0)
    else:
        raise ValueError(f"origen desconocido: {origen}")
    return {t: (ruta, sha) for t, (ruta, sha, _) in sorted(salida.items())}


def verificar_territorio(territorio: str, ruta: str, sha_declarado: str | None, motor: Path = MOTOR) -> dict:
    """Informe de un territorio; cualquier entrada ilegible es un fallo del territorio (nunca una excepción que pare el lote)."""
    informe = {"territory_id": territorio, "composition": ruta}
    try:
        informe["composition_sha256"] = _sha256(Path(motor) / ruta)
        contrato = contrato_de(territorio, motor)
        informe["contract"] = contrato.relative_to(motor).as_posix()
        informe["contract_sha256"] = _sha256(contrato)
        grafo = grafo_de(territorio, motor)
        spec = spec_desde_contrato(territorio, yaml.safe_load(contrato.read_text(encoding="utf-8")) or {}, composicion=ruta,
                                   grafo=grafo.relative_to(motor).as_posix() if grafo else None, motor=motor)
        informe.update(V.verify(Path(motor), spec))
        informe["graph"] = spec.get("graph")
        if sha_declarado and informe["composition_sha256"] != sha_declarado:
            informe["technical_failures"].append("composition_sha256_mismatch")
            informe["verification_errors"].append("composition_sha256_mismatch")
    except (ContratoIncompleto, KeyError, ValueError, OSError, yaml.YAMLError) as exc:
        informe.update({"decision": "BLOCKED_NOT_VERIFIED", "technical_failures": [f"{type(exc).__name__}: {exc}"],
                        "verification_errors": ["not_verified"], "checks_run": [], "checks_not_run": {}})
    return informe


def verificar_territorios(ids=None, *, motor: Path = MOTOR, origen: str = "runs") -> dict:
    disponibles = composiciones(motor, origen)
    pedidos = list(disponibles) if not ids else list(ids)
    desconocidos = [t for t in pedidos if t not in disponibles]
    if desconocidos:
        raise ValueError(f"sin composición versionada ({origen}) para: {', '.join(desconocidos)}")
    resultados = [verificar_territorio(t, *disponibles[t], motor=motor) for t in pedidos]
    falla = [r["territory_id"] for r in resultados if r["verification_errors"]]
    return {"schema_version": "1.1.0", "tool_version": VERSION, "audit_finding": "M-A4CERT-07", "origin": origen,
            "independence": "stdlib_only_no_imports_from_modulos_ddd_core_or_existing_validator (el contrato solo se lee)",
            "avisos": list(AVISOS), "territories": resultados,
            "summary": {"territories": len(resultados), "pass": sum(r["decision"] == "PASS" for r in resultados),
                        "outside_target_tolerance": sorted(r["territory_id"] for r in resultados if r.get("outside_target_tolerance")),
                        "failed": falla},
            "decision": "FAIL" if falla else "PASS"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[2])
    ap.add_argument("--territorios", default="todos", help="ids separados por comas (aut02,nac07) o «todos»")
    ap.add_argument("--origen", choices=("runs", "raiz"), default="runs")
    ap.add_argument("--salida", type=Path)
    ap.add_argument("--config-salida", type=Path, help="escribe también la configuración generada (la entrada de verificar_independiente_m03_m06)")
    args = ap.parse_args(argv)
    for aviso in AVISOS:
        print(aviso, file=sys.stderr)
    ids = None if args.territorios == "todos" else [t.strip() for t in args.territorios.split(",") if t.strip()]
    try:
        informe = verificar_territorios(ids, origen=args.origen)
    except (ValueError, OSError, KeyError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    for r in informe["territories"]:
        marca = "FALLA" if r["verification_errors"] else "ok"
        extra = f" tolerancia: {len(r['outside_target_tolerance'])} distrito(s) fuera" if r.get("outside_target_tolerance") else ""
        print(f"[{marca}] {r['territory_id']}: {r['decision']} {', '.join(r['technical_failures'])}{extra}")
    print(f"{informe['decision']}: {informe['summary']['territories']} territorios, fallan {len(informe['summary']['failed'])}"
          + (f" ({', '.join(informe['summary']['failed'])})" if informe["summary"]["failed"] else ""))
    if args.salida:
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(json.dumps(informe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.config_salida:
        specs = []
        for t, (ruta, _) in composiciones(MOTOR, args.origen).items():
            if ids and t not in ids:
                continue
            grafo = grafo_de(t)
            specs.append(spec_desde_contrato(t, yaml.safe_load(contrato_de(t).read_text(encoding="utf-8")), composicion=ruta,
                                             grafo=grafo.relative_to(MOTOR).as_posix() if grafo else None))
        args.config_salida.parent.mkdir(parents=True, exist_ok=True)
        args.config_salida.write_text(json.dumps({"schema_version": "1.0.0", "territories": specs}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 1 if informe["decision"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())

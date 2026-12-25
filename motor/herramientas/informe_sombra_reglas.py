#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
HERRAMIENTA: Informe «sombra» de divergencias de reglas (Deslinde `evaluar` frente a `validar_ejecucion`)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Sombra de reglas F2 · medir y documentar
FECHA: 2026-12-18
ESTADO: vigente — solo lectura (no escribe en el motor, los contratos ni los datos).
CAMBIOS: fichero nuevo (auditoría 18-12, M-A4CERT-11).
MOTIVO: la fase F2 «sombra» de `documentacion/ARQUITECTURA/NUCLEO_REGLAS.md` (informe de discrepancias por territorio entre la validación de producción
  y el núcleo de reglas de Deslinde) no constaba hecha: `NUCLEO_REGLAS.md` seguía en «propuesta para decidir» mientras Deslinde ya aplica D-44 y producción
  conservaba otras reglas. Esta herramienta mide, no decide: ningún criterio ni umbral cambia.
ANTERIOR: ninguna (fichero nuevo)
QUÉ HACE: para cada territorio con composición versionada (`motor/datos/composicion/runs/<id>_<run>.csv`, el run más reciente, con su sha256 contra
  `MANIFEST.json`) y su contrato (`motor/territorios/<id>/config/<id>_<año>.yaml`, la edición cuyo `source_baseline` casa con la composición):
  (1) EJECUTA `validar_ejecucion.main()` real (en proceso, con sus lecturas de GeoJSON sustituidas por tablas en memoria: el código de reglas es el de
  producción, no una copia); (2) evalúa el mismo plan con `deslinde.reglas.evaluar` y `Criterio()` (D-44, valores aprobados) y con
  `Criterio.compatibilidad_produccion()` (perfil que describe validar_ejecucion 1.3.5); (3) escribe una fila por discrepancia (territorio, perfil, regla)
  con su causa: la decisión de criterio cuyo cambio, ella sola, hace coincidir el veredicto (exención «primera» frente a «todas», `max_mixed`, provincia
  por defecto, tolerancia), una regla que solo existe en producción (universo y `source_baseline` del contrato) o la marca «sin explicar»; (4) repite
  lo mismo sobre CASOS DE CONTROL escritos a mano (una divergencia por caso) para que se vea qué detecta la herramienta aunque el dato real no la active.
  Límites que declara el informe: sin grafo M03 versionado (salvo tres territorios) la contigüidad no se compara (ambos lados reciben el mismo grafo
  en cadena por distrito, que la cumple); la composición versionada no trae `ddd_closed_urban` (R-NUCLEO) ni `M04_PARTITION_UNIT` (aut03 y aut11 quedan
  «no evaluables»); en las islas la partición sale de `motor/configuracion/particiones_insulares_2025.json` y el municipio va sin sufijo de partición;
  M06 no se ejecuta (su `population_floor` del resumen, con su propia exención «la primera», no entra: validar_ejecucion recalcula la suya).
  La comparación es por CLASE de regla (qué reglas viola cada lado), no por distrito ni por recuento: si los dos lados violan la misma regla en
  distritos distintos, o en distinto número de ellos, el informe no lo ve. Y el informe es una foto: sus cifras no se actualizan solas;
  `--comprobar-foto INFORME.md` dice si el código de producción o de Deslinde que cita (sha256) ya no es el que hay en el árbol.
USO: python motor/herramientas/informe_sombra_reglas.py [--solo aut04,nac07] [--salida informe.md] [--json datos.json] [--estricto] [--raiz DIR]
  Sin argumentos escribe el Markdown en la salida estándar. `--estricto` sale con 1 si queda alguna discrepancia «sin explicar» y con 2 si no
  se evaluó ningún territorio (nunca «0 evaluados = bien»). Un id de `--solo` sin composición versionada sale con 2. `--raiz` cambia de dónde
  salen las composiciones, los contratos y las particiones (el código que se ejecuta es siempre el de este árbol).
  `python motor/herramientas/informe_sombra_reglas.py --comprobar-foto documentacion/ARQUITECTURA/INFORME_SOMBRA_REGLAS_2026-12-18.md`: sale con 1
  si el sha256 de `validar_ejecucion.py`, `evaluar.py` o `modelo.py` del informe no es el actual.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import csv
import hashlib
import io
import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass, field, replace
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[2]
for _p in (RAIZ / "motor", RAIZ / "motor" / "paquetes" / "deslinde" / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import yaml  # noqa: E402
from deslinde.adaptadores import problema_y_plan  # noqa: E402
from deslinde.reglas import Criterio, ErrorContrato, ErrorDatos, Reglas, comparar_criterios, evaluar, resumen_por_opcion  # noqa: E402
from deslinde.reglas.modelo import OPCIONES  # noqa: E402

COMPOSICIONES = "motor/datos/composicion"
TERRITORIOS = "motor/territorios"
PARTICIONES = "motor/configuracion/particiones_insulares_2025.json"
DECISIONES = ("tolerancia", "max_mixtos", "provincia_defecto", "exencion_particion")
PERFILES = (("Criterio()", Criterio()), ("compatibilidad_produccion()", Criterio.compatibilidad_produccion()))
SIN_EXPLICAR = "sin explicar"
CODIGO_CITADO = {"validar_ejecucion": "motor/herramientas/validar_ejecucion.py",
                 "deslinde_modelo": "motor/paquetes/deslinde/src/deslinde/reglas/modelo.py",
                 "deslinde_evaluar": "motor/paquetes/deslinde/src/deslinde/reglas/evaluar.py"}

# Fallos de validar_ejecucion → clase de regla (los mismos códigos que `deslinde.reglas.modelo.CODIGOS`). None = consecuencia de otra clase.
PREFIJOS = (
    ("CLAVE_CONTRATO_", "ERROR-CONTRATO"), ("escalera D-268", "ERROR-CONTRATO"), ("falta campo", "ERROR-DATOS"),
    ("distritos bajo límite poblacional", "R-POB-SUELO"), ("distritos sobre límite poblacional", "R-POB-TECHO"),
    ("distritos desconectados", "R-CONTIG"), ("distritos interprovinciales", "R-PROV"), ("provincia ", "R-CUOTA"),
    ("municipios con fragmentación inválida", None),  # se expande con `municipality_violations[].reasons` (min, max, mixtos)
    ("distritos=", "R-K"), ("geometrías distritales", "R-K"),
    ("identificadores de sección duplicados", "R-ATOM"), ("district_id nulo", "R-ATOM"), ("identificador de sección nulo", "R-ATOM"),
    ("secciones del grafo sin asignar", "SOLO-PRODUCCION:universo"), ("secciones del plan ausentes del grafo", "SOLO-PRODUCCION:universo"),
    ("población total no conservada frente al contrato", "SOLO-PRODUCCION:baseline"), ("secciones del plan=", "SOLO-PRODUCCION:baseline"),
    ("población de secciones no conservada", "SOLO-PRODUCCION:población"), ("nodos del grafo sin población", "SOLO-PRODUCCION:población"),
    ("población no conservada", "SOLO-PRODUCCION:población"),
)
MOTIVO_MUNICIPAL = {"min": "R-MUN-MIN", "max": "R-MUN-MAX", "mixtos": "R-MUN-MIXTOS"}
EXPLICACION_SOLO_PRODUCCION = {
    "SOLO-PRODUCCION:universo": "regla solo de producción (M-A4CERT-02): el plan debe asignar exactamente los nodos del grafo M03; Deslinde juzga las unidades que se le dan",
    "SOLO-PRODUCCION:baseline": "regla solo de producción (M-A4CERT-02): `validation.source_baseline` fija población total y nº de secciones del padrón de la edición; "
                                "Deslinde no lee el padrón. Aparece cuando la composición versionada no es la de la edición del contrato",
    "SOLO-PRODUCCION:población": "regla solo de producción (M-A4CERT-02): la población de cada sección es la `pop` de su nodo del grafo M03",
}
EXPLICACION_DECISION = {
    ("exencion_particion", "todas"): "exención de suelo por partición: «todas» las particiones del distrito exentas (Criterio, D-44) frente a «la primera» ordenada (validar_ejecucion `floor_exempt_districts`, M06)",
    ("exencion_particion", "primera"): "exención de suelo por partición: «la primera» ordenada (producción) frente a «todas» las particiones exentas (Criterio, D-44)",
    ("exencion_particion", "alguna"): "exención de suelo por partición: basta una partición exenta (opción no aprobada) frente a la regla del otro lado",
    ("max_mixtos", "fijo_1"): "máximo de distritos mixtos: 1 fijo (perfil de compatibilidad, validar_ejecucion ≤ 1.3.8) frente al del contrato (Criterio, D-44/D-66)",
    ("max_mixtos", "contrato"): "máximo de distritos mixtos: el del contrato (Criterio y validar_ejecucion 1.4.0) frente a 1 fijo (perfil de compatibilidad)",
    ("provincia_defecto", "no"): "provincia única por defecto: False si el contrato no la declara (perfil de compatibilidad, validar_ejecucion ≤ 1.3.8) frente a clave obligatoria (Criterio, D-44; validar_ejecucion 1.4.0 falla cerrado)",
    ("provincia_defecto", "si"): "provincia única por defecto: True si el contrato no la declara (opción no aprobada) frente a la regla del otro lado",
    ("provincia_defecto", "obligatoria"): "provincia única: clave obligatoria en el contrato (Criterio, D-44; validar_ejecucion 1.4.0) frente a False por defecto (perfil de compatibilidad)",
    ("tolerancia", "dura"): "tolerancia dura (opción no aprobada: D-44 fija la tolerancia como métrica de elección, no como regla)",
    ("tolerancia", "metrica"): "tolerancia métrica (D-44) frente a tolerancia dura",
}


# ------------------------------------------------------------------------------------------------------------------------------ datos
@dataclass
class Caso:
    """Un plan por juzgar: contrato, filas (una por sección) y los nombres de campo que el contrato declara."""

    nombre: str
    cfg: dict
    filas: list  # dicts: seccion, distrito, poblacion + un valor por cada campo extra (provincia, municipio…)
    campo_provincia: str = "CPRO"
    campo_municipio: str = "CUMUN"
    aviso: list = field(default_factory=list)


@dataclass
class Veredicto:
    estado: str  # PASS | FAIL | ERROR
    clases: frozenset
    detalle: tuple = ()
    sin_clase: tuple = ()  # fallos de producción que no sabemos clasificar (nunca se ocultan)


def sha256_de(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as fh:
        for bloque in iter(lambda: fh.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def version_de(ruta: Path) -> str:
    m = re.search(r"(?m)^VERSIÓN:\s*(\S+)", ruta.read_text(encoding="utf-8")[:6000])
    return m.group(1) if m else "?"


# ------------------------------------------------------------------------------------------------------------------------------ producción
def _grafo_en_cadena(filas: list) -> dict:
    """Grafo M03 sintético: un nodo por sección y, dentro de cada distrito, una cadena entre sus secciones (contigüidad vacía)."""
    por_distrito: dict = {}
    for f in filas:
        por_distrito.setdefault(str(f["distrito"]), []).append(str(f["seccion"]))
    aristas = []
    for _, ids in sorted(por_distrito.items()):
        ids = sorted(ids)
        aristas += [{"u": a, "v": b} for a, b in zip(ids, ids[1:])]
    return {"nodes": [{"id": str(f["seccion"]), "pop": int(f["poblacion"])} for f in filas], "edges": aristas}


def clases_produccion(informe: dict) -> tuple:
    """(clases, fallos sin clasificar) de un VALIDACION.json de validar_ejecucion."""
    clases: set = set()
    sin_clase: list = []
    for fallo in informe.get("failures", []):
        for prefijo, clase in PREFIJOS:
            if fallo.startswith(prefijo):
                if clase:
                    clases.add(clase)
                break
        else:
            clases.add("SIN-CLASE")
            sin_clase.append(fallo)
    for v in informe.get("municipality_violations", []):
        for razon in v.get("reasons", []):
            clases.add(MOTIVO_MUNICIPAL[razon.split("=")[0]])
    return frozenset(clases), tuple(sin_clase)


def veredicto_produccion(caso: Caso) -> Veredicto:
    """Ejecuta `validar_ejecucion.main()` REAL sobre el plan del caso (sus lecturas de GeoJSON van a tablas en memoria)."""
    import pandas as pd
    from herramientas import validar_ejecucion as VAL

    val = caso.cfg.get("validation") or {}
    campos = {"CUSEC_KEY": [str(f["seccion"]) for f in caso.filas], "district_id": [int(f["distrito"]) for f in caso.filas],
              "POP": [int(f["poblacion"]) for f in caso.filas]}
    for campo in {caso.campo_provincia, caso.campo_municipio}:
        campos[campo] = [str(f[campo]) for f in caso.filas]
    sec = pd.DataFrame(campos)
    dist = pd.DataFrame({"district_id": sorted(set(sec["district_id"]))})
    resumen = sec.groupby("district_id", as_index=False)["POP"].sum().rename(columns={"POP": "district_pop"})
    cfg = copy.deepcopy(caso.cfg)
    with tempfile.TemporaryDirectory(prefix="sombra_") as tmp:
        raiz = Path(tmp)
        rutas = {n: raiz / n for n in ("secciones.geojson", "distritos.geojson", "resumen.csv", "grafo.json")}
        resumen.to_csv(rutas["resumen.csv"], index=False)
        rutas["grafo.json"].write_text(json.dumps(_grafo_en_cadena(caso.filas)), encoding="utf-8")
        for n in ("secciones.geojson", "distritos.geojson"):
            rutas[n].write_text("{}", encoding="utf-8")
        modulos = cfg.setdefault("modulos", {})
        modulos["modulo_03_construir_grafo"] = {"out_graph_json": str(rutas["grafo.json"])}
        modulos.setdefault("modulo_05_optimizar_distritos", {}).pop("out_geojson", None)  # sin salida M05 en disco
        modulos["modulo_06_consolidar_distritos"] = {
            "id_field": "CUSEC_KEY", "district_field": "district_id", "pop_field": "POP", "province_field": caso.campo_provincia,
            "municipality_field": caso.campo_municipio, "expected_districts": int(val.get("expected_districts", 0)),
            "out_geojson": str(rutas["secciones.geojson"]), "out_district_geojson": str(rutas["distritos.geojson"]),
            "out_summary_csv": str(rutas["resumen.csv"])}
        marcos = {"secciones.geojson": sec, "distritos.geojson": dist}
        previo = os.environ.get("DDD_RUN_ID")
        with contextlib.ExitStack() as pila:
            pila.enter_context(mock.patch.object(VAL, "ROOT", raiz))
            pila.enter_context(mock.patch.object(VAL, "read_geo", lambda ruta: marcos[Path(str(ruta)).name]))
            pila.enter_context(mock.patch.object(VAL, "load_params_yaml", lambda _ruta: cfg))
            pila.enter_context(mock.patch.object(VAL, "validate_geodataframe", lambda *_a, **_k: None))  # la geometría no entra en las reglas
            pila.enter_context(mock.patch.object(sys, "argv", ["validar_ejecucion.py", "--params", "contrato-en-memoria", "--run-id", "sombra"]))
            with contextlib.redirect_stdout(io.StringIO()):
                try:
                    VAL.main()
                except SystemExit:
                    pass
        if previo is None:
            os.environ.pop("DDD_RUN_ID", None)  # main() lo escribe
        else:
            os.environ["DDD_RUN_ID"] = previo
        informe = json.loads((raiz / "ejecuciones" / "sombra" / "VALIDACION.json").read_text(encoding="utf-8"))
    clases, sin_clase = clases_produccion(informe)
    estado = "ERROR" if clases & {"ERROR-CONTRATO", "ERROR-DATOS"} else ("PASS" if informe.get("estado") == "PASS" else "FAIL")
    return Veredicto(estado, clases, tuple(informe.get("failures", [])), sin_clase)


# ------------------------------------------------------------------------------------------------------------------------------ Deslinde
def problema_de(caso: Caso):
    """(Problema, plan) con el adaptador oficial `problema_y_plan` sobre el mismo plan y el mismo grafo que ve producción."""
    with tempfile.TemporaryDirectory(prefix="sombra_") as tmp:
        raiz = Path(tmp)
        csv_ruta, grafo_ruta = raiz / "composicion.csv", raiz / "grafo.json"
        columnas = ["CUSEC_KEY", "district_id", "section_pop"] + sorted({caso.campo_provincia, caso.campo_municipio})
        with open(csv_ruta, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(columnas)
            for f in caso.filas:
                w.writerow([f["seccion"], f["distrito"], f["poblacion"]] + [f[c] for c in columnas[3:]])
        grafo_ruta.write_text(json.dumps(_grafo_en_cadena(caso.filas)), encoding="utf-8")
        problema, plan, _avisos = problema_y_plan(csv_ruta, grafo_ruta, caso.cfg)
    return problema, plan


def veredicto_nucleo(caso: Caso, criterio: Criterio, _cache: dict | None = None) -> Veredicto:
    """`deslinde.reglas.evaluar` con las reglas del contrato bajo `criterio`; un contrato o dato que falta es ERROR (no PASS)."""
    if _cache is not None and "problema" in _cache:
        problema, plan = _cache["problema"]
    else:
        problema, plan = problema_de(caso)
        if _cache is not None:
            _cache["problema"] = (problema, plan)
    try:
        informe = evaluar(problema, Reglas.desde_contrato(caso.cfg, criterio), plan)
    except ErrorContrato as exc:
        return Veredicto("ERROR", frozenset({"ERROR-CONTRATO"}), (str(exc),))
    except ErrorDatos as exc:
        return Veredicto("ERROR", frozenset({"ERROR-DATOS"}), (str(exc),))
    return Veredicto("PASS" if informe.valido else "FAIL", frozenset(informe.codigos()),
                     tuple(f"{v.regla} {v.ambito} {v.detalle}".strip() for v in informe.violaciones))


# ------------------------------------------------------------------------------------------------------------------------------ comparación
def atribuir(caso: Caso, clase: str, produccion: Veredicto, base: Criterio, cache: dict) -> list:
    """Decisiones de criterio cuyo cambio, solo ella, hace que `evaluar` coincida con producción en `clase`."""
    out = []
    for decision in DECISIONES:
        for opcion in OPCIONES[decision]:
            if opcion == getattr(base, decision):
                continue
            v = veredicto_nucleo(caso, replace(base, **{decision: opcion}), cache)
            if (clase in v.clases) == (clase in produccion.clases):
                out.append((decision, opcion))
    return out


def comparar(caso: Caso, variantes: bool = False) -> dict:
    """Veredictos de producción y de cada perfil de Deslinde, y una fila por (perfil, regla) en que difieren.
    Con `variantes`, además el veredicto de Deslinde con las 36 combinaciones de las cuatro decisiones de criterio (D-44)."""
    cache: dict = {}
    produccion = veredicto_produccion(caso)
    perfiles, filas = {}, []
    for nombre, criterio in PERFILES:
        nucleo = veredicto_nucleo(caso, criterio, cache)
        perfiles[nombre] = nucleo
        for clase in sorted(produccion.clases ^ nucleo.clases):
            lado = "producción" if clase in produccion.clases else nombre
            if clase.startswith("SOLO-PRODUCCION"):
                causa, explicacion = "regla solo de producción", EXPLICACION_SOLO_PRODUCCION[clase]
            elif clase == "SIN-CLASE":
                causa, explicacion = "fallo de producción sin clasificar", SIN_EXPLICAR + ": " + "; ".join(produccion.sin_clase)
            else:
                atribuidas = atribuir(caso, clase, produccion, criterio, cache)
                if atribuidas:
                    causa = ", ".join(f"{d}={o}" for d, o in atribuidas)
                    explicacion = "; ".join(EXPLICACION_DECISION.get(x, f"{x[0]}={x[1]}") for x in atribuidas)
                else:
                    causa, explicacion = SIN_EXPLICAR, SIN_EXPLICAR
            filas.append({"territorio": caso.nombre, "perfil": nombre, "regla": clase, "la_marca": lado, "causa": causa,
                          "explicacion": explicacion})
    r = {"territorio": caso.nombre, "produccion": produccion, "perfiles": perfiles, "filas": filas}
    if variantes:
        problema, plan = cache["problema"]
        r["variantes"] = comparar_criterios(problema, caso.cfg, plan)
    return r


# ------------------------------------------------------------------------------------------------------------------------------ casos de control
def _contrato_base(**val) -> dict:
    base = {"expected_districts": 2, "population_floor_ratio": 0.85, "population_cap_ratio": 1.75, "target_tolerance_ratio": 0.5,
            "province_field": "CPRO", "municipality_field": "CUMUN", "require_graph_contiguity": True,
            "require_single_province_per_district": True, "require_municipality_discipline": False,
            "require_m06_population_conservation": True, "require_m06_assignment_identity_with_m05": False,
            "max_mixed_districts_per_split_municipality": 1}
    base.update(val)
    return {"meta": {"run_name": "control"}, "validation": {k: v for k, v in base.items() if v is not None}}


def _caso(nombre: str, val: dict, secciones: list) -> Caso:
    """`secciones`: (municipio de 5 cifras, distrito, población); la provincia son las 2 primeras cifras del municipio."""
    filas = [{"seccion": f"{mun}01{i:03d}", "distrito": d, "poblacion": p, "CPRO": mun[:2], "CUMUN": mun}
             for i, (mun, d, p) in enumerate(secciones, start=1)]
    val = dict(val)
    val["source_baseline"] = {"population_total": sum(p for _, _, p in secciones), "target_section_count": len(secciones)}
    return Caso(nombre, _contrato_base(**val), filas)


def casos_de_control() -> list:
    """Planes mínimos escritos a mano: cada uno activa UNA divergencia que los contratos reales no activan. Con lo esperado en `CONTROLES_ESPERADOS`."""
    return [
        # K=2, objetivo 400, suelo 340. El distrito 1 (provincias 02 y 03, 200 hab.) queda bajo el suelo; la partición «02» es la primera y está exenta.
        _caso("control-exencion-primera-frente-a-todas",
              {"require_single_province_per_district": False, "population_floor_exempt_partitions": ["02"]},
              [("02001", 1, 100), ("03001", 1, 100), ("03002", 2, 600)]),
        # K=3, 1.100 hab. La población de 5 cifras «01001» (900 hab.) se reparte en los tres distritos y dos de ellos son mixtos.
        _caso("control-max-mixed-2",
              {"expected_districts": 3, "population_floor_ratio": 0.8, "require_municipality_discipline": True,
               "max_mixed_districts_per_split_municipality": 2, "province_districts": {"01": 3}},
              [("01001", 1, 300), ("01002", 1, 100), ("01001", 2, 300), ("01003", 2, 100), ("01001", 3, 300)]),
        # El contrato no declara la provincia única y el distrito 1 cruza las provincias 01 y 02.
        _caso("control-provincia-por-defecto",
              {"require_single_province_per_district": None},
              [("01001", 1, 200), ("02001", 1, 200), ("02002", 2, 400)]),
        # Un plan válido cuya población no es la del padrón que fija `source_baseline`.
        _alterar_baseline(_caso("control-baseline-del-contrato", {}, [("01001", 1, 400), ("01002", 2, 400)]), population_total=999),
        # Los dos lados fallan (mismo estado) con la misma regla de suelo (el distrito 3, 200 hab., bajo el suelo de 267) y solo el perfil de compatibilidad
        # añade una clase (R-MUN-MIXTOS: dos distritos mixtos con el máximo fijo en 1): la divergencia está en las clases, no en el estado PASS/FAIL.
        _caso("control-mismo-estado-otras-clases",
              {"expected_districts": 3, "population_floor_ratio": 0.8, "require_municipality_discipline": True,
               "max_mixed_districts_per_split_municipality": 2, "province_districts": {"01": 3}},
              [("01001", 1, 300), ("01002", 1, 100), ("01001", 2, 300), ("01003", 2, 100), ("01001", 3, 200)]),
    ]


def _alterar_baseline(caso: Caso, **cambios) -> Caso:
    caso.cfg["validation"]["source_baseline"].update(cambios)
    return caso


# ------------------------------------------------------------------------------------------------------------------------------ territorios reales
def _yaml(ruta: Path) -> dict:
    return yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}


def composiciones_versionadas(raiz: Path = RAIZ) -> dict:
    """{territorio: {csv, run_id, sha256, manifiesto_ok}} con el run más reciente de cada territorio `autNN`/`nacNN` de `runs/`."""
    carpeta = raiz / COMPOSICIONES / "runs"
    manifiesto = json.loads((raiz / COMPOSICIONES / "MANIFEST.json").read_text(encoding="utf-8"))["runs"]
    manifiesto_runs = json.loads((raiz / COMPOSICIONES / "MANIFEST_RUNS.json").read_text(encoding="utf-8"))["ficheros"]
    ultimos: dict = {}
    for ruta in sorted(carpeta.glob("*.csv")):
        m = re.fullmatch(r"((?:aut|nac)\d\d)_(\d+)\.csv", ruta.name)
        if m and int(m.group(2)) >= int(ultimos.get(m.group(1), {}).get("run_id", 0)):
            ultimos[m.group(1)] = {"csv": ruta, "run_id": m.group(2)}
    for t, d in ultimos.items():
        d["sha256"] = sha256_de(d["csv"])
        declarados = {manifiesto.get(f"{t}/{d['run_id']}", {}).get("sha256_csv"), manifiesto_runs.get(f"runs/{d['csv'].name}", {}).get("sha256_csv")}
        d["manifiesto_ok"] = d["sha256"] in declarados
    return dict(sorted(ultimos.items()))


def leer_composicion_csv(ruta: Path) -> list:
    with open(ruta, encoding="utf-8", newline="") as fh:
        return [{"seccion": str(f["seccion"]).zfill(10), "distrito": f["distrito"], "poblacion": int(f["poblacion"])} for f in csv.DictReader(fh)]


def contrato_de(territorio: str, filas: list, raiz: Path = RAIZ) -> tuple:
    """(ruta, contrato, casa): la edición cuyo `source_baseline` coincide con la composición; si ninguna, la más reciente (casa=False)."""
    candidatas = sorted((raiz / TERRITORIOS / territorio / "config").glob(f"{territorio}_[0-9]*.yaml"), reverse=True)
    if not candidatas:
        return None, None, False
    total, n = sum(f["poblacion"] for f in filas), len(filas)
    for ruta in candidatas:
        cfg = _yaml(ruta)
        base = (cfg.get("validation") or {}).get("source_baseline") or {}
        if base.get("population_total") == total and base.get("target_section_count") == n:
            return ruta, cfg, True
    return candidatas[0], _yaml(candidatas[0]), False


def caso_de_territorio(territorio: str, comp: dict, raiz: Path = RAIZ) -> tuple:
    """(Caso, None) o (None, motivo de que no sea evaluable)."""
    filas = leer_composicion_csv(comp["csv"])
    ruta, cfg, casa = contrato_de(territorio, filas, raiz)
    if cfg is None:
        return None, "sin contrato en motor/territorios/<id>/config/"
    val = cfg.get("validation") or {}
    part = cfg.get("partitioning") or {}
    if part.get("enabled") and part.get("strategy") == "connected_internal_units":
        return None, f"la disciplina municipal se mide por `{part.get('partition_unit_field')}`, que la composición versionada no trae"
    cp, cm = str(val.get("province_field") or "CPRO"), str(val.get("municipality_field") or "CUMUN")
    particion = None
    if cp not in ("CPRO",) or cm not in ("CUMUN", "DDD_MUNICIPALITY_PARTITION"):
        tabla = _yaml_json(raiz / PARTICIONES).get("territories", {}).get(territorio, {}).get("municipality_to_partition")
        if cp != "DDD_PARTITION" or cm != "DDD_MUNICIPALITY_PARTITION" or not tabla:
            return None, f"campos `{cp}`/`{cm}` sin tabla de particiones para derivarlos de la sección"
        particion = tabla
    for f in filas:
        f["CPRO"], f["CUMUN"] = f["seccion"][:2], f["seccion"][:5]
        if particion is not None:
            destino = particion.get(f["CUMUN"])
            if destino is None:
                return None, f"el municipio {f['CUMUN']} no está en la tabla de particiones insulares"
            f["DDD_PARTITION"], f["DDD_MUNICIPALITY_PARTITION"] = destino, f["CUMUN"]
    caso = Caso(territorio, cfg, filas, cp, cm)
    caso.aviso.append(f"contrato {ruta.name}" + ("" if casa else " (su source_baseline NO casa con la composición: otra edición)"))
    return caso, None


def _yaml_json(ruta: Path) -> dict:
    return json.loads(ruta.read_text(encoding="utf-8"))


# ------------------------------------------------------------------------------------------------------------------------------ informe
def _marca(v: Veredicto) -> str:
    return v.estado if not v.clases else f"{v.estado} ({', '.join(sorted(v.clases))})"


def ejecutar(territorios: list | None = None, raiz: Path = RAIZ) -> dict:
    """Los datos (composiciones, contratos, particiones) salen de `raiz`; el código que juzga es siempre el de este árbol (`RAIZ`): es lo que se importa."""
    comps = composiciones_versionadas(raiz)
    resultado = {"validar_ejecucion": {"version": version_de(RAIZ / CODIGO_CITADO["validar_ejecucion"]),
                                       "sha256": sha256_de(RAIZ / CODIGO_CITADO["validar_ejecucion"])},
                 "deslinde_modelo": {"version": version_de(RAIZ / CODIGO_CITADO["deslinde_modelo"]),
                                     "sha256": sha256_de(RAIZ / CODIGO_CITADO["deslinde_modelo"])},
                 "deslinde_evaluar": {"version": version_de(RAIZ / CODIGO_CITADO["deslinde_evaluar"]),
                                      "sha256": sha256_de(RAIZ / CODIGO_CITADO["deslinde_evaluar"])},
                 "perfiles": {n: {d: getattr(c, d) for d in DECISIONES} for n, c in PERFILES},
                 "territorios": [], "no_evaluables": [], "controles": []}
    for t, comp in comps.items():
        if territorios and t not in territorios:
            continue
        caso, motivo = caso_de_territorio(t, comp, raiz)
        if caso is None:
            resultado["no_evaluables"].append({"territorio": t, "motivo": motivo})
            continue
        r = comparar(caso, variantes=True)
        r.update({"csv": str(comp["csv"].relative_to(raiz)), "run_id": comp["run_id"], "sha256": comp["sha256"],
                  "manifiesto_ok": comp["manifiesto_ok"], "secciones": len(caso.filas),
                  "k": int((caso.cfg.get("validation") or {}).get("expected_districts", 0)), "aviso": caso.aviso})
        resultado["territorios"].append(r)
    resultado["resumen_por_opcion"] = resumen_por_opcion({r["territorio"]: r["variantes"] for r in resultado["territorios"]})
    if not territorios:
        resultado["controles"] = [comparar(c) for c in casos_de_control()]
    return resultado


def filas_de(resultado: dict, seccion: str = "territorios") -> list:
    return [f for r in resultado[seccion] for f in r["filas"]]


def render_markdown(res: dict) -> str:
    L = ["# Informe «sombra» de divergencias de reglas: Deslinde `evaluar` frente a `validar_ejecucion`", "",
         "Generado por `motor/herramientas/informe_sombra_reglas.py` 1.0.0 (M-A4CERT-11). Mide y documenta; no cambia ningún criterio ni umbral, y no certifica la validez de "
         "ningún mapa: compara dos validadores sobre la misma entrada. Es una foto de los ficheros citados (con su sha256) y sus cifras NO se actualizan solas: "
         "`python motor/herramientas/informe_sombra_reglas.py --comprobar-foto <este fichero>` dice si el código que cita ya cambió; para rehacerla: "
         "`python motor/herramientas/informe_sombra_reglas.py --salida <fichero.md>`.", "",
         "## 1. Qué se comparó", "",
         f"- Producción: `validar_ejecucion.main()` real, versión {res['validar_ejecucion']['version']}, sha256 `{res['validar_ejecucion']['sha256']}`.",
         f"- Núcleo: `deslinde.reglas.evaluar` {res['deslinde_evaluar']['version']} (sha256 `{res['deslinde_evaluar']['sha256']}`) con `modelo.py` "
         f"{res['deslinde_modelo']['version']} (sha256 `{res['deslinde_modelo']['sha256']}`).",
         "- Perfiles de `Criterio`:"]
    for n, d in res["perfiles"].items():
        L.append(f"  - `{n}`: " + ", ".join(f"{k}={v}" for k, v in d.items()))
    L += ["- Territorios: el run más reciente de cada `autNN`/`nacNN` en `motor/datos/composicion/runs/` (sha256 contra `MANIFEST.json` y `MANIFEST_RUNS.json`) y el contrato de "
          "`motor/territorios/<id>/config/` cuyo `source_baseline` casa con la composición.",
          "- Límites: la comparación es por CLASE de regla (qué reglas viola cada lado), no por distrito ni por recuento: si los dos lados violan la misma regla en distritos "
         "distintos, o en un número distinto de ellos, aquí no consta; contigüidad no comparada (ambos lados reciben el mismo grafo en cadena por distrito); R-NUCLEO no comparado (la composición no trae "
          "`ddd_closed_urban`); M06 no se ejecuta (su `population_floor` del resumen no entra: producción recalcula la exención sobre las secciones); en las islas "
          "la partición sale de `particiones_insulares_2025.json` por municipio y el municipio va sin sufijo de partición (un componente físico dentro de un municipio de otro, como "
          "el 35-C04 de aut05, 733 hab. según `partition_populations` de su contrato, queda en la partición del municipio: de ahí el R-CUOTA y R-POB-SUELO de aut05, que no son una divergencia).", ""]
    ts = res["territorios"]
    filas = filas_de(res)
    sin = [f for f in filas if f["causa"] == SIN_EXPLICAR or f["causa"].startswith("fallo de producción sin clasificar")]
    L += ["## 2. Resultado", "",
          f"- Territorios evaluados: {len(ts)}; no evaluables: {len(res['no_evaluables'])}.",
          f"- Con veredicto de producción PASS: {sum(1 for r in ts if r['produccion'].estado == 'PASS')}; FAIL: {sum(1 for r in ts if r['produccion'].estado == 'FAIL')}; "
          f"ERROR: {sum(1 for r in ts if r['produccion'].estado == 'ERROR')}.",
          f"- Discrepancias (una por perfil y regla): {len(filas)}; sin explicar: {len(sin)}.", ""]
    noaptos = [r for r in ts if r["produccion"].estado != "PASS" or any(v.estado != "PASS" for v in r["perfiles"].values())]
    if noaptos:
        L += ["Territorios con algún veredicto distinto de PASS (la composición versionada no cumple lo que declara el contrato vigente, o el dato derivado "
              "es aproximado; si los tres lados coinciden no es una divergencia de reglas):", ""]
        L += [f"- `{r['territorio']}`: producción {_marca(r['produccion'])}: " + "; ".join(r["produccion"].detalle) for r in noaptos] + [""]
    L += ["## 3. Discrepancias por territorio", ""]
    if filas:
        L += ["| Territorio | Perfil de Deslinde | Regla | La marca | Causa | Explicación |", "|---|---|---|---|---|---|"]
        for f in filas:
            L.append(f"| {f['territorio']} | `{f['perfil']}` | {f['regla']} | {f['la_marca']} | {f['causa']} | {f['explicacion']} |")
    else:
        L.append("Ninguna: en los territorios evaluados producción y Deslinde (con los dos perfiles) dan las mismas clases de violación.")
    L += ["", "## 4. Cuántos territorios cambian de veredicto con cada opción de criterio (la condición con que D-44 quedó «provisional»)", "",
          "Cada fila cambia SOLO esa decisión respecto de `Criterio()` y cuenta los territorios evaluados cuyo veredicto de Deslinde (PASS, FAIL o ERROR) cambia.", "",
          "| Opción | Territorios que cambian |", "|---|--:|"]
    L += [f"| `{o}` | {n} |" for o, n in sorted(res["resumen_por_opcion"].items())]
    L += ["", "## 5. Casos de control (planes escritos a mano; una divergencia por caso)", ""]
    if not res["controles"]:
        L.append("No se ejecutaron (se omiten con `--solo`).")
    else:
        L += ["| Caso | Producción | `Criterio()` | `compatibilidad_produccion()` | Discrepancias |", "|---|---|---|---|---|"]
    for c in res["controles"]:
        ds = "; ".join(f"{f['perfil']}: {f['regla']} ← {f['causa']}" for f in c["filas"]) or "ninguna"
        L.append(f"| {c['territorio']} | {_marca(c['produccion'])} | {_marca(c['perfiles']['Criterio()'])} | "
                 f"{_marca(c['perfiles']['compatibilidad_produccion()'])} | {ds} |")
    L += ["", "## 6. Territorios no evaluables", ""]
    L += ([f"- `{n['territorio']}`: {n['motivo']}." for n in res["no_evaluables"]] or ["Ninguno."])
    L += ["", "## 7. Entradas (composición versionada y contrato)", "", "| Territorio | Secciones | K | Run | sha256 de la composición | Manifiesto | Producción | `Criterio()` | `compatibilidad_produccion()` | Contrato |",
          "|---|--:|--:|---|---|---|---|---|---|---|"]
    for r in ts:
        L.append(f"| {r['territorio']} | {r['secciones']} | {r['k']} | {r['run_id']} | `{r['sha256'][:16]}…` | {'OK' if r['manifiesto_ok'] else 'NO'} | "
                 f"{_marca(r['produccion'])} | {_marca(r['perfiles']['Criterio()'])} | {_marca(r['perfiles']['compatibilidad_produccion()'])} | {'; '.join(r['aviso'])} |")
    return "\n".join(L) + "\n"


def a_json(res: dict) -> dict:
    def v(x):
        return {"estado": x.estado, "clases": sorted(x.clases), "detalle": list(x.detalle)}
    out = {k: res[k] for k in ("validar_ejecucion", "deslinde_modelo", "deslinde_evaluar", "perfiles", "no_evaluables", "resumen_por_opcion")}
    for sec in ("territorios", "controles"):
        out[sec] = [{**{k: x[k] for k in x if k not in ("produccion", "perfiles", "filas", "variantes")}, "produccion": v(x["produccion"]),
                     "perfiles": {n: v(p) for n, p in x["perfiles"].items()}, "filas": x["filas"]} for x in res[sec]]
    return out


def comprobar_foto(texto: str) -> list:
    """Diferencias entre el código que cita un informe ya escrito (versión y sha256 de `validar_ejecucion.py`, `evaluar.py` y `modelo.py`) y el del árbol."""
    h = r"([0-9a-f]{64})"
    hallazgos = {
        "validar_ejecucion": re.search(rf"`validar_ejecucion\.main\(\)` real, versión (\S+), sha256 `{h}`", texto),
        "deslinde_evaluar": re.search(rf"`deslinde\.reglas\.evaluar` (\S+) \(sha256 `{h}`\)", texto),
        "deslinde_modelo": re.search(rf"con `modelo\.py` (\S+) \(sha256 `{h}`\)", texto),
    }
    difs = []
    for clave, m in hallazgos.items():
        ruta = RAIZ / CODIGO_CITADO[clave]
        if m is None:
            difs.append(f"{CODIGO_CITADO[clave]}: el informe no cita su versión y su sha256 (¿es un informe de esta herramienta?)")
        elif sha256_de(ruta) != m.group(2):
            difs.append(f"{CODIGO_CITADO[clave]}: el informe cita {m.group(1)} (sha256 {m.group(2)[:12]}…) y el árbol tiene {version_de(ruta)} (sha256 {sha256_de(ruta)[:12]}…)")
    return difs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("USO:")[0].strip().splitlines()[2])
    ap.add_argument("--solo", help="ids de territorio separados por comas (por defecto, todos; sin ellos tampoco se ejecutan los casos de control)")
    ap.add_argument("--salida", help="fichero Markdown de salida (por defecto, la salida estándar)")
    ap.add_argument("--json", dest="json_salida", help="fichero JSON con los veredictos y las filas")
    ap.add_argument("--estricto", action="store_true", help="sale con 1 si queda alguna discrepancia sin explicar y con 2 si no se evaluó ningún territorio")
    ap.add_argument("--raiz", type=Path, default=RAIZ, help="árbol de donde salen composiciones, contratos y particiones (el código es siempre el de este árbol)")
    ap.add_argument("--comprobar-foto", dest="foto", help="informe Markdown ya escrito: sale con 1 si el código que cita (sha256) ya no es el del árbol")
    a = ap.parse_args(argv)
    if a.foto:
        difs = comprobar_foto(Path(a.foto).read_text(encoding="utf-8"))
        print("\n".join(difs) if difs else "informe al día: cita el código actual")
        return 1 if difs else 0
    pedidos = [x.strip() for x in a.solo.split(",") if x.strip()] if a.solo else None
    desconocidos = sorted(set(pedidos or ()) - set(composiciones_versionadas(a.raiz)))
    if desconocidos:
        sys.stderr.write(f"sin composición versionada para: {', '.join(desconocidos)}\n")
        return 2
    res = ejecutar(pedidos, a.raiz)
    texto = render_markdown(res)
    if a.salida:
        Path(a.salida).write_text(texto, encoding="utf-8")
    else:
        sys.stdout.write(texto)
    if a.json_salida:
        Path(a.json_salida).write_text(json.dumps(a_json(res), ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    sin = [f for f in filas_de(res) + filas_de(res, "controles") if f["causa"] == SIN_EXPLICAR or f["causa"].startswith("fallo de producción sin clasificar")]
    if a.estricto and not res["territorios"]:
        sys.stderr.write("ningún territorio evaluado: con --estricto eso no se da por bien\n")
        return 2
    return 1 if (a.estricto and sin) else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Matriz de pilas para M01→M05 y comprobación de la pila instalada (M-A3-06).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Matriz de pilas: mismo resultado entre pilas o rechazo documentado
FECHA: 2026-12-18
ESTADO: candidato
QUÉ HACE: tres órdenes, solo con la biblioteca estándar (PyYAML solo para derivar el contrato de la matriz):
  - `matriz`: para cada pila (un intérprete de Python con sus librerías) y cada territorio pequeño, ejecuta M01→M05 reales
    por la línea de órdenes sobre un contrato derivado del real (solo cambian las rutas de entrada, que apuntan a un extracto
    literal de las fuentes oficiales de `motor/inputs/`; el contrato real no corre con ellas tal cual) y compara contra la pila
    de referencia, módulo a módulo y por contenido: GeoJSON descomprimido (como `unzip -p … | sha256sum`), JSONL, grafo e informes
    con claves ordenadas (sin claves volátiles y con la raíz de trabajo sustituida). Salida: tabla territorio × pila × módulo con
    IGUAL / DISTINTO / FALLA / SIN_DATO y la causa; si M05 no sale igual, diagnostica DENTRO de esa pila cómo lee OGR (pyogrio) la columna
    `ddd_unit_id` del GeoJSON de M04 (OGR_OMITE_COLUMNA / OGR_COLAPSA_IDS / OGR_FIEL).
  - `comprobar`: dado el entorno actual, dice «pila admitida», «pila no probada» o «pila rechazada (causa)» según
    `motor/configuracion/pilas_admitidas.json`. Salida 0 admitida, 1 rechazada, 2 no probada.
  - `requisitos ID`: imprime las versiones fijadas de una pila del registro (`paquete==versión`), para montar su entorno.
  No cambia M01-M05 ni `ddd_core`: lo medido es el motor tal cual. Cada pila nueva que se mida se anota a mano en el registro.
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: la auditoría del 18-12 (H-A3-03, M-A3-06) halló que M05 solo corre en la pila congelada de `operacion/requirements.lock`
  (con pyogrio 0.13.0, GDAL 3.12.4, aborta con «una unidad territorial llega partida entre distritos» en las provincias 01-23 con K>1:
  pyogrio lee `ddd_unit_id` («NN:…») como hora; no es pandas 3, como creía la nota anterior) y que ninguna prueba comparaba pilas. Un tercero que instala otras versiones no tenía forma de saber si su resultado vale.
ANTERIOR: ninguna (fichero nuevo)

Uso (desde la raíz del repositorio; la matriz tarda ~15 s por pila y territorio pequeño y no usa red):
  python motor/herramientas/matriz_pilas.py comprobar [--versiones-json JSON]
  python motor/herramientas/matriz_pilas.py matriz --pila lock=/ruta/venv_lock/bin/python --pila otra=/ruta/venv2/bin/python
         [--territorio nac42 --territorio nac01] [--referencia lock] [--salida-json F] [--contra-registro] [--entradas DIR]
  python motor/herramientas/matriz_pilas.py requisitos lock
Salida de `matriz`: 0 si todo IGUAL (y, con --contra-registro, si lo medido es lo que dice el registro); 1 si algo difiere o falla
(o el registro ya no dice lo medido); 2 si una pila medida no está en el registro.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
MOTOR = RAIZ / "motor"
REGISTRO = MOTOR / "configuracion" / "pilas_admitidas.json"
LOCK = RAIZ / "operacion/requirements.lock"
EJEMPLO_SORIA = MOTOR / "ejemplos" / "soria_2025"

# Paquetes del lock que deciden el resultado, más GDAL y GEOS (vienen dentro de las ruedas de pyogrio y shapely) y la versión menor de Python.
PAQUETES = ("pandas", "PyYAML", "geopandas", "shapely", "numpy", "pyproj", "pyogrio")
CLAVES_PILA = ("python", *PAQUETES, "gdal", "geos")
MODULOS = ("M01", "M02", "M03", "M04", "M05")
SCRIPTS = {"M01": "01_preparar_base_territorial.py", "M02": "02_construir_adyacencias.py", "M03": "03_construir_grafo.py",
           "M04": "04_generar_semillas.py", "M05": "05_optimizar_distritos.py"}
# módulo -> [(nombre corto, sufijo del fichero tras «<territorio>_2025_», tipo)]; «zip» se compara descomprimido, «json» canonizado.
ARTEFACTOS = {
    "M01": [("geojson", "m01_secciones_poblacion.geojson.zip", "zip"), ("informe", "m01_informe.json", "json")],
    "M02": [("aristas", "m02_adyacencias.jsonl", "texto")],
    "M03": [("grafo", "m03_grafo.json", "texto"), ("informe", "m03_informe.json", "json")],
    "M04": [("geojson", "m04_semillas.geojson.zip", "zip"), ("informe", "m04_informe.json", "json")],
    "M05": [("geojson", "m05_distritos_optimizados.geojson.zip", "zip"), ("informe", "m05_informe.json", "json")],
}
CLAVES_VOLATILES = frozenset({"generated_at", "timestamp", "fecha", "created_at", "elapsed_s", "elapsed_seconds", "duration_s", "run_id"})
ESTADOS_REGISTRO = ("admitida", "rechazada")
ESTADOS_CELDA = ("REF", "IGUAL", "DISTINTO", "FALLA", "SIN_DATO")
TIEMPO_MODULO_S = 600


class ErrorPilas(Exception):
    """Fallo con mensaje accionable (entrada, registro o entorno), no un error de programa."""


# --- la pila: versiones, registro y clasificación ------------------------------------------------------------------------

def leer_lock(ruta: Path = LOCK) -> dict[str, str]:
    """`paquete -> versión` de un fichero de requisitos con líneas `paquete==versión` (los comentarios `#` se ignoran)."""
    versiones: dict[str, str] = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.split("#", 1)[0].strip()
        if "==" in linea:
            nombre, version = linea.split("==", 1)
            versiones[nombre.strip()] = version.strip()
    return versiones


def versiones_instaladas() -> dict[str, str | None]:
    """Versiones de la pila del intérprete que ejecuta esto (None si falta el paquete)."""
    from importlib import metadata
    v: dict[str, str | None] = {"python": f"{sys.version_info.major}.{sys.version_info.minor}"}
    for paquete in PAQUETES:
        try:
            v[paquete] = metadata.version(paquete)
        except metadata.PackageNotFoundError:
            v[paquete] = None
    try:
        import pyogrio
        v["gdal"] = pyogrio.__gdal_version_string__
    except Exception:
        v["gdal"] = None
    try:
        import shapely
        v["geos"] = shapely.geos_version_string
    except Exception:
        v["geos"] = None
    return v


def cargar_registro(ruta: Path = REGISTRO) -> dict:
    """Registro de pilas probadas, validado: falla con un mensaje que dice qué corregir."""
    registro = json.loads(ruta.read_text(encoding="utf-8"))
    pilas = registro.get("pilas")
    if not isinstance(pilas, list) or not pilas:
        raise ErrorPilas(f"{ruta.name}: `pilas` debe ser una lista no vacía")
    ids = [p.get("id") for p in pilas]
    if len(set(ids)) != len(ids) or not all(ids):
        raise ErrorPilas(f"{ruta.name}: cada pila lleva un `id` único")
    if registro.get("referencia") not in ids:
        raise ErrorPilas(f"{ruta.name}: `referencia` debe ser el id de una pila del registro")
    for p in pilas:
        if p.get("estado") not in ESTADOS_REGISTRO:
            raise ErrorPilas(f"{ruta.name}: la pila {p.get('id')} tiene estado {p.get('estado')!r}; admitidos: {ESTADOS_REGISTRO}")
        faltan = [k for k in CLAVES_PILA if k not in (p.get("versiones") or {})]
        if faltan:
            raise ErrorPilas(f"{ruta.name}: la pila {p['id']} no declara {faltan} en `versiones`")
        if p["estado"] == "rechazada" and not (p.get("causa") or "").strip():
            raise ErrorPilas(f"{ruta.name}: la pila rechazada {p['id']} necesita `causa`")
    return registro


def _resumen(versiones: dict) -> str:
    return ", ".join(f"{k} {versiones.get(k)}" for k in CLAVES_PILA)


def clasificar_pila(versiones: dict, registro: dict) -> dict:
    """{estado: admitida | rechazada | no probada, pila: id o None, mensaje}. Solo cuenta la igualdad EXACTA de `CLAVES_PILA`."""
    actual = {k: versiones.get(k) for k in CLAVES_PILA}
    for pila in registro["pilas"]:
        if all(pila["versiones"].get(k) == actual[k] for k in CLAVES_PILA):
            if pila["estado"] == "admitida":
                mensaje = f"pila admitida ({pila['id']}): {_resumen(actual)}."
                if pila["id"] != registro["referencia"]:
                    mensaje += f" Alcance: {pila.get('alcance', 'territorios medidos')}; la producción usa operacion/requirements.lock."
                return {"estado": "admitida", "pila": pila["id"], "mensaje": mensaje}
            return {"estado": "rechazada", "pila": pila["id"], "mensaje": (
                f"pila rechazada ({pila['id']}): {pila['causa'].strip()} "
                "Qué hacer: crea un entorno limpio e instala las versiones de operacion/requirements.lock "
                "(python -m pip install -r operacion/requirements.lock); no ejecutes M05 con esta pila.")}
    ref = next(p for p in registro["pilas"] if p["id"] == registro["referencia"])
    difiere = [f"{k} {actual[k]} (lock {ref['versiones'][k]})" for k in CLAVES_PILA if actual[k] != ref["versiones"][k]]
    return {"estado": "no probada", "pila": None, "mensaje": (
        "pila no probada: no figura en motor/configuracion/pilas_admitidas.json. Difiere de la pila del lock en: " + "; ".join(difiere) + ". "
        "Qué hacer: usa operacion/requirements.lock, o mide esta pila (python motor/herramientas/matriz_pilas.py matriz --pila lock=… "
        "--pila esta=<su python>) y anota el resultado en el registro antes de fiarte de sus mapas.")}


CODIGO_SALIDA = {"admitida": 0, "rechazada": 1, "no probada": 2}


# --- huellas de contenido y comparación ------------------------------------------------------------------------------------

def sha256_bytes(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def canonizar_informe(texto: str | bytes, raiz: str = "") -> bytes:
    """JSON con claves ordenadas, sin claves volátiles y con la raíz de trabajo sustituida por `<RAIZ>`."""
    def limpiar(o):
        if isinstance(o, dict):
            return {k: limpiar(v) for k, v in sorted(o.items()) if k not in CLAVES_VOLATILES}
        if isinstance(o, list):
            return [limpiar(v) for v in o]
        if isinstance(o, str) and raiz:
            return o.replace(raiz, "<RAIZ>")
        return o
    return json.dumps(limpiar(json.loads(texto)), ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def huellas_modulo(cache: Path, territorio: str, modulo: str, raiz: str) -> dict[str, str]:
    """{artefacto: sha256} de lo que escribió el módulo; falla con ErrorPilas si falta un fichero."""
    huellas: dict[str, str] = {}
    for nombre, sufijo, tipo in ARTEFACTOS[modulo]:
        ruta = cache / f"{territorio}_2025_{sufijo}"
        if not ruta.is_file():
            raise ErrorPilas(f"{modulo} terminó sin escribir {ruta.name}")
        if tipo == "zip":
            with zipfile.ZipFile(ruta) as z:
                huellas[nombre] = sha256_bytes(z.read(z.namelist()[0]))
        elif tipo == "json":
            huellas[nombre] = sha256_bytes(canonizar_informe(ruta.read_bytes(), raiz))
        else:
            huellas[nombre] = sha256_bytes(ruta.read_bytes().replace(raiz.encode("utf-8"), b"<RAIZ>") if raiz else ruta.read_bytes())
    return huellas


def comparar(resultados: dict, referencia: str) -> dict:
    """resultados[pila][territorio][modulo] = {estado_ejecucion: OK|FALLA|NO_EJECUTADO, huellas, causa} →
    comparacion[pila][territorio][modulo] = {estado: REF|IGUAL|DISTINTO|FALLA|SIN_DATO, causa}."""
    salida: dict = {}
    for pila, por_t in resultados.items():
        for t, por_m in por_t.items():
            for m in MODULOS:
                r = por_m.get(m) or {"estado_ejecucion": "NO_EJECUTADO"}
                ref = (resultados.get(referencia, {}).get(t, {}).get(m)) or {"estado_ejecucion": "NO_EJECUTADO"}
                if r["estado_ejecucion"] == "FALLA":
                    celda = {"estado": "FALLA", "causa": r.get("causa", "")}
                elif r["estado_ejecucion"] != "OK":
                    celda = {"estado": "SIN_DATO", "causa": "no se ejecutó: falló un módulo anterior"}
                elif pila == referencia:
                    celda = {"estado": "REF", "causa": ""}
                elif ref["estado_ejecucion"] != "OK":
                    celda = {"estado": "SIN_DATO", "causa": "la pila de referencia no produjo este módulo"}
                else:
                    claves = sorted(set(r["huellas"]) | set(ref["huellas"]))
                    distintos = [a for a in claves if r["huellas"].get(a) != ref["huellas"].get(a)]
                    celda = {"estado": "DISTINTO" if distintos else "IGUAL", "causa": ("difiere: " + ", ".join(distintos)) if distintos else ""}
                salida.setdefault(pila, {}).setdefault(t, {})[m] = celda
    return salida


def tabla_markdown(comparacion: dict, pilas: list[str], territorios: list[str], referencia: str) -> str:
    filas = ["| Territorio | Pila | " + " | ".join(MODULOS) + " |", "|---|---|" + "---|" * len(MODULOS)]
    causas = []
    for t in territorios:
        for pila in pilas:
            celdas = comparacion[pila][t]
            filas.append(f"| {t} | {pila}{' (referencia)' if pila == referencia else ''} | " + " | ".join(celdas[m]["estado"] for m in MODULOS) + " |")
            for m in MODULOS:
                if celdas[m]["causa"] and celdas[m]["estado"] in ("FALLA", "DISTINTO"):
                    causas.append(f"- {t} · {pila} · {m}: {celdas[m]['causa']}")
    return "\n".join(filas + ([""] + causas if causas else []))


def contrastar_con_registro(comparacion: dict, versiones: dict, registro: dict, referencia: str) -> tuple[list[str], list[str]]:
    """(discrepancias, pilas no registradas): lo medido frente a `resultado` de cada pila del registro."""
    discrepancias, no_registradas = [], []
    cl_ref = clasificar_pila(versiones[referencia], registro)
    if cl_ref["pila"] != registro["referencia"]:
        return [f"la pila de referencia medida ({referencia}) no es la del registro ({registro['referencia']}): no se contrasta"], []
    for pila, por_t in comparacion.items():
        cl = clasificar_pila(versiones[pila], registro)
        if cl["pila"] is None:
            no_registradas.append(f"{pila}: {cl['mensaje']}")
            continue
        declarado = next(p for p in registro["pilas"] if p["id"] == cl["pila"]).get("resultado", {})
        for t, por_m in por_t.items():
            for m, celda in por_m.items():
                esperado = (declarado.get(t) or {}).get(m)
                if esperado != celda["estado"]:
                    discrepancias.append(f"{t} · {pila} ({cl['pila']}) · {m}: el registro dice {esperado}, la medición {celda['estado']}")
    return discrepancias, no_registradas


# --- diagnóstico de `ddd_unit_id` (se ejecuta DENTRO de la pila medida) --------------------------------------------------------

def diagnostico_en_este_interprete(ruta_zip: str) -> dict:
    """Lee el GeoJSON de M04 como lo hace M05 (OGR vía geopandas) y como lo hace M04 (JSON, sin OGR) y cuenta los ids distintos."""
    import io
    with zipfile.ZipFile(ruta_zip) as z:
        nombre = next(n for n in z.namelist() if n.lower().endswith((".geojson", ".json")) and not n.endswith("/"))
        crudo = z.read(nombre)
    ids = [str((f.get("properties") or {}).get("ddd_unit_id")) for f in json.loads(crudo.decode("utf-8")).get("features", [])]
    salida: dict = {"filas": len(ids), "ids_json": len(set(ids)), "ejemplo_json": ids[0] if ids else None}
    try:
        import geopandas as gpd
        g = gpd.read_file(io.BytesIO(crudo))
    except Exception as exc:  # noqa: BLE001 - se informa tal cual
        salida["ogr"] = {"lee": False, "error": f"{type(exc).__name__}: {exc}"[:200]}
        return salida
    if "ddd_unit_id" not in g.columns:
        salida["ogr"] = {"lee": True, "columna": False}
    else:
        col = g["ddd_unit_id"]
        salida["ogr"] = {"lee": True, "columna": True, "dtype": str(col.dtype), "tipo_valor": type(col.iloc[0]).__name__ if len(col) else None,
                         "ids_tras_str": int(col.astype(str).nunique())}
    return salida


def veredicto_unit_id(d: dict) -> str:
    """Código y texto corto del diagnóstico de `ddd_unit_id` (entrada: lo que devuelve `diagnostico_en_este_interprete`)."""
    ogr = d.get("ogr") or {}
    if not ogr.get("lee", False):
        return f"OGR_NO_LEE: geopandas no puede leer el GeoJSON de M04 ({ogr.get('error', 'sin detalle')})"
    if not ogr.get("columna", False):
        return ("OGR_OMITE_COLUMNA: pyogrio omite `ddd_unit_id` (campo de hora, tipo OGR 10; pyogrio ≤0.12 avisa «unsupported OGR type: 10») y M05 toma "
                "los ids del JSON (ruta de respaldo de motor/modulos/05_optimizar_distritos.py): resultado correcto")
    if ogr.get("ids_tras_str") != d.get("ids_json"):
        return (f"OGR_COLAPSA_IDS: la lectura OGR (pyogrio) devuelve `ddd_unit_id` como {ogr.get('tipo_valor')} ({ogr.get('dtype')}) y {d.get('ids_json')} ids distintos del JSON "
                f"(p. ej. «{d.get('ejemplo_json')}») quedan en {ogr.get('ids_tras_str')} tras astype(str): M05 ve una unidad partida entre distritos")
    return "OGR_FIEL: OGR conserva los ids de `ddd_unit_id` tal cual están en el JSON"


# --- ejecución de la matriz --------------------------------------------------------------------------------------------------

def _ejecutar_en(python: str, codigo: str, *args: str) -> dict:
    """Corre `codigo` con el intérprete de una pila (modo aislado) importando esta herramienta; devuelve el JSON que imprime."""
    p = subprocess.run([python, "-I", "-c", "import sys, json; sys.path.insert(0, sys.argv[1]); import matriz_pilas as m; " + codigo,
                        str(Path(__file__).resolve().parent), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise ErrorPilas(f"el intérprete {python} no pudo ejecutar la comprobación: {(p.stderr or p.stdout).strip().splitlines()[-1:]}")
    return json.loads(p.stdout)


def versiones_de_interprete(python: str) -> dict:
    return _ejecutar_en(python, "print(json.dumps(m.versiones_instaladas()))")


def diagnosticar_en_pila(python: str, ruta_zip: Path) -> dict:
    d = _ejecutar_en(python, "print(json.dumps(m.diagnostico_en_este_interprete(sys.argv[2])))", str(ruta_zip))
    d["veredicto"] = veredicto_unit_id(d)
    return d


def _cargar_extractor():
    spec = importlib.util.spec_from_file_location("extraer_ejemplo_soria", EJEMPLO_SORIA / "extraer_ejemplo.py")
    modulo = importlib.util.module_from_spec(spec)
    previo, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(modulo)
    finally:
        sys.dont_write_bytecode = previo
    return modulo


def contrato_derivado(real: dict, territorio: str) -> dict:
    """Contrato real con la raíz en la carpeta de trabajo y las entradas del extracto; el resto (K, límites, criterios), tal cual."""
    c = copy.deepcopy(real)
    validacion = c.get("validation") or {}
    if validacion.get("hard_partition_mode") == "physical_components":
        raise ErrorPilas(f"{territorio} exige particiones físicas (islas o puentes): fuera del alcance de la matriz")
    entrada = c["io"]["input"]
    entrada["seccionado"].update(path=f"datos/seccionado_{territorio}_2025.zip", archive_member="SECC_CE_20250101.shp")
    entrada["population_cip"].update(paths=[f"datos/poblacion_{territorio}_2025.csv"], sep="\t", container="file", archive_member="")
    c["io"]["project_root"] = {"path": ".."}
    return c


def preparar_territorio(territorio: str, destino: Path, entradas: Path | None) -> None:
    """Deja en `destino` el extracto de entradas (`datos/`) y el contrato derivado (`config/`)."""
    try:
        import yaml
    except ImportError as exc:  # pragma: no cover - entorno sin PyYAML
        raise ErrorPilas("falta PyYAML en el intérprete que ejecuta la matriz: python -m pip install -r operacion/requirements.lock") from exc
    ruta = MOTOR / "territorios" / territorio / "config" / f"{territorio}_2025.yaml"
    if not ruta.is_file():
        raise ErrorPilas(f"no existe el contrato {ruta.relative_to(RAIZ)}")
    real = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    codigos = (real.get("territory_contract") or {}).get("province_codes") or []
    if len(codigos) != 1:
        raise ErrorPilas(f"{territorio} no es provincial (province_codes={codigos}): la matriz mide territorios de una provincia")
    datos = destino / "datos"
    datos.mkdir(parents=True, exist_ok=True)
    (destino / "config").mkdir(parents=True, exist_ok=True)
    if territorio == "nac42":  # Soria: el extracto está versionado (motor/ejemplos/soria_2025/datos) y no hacen falta las fuentes completas
        shutil.copyfile(EJEMPLO_SORIA / "datos" / "seccionado_soria_2025.zip", datos / f"seccionado_{territorio}_2025.zip")
        shutil.copyfile(EJEMPLO_SORIA / "datos" / "poblacion_soria_2025.csv", datos / f"poblacion_{territorio}_2025.csv")
    else:
        ex = _cargar_extractor()
        with tempfile.TemporaryDirectory(prefix="ddd_matriz_fuentes_") as tmp:
            try:
                rutas = ex.preparar_fuentes(entradas, Path(tmp))
                miembros, _ = ex.extraer_seccionado(rutas["seccionado"], str(codigos[0]))
                csv, _ = ex.extraer_padron(rutas["padron"], ex.FUENTES["padron"]["miembro"], str(codigos[0]))
            except (ex.ErrorEjemplo, ValueError) as exc:
                raise ErrorPilas(f"no se pudo sacar el extracto de {territorio} de las fuentes oficiales: {exc}") from exc
        (datos / f"seccionado_{territorio}_2025.zip").write_bytes(ex.zip_determinista(miembros))
        (datos / f"poblacion_{territorio}_2025.csv").write_bytes(csv)
    (destino / "config" / f"{territorio}_2025.yaml").write_text(
        yaml.safe_dump(contrato_derivado(real, territorio), allow_unicode=True, sort_keys=False), encoding="utf-8")


def _causa(salida: str) -> str:
    lineas = [x.strip() for x in salida.splitlines() if x.strip()]
    return (lineas[-1] if lineas else "sin salida")[:300]


def ejecutar_modulo(python: str, modulo: str, contrato: Path, cwd: Path, tiempo: int) -> dict:
    env = {**os.environ, "PYTHONHASHSEED": "0", "PYTHONIOENCODING": "utf-8"}
    env.pop("PYTHONPATH", None)  # como en la CI: el módulo coloca su propio sys.path
    t0 = time.monotonic()
    try:
        p = subprocess.run([python, str(MOTOR / "modulos" / SCRIPTS[modulo]), "--params", str(contrato)], cwd=cwd, env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=tiempo)
        rc, salida = p.returncode, (p.stdout or "") + "\n" + (p.stderr or "")
    except subprocess.TimeoutExpired:
        rc, salida = -9, f"TIMEOUT: más de {tiempo} s"
    return {"rc": rc, "segundos": round(time.monotonic() - t0, 1), "causa": _causa(salida)}


def medir_territorio(python: str, raiz: Path, territorio: str, tiempo: int) -> dict:
    """M01→M05 en `raiz`; se detiene en el primer fallo. {modulo: {estado_ejecucion, segundos, huellas | causa}, diagnostico_unit_id?}"""
    contrato = raiz / "config" / f"{territorio}_2025.yaml"
    cache = raiz / "territorios" / territorio / ".cache" / "ddd" / "preparacion" / f"{territorio}_2025"
    res: dict = {}
    caido = False
    for m in MODULOS:
        if caido:
            res[m] = {"estado_ejecucion": "NO_EJECUTADO"}
            continue
        r = ejecutar_modulo(python, m, contrato, raiz, tiempo)
        if r["rc"] == 0:
            try:
                res[m] = {"estado_ejecucion": "OK", "segundos": r["segundos"], "huellas": huellas_modulo(cache, territorio, m, str(raiz))}
                continue
            except ErrorPilas as exc:
                r["causa"] = str(exc)
        res[m] = {"estado_ejecucion": "FALLA", "segundos": r["segundos"], "causa": f"rc={r['rc']}: {r['causa']}"}
        caido = True
    m04 = cache / f"{territorio}_2025_m04_semillas.geojson.zip"
    if res["M04"]["estado_ejecucion"] == "OK" and m04.is_file():
        res["diagnostico_unit_id"] = diagnosticar_en_pila(python, m04)
    return res


def medir(pilas: dict[str, str], territorios: list[str], entradas: Path | None, tiempo: int, base: Path) -> tuple[dict, dict]:
    """(resultados, versiones) para cada pila y territorio; los intérpretes se ejecutan de uno en uno (la máquina es compartida)."""
    for t in territorios:
        preparar_territorio(t, base / "entradas" / t, entradas)
    resultados: dict = {}
    versiones: dict = {}
    for etiqueta, python in pilas.items():
        versiones[etiqueta] = versiones_de_interprete(python)
        for t in territorios:
            raiz = base / "pilas" / etiqueta / t
            shutil.copytree(base / "entradas" / t, raiz)
            print(f"[matriz] {etiqueta} · {t} …", file=sys.stderr, flush=True)
            resultados.setdefault(etiqueta, {})[t] = medir_territorio(python, raiz, t, tiempo)
    return resultados, versiones


def _separar_pila(texto: str) -> tuple[str, str]:
    etiqueta, _, python = texto.partition("=")
    if not etiqueta or not python or not Path(python).exists():
        raise argparse.ArgumentTypeError(f"--pila espera ETIQUETA=RUTA_DEL_PYTHON existente, no {texto!r}")
    return etiqueta, python


def _orden_matriz(args) -> int:
    pilas = dict(args.pila)
    if len(pilas) != len(args.pila):
        raise ErrorPilas("las etiquetas de --pila deben ser distintas")
    referencia = args.referencia or next(iter(pilas))
    if referencia not in pilas:
        raise ErrorPilas(f"--referencia {referencia} no es ninguna de las pilas {list(pilas)}")
    territorios = args.territorio or ["nac42"]
    base = Path(args.conservar) if args.conservar else Path(tempfile.mkdtemp(prefix="ddd_matriz_pilas_"))
    try:
        resultados, versiones = medir(pilas, territorios, args.entradas, args.tiempo_modulo, base)
    finally:
        if not args.conservar:
            shutil.rmtree(base, ignore_errors=True)
    comparacion = comparar(resultados, referencia)
    print(tabla_markdown(comparacion, list(pilas), territorios, referencia))
    for pila in pilas:
        for t in territorios:
            d = resultados[pila][t].get("diagnostico_unit_id")
            if d and not d["veredicto"].startswith("OGR_FIEL"):
                print(f"- diagnóstico {t} · {pila}: {d['veredicto']}")
    codigo = 0 if all(c["estado"] in ("REF", "IGUAL") for por_t in comparacion.values() for por_m in por_t.values() for c in por_m.values()) else 1
    if args.contra_registro:
        discrepancias, no_registradas = contrastar_con_registro(comparacion, versiones, cargar_registro(), referencia)
        for d in discrepancias + no_registradas:
            print(f"REGISTRO: {d}", file=sys.stderr)
        codigo = 1 if discrepancias else (2 if no_registradas else 0)
    if args.salida_json:
        Path(args.salida_json).write_text(json.dumps({"referencia": referencia, "versiones": versiones, "resultados": resultados, "comparacion": comparacion},
                                                      ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return codigo


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    c = sub.add_parser("comprobar", help="dice si la pila del entorno actual está admitida, rechazada o no probada")
    c.add_argument("--versiones-json", default=None, help="versiones a clasificar en lugar de las instaladas (JSON con las claves de la pila)")
    c.add_argument("--registro", type=Path, default=REGISTRO)
    m = sub.add_parser("matriz", help="ejecuta M01→M05 en cada pila y compara")
    m.add_argument("--pila", action="append", required=True, type=_separar_pila, help="ETIQUETA=RUTA del python de la pila (la primera es la referencia)")
    m.add_argument("--territorio", action="append", help="nacNN provincial sin islas ni puentes (por defecto nac42, Soria)")
    m.add_argument("--referencia", default=None)
    m.add_argument("--salida-json", default=None)
    m.add_argument("--contra-registro", action="store_true", help="falla si lo medido no es lo que dice motor/configuracion/pilas_admitidas.json")
    m.add_argument("--entradas", type=Path, default=None, help="carpeta con seccionado_2025.zip y 65034.csv.zip (por defecto motor/inputs)")
    m.add_argument("--tiempo-modulo", type=int, default=TIEMPO_MODULO_S)
    m.add_argument("--conservar", default=None, help="carpeta donde dejar las salidas de cada pila (por defecto un directorio temporal que se borra)")
    r = sub.add_parser("requisitos", help="imprime `paquete==versión` de una pila del registro")
    r.add_argument("id")
    r.add_argument("--registro", type=Path, default=REGISTRO)
    args = ap.parse_args(argv)
    try:
        if args.orden == "comprobar":
            registro = cargar_registro(args.registro)
            versiones = json.loads(args.versiones_json) if args.versiones_json else versiones_instaladas()
            veredicto = clasificar_pila(versiones, registro)
            print(veredicto["mensaje"])
            return CODIGO_SALIDA[veredicto["estado"]]
        if args.orden == "requisitos":
            pila = next((p for p in cargar_registro(args.registro)["pilas"] if p["id"] == args.id), None)
            if pila is None:
                raise ErrorPilas(f"no hay ninguna pila {args.id!r} en el registro")
            for paquete in PAQUETES:
                print(f"{paquete}=={pila['versiones'][paquete]}")
            return 0
        return _orden_matriz(args)
    except ErrorPilas as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

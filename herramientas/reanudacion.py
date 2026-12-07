#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reanudar por clave y huella (T-541a, D-262): qué etapas M01-M06 de un territorio se pueden saltar.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.0
NOMBRE DE VERSIÓN: Reanudación por clave y huella · nombres lógicos
FECHA: 2026-12-07
ESTADO: candidato
ANTERIOR: legacy/herramientas/reanudacion_v1.0.0_20261207.py
CAMBIOS: 1.1.0 (T-754): las rutas del índice (código de cada etapa, contrato, `operacion/requirements.lock`) son NOMBRES
  LÓGICOS (herramientas/rutas_logicas.py; hoy = la ruta de siempre) y cada fichero se lee en su ruta física; `@motor2`
  sale de huella_checkpoint_motor.huella_motor2 (misma fórmula que ddd_motor2.produccion.huella_motor, por nombre
  lógico). Con el mapa identidad, claves y huellas son byte a byte las de 1.0.0 (tests/test_t754_huellas_nombre_logico.py).
  1.0.0: fichero nuevo.
MOTIVO 1.1.0: T-754 / D-295: mover carpetas (D-293) no debe cambiar ninguna clave de reanudación.
MOTIVO: D-217 / T-509 (apartado 4, T-541): «no hay que acordarse de qué modo usar». Criterio: relanzar sin cambios ejecuta
  0 etapas; cambiar un byte de M02 invalida M02 en adelante y no M01.
DISEÑO:
  - Identidad: la de T-598b (herramientas/producto_r2.py, D-256): sha256 del ÍNDICE CANÓNICO, una línea
    «<sha256>  <ruta>\\n» por fichero, ordenada por la ruta en bytes UTF-8. Se reimplementa aquí (misma fórmula, fijada por
    test con un literal) para no depender de #1205 ni modificarlo.
  - Huella del contrato: identidad del índice del fichero `territorios/<t>/config/<t>_<edición>.yaml`.
  - Huella de la etapa Mxx (encadenada): identidad del índice de su código (`modulos/0x_*.py` y su cierre de imports
    `ddd_core`, como `huella_checkpoint_m05.engine_files`, más lo que se carga de forma dinámica: `ddd_core/m04_*.py` y
    `configuracion/m04_engine.json` en M04, `ddd_core/m05_gerrychain_*.py` en M05; con motor2, en M05 también `@motor2`:
    la huella de producción `ddd_motor2.produccion.huella_motor(territorio=…)`, que cubre ddd_motor2, Deslinde, los datos
    de naturalidad, `datos/composicion/*.csv` y el mapa vigente publicado del territorio) más líneas virtuales: `@contrato`
    (huella del contrato), `@previa` (huella de la etapa anterior; vacía en M01), `@parametros` (sha256 del JSON canónico
    de los parámetros de ejecución de esa etapa, completos: esquema cerrado PARAMETROS con los que pasa P20 al motor
    —algoritmo, motor, punto de entrada de GerryChain, hashes únicos—; el omitido toma su valor por defecto declarado, el
    desconocido falla y el que no tiene valor por defecto es obligatorio; la semilla va en el contrato) y, solo en M01, `@fuentes`
    (package_sha256 del paquete P11 que sustituye la 01; obligatorio, nunca el del contrato, que es el del paquete local) y `@entorno` (sha256 de operacion/requirements.lock). Por la cadena, lo
    que entra en una etapa invalida esa y las siguientes: cambiar M02 cambia la huella de M02 a M06 y no la de M01.
  - Clave: `ci-productos/reanudacion/<territorio>/<edición>/<huella_contrato[:12]>/<etapa>/<huella_etapa>.json`.
  - Regla: una etapa se salta si su clave está en el almacén; la primera que falta y todas las siguientes se ejecutan.
  - Para T-541b: saltar exige que el almacén devuelva una identidad VERIFICADA (la del producto en R2, comprobada al
    bajarlo como en producto_r2) y que el run que la escribió acabara en success; registrar solo tras success. Que la clave
    exista no basta.
  - Almacén: cualquier objeto con `existe(clave) -> str | None` (identidad del producto o None). Aquí, en memoria y en un
    fichero JSON {clave: identidad}; el de R2 y el enganche a P20 / P00-cadena son T-541b (tras T-598b).
QUÉ HACE: `plan --territorio T --edicion E --fuentes SHA [--parametro M05.motor=motor2 …] [--hechas F.json] [--json]`: plan en seco (sin red): cada etapa con su clave,
  su huella y «saltar» o «ejecutar». Sin `--fuentes` falla.
NO HACE: ejecutar etapas, leer ni escribir R2, ni decidir el modo de la 00 actual.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from herramientas.huella_checkpoint_m05 import engine_files  # noqa: E402
from herramientas.rutas_logicas import glob_logico, ruta  # noqa: E402

ESQUEMA = "ddd.reanudacion/1.0"
RAIZ = "ci-productos/reanudacion"
ETAPAS = {
    "M01": "modulos/01_preparar_base_territorial.py",
    "M02": "modulos/02_construir_adyacencias.py",
    "M03": "modulos/03_construir_grafo.py",
    "M04": "modulos/04_generar_semillas.py",
    "M05": "modulos/05_optimizar_distritos.py",
    "M06": "modulos/06_consolidar_distritos.py",
}
DINAMICOS = {"M04": ("ddd_core/m04_*.py", "configuracion/m04_engine.json"), "M05": ("ddd_core/m05_gerrychain_*.py",)}
ENTORNO = "operacion/requirements.lock"
SALTAR, EJECUTAR = "saltar", "ejecutar"
OBLIGATORIO = object()
# Esquema cerrado de parámetros de ejecución por etapa: nombre → valor por defecto (el de p20-distritos.yml, job `entrada`)
# u OBLIGATORIO. Un parámetro nuevo que cambie el resultado se añade aquí; si no, el llamador no puede pasarlo.
PARAMETROS: dict[str, dict[str, object]] = {
    "M01": {}, "M02": {}, "M03": {}, "M04": {},
    "M05": {"algoritmo": "Canónico", "motor": "motor2", "gerrychain_entrypoint": "", "require_unique_hashes": "false"},
    "M06": {},
}
_HEX = re.compile(r"^[0-9a-f]{64}$")


def _sha_fichero(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def indice(lineas: dict[str, str]) -> str:
    """Índice canónico de {ruta: sha256}: «<sha256>  <ruta>\\n», orden por la ruta en bytes UTF-8 (= producto_r2.indice)."""
    for r in lineas:
        if "\n" in r or "\r" in r:
            raise ValueError(f"REANUDACION_RUTA_INVALIDA: {r!r}")
    return "".join(f"{lineas[r]}  {r}\n" for r in sorted(lineas, key=lambda r: r.encode("utf-8")))


def identidad(lineas: dict[str, str]) -> str:
    return hashlib.sha256(indice(lineas).encode("utf-8")).hexdigest()


def ruta_contrato(territorio: str, edicion: str) -> str:
    return f"territorios/{territorio}/config/{territorio}_{edicion}.yaml"


def huella_contrato(root: Path, territorio: str, edicion: str) -> str:
    rel = ruta_contrato(territorio, edicion)
    return identidad({rel: _sha_fichero(ruta(root, rel))})


def ficheros_etapa(root: Path, etapa: str) -> tuple[str, ...]:
    root = Path(root)
    fs = set(engine_files(root, ETAPAS[etapa]))
    for patron in DINAMICOS.get(etapa, ()):
        fs.update(glob_logico(root, patron))
    return tuple(sorted(fs))


def _canon(data) -> bytes:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def huella_entorno(root: Path) -> str:
    fichero = ruta(root, ENTORNO)
    if not fichero.is_file():
        raise ValueError(f"REANUDACION_SIN_ENTORNO: falta {ENTORNO}")
    return _sha_fichero(fichero)


def parametros_completos(parametros: dict | None) -> dict[str, dict[str, str]]:
    """Materializa el esquema: valores por defecto para lo omitido; falla con etapa o nombre desconocido u obligatorio ausente."""
    parametros = parametros or {}
    desconocidas = set(parametros) - set(PARAMETROS)
    if desconocidas:
        raise ValueError(f"REANUDACION_ETAPA_INVALIDA: {sorted(desconocidas)}")
    salida: dict[str, dict[str, str]] = {}
    for etapa, esquema in PARAMETROS.items():
        dados = parametros.get(etapa) or {}
        sobran = set(dados) - set(esquema)
        if sobran:
            raise ValueError(f"REANUDACION_PARAMETRO_DESCONOCIDO: {etapa}.{sorted(sobran)}")
        salida[etapa] = {}
        for nombre, defecto in esquema.items():
            if nombre in dados:
                salida[etapa][nombre] = str(dados[nombre])
            elif defecto is OBLIGATORIO:
                raise ValueError(f"REANUDACION_PARAMETRO_OBLIGATORIO: {etapa}.{nombre}")
            else:
                salida[etapa][nombre] = str(defecto)
    motor, alg = salida["M05"]["motor"], salida["M05"]["algoritmo"]
    if motor not in ("m05", "motor2"):
        raise ValueError(f"REANUDACION_MOTOR_DESCONOCIDO: {motor!r} (m05 | motor2)")
    if motor == "motor2" and alg != "Canónico":  # p20-distritos.yml, job `resolve`
        raise ValueError(f"REANUDACION_MOTOR2_SOLO_CANONICO: {alg!r}")
    return salida


def huella_motor2(root: Path, territorio: str) -> str:
    from herramientas.huella_checkpoint_motor import huella_motor2 as _h  # noqa: PLC0415
    return _h(Path(root), territorio=territorio)["fingerprint"]


def huella_etapa(root: Path, etapa: str, contrato: str, previa: str, *, parametros: dict | None = None,
                 fuentes: str = "", entorno: str = "", territorio: str = "") -> str:
    root = Path(root)
    lineas = {rel: _sha_fichero(ruta(root, rel)) for rel in ficheros_etapa(root, etapa)}
    lineas["@contrato"] = contrato
    lineas["@previa"] = previa
    lineas["@parametros"] = hashlib.sha256(_canon(parametros or {})).hexdigest()
    if etapa == "M05" and (parametros or {}).get("motor") == "motor2":
        lineas["@motor2"] = huella_motor2(root, territorio)
    if etapa == "M01":
        if not _HEX.match(fuentes or ""):
            raise ValueError(f"REANUDACION_FUENTES_INVALIDAS: {fuentes!r} (package_sha256 del paquete P11)")
        lineas["@fuentes"] = fuentes
        lineas["@entorno"] = entorno
    return identidad(lineas)


def clave(territorio: str, edicion: str, contrato: str, etapa: str, huella: str) -> str:
    for nombre, valor in (("territorio", territorio), ("edicion", edicion)):
        if not valor or "/" in valor or ".." in valor:
            raise ValueError(f"REANUDACION_{nombre.upper()}_INVALIDO: {valor!r}")
    if etapa not in ETAPAS:
        raise ValueError(f"REANUDACION_ETAPA_INVALIDA: {etapa!r}")
    return f"{RAIZ}/{territorio}/{edicion}/{contrato[:12]}/{etapa}/{huella}.json"


class AlmacenMemoria:
    def __init__(self, hechas: dict[str, str] | None = None):
        self.hechas = dict(hechas or {})

    def existe(self, k: str) -> str | None:
        return self.hechas.get(k)

    def registrar(self, k: str, ident: str) -> None:
        self.hechas[k] = ident


class AlmacenFichero(AlmacenMemoria):
    """{clave: identidad del producto} en un JSON local (plan en seco con lo que se sabe hecho)."""

    def __init__(self, ruta: Path):
        ruta = Path(ruta)
        super().__init__(json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else {})


def plan(root: Path, territorio: str, edicion: str, almacen, *, fuentes: str,
         parametros: dict | None = None) -> dict:
    """`fuentes`: package_sha256 del paquete P11 (obligatorio). `parametros`: {etapa: {nombre: valor}} del esquema PARAMETROS
    (p. ej. {"M05": {"algoritmo": "GerryChain 50"}}); lo omitido toma el valor por defecto declarado."""
    root = Path(root)
    parametros = parametros_completos(parametros)
    contrato = huella_contrato(root, territorio, edicion)
    fuentes = (fuentes or "").strip().lower()
    entorno = huella_entorno(root)
    previa, pendiente, etapas = "", False, []
    for etapa in ETAPAS:
        h = huella_etapa(root, etapa, contrato, previa, parametros=parametros.get(etapa), fuentes=fuentes, entorno=entorno,
                        territorio=territorio)
        k = clave(territorio, edicion, contrato, etapa, h)
        ident = None if pendiente else almacen.existe(k)
        pendiente = pendiente or ident is None
        etapas.append({"etapa": etapa, "clave": k, "huella": h, "accion": EJECUTAR if pendiente else SALTAR,
                       "identidad_producto": ident})
        previa = h
    return {"schema": ESQUEMA, "territorio": territorio, "edicion": edicion,
            "contrato": ruta_contrato(territorio, edicion), "huella_contrato": contrato, "fuentes": fuentes,
            "entorno": entorno, "parametros": parametros, "etapas": etapas,
            "a_ejecutar": sum(e["accion"] == EJECUTAR for e in etapas)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="orden", required=True)
    p = sub.add_parser("plan", help="plan en seco (sin red)")
    p.add_argument("--territorio", required=True)
    p.add_argument("--edicion", required=True)
    p.add_argument("--fuentes", required=True, help="package_sha256 del paquete P11 (obligatorio)")
    p.add_argument("--parametro", action="append", default=[], help="ETAPA.nombre=valor (p. ej. M05.motor=motor2)")
    p.add_argument("--hechas", help="JSON {clave: identidad} con lo que ya está hecho")
    p.add_argument("--root", default=str(ROOT))
    p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    almacen = AlmacenFichero(Path(a.hechas)) if a.hechas else AlmacenMemoria()
    parametros: dict = {}
    for item in a.parametro:
        izq, sep, valor = item.partition("=")
        etapa, punto, nombre = izq.partition(".")
        if not (sep and punto and nombre):
            ap.error(f"--parametro sin forma ETAPA.nombre=valor: {item!r}")
        parametros.setdefault(etapa, {})[nombre] = valor
    r = plan(Path(a.root), a.territorio, a.edicion, almacen, fuentes=a.fuentes, parametros=parametros)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print(f"REANUDACION {r['territorio']} {r['edicion']} contrato={r['huella_contrato']} fuentes={r['fuentes']} "
              f"entorno={r['entorno']} a_ejecutar={r['a_ejecutar']}")
        for e in r["etapas"]:
            print(f"  {e['etapa']}  {e['accion']:<8}  {e['clave']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

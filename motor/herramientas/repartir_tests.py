#!/usr/bin/env python3
"""Reparte la suite unittest en grupos equilibrados por tiempo y ejecuta uno (T-50).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.3.0
NOMBRE DE VERSIÓN: Suite en paralelo
FECHA: 2026-12-08
ESTADO: candidato
CAMBIOS: 1.3.0 (T-766): `grupos_documentacion` (el cálculo de los grupos del job `documentacion` de P90, antes un snippet en el YAML) descarta
  EXCLUIDOS_DESCUBRIMIENTO: el job ya no carga `test_preflight_caceres_n08` (lee la disposición plana) en una PR de solo documentación. El resto, idéntico.
  1.2.0 (T-762, D-293 fase 3): los tests viven en pruebas/tests; el paquete sigue llamándose `tests` (pruebas/ entra en
  sys.path) y el descubrimiento parte de `pruebas/tests` (raíz de nombres = esa carpeta, como en main con `tests`): mismos nombres de
  módulo y mismas claves de tiempos_ci. 1.1.0 (T-754, D-295, opción A del Planificador): `EXCLUIDOS_DESCUBRIMIENTO` (fichero → motivo) no entra en el
  descubrimiento directo: `pruebas/tests/test_preflight_caceres_n08.py` (huella N08, idéntico a main) lee la disposición plana y lo
  ejecuta `pruebas/tests/test_t754_caceres_montado.py` en un árbol plano montado. El descubrimiento va fichero a fichero (mismo
  cargador, mismo orden); sys.path lleva la raíz del repositorio (como en main) y motor/; el resto, idéntico. 1.0.0: versión inicial.
MOTIVO: el job `pruebas` tardaba ~13-15 min porque la suite (2.168 tests, ~660 s) corría en un solo proceso.
QUÉ HACE: descubre exactamente lo mismo que `python -m unittest discover -s pruebas/tests -p 'test_*.py'` (mismo cargador,
  mismo directorio), toma cada fichero descubierto como unidad, lo pesa con `pruebas/tests/tiempos_ci.json` (los que no
  están pesan la mediana) y reparte las unidades entre N grupos con el algoritmo LPT (la más pesada al grupo menos
  cargado; empates por nombre e índice). El reparto es determinista: todos los grupos calculan la misma partición
  y cada unidad cae en uno solo. Ejecuta el grupo pedido con salida -v y sale 1 si falla algún test o import.
NO HACE: quitar ni filtrar tests (salvo EXCLUIDOS_DESCUBRIMIENTO, ejecutados por su envoltorio); un fallo de import (_FailedTest) se ejecuta como cualquier otra unidad.
ANTERIOR: archivo/legacy/herramientas/repartir_tests_v1.2.0_20261208.py
ANTERIOR (1.1.0): archivo/legacy/herramientas/repartir_tests_v1.1.0_20261208.py
ANTERIOR (1.0.0): archivo/legacy/herramientas/repartir_tests_v1.0.0_20261107.py

Uso: python motor/herramientas/repartir_tests.py --grupos N --grupo K   (K de 1 a N)
     python motor/herramientas/repartir_tests.py --grupos N --listar      (partición y carga estimada, sin ejecutar)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TIEMPOS = ROOT / "pruebas/tests" / "tiempos_ci.json"
# T-754: ficheros que la suite no descubre directamente; cada uno lo ejecuta su envoltorio (que falla si no puede).
EXCLUIDOS_DESCUBRIMIENTO = {
    "test_preflight_caceres_n08.py": "huella N08 (idéntico a main); lo ejecuta pruebas/tests/test_t754_caceres_montado.py en un árbol plano",
}


def ficheros_descubiertos(tests: Path = ROOT / "pruebas/tests") -> list[str]:
    """Ficheros `test_*.py` que entran en la suite (orden del cargador), sin EXCLUIDOS_DESCUBRIMIENTO."""
    return sorted(p.name for p in tests.glob("test_*.py") if p.name not in EXCLUIDOS_DESCUBRIMIENTO)


def repartir(pesos: dict[str, float], grupos: int) -> list[list[str]]:
    """LPT determinista: cada nombre en un único grupo."""
    if grupos < 1:
        raise ValueError("grupos debe ser ≥ 1")
    carga = [0.0] * grupos
    salida: list[list[str]] = [[] for _ in range(grupos)]
    for nombre in sorted(pesos, key=lambda n: (-pesos[n], n)):
        g = min(range(grupos), key=lambda i: (carga[i], i))
        salida[g].append(nombre)
        carga[g] += pesos[nombre]
    return salida


def _primer_id(suite) -> str | None:
    for t in suite:
        if isinstance(t, unittest.TestSuite):
            r = _primer_id(t)
            if r:
                return r
        else:
            return t.id()
    return None


def unidades() -> dict[str, unittest.TestSuite]:
    """Un TestSuite por fichero descubierto, con nombre único (módulo del primer test)."""
    os.chdir(ROOT)
    for ruta in (str(ROOT), str(ROOT / "pruebas"), str(ROOT / "motor")):  # raíz (`archivo.g10`), pruebas/ (`from tests import`, T-762), motor/
        if ruta not in sys.path:
            sys.path.insert(0, ruta)
    hijos = [h for f in ficheros_descubiertos() for h in unittest.defaultTestLoader.discover(start_dir="pruebas/tests", pattern=f)]
    salida: dict[str, unittest.TestSuite] = {}
    for i, hijo in enumerate(hijos):
        if hijo.countTestCases() == 0:
            continue
        tid = _primer_id(hijo) or f"vacio.{i}"
        nombre = tid.rsplit(".", 2)[0] if tid.count(".") >= 2 else tid
        if nombre in salida or nombre == "unittest.loader":
            nombre = f"{nombre}#{i}" if nombre != "unittest.loader" else f"{tid}#{i}"
        salida[nombre] = hijo
    return salida


def pesos_de(nombres, tiempos: dict[str, float]) -> dict[str, float]:
    conocidos = [v for v in tiempos.values() if v > 0]
    defecto = statistics.median(conocidos) if conocidos else 1.0
    return {n: float(tiempos.get(n.split("#")[0], defecto)) or 0.01 for n in nombres}


def grupos_documentacion(leen, tiempos: dict[str, float], grupos: int = 2, tests: Path = ROOT / "pruebas/tests") -> list[list[str]]:
    """T-766: grupos de módulos del job `documentacion` de P90. `leen` = ficheros que citan LECTORES_DOC (tests y ayudantes); un test que
    cita un ayudante también entra. Sin EXCLUIDOS_DESCUBRIMIENTO (los ejecuta su envoltorio, como en la suite)."""
    leen = [Path(a) for a in leen]
    mods = {p.stem for p in leen if p.name.startswith("test_")}
    ayudantes = sorted(p.stem for p in leen if not p.name.startswith("test_"))
    if ayudantes:
        patron = re.compile(r"\b(" + "|".join(map(re.escape, ayudantes)) + r")\b")
        mods |= {p.stem for p in Path(tests).glob("test_*.py") if patron.search(p.read_text(encoding="utf-8"))}
    mods = sorted(m for m in mods if m + ".py" not in EXCLUIDOS_DESCUBRIMIENTO)
    return repartir(pesos_de(mods, tiempos), grupos)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--grupos", type=int, required=True)
    ap.add_argument("--grupo", type=int, help="1..N")
    ap.add_argument("--listar", action="store_true")
    ap.add_argument("--tiempos", type=Path, default=TIEMPOS)
    a = ap.parse_args(argv)
    tiempos = json.loads(a.tiempos.read_text(encoding="utf-8")).get("modulos", {}) if a.tiempos.is_file() else {}
    todas = unidades()
    pesos = pesos_de(todas, tiempos)
    particion = repartir(pesos, a.grupos)
    if a.listar:
        print(json.dumps([{"grupo": i + 1, "unidades": len(g), "tests": sum(todas[n].countTestCases() for n in g),
                           "segundos_estimados": round(sum(pesos[n] for n in g), 1)} for i, g in enumerate(particion)],
                         ensure_ascii=False, indent=1))
        return 0
    if not a.grupo or not 1 <= a.grupo <= a.grupos:
        ap.error("--grupo debe estar entre 1 y --grupos")
    mio = particion[a.grupo - 1]
    suite = unittest.TestSuite(todas[n] for n in mio)
    total = sum(s.countTestCases() for s in todas.values())
    print(f"Grupo {a.grupo}/{a.grupos}: {len(mio)} de {len(todas)} ficheros, {suite.countTestCases()} de {total} tests, "
          f"~{round(sum(pesos[n] for n in mio))} s estimados.", flush=True)
    resultado = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if resultado.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Averigua qué módulos de tests abren de verdad el catálogo de preparación vivo (T-706).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Trazado de lecturas del catálogo vivo
FECHA: 2026-12-03
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: `test_t696_estado_final_catalogo` repetía 63 módulos (los que mencionan «catalogo_preparacion») y tardaba ~516 s;
  muchos solo citan el nombre y no abren el fichero.
QUÉ HACE: ejecuta cada `pruebas/tests/test_*.py` en un proceso propio con un `sitecustomize` (también heredado por los procesos
  hijo) que instala un gancho de auditoría (`sys.addaudithook`, evento `open`) y anota si se abre
  `motor/configuracion/catalogo_preparacion.yaml` de la raíz viva. Escribe `pruebas/tests/catalogo_vivo_modulos.json` con tres listas:
  `leen` (abren el catálogo vivo), `mencionan_sin_leer` (su texto lo cita pero no lo abren) y `no_leen` (el resto),
  más `sha256` de cada módulo en el momento del trazado: si un módulo cambia, `test_t696` falla hasta volver a trazarlo.
NO HACE: juzgar si el test pasa (solo mira las aperturas) ni lanzar nada fuera de la copia local.

Uso: python motor/herramientas/modulos_catalogo_vivo.py                 (traza todos los módulos y reescribe el JSON)
     python motor/herramientas/modulos_catalogo_vivo.py --nuevos        (traza solo los módulos nuevos o cuyo sha256 ha cambiado)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SALIDA = ROOT / "pruebas/tests" / "catalogo_vivo_modulos.json"
CATALOGO = "motor/configuracion/catalogo_preparacion.yaml"
CLAVE = "catalogo_preparacion"
ENV_REG = "DDD_TRAZA_CATALOGO"

SITECUSTOMIZE = """\
import os, sys
_reg = os.environ.get("DDD_TRAZA_CATALOGO")
_obj = os.environ.get("DDD_TRAZA_OBJETIVO")
if _reg and _obj:
    def _gancho(evento, args):
        if evento != "open":
            return
        ruta = args[0]
        if isinstance(ruta, bytes):
            ruta = os.fsdecode(ruta)
        if not isinstance(ruta, str):
            return
        try:
            if os.path.realpath(ruta) == _obj:
                with open(_reg, "a") as f:  # evento anidado: el gancho ignora su propio open (ruta distinta)
                    f.write("1\\n")
        except Exception:
            pass
    sys.addaudithook(_gancho)
"""


def modulos_de_test() -> list[str]:
    return sorted(p.stem for p in (ROOT / "pruebas/tests").glob("test_*.py"))


def sha256_de(modulo: str) -> str:
    return hashlib.sha256((ROOT / "pruebas/tests" / f"{modulo}.py").read_bytes()).hexdigest()


def menciona(modulo: str) -> bool:
    return CLAVE in (ROOT / "pruebas/tests" / f"{modulo}.py").read_text(encoding="utf-8", errors="ignore")


def lee_catalogo_vivo(modulo: str, ayuda: Path) -> bool:
    reg = ayuda / f"{modulo}.reg"
    env = {**os.environ, ENV_REG: str(reg), "DDD_TRAZA_OBJETIVO": os.path.realpath(ROOT / CATALOGO),
           "PYTHONPATH": os.pathsep.join(filter(None, [str(ayuda), os.environ.get("PYTHONPATH", "")]))}
    subprocess.run([sys.executable, "-m", "unittest", f"tests.{modulo}"], cwd=ROOT, env=env,
                   capture_output=True, text=True, timeout=1500)
    return reg.is_file() and reg.stat().st_size > 0


def clasificar(modulos: list[str], hilos: int = 4) -> dict[str, list[str]]:
    with tempfile.TemporaryDirectory() as t:
        ayuda = Path(t)
        (ayuda / "sitecustomize.py").write_text(SITECUSTOMIZE, encoding="utf-8")
        with ThreadPoolExecutor(max_workers=hilos) as pool:
            lee = list(pool.map(lambda m: lee_catalogo_vivo(m, ayuda), modulos))
    salida: dict[str, list[str]] = {"leen": [], "mencionan_sin_leer": [], "no_leen": []}
    for m, l in zip(modulos, lee):
        salida["leen" if l else "mencionan_sin_leer" if menciona(m) else "no_leen"].append(m)
    return salida


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--nuevos", action="store_true", help="solo los módulos nuevos o con el sha256 cambiado")
    ap.add_argument("--hilos", type=int, default=4)
    a = ap.parse_args(argv)
    previo = json.loads(SALIDA.read_text(encoding="utf-8")) if SALIDA.is_file() else {}
    todos = modulos_de_test()
    listas = ("leen", "mencionan_sin_leer", "no_leen")
    if a.nuevos and previo:
        shas = previo.get("sha256", {})
        retrazar = [m for m in todos if shas.get(m) != sha256_de(m)]
        res = clasificar(retrazar, a.hilos) if retrazar else {k: [] for k in listas}
        res = {k: sorted((set(previo.get(k, [])) - set(retrazar)) & set(todos) | set(res[k])) for k in listas}
    else:
        res = clasificar(todos, a.hilos)
    res["sha256"] = {m: sha256_de(m) for m in todos}
    SALIDA.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print({k: len(v) for k, v in res.items()}, "→", SALIDA)
    return 0


if __name__ == "__main__":
    sys.exit(main())

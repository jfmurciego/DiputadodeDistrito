"""T-706: reparte en N fragmentos los módulos que leen el catálogo vivo y los repite en la copia en estado final.

VERSIÓN: 1.0.2 · FECHA: 2026-12-08
CAMBIOS: 1.0.2 (T-762, D-293 fase 3): la copia ejecuta `tests.<m>` con pruebas/ en PYTHONPATH (el paquete vive en pruebas/tests).
CAMBIOS 1.0.1 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/_t696_fragmentos_v1.0.1_20261208.py
ANTERIOR (1.0.1): archivo/legacy/tests/_t696_fragmentos_v1.0.0_20261207.py
ANTERIOR (1.0.0): — (nuevo; test auxiliar, sin copia en archivo/legacy/)
CAMBIOS 1.0.0: antes un solo módulo (`test_t696_estado_final_catalogo`, ~516 s) repetía los 62 módulos y el reparto LPT de la CI
no podía dividirlo. Ahora hay N ficheros `test_t706_estado_final_<k>.py`, cada uno con su parte (partición LPT determinista
con los pesos de `pruebas/tests/tiempos_ci.json`; sin peso, la mediana), y la CI los reparte entre grupos como cualquier otro módulo.
"""
from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _catalogo_estado_final as ef  # noqa: E402

ROOT = ef.ROOT
ENV_COPIA = "DDD_ESTADO_FINAL"
FRAGMENTOS = 5
PROPIOS = {"test_t696_estado_final_catalogo"} | {f"test_t706_estado_final_{k}" for k in range(1, FRAGMENTOS + 1)}


def leen() -> list[str]:
    c = json.loads((ROOT / "pruebas/tests" / "catalogo_vivo_modulos.json").read_text(encoding="utf-8"))
    return [m for m in c["leen"] if m not in PROPIOS]


def particion(n: int = FRAGMENTOS) -> list[list[str]]:
    pesos = json.loads((ROOT / "pruebas/tests" / "tiempos_ci.json").read_text(encoding="utf-8"))["modulos"]
    mods = leen()
    conocidos = [pesos[m] for m in mods if pesos.get(m, 0) > 0]
    mediana = statistics.median(conocidos) if conocidos else 1.0
    w = {m: float(pesos.get(m) or mediana) for m in mods}
    carga, salida = [0.0] * n, [[] for _ in range(n)]
    for m in sorted(w, key=lambda x: (-w[x], x)):
        g = min(range(n), key=lambda i: (carga[i], i))
        salida[g].append(m)
        carga[g] += w[m]
    return salida


class Fragmento:
    """Mezcla: la clase concreta define `K` (1..FRAGMENTOS) y hereda también de unittest.TestCase."""
    K = 0

    @classmethod
    def setUpClass(cls):
        if os.environ.get(ENV_COPIA):
            raise unittest.SkipTest("ya estamos dentro de la copia en estado final")
        cls._tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._tmp.cleanup)
        cls.copia = ef.construir(Path(cls._tmp.name) / "raiz")

    def test_los_modulos_del_fragmento_pasan(self):
        mods = particion()[self.K - 1]
        env = {**os.environ, ENV_COPIA: "1", "PYTHONPATH": os.pathsep.join((str(self.copia / "motor"), str(self.copia / "pruebas")))}  # T-754: el código de la copia, no el del repositorio vivo

        def correr(m: str):
            r = subprocess.run([sys.executable, "-m", "unittest", f"tests.{m}"], cwd=self.copia, env=env,
                               capture_output=True, text=True, timeout=1500)
            return m, r.returncode, (r.stdout + r.stderr)[-1500:]

        with ThreadPoolExecutor(max_workers=4) as pool:
            for m, rc, cola in pool.map(correr, mods):
                with self.subTest(modulo=m):
                    self.assertEqual(rc, 0, f"{m} falla con las 52 en estado final (¿fija el estado vivo de una provincia?):\n{cola}")

"""T-696: los módulos que leen el catálogo pasan también con las 52 circunscripciones en estado final.

VERSIÓN: 1.0.0 · FECHA: 2026-12-02
ANTERIOR: — (nuevo; test, sin copia en legacy/)
CAMBIOS 1.0.0: cada módulo de tests que lee `catalogo_preparacion` se ejecuta en una copia de la raíz donde nac01..nac52
están preparadas (paquete nuevo) y cerradas (mapa M06 nuevo), con receipts, contratos, manifiestos y procedencia coherentes
(`tests/_catalogo_estado_final.py`). Un test que fije el estado vivo de una provincia concreta cae aquí, en su propia PR.
Regla: con el catálogo vivo, un test solo comprueba invariantes (p. ej. «sin bloqueos de linaje»), nunca el estado de una provincia.
"""
from __future__ import annotations

import os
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
PROPIO = Path(__file__).name


def modulos_que_leen_el_catalogo() -> list[str]:
    return sorted(p.stem for p in (ROOT / "tests").glob("test_*.py")
                  if p.name != PROPIO and "catalogo_preparacion" in p.read_text(encoding="utf-8", errors="ignore"))


@unittest.skipIf(os.environ.get(ENV_COPIA), "ya estamos dentro de la copia en estado final")
class EstadoFinal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._tmp.cleanup)
        cls.copia = ef.construir(Path(cls._tmp.name) / "raiz")

    def test_52_planifican_sin_bloqueo(self):
        sys.path.insert(0, str(self.copia))
        from herramientas.resolver_ejecucion_completa import build_plan
        cat = self.copia / "configuracion/catalogo_preparacion.yaml"
        for i in range(1, 53):
            with self.subTest(territorio=f"nac{i:02d}"):
                build_plan(territory=f"nac{i:02d}", edition="2025", execution_mode="reuse", catalog=cat, root_dir=self.copia)

    def test_los_modulos_que_leen_el_catalogo_pasan(self):
        mods = modulos_que_leen_el_catalogo()
        self.assertGreater(len(mods), 30)
        env = {**os.environ, ENV_COPIA: "1"}

        def correr(m: str):
            r = subprocess.run([sys.executable, "-m", "unittest", f"tests.{m}"], cwd=self.copia, env=env,
                               capture_output=True, text=True, timeout=1500)
            return m, r.returncode, (r.stdout + r.stderr)[-1500:]

        with ThreadPoolExecutor(max_workers=4) as pool:
            for m, rc, cola in pool.map(correr, mods):
                with self.subTest(modulo=m):
                    self.assertEqual(rc, 0, f"{m} falla con las 52 en estado final (¿fija el estado vivo de una provincia?):\n{cola}")


if __name__ == "__main__":
    unittest.main()

"""T-696: los módulos que leen el catálogo pasan también con las 52 circunscripciones en estado final.

VERSIÓN: 1.1.1 · FECHA: 2026-12-03
ANTERIOR: archivo/legacy/tests/test_t696_estado_final_catalogo_v1.1.0_20261203.py
CAMBIOS 1.1.1 (T-706c): el fallo de la clasificación nombra cada módulo desfasado y el comando exacto que lo arregla.
CAMBIOS 1.1.0 (T-706): la repetición pasa a 5 ficheros `test_t706_estado_final_<k>.py` (reparto por la CI); la lista de módulos a repetir ya no sale de buscar el texto «catalogo_preparacion» (63 módulos, ~516 s):
es `leen` de `pruebas/tests/catalogo_vivo_modulos.json`, obtenida con `motor/herramientas/modulos_catalogo_vivo.py` a partir de las aperturas
reales del fichero. Un test nuevo falla si un módulo no está clasificado, cambió desde el trazado (sha256) o si cita el catálogo y no figura en `leen` ni en
`mencionan_sin_leer`.
CAMBIOS 1.0.0: cada módulo de tests que lee `catalogo_preparacion` se ejecuta en una copia de la raíz donde nac01..nac52
están preparadas (paquete nuevo) y cerradas (mapa M06 nuevo), con receipts, contratos, manifiestos y procedencia coherentes
(`pruebas/tests/_catalogo_estado_final.py`). Un test que fije el estado vivo de una provincia concreta cae aquí, en su propia PR.
Regla: con el catálogo vivo, un test solo comprueba invariantes (p. ej. «sin bloqueos de linaje»), nunca el estado de una provincia.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _catalogo_estado_final as ef  # noqa: E402

ROOT = ef.ROOT
ENV_COPIA = "DDD_ESTADO_FINAL"
PROPIO = Path(__file__).name


CLASIFICACION = ROOT / "pruebas/tests" / "catalogo_vivo_modulos.json"


def clasificacion() -> dict[str, list[str]]:
    return json.loads(CLASIFICACION.read_text(encoding="utf-8"))


def modulos_que_leen_el_catalogo() -> list[str]:
    return [m for m in clasificacion()["leen"] if m != PROPIO[:-3]]


def sin_clasificar() -> list[str]:
    """Módulos de test que el trazado no conoce, o que citan el catálogo sin figurar en `leen` ni `mencionan_sin_leer`."""
    c = clasificacion()
    conocidos = {m for k in ("leen", "mencionan_sin_leer", "no_leen") for m in c[k]}
    citan_ok = set(c["leen"]) | set(c["mencionan_sin_leer"])
    shas = c.get("sha256", {})
    mal = []
    for p in sorted((ROOT / "pruebas/tests").glob("test_*.py")):
        if p.stem not in conocidos:
            mal.append(f"{p.stem}: sin clasificar")
        elif shas.get(p.stem) != hashlib.sha256(p.read_bytes()).hexdigest():
            mal.append(f"{p.stem}: cambió desde el último trazado")
        elif p.stem not in citan_ok and "catalogo_preparacion" in p.read_text(encoding="utf-8", errors="ignore"):
            mal.append(f"{p.stem}: cita el catálogo y está en no_leen")
    return mal


class Clasificacion(unittest.TestCase):
    def test_todo_modulo_esta_clasificado(self):
        mal = sin_clasificar()
        self.assertEqual(mal, [], "Módulos desfasados en pruebas/tests/catalogo_vivo_modulos.json:\n  " + "\n  ".join(mal)
                         + "\nArreglo: `python motor/herramientas/modulos_catalogo_vivo.py --nuevos` (retraza solo esos módulos) y sube el JSON.")

    def test_los_clasificados_existen(self):
        c = clasificacion()
        for m in c["leen"] + c["mencionan_sin_leer"] + c["no_leen"]:
            self.assertTrue((ROOT / "pruebas/tests" / f"{m}.py").is_file(), f"{m} ya no existe: regenera el JSON")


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
        cat = self.copia / "motor/configuracion/catalogo_preparacion.yaml"
        for i in range(1, 53):
            with self.subTest(territorio=f"nac{i:02d}"):
                build_plan(territory=f"nac{i:02d}", edition="2025", execution_mode="reuse", catalog=cat, root_dir=self.copia)

    def test_los_fragmentos_cubren_los_modulos_que_leen(self):
        """La repetición de los módulos vive en `test_t706_estado_final_<k>.py`; aquí se garantiza que no falta ninguno."""
        import _t696_fragmentos as fr
        cubiertos = sorted(m for g in fr.particion() for m in g)
        self.assertEqual(cubiertos, sorted(fr.leen()))
        self.assertGreater(len(cubiertos), 3)
        for k in range(1, fr.FRAGMENTOS + 1):
            self.assertTrue((ROOT / "pruebas/tests" / f"test_t706_estado_final_{k}.py").is_file())


if __name__ == "__main__":
    unittest.main()

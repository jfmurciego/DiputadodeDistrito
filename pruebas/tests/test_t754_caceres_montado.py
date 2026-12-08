"""T-754 (D-295, opción A del Planificador, 07-12): `pruebas/tests/test_preflight_caceres_n08.py` entra en la huella N08 y queda byte a
byte como en main; lee `herramientas/` y `docs/ESTUDIOS/N08_*` en la raíz, que ahora viven en motor/. La suite no lo descubre
directamente (`motor/herramientas/repartir_tests.EXCLUIDOS_DESCUBRIMIENTO`): este envoltorio lo ejecuta, sin tocarlo, dentro de
un árbol PLANO como el de aee8215e (la unión de la raíz del repositorio y de motor/, como monta el verificador N08) y exige
«OK». Si no puede montar el árbol, FALLA (nunca se salta).

VERSIÓN: 1.0.2
FECHA: 2026-12-08
ANTERIOR: archivo/legacy/tests/test_t754_caceres_montado_v1.0.1_20261208.py
ANTERIOR (1.0.1): archivo/legacy/tests/test_t754_caceres_montado_v1.0.0_20261208.py
CAMBIOS: 1.0.2 (T-762 4/4): las copias archivadas viven en archivo/legacy/: el árbol plano las monta en «legacy», como en main.
  1.0.1 (T-762, D-293 fase 3): los tests viven en pruebas/tests; el árbol plano une además pruebas/, de modo que el
  test envuelto vuelve a quedar en `tests/` (mudanza:vieja) (su ROOT = parents[1] = la raíz del árbol plano), sin cambiar un byte.
  1.0.0: fichero nuevo.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENVUELTO = "test_preflight_caceres_n08.py"


def _unir(fuentes: list[Path], destino: Path) -> None:
    """Refleja en `destino` la unión de `fuentes` con enlaces simbólicos; las carpetas homónimas se funden."""
    destino.mkdir(parents=True, exist_ok=True)
    nombres: dict[str, list[Path]] = {}
    for fuente in fuentes:
        for e in fuente.iterdir():
            if e.name in (".git", "motor", "pruebas", "__pycache__"):
                continue
            nombres.setdefault(e.name, []).append(e)
    for nombre, entradas in nombres.items():
        if len(entradas) > 1 and all(e.is_dir() and not e.is_symlink() for e in entradas):
            _unir(entradas, destino / nombre)
        else:
            (destino / nombre).symlink_to(entradas[0], target_is_directory=entradas[0].is_dir())


def montar(destino: Path) -> Path:
    """(mudanza:vieja) Árbol plano: raíz del repositorio + motor/ + pruebas/; tests/ es una carpeta real con el test copiado (su ROOT es `destino`)."""
    if not (ROOT / "motor" / "herramientas").is_dir():
        raise AssertionError("T754_CACERES_SIN_MOTOR: no hay motor/herramientas que montar")
    _unir([ROOT, ROOT / "motor", ROOT / "pruebas"], destino)
    (destino / "legacy").symlink_to(ROOT / "archivo" / "legacy", target_is_directory=True)  # mudanza:vieja (T-762 4/4)
    (destino / "tests").unlink()  # mudanza:vieja
    (destino / "tests").mkdir()  # mudanza:vieja
    for e in (ROOT / "pruebas" / "tests").iterdir():
        if e.name in (ENVUELTO, "__init__.py"):
            shutil.copy2(e, destino / "tests" / e.name)  # mudanza:vieja
        elif e.name != "__pycache__":
            (destino / "tests" / e.name).symlink_to(e, target_is_directory=e.is_dir())  # mudanza:vieja
    return destino


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class CaceresMontado(unittest.TestCase):
    def test_preflight_caceres_n08_en_arbol_plano(self):
        with tempfile.TemporaryDirectory(prefix="ddd-t754-caceres-") as td:
            d = montar(Path(td) / "raiz")
            self.assertEqual(_sha(d / "tests" / ENVUELTO), _sha(ROOT / "pruebas/tests" / ENVUELTO))  # mudanza:vieja
            self.assertTrue((d / "herramientas" / "preflight_caceres_n08.py").is_file())
            self.assertTrue((d / "docs" / "ESTUDIOS" / "N08_CACERES_20261012").is_dir())
            env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
            p = subprocess.run([sys.executable, "-m", "unittest", "tests." + ENVUELTO[:-3]], cwd=d, env=env,
                               capture_output=True, text=True, timeout=600)
            ran = re.search(r"^Ran (\d+) tests?", p.stderr, re.M)
            self.assertEqual(p.returncode, 0, p.stderr[-4000:])
            self.assertTrue(ran and int(ran.group(1)) > 0, p.stderr[-2000:])
            self.assertRegex(p.stderr.strip().splitlines()[-1], r"^OK\b")

    def test_la_suite_no_lo_descubre_directamente(self):
        sys.path.insert(0, str(ROOT / "motor" / "herramientas"))
        import repartir_tests  # noqa: PLC0415
        self.assertIn(ENVUELTO, repartir_tests.EXCLUIDOS_DESCUBRIMIENTO)
        self.assertNotIn(ENVUELTO, repartir_tests.ficheros_descubiertos())
        self.assertIn("test_t754_caceres_montado.py", repartir_tests.ficheros_descubiertos())


if __name__ == "__main__":
    unittest.main()

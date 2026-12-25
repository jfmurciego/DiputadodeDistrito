"""T-527 (E-1 de T-509), mitad de ESTADO VIVO: el espejo lista las mismas entradas que el registro VIVO de productos del visor.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
MOTIVO: auditoría M-A7-03 (H-A7-01). `RegistroReal` salió de `test_t527_espejo_registro`: lee `motor/orchestracion/publicaciones_visor.json` (497 productos que reescriben
  las P00 y P40; ~50 s) y ponía `main` en rojo cuando un robot lo tocaba sin pasar la suite (2 de 20 rojos en 14 días). Las pruebas de código
  (`Espejo` y `RegistroCongelado`) siguen bloqueando en `test_t527_espejo_registro`.
CÓMO SE EJECUTA: solo con DDD_ESTADO_VIVO=1, hoy a mano: `DDD_ESTADO_VIVO=1 python -m unittest tests.test_t527_espejo_registro_vivo`. Ningún job de CI lo
  exporta todavía: el cableado en el job `estado_vivo` y la nocturna de `p90-automatico.yml` (ruta protegida) está propuesto en `PROPUESTA_p90_estado_vivo.diff`.
  Sin la variable se salta con motivo (declarado en skips_declarados.json); NO está desactivado.
"""
import collections
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import espejo_registro_productos as esp  # noqa: E402


def _git(repo, *a, **k):
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, check=True, **k)


def _productos_del_registro():
    """Los productos tal como están en el fichero del registro (lectura directa, sin pasar por el espejo)."""
    return json.loads((ROOT / "motor/orchestracion" / "publicaciones_visor.json").read_text(encoding="utf-8"))["products"]


class RegistroReal(unittest.TestCase):
    """Invariante sin cifra fija (T-746d): el espejo tiene las mismas entradas que el registro del que deriva, contadas desde el propio fichero."""

    def test_espejo_lista_las_mismas_entradas_que_el_registro(self):
        productos = _productos_del_registro()
        objetos = esp.leer_objetos()
        self.assertGreater(len(productos), 0)
        self.assertEqual(len(objetos), len(productos))
        self.assertEqual(sorted((o["id"], o["blob_sha"]) for o in objetos), sorted((p["id"], p["blob_sha"]) for p in productos))
        self.assertEqual(collections.Counter(o["kind"] for o in objetos), collections.Counter(p["kind"] for p in productos))
        # suelo por tipo, sin cifra: ningún tipo esperado puede faltar a la vez en el registro y en el espejo
        for tipo in ("canonical_m06", "canonical_m08", "static"):
            self.assertGreaterEqual(sum(1 for p in productos if p["kind"] == tipo), 1, tipo)
            self.assertGreaterEqual(sum(1 for o in objetos if o["kind"] == tipo), 1, tipo)

    def test_arbol_del_registro_real_tiene_una_entrada_por_producto(self):
        """El árbol (git mktree --missing, sin los blobs) del registro real: `comprobar_arbol` solo se queja de que los blobs no están en este repo."""
        objetos = esp.leer_objetos()
        with tempfile.TemporaryDirectory() as d:
            _git(d, "init", "-q")
            lineas = "".join(f"100644 blob {o['blob_sha']}\t{o['id']}\n" for o in sorted(objetos, key=lambda o: o["id"]))
            arbol = _git(d, "mktree", "--missing", input=lineas.encode()).stdout.decode().strip()
            commit = _git(d, "commit-tree", arbol, "-m", "t", env={**os.environ, **esp._ENTORNO_COMMIT}).stdout.decode().strip()
            errores = esp.comprobar_arbol(Path(d), commit, objetos)
            self.assertEqual(len(errores), len(objetos))  # uno por blob ausente del repositorio vacío, ninguno por id, blob_sha o recuento
            self.assertTrue(all("cat-file" in e for e in errores), errores[:2])

    def test_ensayo_sin_objetos_falla_y_los_nombra(self):
        productos = _productos_del_registro()
        with tempfile.TemporaryDirectory() as d:
            _git(d, "init", "-q")
            self.assertEqual(esp.main(["--repo", d]), 1)
            faltan = esp.faltan(Path(d), esp.leer_objetos())
            self.assertEqual(sorted(o["id"] for o in faltan), sorted(p["id"] for p in productos))


@unittest.skipUnless(os.environ.get("DDD_ESTADO_VIVO") == "1", "estado vivo: solo con DDD_ESTADO_VIVO=1 (el cableado en el workflow está propuesto y aún no aplicado)")
class RegistroReal(unittest.TestCase):
    """Invariante sin cifra fija (T-746d): el espejo tiene las mismas entradas que el registro del que deriva, contadas desde el propio fichero."""

    def test_espejo_lista_las_mismas_entradas_que_el_registro(self):
        productos = _productos_del_registro()
        objetos = esp.leer_objetos()
        self.assertGreater(len(productos), 0)
        self.assertEqual(len(objetos), len(productos))
        self.assertEqual(sorted((o["id"], o["blob_sha"]) for o in objetos), sorted((p["id"], p["blob_sha"]) for p in productos))
        self.assertEqual(collections.Counter(o["kind"] for o in objetos), collections.Counter(p["kind"] for p in productos))
        # suelo por tipo, sin cifra: ningún tipo esperado puede faltar a la vez en el registro y en el espejo
        for tipo in ("canonical_m06", "canonical_m08", "static"):
            self.assertGreaterEqual(sum(1 for p in productos if p["kind"] == tipo), 1, tipo)
            self.assertGreaterEqual(sum(1 for o in objetos if o["kind"] == tipo), 1, tipo)

    def test_arbol_del_registro_real_tiene_una_entrada_por_producto(self):
        """El árbol (git mktree --missing, sin los blobs) del registro real: `comprobar_arbol` solo se queja de que los blobs no están en este repo."""
        objetos = esp.leer_objetos()
        with tempfile.TemporaryDirectory() as d:
            _git(d, "init", "-q")
            lineas = "".join(f"100644 blob {o['blob_sha']}\t{o['id']}\n" for o in sorted(objetos, key=lambda o: o["id"]))
            arbol = _git(d, "mktree", "--missing", input=lineas.encode()).stdout.decode().strip()
            commit = _git(d, "commit-tree", arbol, "-m", "t", env={**os.environ, **esp._ENTORNO_COMMIT}).stdout.decode().strip()
            errores = esp.comprobar_arbol(Path(d), commit, objetos)
            self.assertEqual(len(errores), len(objetos))  # uno por blob ausente del repositorio vacío, ninguno por id, blob_sha o recuento
            self.assertTrue(all("cat-file" in e for e in errores), errores[:2])

    def test_ensayo_sin_objetos_falla_y_los_nombra(self):
        productos = _productos_del_registro()
        with tempfile.TemporaryDirectory() as d:
            _git(d, "init", "-q")
            self.assertEqual(esp.main(["--repo", d]), 1)
            faltan = esp.faltan(Path(d), esp.leer_objetos())
            self.assertEqual(sorted(o["id"] for o in faltan), sorted(p["id"] for p in productos))


if __name__ == "__main__":
    unittest.main()

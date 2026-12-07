"""T-651 (D-259): el generador genérico (reagregacion_autonomicas --mapa-vigente, solo Observatorio) no toca las comunidades con procedencia «oficial».

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import reagregacion_autonomicas as ra  # noqa: E402


def manifest(raiz: Path, aut: str, ele: str, procedencia: str) -> Path:
    f = raiz / aut / ele / "MANIFEST.json"
    f.parent.mkdir(parents=True)
    f.write_text(json.dumps({"procedencia": procedencia}), encoding="utf-8")
    return f


class Guarda(unittest.TestCase):
    def test_solo_las_oficiales(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            manifest(raiz, "aut09", "202405", "oficial")
            manifest(raiz, "aut12", "202402", "oficial")
            manifest(raiz, "aut13", "202305", "secundaria")
            self.assertEqual(ra.comunidades_oficiales(["aut09", "aut12", "aut13", "aut99"], raiz), ["aut09", "aut12"])

    def test_el_generador_omite_la_oficial_y_no_escribe(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            f = manifest(raiz, "aut09", "202405", "oficial")
            antes = f.read_bytes()
            salida = io.StringIO()
            with contextlib.redirect_stdout(salida):
                rc = ra.main(["--comunidad", "aut09", "--trabajo", str(raiz / "trabajo"), "--salida", str(raiz), "--mapa-vigente"])
            self.assertEqual(rc, 0)
            self.assertIn("OMITIDA aut09", salida.getvalue())
            self.assertEqual(f.read_bytes(), antes)  # sigue «oficial», sin descargas ni reescritura
            self.assertFalse((raiz / "trabajo").exists())

    def test_procesar_omite_la_oficial_aunque_se_llame_directamente(self):
        """La guarda está en la función que escribe: sin pasar por main, con una salida que pueda apuntar a la ruta vigente."""
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            f = manifest(raiz, "aut12", "202402", "oficial")
            antes = f.read_bytes()
            salida = io.StringIO()
            with contextlib.redirect_stdout(salida):
                r = ra.procesar("aut12", [], SimpleNamespace(salida=raiz), None, None, None, None, None, set())
            self.assertEqual(r, ({}, {}, []))
            self.assertIn("OMITIDA aut12", salida.getvalue())
            self.assertEqual(sorted(p.name for p in raiz.rglob("*") if p.is_file()), ["MANIFEST.json"])  # nada escrito
            self.assertEqual(f.read_bytes(), antes)

    def test_procesar_no_omite_una_secundaria(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            manifest(raiz, "aut13", "202305", "secundaria")
            # sin la guarda sigue por el camino normal; con `filas` vacío y composición real inexistente falla al leerla, no se omite
            with self.assertRaises(FileNotFoundError):
                ra.procesar("aut13", [], SimpleNamespace(salida=raiz), None, {}, {}, {}, {}, set(), mapa=(raiz / "no_existe.csv", "1"))

    def test_los_manifest_reales_de_las_oficiales_estan_protegidos(self):
        reales = ra.comunidades_oficiales(["aut09", "aut12", "aut13"], ROOT / ra.SALIDA_VIGENTE)
        self.assertIn("aut09", reales)
        self.assertIn("aut12", reales)
        self.assertNotIn("aut13", reales)  # 13 comunidades siguen en secundaria


if __name__ == "__main__":
    unittest.main()

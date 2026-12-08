"""T-762 (2/4, D-293): el visor v2 vive en web/visor/v2 y se publica en /v2/ del sitio, como antes.

VERSIÓN: 1.0.0
FECHA: 2026-12-08
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
  Comprueba también que `construir_vista_previa.py` funciona desde web/visor/v2 y que el servidor local de
  `ver_visor_v2_local.py` sirve textos.md como lo publica P40.
MOTIVO: la P40 simulada no ejecuta el job `preparar` (con simular=true solo resuelve): el `cp -R … /v2/` se comprueba aquí, en
  estático, para P40 y para el job `web` de P90 (que sí lo ejecuta en cada PR que toca la web).
"""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ("p40-publicacion.yml", "p90-automatico.yml")
CP_V2 = re.compile(r"cp -R (\S+)/\. (\S+)")


class VisorV2EnWeb(unittest.TestCase):
    def test_cada_copia_del_v2_parte_de_web_visor_v2_y_llega_a_v2(self):
        vistas = 0
        for nombre in WORKFLOWS:
            texto = (ROOT / ".github" / "workflows" / nombre).read_text(encoding="utf-8")
            copias = [(o, d) for o, d in CP_V2.findall(texto) if d.rstrip("/").endswith("/v2")]
            self.assertTrue(copias, f"{nombre}: sin `cp -R …/. …/v2/`")
            for origen, destino in copias:
                vistas += 1
                self.assertEqual(origen, "web/visor/v2", f"{nombre}: copia el v2 desde {origen}")
                self.assertTrue((ROOT / origen / "index.html").is_file(), f"{nombre}: falta {origen}/index.html")
                self.assertTrue(destino.endswith("/v2/"), f"{nombre}: el destino {destino} ya no es /v2/")
        self.assertGreaterEqual(vistas, 2)

    def test_la_raiz_ya_no_tiene_visor(self):
        self.assertFalse((ROOT / "visor" / "v2" / "index.html").exists())  # mudanza:vieja
        for nombre in WORKFLOWS:
            texto = (ROOT / ".github" / "workflows" / nombre).read_text(encoding="utf-8")
            self.assertNotRegex(texto, r"(?<![\w/])visor/v2/")  # mudanza:vieja

    def test_construir_vista_previa_funciona_desde_web_visor_v2(self):
        """El script se ejecuta en una copia con la disposición del repositorio (web/visor/v2 y web/textos.md)."""
        with tempfile.TemporaryDirectory() as td:
            raiz = Path(td) / "repo"
            shutil.copytree(ROOT / "web" / "visor" / "v2", raiz / "web" / "visor" / "v2",
                            ignore=shutil.ignore_patterns("secciones", "rotacion.json", "territorial.json", "galeria"))
            shutil.copy2(ROOT / "web" / "textos.md", raiz / "web" / "textos.md")
            salida = Path(td) / "vista.html"
            r = subprocess.run([sys.executable, str(raiz / "web" / "visor" / "v2" / "construir_vista_previa.py"), str(salida)],
                               capture_output=True, text=True, cwd=td, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr)
            html = salida.read_text(encoding="utf-8")
            self.assertIn('id="d-textos"', html)
            self.assertIn('id="d-prov"', html)
            self.assertNotIn('data-textos="../../web/textos.md"', html)

    def test_el_servidor_local_sirve_textos_md_desde_web_visor_v2(self):
        sys.path.insert(0, str(ROOT / "motor" / "herramientas"))
        import ver_visor_v2_local as v  # noqa: PLC0415
        html = (ROOT / "web" / "visor" / "v2" / "index.html").read_text(encoding="utf-8")
        self.assertIn('data-textos="../../web/textos.md"', html)  # lo publicado no cambia; P40/P90 lo reescriben con sed
        self.assertEqual(v.ruta_local("/web/web/textos.md"), "/web/textos.md")
        self.assertEqual(v.ruta_local("/web/web/textos.md?v=1"), "/web/textos.md?v=1")
        self.assertEqual(v.ruta_local("/web/visor/v2/v2.js"), "/web/visor/v2/v2.js")
        self.assertTrue((ROOT / v.ruta_local("/web/web/textos.md").lstrip("/")).is_file())


if __name__ == "__main__":
    unittest.main()

"""T-762 (2/4, D-293): el visor v2 vive en web/visor/v2 y se publica en /v2/ del sitio, como antes.

VERSIÓN: 1.0.0
FECHA: 2026-12-08
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: la P40 simulada no ejecuta el job `preparar` (con simular=true solo resuelve): el `cp -R … /v2/` se comprueba aquí, en
  estático, para P40 y para el job `web` de P90 (que sí lo ejecuta en cada PR que toca la web).
"""
import re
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


if __name__ == "__main__":
    unittest.main()

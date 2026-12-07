"""Versión 1.0.0 — T-751 (D-293): el README público no lleva estado operativo.
Fecha: 2026-12-06. Estado: candidato. Anterior: ninguna (fichero nuevo).
Valor esperado literal: sin marcadores, el README queda byte a byte igual; con marcadores, solo se reescribe el bloque.
"""
import re
import sys
import tempfile
import unittest
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "motor/herramientas"))
sys.path.insert(0, str(R))

from herramientas.generar_estado_operativo import END, START, update_readme  # noqa: E402
from herramientas.persistir_estado_operativo_compartido import SHARED_PATHS  # noqa: E402

ESTADO = {"generated_at": "2026-12-06T00:00:00+00:00", "edition": "2025",
          "kpis": {k: v for n in ("complete", "territorial_validated", "ready", "pending", "blocked")
                   for k, v in ((n, 0), (n + "_names", []))},
          "territories": []}


class ReadmeSinEstado(unittest.TestCase):
    def test_sin_marcadores_no_toca_el_readme(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "README.md"
            texto = "# Diputado de Distrito\n\nSolo texto público.\n"
            p.write_text(texto, encoding="utf-8")
            update_readme(p, ESTADO)  # antes lanzaba ValueError
            self.assertEqual(p.read_text(encoding="utf-8"), texto)

    def test_con_marcadores_sigue_reescribiendo_solo_el_bloque(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "README.md"
            p.write_text("cabecera\n" + START + "\nviejo\n" + END + "\ncola\n", encoding="utf-8")
            update_readme(p, ESTADO)
            t = p.read_text(encoding="utf-8")
            self.assertTrue(t.startswith("cabecera\n" + START) and t.endswith(END + "\ncola\n"))
            self.assertNotIn("viejo", t)

    def test_el_readme_real_no_lleva_estado_ni_territorios_en_verde(self):
        t = (R / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("DDD:ESTADO", t)
        self.assertIsNone(re.search("[🟢🟡🔵🔴]", t))
        self.assertNotIn("Cadena completa validada", t)

    def test_readme_ya_no_es_ruta_compartida(self):
        self.assertNotIn("README.md", SHARED_PATHS)


if __name__ == "__main__":
    unittest.main()

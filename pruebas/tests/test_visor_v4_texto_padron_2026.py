"""Texto del padrón 2026 en el visor nacional y en la V4 (D-236), palabra por palabra, y ninguno con el antiguo.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-11-30 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo; T-594 lo separa de pruebas/tests/test_t206_texto_padron_2026.py para que corra en el job web,
  porque lee web/visor/v4)
"""
import unittest

from tests.test_t206_texto_padron_2026 import ANTIGUO, LITERAL, RAIZ


class TextoPadron2026VisorV4(unittest.TestCase):
    def test_visor_nacional_y_v4_llevan_el_literal_y_ninguno_el_antiguo(self):
        nacional = (RAIZ / "web/visor/nacional/nacional.js").read_text(encoding="utf-8")
        v4 = (RAIZ / "web/visor/v4/mapa/index.html").read_text(encoding="utf-8")
        self.assertEqual(nacional.count(LITERAL), 1)
        self.assertIn('id="padron-note" class="election-note" hidden>' + LITERAL + "</p>", v4)
        for rel in ("web/visor/nacional/nacional.js", "web/visor/v2/v2.js", "web/visor/v3/index.html", "web/visor/v4/mapa/index.html"):
            self.assertNotIn(ANTIGUO, (RAIZ / rel).read_text(encoding="utf-8"), rel)


if __name__ == "__main__":
    unittest.main()

"""T-531: la P40 empaqueta y valida el paquete de datos abiertos justo después de materializarlo."""
import re
import unittest
from pathlib import Path

P40 = Path(__file__).resolve().parents[2] / ".github/workflows/p40-publicacion.yml"


class P40Empaqueta(unittest.TestCase):
    def test_orden_materializar_empaquetar_validar(self):
        t = P40.read_text(encoding="utf-8")
        pos = [t.find(x) for x in ("generar_datos_abiertos.py --registro /tmp/publicaciones_visor.candidate.json --materializar",
                                   "paquete_datos_abiertos.py empaquetar /tmp/site-candidate/datos",
                                   "paquete_datos_abiertos.py validar /tmp/site-candidate/datos")]
        self.assertTrue(all(p >= 0 for p in pos), pos)
        self.assertEqual(pos, sorted(pos))


if __name__ == "__main__":
    unittest.main()

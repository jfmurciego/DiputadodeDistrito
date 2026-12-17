"""El receipt del producto territorial se resuelve bajo motor/ (T-754), igual que el catálogo."""
import json
import tempfile
import unittest
from pathlib import Path

from herramientas.promover_catalogo_tras_preparacion import _capture_territorial_product_guard


class ReceiptBajoMotor(unittest.TestCase):
    def test_receipt_bajo_motor(self):
        rel = "territorios/aut01/evidencia/catalogo/territorial_product_2025.json"
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "motor" / rel
            p.parent.mkdir(parents=True)
            p.write_text("{}", encoding="utf-8")
            st = {"territorial_product_available": True, "evidence": {"territorial_product": rel},
                  "last_valid_checkpoint": {}}
            g = _capture_territorial_product_guard(Path(d), st)
            self.assertEqual(g["receipt_path"], rel)

    def test_receipt_en_arbol_plano(self):
        rel = "territorios/aut01/evidencia/catalogo/territorial_product_2025.json"
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / rel
            p.parent.mkdir(parents=True)
            p.write_text("{}", encoding="utf-8")
            st = {"territorial_product_available": True, "evidence": {"territorial_product": rel},
                  "last_valid_checkpoint": {}}
            self.assertEqual(_capture_territorial_product_guard(Path(d), st)["receipt_path"], rel)


if __name__ == "__main__":
    unittest.main()

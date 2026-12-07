"""Versión 1.0.0 — T-557 (D-218, decisión del propietario): LICENSE es el texto oficial de PolyForm Strict 1.0.0.
Fecha: 2026-11-28. Estado: candidato. Anterior: ninguna (fichero nuevo).
Valor esperado literal (no recalculado): sha256 y tamaño del fichero PolyForm-Strict-1.0.0.md de la etiqueta 1.0.0 de
github.com/polyformproject/polyform-licenses, descargado de raw.githubusercontent.com (blob git 90abd0e6c64a135f42451762337a397bf27f4862).
"""
import hashlib
import re
import unittest
from pathlib import Path

R = Path(__file__).resolve().parents[1]
SHA_OFICIAL = "9eb48619fbc193ab7bb327b090cfcc703000265b83e670f81f231d0b1c43c56e"
BYTES_OFICIAL = 3593
MENCION = "PolyForm Strict 1.0.0"


class LicenciaPolyform(unittest.TestCase):
    def test_license_coincide_byte_a_byte_con_el_oficial(self):
        b = (R / "LICENSE").read_bytes()
        self.assertEqual(len(b), BYTES_OFICIAL)
        self.assertEqual(hashlib.sha256(b).hexdigest(), SHA_OFICIAL)
        self.assertTrue(b.startswith(b"# PolyForm Strict License 1.0.0\n"))

    def test_mencionan_la_licencia(self):
        for rel in ("README.md", ".github/CONTRIBUTING.md", "documentacion/AVISOS_LICENCIA.md", "motor/paquetes/deslinde/README.md",
                    "documentacion/documentacion_publica/docs/metodo.md"):
            self.assertIn(MENCION, (R / rel).read_text(encoding="utf-8"), rel)
        cff = (R / "CITATION.cff").read_text(encoding="utf-8")
        self.assertRegex(cff, r"(?m)^license: PolyForm-Strict-1\.0\.0$")
        py = (R / "motor/paquetes/deslinde/pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('license = {text = "PolyForm-Strict-1.0.0"}', py)

    def test_fechas_de_cada_licencia_en_avisos(self):
        a = re.sub(r"\s+", " ", (R / "documentacion/AVISOS_LICENCIA.md").read_text(encoding="utf-8"))
        for frag in ("Hasta el 14 de noviembre de 2026", "Del 14 al 28 de noviembre de 2026", "Desde el 28 de noviembre de 2026"):
            self.assertIn(frag, a)
        self.assertNotIn("a partir del 14 de noviembre de 2026", a)
        self.assertIn("desde el 28-11-2026", (R / "README.md").read_text(encoding="utf-8"))

    def test_ningun_fichero_declara_otra_licencia_para_el_codigo(self):
        prohibidos = re.compile(r"licencia propietaria|sin licencia de uso|\*\*Código\*\*: Apache|license:\s*Apache|"
                                r"Recomendaci[óo]n:\s*\*\*Apache")
        for rel in ("README.md", ".github/CONTRIBUTING.md", "CITATION.cff", "documentacion/AVISOS_LICENCIA.md", "motor/paquetes/deslinde/README.md",
                    "motor/paquetes/deslinde/pyproject.toml", "documentacion/documentacion_publica/docs/metodo.md"):
            self.assertIsNone(prohibidos.search((R / rel).read_text(encoding="utf-8")), rel)


if __name__ == "__main__":
    unittest.main()

"""Versión 2.0.0 — D-301 (propietario, 11-12-2026): LICENSE es el texto oficial de la GNU AGPL v3 y hay licencia comercial aparte.
Fecha: 2026-12-11. Estado: candidato. Anterior: la versión 1.0.0 (T-557) comprobaba PolyForm Strict 1.0.0.
Valor esperado literal (no recalculado): sha256 y tamaño del texto oficial de la AGPL-3.0 (plantilla de GitHub, 661 líneas).
"""
import hashlib
import re
import unittest
from pathlib import Path

R = Path(__file__).resolve().parents[2]
SHA_OFICIAL = "8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef"
BYTES_OFICIAL = 34523
MENCION = "AGPL-3.0-only"
CONTACTO = "diputadodedistrito.w3oan@passmail.com"


class LicenciaAgpl(unittest.TestCase):
    def test_license_coincide_byte_a_byte_con_el_oficial(self):
        b = (R / "LICENSE").read_bytes()
        self.assertEqual(len(b), BYTES_OFICIAL)
        self.assertEqual(hashlib.sha256(b).hexdigest(), SHA_OFICIAL)
        self.assertIn(b"GNU AFFERO GENERAL PUBLIC LICENSE", b[:200])

    def test_mencionan_la_licencia(self):
        faltan = [rel for rel in ("README.md", ".github/CONTRIBUTING.md", "documentacion/AVISOS_LICENCIA.md",
                                  "documentacion/documentacion_publica/docs/metodo.md")
                  if MENCION not in (R / rel).read_text(encoding="utf-8")]
        self.assertEqual(faltan, [])
        cff = (R / "CITATION.cff").read_text(encoding="utf-8")
        py = (R / "motor/paquetes/deslinde/pyproject.toml").read_text(encoding="utf-8")
        declarada = (re.search(r"(?m)^license: (\S+)$", cff).group(1),
                     re.search(r'license = \{text = "([^"]+)"\}', py).group(1))
        self.assertEqual(declarada, (MENCION, MENCION))

    def test_licencia_comercial_y_cla(self):
        faltan = [(rel, frase) for rel, frase in (("README.md", CONTACTO), ("documentacion/AVISOS_LICENCIA.md", CONTACTO),
                                                 (".github/CONTRIBUTING.md", "Acepto el CLA"))
                  if frase not in (R / rel).read_text(encoding="utf-8")]
        self.assertEqual(faltan, [])

    def test_fechas_de_cada_licencia_en_avisos(self):
        a = re.sub(r"\s+", " ", (R / "documentacion/AVISOS_LICENCIA.md").read_text(encoding="utf-8"))
        faltan = [f for f in ("hasta el 14 de noviembre de 2026", "del 14 al 28 de noviembre de 2026", "11 de diciembre de 2026")
                  if f not in a]
        self.assertEqual(faltan, [])

    def test_ningun_fichero_declara_otra_licencia_para_el_codigo(self):
        prohibidos = re.compile(r"licencia propietaria|sin licencia de uso|\*\*Código\*\*: Apache|license:\s*Apache|"
                                r"license:\s*PolyForm|Recomendaci[óo]n:\s*\*\*Apache")
        for rel in ("README.md", ".github/CONTRIBUTING.md", "CITATION.cff", "documentacion/AVISOS_LICENCIA.md", "motor/paquetes/deslinde/README.md",
                    "motor/paquetes/deslinde/pyproject.toml", "documentacion/documentacion_publica/docs/metodo.md"):
            self.assertIsNone(prohibidos.search((R / rel).read_text(encoding="utf-8")), rel)


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Los documentos de comunidad (README, SECURITY, CONTRIBUTING, CODE_OF_CONDUCT) no llevan enlaces relativos rotos (M-A9GOB-14, parte de enlaces).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-20 · ESTADO: candidato
CAMBIOS: 1.0.0 — fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
QUÉ COMPRUEBA: cada enlace Markdown relativo (`[texto](ruta)`, también imágenes) de esos cuatro documentos apunta a un fichero o carpeta que existe, contando la ruta desde la carpeta del propio
  documento: los de `.github/` no son los de la raíz. Los enlaces con esquema (https, mailto) y los que solo llevan ancla no se miran. El comprobador se prueba aparte con textos sintéticos.
MOTIVO: `.github/CONTRIBUTING.md` apuntaba a `LICENSE` y a `.github/CODE_OF_CONDUCT.md` como si estuviera en la raíz: las dos rutas no existían desde `.github/` (auditoría del 17-12-2026, M-A9GOB-14).
"""
import re
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COMUNIDAD = ("README.md", "SECURITY.md", ".github/CONTRIBUTING.md", ".github/CODE_OF_CONDUCT.md")
ENLACE = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+[\"'][^\"']*[\"'])?\s*\)")
CON_ESQUEMA = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


def enlaces_rotos(documento: Path) -> list[str]:
    """Enlaces relativos de un documento Markdown cuya ruta (desde su carpeta) no existe."""
    rotos = []
    for destino in ENLACE.findall(documento.read_text(encoding="utf-8")):
        if destino.startswith("#") or CON_ESQUEMA.match(destino):
            continue
        ruta = destino.split("#", 1)[0].split("?", 1)[0]
        if ruta and not (documento.parent / ruta).exists():
            rotos.append(destino)
    return rotos


class Comprobador(unittest.TestCase):
    """El comprobador de enlaces detecta lo que debe y deja pasar lo que no es una ruta."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.raiz = Path(self._tmp.name)
        (self.raiz / ".github").mkdir()
        (self.raiz / "LICENSE").write_text("x", encoding="utf-8")
        (self.raiz / ".github/CODE_OF_CONDUCT.md").write_text("x", encoding="utf-8")

    def doc(self, texto: str) -> Path:
        ruta = self.raiz / ".github/CONTRIBUTING.md"
        ruta.write_text(texto, encoding="utf-8")
        return ruta

    def test_la_ruta_se_cuenta_desde_la_carpeta_del_documento(self):
        self.assertEqual(enlaces_rotos(self.doc("[a](LICENSE) y [b](.github/CODE_OF_CONDUCT.md)")), ["LICENSE", ".github/CODE_OF_CONDUCT.md"])
        self.assertEqual(enlaces_rotos(self.doc("[a](../LICENSE) y [b](CODE_OF_CONDUCT.md)")), [])  # mudanza:vieja (enlace relativo desde .github/)

    def test_no_miran_los_esquemas_ni_las_anclas(self):
        texto = "[a](https://example.org/x) [b](mailto:a@b.es) [c](#seccion) [d](http://example.org/LICENSE)"
        self.assertEqual(enlaces_rotos(self.doc(texto)), [])

    def test_ancla_y_consulta_se_quitan_antes_de_buscar_el_fichero(self):
        self.assertEqual(enlaces_rotos(self.doc("[a](../LICENSE#seccion) [b](CODE_OF_CONDUCT.md?x=1)")), [])  # mudanza:vieja (enlace relativo desde .github/)
        self.assertEqual(enlaces_rotos(self.doc("[a](../NOEXISTE#seccion)")), ["../NOEXISTE#seccion"])

    def test_imagenes_y_titulos(self):
        self.assertEqual(enlaces_rotos(self.doc('![logo](../logo.png "Logo") [a](../LICENSE "Licencia")')), ["../logo.png"])


class EnElRepositorio(unittest.TestCase):
    def test_los_documentos_de_comunidad_existen(self):
        for rel in COMUNIDAD:
            self.assertTrue((ROOT / rel).is_file(), rel)

    def test_ningun_enlace_relativo_esta_roto(self):
        for rel in COMUNIDAD:
            self.assertEqual(enlaces_rotos(ROOT / rel), [], f"{rel}: enlace relativo roto (cuenta la ruta desde la carpeta del documento)")

    def test_contribuir_enlaza_la_licencia_y_el_codigo_de_conducta(self):
        enlaces = ENLACE.findall((ROOT / ".github/CONTRIBUTING.md").read_text(encoding="utf-8"))
        self.assertIn("../LICENSE", enlaces)
        self.assertIn("CODE_OF_CONDUCT.md", enlaces)  # mudanza:vieja (enlace relativo desde .github/)


if __name__ == "__main__":
    unittest.main()

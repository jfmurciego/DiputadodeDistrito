"""T-605 (D-243): el paso de la P40 que sube los datos de «Busca tu distrito».

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-01 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
Esperados literales: la bandera está encendida, el paso existe en la P40 tras la V4 y antes de la doble vuelta, y la cita del INE es la fórmula del aviso legal.
"""
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "herramientas"))
import preparar_busca_distrito as pb  # noqa: E402

FORMULA_INE = "Elaboración propia con datos extraídos del sitio web del INE: www.ine.es"


class Encendido(unittest.TestCase):
    def test_bandera_encendida(self):
        self.assertTrue(pb.bandera_encendida())

    def test_bandera_apagada_no_sube_nada(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            (raiz / "visor/v4/mapa").mkdir(parents=True)
            (raiz / "visor/v4/mapa/explorar.js").write_text("const BUSCA_TU_DISTRITO=false;", encoding="utf-8")
            sitio = Path(t) / "sitio"
            self.assertFalse(pb.preparar(sitio, raiz=raiz))
            self.assertFalse((sitio / "datos").exists())

    def test_encendido_sin_buscar_js_falla(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(SystemExit) as c:
                pb.preparar(Path(t))
            self.assertIn("BUSCAR_JS_AUSENTE", str(c.exception))

    def test_paso_en_la_p40_entre_la_v4_y_la_doble_vuelta(self):
        wf = (ROOT / ".github/workflows/p40-publicacion.yml").read_text(encoding="utf-8")
        orden = [wf.index("- name: " + n) for n in ("Promocionar la V4 como portada oficial (T-428)", "Datos de «Busca tu distrito» (T-605)",
                                       "Doble vuelta de los territorios del Congreso para la V4 (D-172)")]
        self.assertEqual(orden, sorted(orden))
        self.assertIn("python herramientas/preparar_busca_distrito.py --site /tmp/site-candidate", wf)

    def test_cita_del_ine_con_la_formula_del_aviso_legal(self):
        js = (ROOT / "visor/v4/mapa/buscar.js").read_text(encoding="utf-8")
        self.assertIn(FORMULA_INE + " (Callejero del Censo Electoral, 30-06-2023)", js)
        self.assertIn("ATRIBUCION", re.search(r'var ayuda = el\("small".*', js).group(0))


if __name__ == "__main__":
    unittest.main()

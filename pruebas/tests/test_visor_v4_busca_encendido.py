"""T-605 (D-243): el paso de la P40 que sube los datos de «Busca tu distrito».

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.1 · FECHA: 2026-12-05 · ESTADO: candidato · ANTERIOR: archivo/legacy/tests/test_visor_v4_busca_encendido_v1.0.0_20261205.py
CAMBIOS 1.0.1 (T-730): marca «# foto» en el test que lee una fuente o contrato histórico; sin cambio de comportamiento.
Esperados literales: la bandera está encendida, el paso existe en la P40 tras la V4 y antes de la doble vuelta, y la cita del INE es la fórmula del aviso legal.
"""
import json
import os
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import preparar_busca_distrito as pb  # noqa: E402

FORMULA_INE = "Elaboración propia con datos extraídos del sitio web del INE: www.ine.es"


class Encendido(unittest.TestCase):
    def test_bandera_encendida(self):
        self.assertTrue(pb.bandera_encendida())

    def test_bandera_apagada_no_sube_nada(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            (raiz / "web/visor/v4/mapa").mkdir(parents=True)
            (raiz / "web/visor/v4/mapa/explorar.js").write_text("const BUSCA_TU_DISTRITO=false;", encoding="utf-8")
            sitio = Path(t) / "sitio"
            self.assertFalse(pb.preparar(sitio, raiz=raiz))
            self.assertFalse((sitio / "datos").exists())

    def test_encendido_sin_buscar_js_falla(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(SystemExit) as c:
                pb.preparar(Path(t), estricto=True)
            self.assertIn("BUSCAR_JS_AUSENTE", str(c.exception))

    def test_paso_en_la_p40_entre_la_v4_y_la_doble_vuelta(self):
        wf = (ROOT / ".github/workflows/p40-publicacion.yml").read_text(encoding="utf-8")
        orden = [wf.index("- name: " + n) for n in ("Promocionar la V4 como portada oficial (T-428)", "Datos de «Busca tu distrito» (T-605)",
                                       "Doble vuelta de los territorios del Congreso para la V4 (D-172)")]
        self.assertEqual(orden, sorted(orden))
        self.assertIn("python motor/herramientas/preparar_busca_distrito.py --site=/tmp/site-candidate", wf)

    def test_cita_del_ine_con_la_formula_del_aviso_legal(self):
        js = (ROOT / "web/visor/v4/mapa/buscar.js").read_text(encoding="utf-8")
        self.assertIn(FORMULA_INE + " (Callejero del Censo Electoral, 30-06-2023)", js)
        self.assertIn("ATRIBUCION", re.search(r'var ayuda = el\("small".*', js).group(0))


def sitio_falso(t):
    """Sitio mínimo: el explorar.js y el buscar.js reales (bandera encendida) sin datos de calles."""
    s = Path(t) / "sitio"
    (s / "mapa").mkdir(parents=True)
    for n in ("explorar.js", "buscar.js"):
        (s / "mapa" / n).write_bytes((ROOT / "web/visor/v4/mapa" / n).read_bytes())
    return s


class Degradacion(unittest.TestCase):
    """Revisión D-233: el callejero sale de R2 (no de www.ine.es) y, si falla, la publicación sigue con el buscador apagado."""

    def test_sin_espejo_en_r2_degrada_y_apaga_el_buscador(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, {"R2_BUCKET": "", "R2_ACCOUNT_ID": ""}):
            s, out = sitio_falso(t), StringIO()
            with redirect_stdout(out):
                self.assertFalse(pb.preparar(s))
            self.assertIn("const BUSCA_TU_DISTRITO=false;", (s / "mapa/explorar.js").read_text(encoding="utf-8"))
            self.assertFalse((s / "datos/calles").exists())
            self.assertIn("::warning::Busca tu distrito apagado", out.getvalue())

    def test_huella_distinta_tambien_degrada(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(pb.fuente_r2, "bajar", return_value=53):
            s = sitio_falso(t)
            with redirect_stdout(StringIO()):
                self.assertFalse(pb.preparar(s))
            self.assertIn("const BUSCA_TU_DISTRITO=false;", (s / "mapa/explorar.js").read_text(encoding="utf-8"))

    def test_estricto_no_degrada(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(pb.fuente_r2, "bajar", return_value=3):
            with self.assertRaises(SystemExit):
                pb.preparar(sitio_falso(t), estricto=True)

    def test_lo_baja_de_r2_con_su_nombre_y_no_de_ine(self):
        fuente = (ROOT / "motor/herramientas/preparar_busca_distrito.py").read_text(encoding="utf-8")
        self.assertNotIn("urllib", fuente)
        with tempfile.TemporaryDirectory() as t, mock.patch.object(pb.fuente_r2, "bajar", return_value=3) as b:
            with redirect_stdout(StringIO()):
                pb.preparar(sitio_falso(t))
            self.assertEqual(b.call_args.args[0], "caj_esp_072023.zip")

    # foto: 2026-12-05 huella oficial del ZIP caj_esp_072023.zip (INE); fuente histórica inmutable
    def test_el_espejo_esta_en_el_indice_con_la_huella_oficial(self):
        f = json.loads((ROOT / "motor/orchestracion/fuentes_r2.json").read_text(encoding="utf-8"))["fuentes"]["caj_esp_072023.zip"]
        self.assertEqual(f["sha256"], "1f17e473ae5b0e16f8c4eb8ed3205a1a5cebde1d9cacf00d4efccae118c5bda3")
        self.assertTrue(f["clave"].startswith("arc-e/fuentes/ine/"))

    def test_el_paso_usa_las_credenciales_de_r2_ya_existentes(self):
        wf = (ROOT / ".github/workflows/p40-publicacion.yml").read_text(encoding="utf-8")
        paso = wf[wf.index("- name: Datos de «Busca tu distrito» (T-605)"):wf.index("- name: Doble vuelta de los territorios del Congreso")]
        for ref in ("secrets.R2_ACCESS_KEY_ID", "secrets.R2_SECRET_ACCESS_KEY", "vars.R2_ACCOUNT_ID", "vars.R2_BUCKET"):
            self.assertIn(ref, paso)
        self.assertNotIn("ine.es/prodyser", paso)


if __name__ == "__main__":
    unittest.main()

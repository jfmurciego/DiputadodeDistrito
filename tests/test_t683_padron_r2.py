# VERSIÓN: 1.0.0
# CAMBIOS: 1.0.0: fichero nuevo (T-683, vía B): el padrón 65034 de R2 se deja verificado en el workspace y la adquisición lo lee antes del INE.
# ANTERIOR: ninguna (fichero nuevo)
"""T-683 vía B: con R2 disponible no se llama al INE; sin la pieza se va al INE; con huella distinta se para."""
import hashlib
import io
import json
import os
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from herramientas import adquirir_fuentes_oficiales as aq
from herramientas import p10_desde_r2 as p10

URL = "https://www.ine.es/jaxiT3/files/t/csv_bdsc/65034.csv"
CSV = "Periodo\tSexo\tEdad\tTotal\n2025\tTotal\t0\t1\n".encode()


def zip_de(miembro: bytes) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("65034.csv", miembro)
    return b.getvalue()


ZIP = zip_de(CSV)
SHA = hashlib.sha256(ZIP).hexdigest()  # sha256 del literal ZIP construido arriba, no recalculado por el código bajo prueba


def indice(td: Path, sha=SHA) -> Path:
    ruta = td / "fuentes_r2.json"
    ruta.write_text(json.dumps({"fuentes": {"65034.csv.zip": {"clave": "arc-e/fuentes/ine/65034.csv_x.zip", "sha256": sha, "origen_url": URL}}}), encoding="utf-8")
    return ruta


class Adquisicion(unittest.TestCase):
    def setUp(self):
        self._orig = aq.live_fetch
        self.td = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self.td, ignore_errors=True))

    def tearDown(self):
        aq.live_fetch = self._orig

    def _dejar(self, contenido: bytes):
        (self.td / aq.CARPETA_R2).mkdir()
        (self.td / aq.CARPETA_R2 / "65034.csv.zip").write_bytes(contenido)

    def test_con_la_copia_de_r2_no_llama_al_ine_y_lo_dice(self):
        self._dejar(ZIP)
        aq.live_fetch = lambda url, *a, **k: self.fail("no debe ir al INE")
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(aq.fuente_preparada(URL, self.td, indice(self.td)), CSV)
        self.assertIn("desde R2: arc-e/fuentes/ine/65034.csv_x.zip", out.getvalue())

    def test_sin_la_copia_devuelve_none(self):
        self.assertIsNone(aq.fuente_preparada(URL, self.td, indice(self.td)))

    def test_url_fuera_del_indice_devuelve_none(self):
        self._dejar(ZIP)
        self.assertIsNone(aq.fuente_preparada("https://www.ine.es/otra.csv", self.td, indice(self.td)))

    def test_huella_distinta_para(self):
        self._dejar(zip_de(CSV + b"x"))
        with self.assertRaisesRegex(RuntimeError, "FUENTE_R2_HUELLA_DISTINTA"):
            aq.fuente_preparada(URL, self.td, indice(self.td))

    def test_el_fetcher_por_defecto_usa_la_copia_preparada_y_si_no_el_ine(self):
        ine = []
        aq.live_fetch = lambda url, *a, **k: ine.append(url) or b"vivo"
        with mock.patch.object(aq, "PROJECT_ROOT", self.td), mock.patch.object(aq, "INDICE_FUENTES_R2", indice(self.td)):
            self.assertEqual(aq.fetch_con_espejo(URL, indice={"piezas": {}}), b"vivo")  # sin copia → INE
            self.assertEqual(ine, [URL])
            self._dejar(ZIP)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(aq.fetch_con_espejo(URL, indice={"piezas": {}}), CSV)  # con copia → R2
            self.assertEqual(ine, [URL])


class Preparacion(unittest.TestCase):
    ENV = {"R2_BUCKET": "b", "R2_ACCOUNT_ID": "a"}

    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self.td, ignore_errors=True))

    def _cp(self, contenido=None, error=None):
        def cp(origen, destino, extra=None):
            if error:
                raise error
            Path(destino).write_bytes(contenido)
        return cp

    def _dejar(self, **kw):
        with mock.patch.dict(os.environ, self.ENV), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return p10.dejar_padron_en_workspace(self.td / "w", cp=self._cp(**kw), indice=indice(self.td))

    def test_r2_con_la_pieza_la_deja_verificada(self):
        self.assertEqual(self._dejar(contenido=ZIP), 0)
        self.assertEqual((self.td / "w" / "65034.csv.zip").read_bytes(), ZIP)

    def test_r2_sin_la_pieza_va_al_ine(self):
        self.assertEqual(self._dejar(error=RuntimeError("404")), 0)
        self.assertFalse((self.td / "w" / "65034.csv.zip").exists())

    def test_r2_con_huella_distinta_para_y_no_deja_nada(self):
        self.assertEqual(self._dejar(contenido=ZIP + b"x"), 53)
        self.assertFalse((self.td / "w" / "65034.csv.zip").exists())

    def test_sin_credenciales_va_al_ine(self):
        with mock.patch.dict(os.environ, {}, clear=True), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(p10.dejar_padron_en_workspace(self.td / "w", cp=self._cp(contenido=ZIP), indice=indice(self.td)), 0)
        self.assertFalse((self.td / "w" / "65034.csv.zip").exists())

    def _main(self, desde_r2, rc_preparar=0, rc_dejar=0):
        llamadas = []

        def preparar(*a, **k):
            p10._salida("desde_r2", desde_r2)
            return rc_preparar

        with mock.patch.object(p10, "preparar", preparar), mock.patch.object(p10, "dejar_padron_en_workspace", lambda: llamadas.append(1) or rc_dejar):
            rc = p10.main(["preparar", "--territory", "nac21", "--edition", "2025", "--population-year", "2025", "--section-year", "2025", "--out", str(self.td / "o")])
        return rc, llamadas

    def test_main_deja_el_padron_solo_si_no_reutiliza_el_paquete(self):
        self.assertEqual(self._main("false"), (0, [1]))
        self.assertEqual(self._main("true"), (0, []))
        self.assertEqual(self._main("false", rc_preparar=54), (54, []))
        self.assertEqual(self._main("false", rc_dejar=53), (53, [1]))


if __name__ == "__main__":
    unittest.main()

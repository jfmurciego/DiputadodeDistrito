"""T-773: los bajadores autonómicos del seccionado INE (historico_autonomico, reagregacion_autonomicas y el script de Cataluña) usan R2 antes
que www.ine.es (CERTIFICATE_VERIFY_FAILED sin el intermedio FNMT). Sin red ni credenciales: `cp` y el sitio simulados."""
import hashlib
import json
import os
import ssl
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor"))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import historico_autonomico as ha  # noqa: E402
import historico_campana as hc  # noqa: E402
import reagregacion_autonomicas as ra  # noqa: E402
import reagregacion_autonomicas_gencat as gencat  # noqa: E402

BUENO = b"PK-zip-bueno-2023"
CAMBIADO = b"<html>Error 503</html>"
ENV = {"R2_BUCKET": "cubo", "R2_ACCOUNT_ID": "cuenta"}


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Base(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self.indice = self.td / "fuentes_r2.json"
        self.escribir_indice({"seccionado_2023.zip": {"clave": f"arc-e/fuentes/ine/seccionado_2023_{sha(BUENO)[:12]}.zip", "sha256": sha(BUENO)}})
        self.destino = self.td / "historicos" / "seccionado_2023.zip"
        self.urls = []

    def escribir_indice(self, fuentes):
        self.indice.write_text(json.dumps({"fuentes": fuentes}), encoding="utf-8")

    @staticmethod
    def cp_con(contenido):
        def cp(origen, destino, extra=None):
            if contenido is None:
                raise OSError("NoSuchKey")
            Path(destino).write_bytes(contenido)
        return cp

    def ine(self, contenido=None, tls=False):
        class Resp:
            headers = {"Content-Type": "application/zip"}
            def __init__(s): s.i = 0
            def read(s, n=-1):
                if s.i:
                    return b""
                s.i = 1
                return contenido
            def __enter__(s): return s
            def __exit__(s, *a): return False

        def urlopen(req, timeout=0):
            self.urls.append(req.full_url)
            if tls:
                raise urllib.error.URLError(ssl.SSLCertVerificationError("CERTIFICATE_VERIFY_FAILED unable to get local issuer certificate"))
            return Resp()
        return mock.patch.multiple(hc.urllib.request, urlopen=urlopen), mock.patch("time.sleep", lambda s: None)

    def bajar(self, cp):  # sobreescrito
        raise NotImplementedError


class Comportamiento:
    """Los mismos escenarios para cada bajador."""

    def test_tls_roto_y_espejo_bueno_usa_el_espejo(self):
        a, b = self.ine(tls=True)
        with a, b, mock.patch.dict(os.environ, ENV):
            r = self.bajar(self.cp_con(BUENO))
        self.assertEqual(Path(r).read_bytes(), BUENO)
        self.assertEqual(self.urls, [])

    def test_espejo_con_otro_sha_falla_cerrado_sin_probar_el_sitio(self):
        a, b = self.ine(BUENO)
        with a, b, mock.patch.dict(os.environ, ENV), self.assertRaises(SystemExit) as c:
            self.bajar(self.cp_con(CAMBIADO))
        self.assertIn("ESPEJO_R2_HUELLA_DISTINTA", str(c.exception))
        self.assertEqual(self.urls, [])
        self.assertFalse(self.destino.exists())

    def test_sin_espejo_y_sitio_con_otro_contenido_falla_cerrado_con_url_y_clave(self):
        a, b = self.ine(CAMBIADO)
        with a, b, mock.patch.dict(os.environ, ENV), self.assertRaises(SystemExit) as c:
            self.bajar(self.cp_con(None))
        m = str(c.exception)
        for parte in ("ESPEJO_SIN_COPIA_VALIDA", hc.INE.format("2023"), f"seccionado_2023_{sha(BUENO)[:12]}.zip"):
            self.assertIn(parte, m)

    def test_sin_espejo_y_tls_roto_falla_cerrado_con_url_y_clave(self):
        a, b = self.ine(tls=True)
        with a, b, mock.patch.dict(os.environ, ENV), self.assertRaises(SystemExit) as c:
            self.bajar(self.cp_con(None))
        m = str(c.exception)
        for parte in ("ESPEJO_SIN_COPIA_VALIDA", hc.INE.format("2023"), "CERTIFICATE_VERIFY_FAILED"):
            self.assertIn(parte, m)

    def test_no_se_desactiva_la_verificacion_tls(self):
        creados = []
        a, b = self.ine(tls=True)
        with a, b, mock.patch.dict(os.environ, ENV), mock.patch.object(ssl, "_create_unverified_context", lambda *x, **k: creados.append(1)), \
                self.assertRaises(SystemExit):
            self.bajar(self.cp_con(None))
        self.assertEqual(creados, [])


class HistoricoAutonomico(Comportamiento, Base):
    def bajar(self, cp):
        return ha._bajar_seccionado_ine(2023, self.destino, sha(BUENO), cp, self.indice)

    def test_sin_huella_del_manifest_falla_cerrado(self):
        with self.assertRaises(SystemExit) as c:
            ha._bajar_seccionado_ine(2023, self.destino, None, self.cp_con(BUENO), self.indice)
        self.assertIn("SIN_HUELLA", str(c.exception))


class ReagregacionAutonomicas(Comportamiento, Base):
    def bajar(self, cp):
        return ra.bajar_seccionado_ine(2023, self.destino, cp, self.indice)

    def test_ano_sin_sha_en_el_indice_falla_cerrado_con_url_y_clave_sin_tocar_el_sitio(self):
        self.escribir_indice({"seccionado_2018.zip": {"clave": None, "sha256": None}})
        a, b = self.ine(BUENO)
        with a, b, self.assertRaises(SystemExit) as c:
            ra.bajar_seccionado_ine(2018, self.td / "s.zip", self.cp_con(BUENO), self.indice)
        for parte in ("ESPEJO_SIN_COPIA_VALIDA", ra.INE.format(2018)):
            self.assertIn(parte, str(c.exception))
        self.assertEqual(self.urls, [])


class Gencat(Comportamiento, Base):
    """El script de Cataluña baja el seccionado con la misma vía R2-primero (antes `ra.bajar` sin huella)."""

    def bajar(self, cp):
        return gencat.bajar_seccionado(2023, self.destino, cp, self.indice)

    def test_con_cache_no_baja_nada(self):
        self.destino.parent.mkdir(parents=True)
        self.destino.write_bytes(b"cache")
        a, b = self.ine(BUENO)
        with a, b:
            gencat.bajar_seccionado(2023, self.destino, self.cp_con(CAMBIADO), self.indice)
        self.assertEqual(self.urls, [])
        self.assertEqual(self.destino.read_bytes(), b"cache")

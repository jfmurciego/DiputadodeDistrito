"""T-772: los seccionados INE del Paso A del histórico salen de R2 (clave y sha256 de fuentes_r2.json) antes que de www.ine.es.
Run 48144711177: CERTIFICATE_VERIFY_FAILED al bajar seccionado_2023.zip. Sin red ni credenciales: `cp` y el sitio simulados."""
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
import historico_campana as hc  # noqa: E402

BUENO = b"PK-zip-bueno-2023"
CAMBIADO = b"<html>Error 503</html>"
ENV = {"R2_BUCKET": "cubo", "R2_ACCOUNT_ID": "cuenta"}


def sha(b):
    return hashlib.sha256(b).hexdigest()


class SeccionadoR2Primero(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self.indice = self.td / "fuentes_r2.json"
        self.escribir_indice(sha(BUENO))
        self.destino = self.td / "historicos" / "seccionado_2023.zip"
        self.urls = []

    def escribir_indice(self, huella):
        self.indice.write_text(json.dumps({"fuentes": {"seccionado_2023.zip": {
            "clave": f"arc-e/fuentes/ine/seccionado_2023_{sha(BUENO)[:12]}.zip", "sha256": huella}}}), encoding="utf-8")

    def cp_con(self, contenido):
        def cp(origen, destino, extra=None):
            if contenido is None:
                raise OSError("NoSuchKey")
            Path(destino).write_bytes(contenido)
        return cp

    def ine(self, contenido=None, tls=False):
        """El sitio vivo en urlopen: sirve `contenido` o rompe la cadena TLS."""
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

    def llamar(self, cp, esperado=None):
        with mock.patch.dict(os.environ, ENV):
            return hc._bajar_seccionado("2023", self.destino, esperado or sha(BUENO), cp=cp, indice=self.indice)

    def test_tls_roto_y_espejo_bueno_usa_el_espejo_sin_tocar_el_sitio(self):
        a, b = self.ine(tls=True)
        with a, b:
            r = self.llamar(self.cp_con(BUENO))
        self.assertEqual(r.read_bytes(), BUENO)
        self.assertEqual(self.urls, [])

    def test_espejo_con_otro_sha_falla_cerrado_sin_probar_el_sitio(self):
        a, b = self.ine(BUENO)
        with a, b, self.assertRaises(SystemExit) as c:
            self.llamar(self.cp_con(CAMBIADO))
        self.assertIn("ESPEJO_R2_HUELLA_DISTINTA", str(c.exception))
        self.assertEqual(self.urls, [])
        self.assertFalse(self.destino.exists())

    def test_indice_distinto_del_sha_fijado_falla_cerrado(self):
        self.escribir_indice(sha(CAMBIADO))
        a, b = self.ine(BUENO)
        with a, b, self.assertRaises(SystemExit) as c:
            self.llamar(self.cp_con(CAMBIADO))
        self.assertIn("ESPEJO_R2_INDICE_DISTINTO", str(c.exception))
        self.assertEqual(self.urls, [])

    def test_sin_espejo_y_sitio_con_el_sha_fijado_sigue_permitido(self):
        a, b = self.ine(BUENO)
        with a, b:
            r = self.llamar(self.cp_con(None))
        self.assertEqual(r.read_bytes(), BUENO)
        self.assertEqual(self.urls, [hc.INE.format("2023")])

    def test_sin_espejo_y_sitio_con_otro_contenido_falla_cerrado_con_url_y_clave(self):
        a, b = self.ine(CAMBIADO)
        with a, b, self.assertRaises(SystemExit) as c:
            self.llamar(self.cp_con(None))
        m = str(c.exception)
        for parte in ("ESPEJO_SIN_COPIA_VALIDA", "seccionado_2023.zip", hc.INE.format("2023"), f"arc-e/fuentes/ine/seccionado_2023_{sha(BUENO)[:12]}.zip",
                      f"bytes={len(CAMBIADO)}", "content-type=application/zip", "primeros80=", sha(CAMBIADO)):
            self.assertIn(parte, m)

    def test_sin_espejo_y_tls_roto_falla_cerrado_con_url_y_clave(self):
        a, b = self.ine(tls=True)
        with a, b, self.assertRaises(SystemExit) as c:
            self.llamar(self.cp_con(None))
        m = str(c.exception)
        for parte in ("ESPEJO_SIN_COPIA_VALIDA", hc.INE.format("2023"), f"seccionado_2023_{sha(BUENO)[:12]}.zip", "CERTIFICATE_VERIFY_FAILED"):
            self.assertIn(parte, m)

    def test_no_se_desactiva_la_verificacion_tls(self):
        creados = []
        with mock.patch.object(ssl, "_create_unverified_context", lambda *a, **k: creados.append(1)):
            a, b = self.ine(BUENO)
            with a, b:
                self.llamar(self.cp_con(None))
        self.assertEqual(creados, [])

    def test_el_indice_real_cubre_todos_los_seccionados_del_paso_a_con_el_sha_fijado(self):
        real = json.loads((ROOT / "motor/orchestracion/fuentes_r2.json").read_text(encoding="utf-8"))["fuentes"]
        fijados = {"2023": hc.SHA_2023, **hc.HISTORICOS}
        for año, fijado in fijados.items():
            f = real[f"seccionado_{año}.zip"]
            self.assertEqual((f["sha256"], bool(f["clave"])), (fijado, True), año)

    def _ejecutar(self, mapa):
        pedidos, vivo = [], []
        with mock.patch.object(hc, "requisitos", lambda *a, **k: []), \
                mock.patch.object(hc, "tabla_2023", lambda clave: Path(__file__)), \
                mock.patch.object(hc.subprocess, "run", lambda *a, **k: None), \
                mock.patch.object(hc, "_bajar_espejo", lambda *a, **k: Path("x")), \
                mock.patch.object(hc, "_bajar_seccionado", lambda año, d, h, **k: pedidos.append((año, h))), \
                mock.patch.object(hc, "_bajar", lambda url, *a, **k: vivo.append(url)), \
                mock.patch.object(hc, "_m06", lambda *a, **k: self.td / "m06.zip"), \
                mock.patch.object(hc, "_correr", lambda *a, **k: 0), \
                mock.patch.object(hc, "puerta_json", lambda *a, **k: {"estado": "PASS"}), \
                mock.patch.object(hc, "paquete_2023", lambda *a, **k: None), \
                mock.patch.object(hc, "registro_tabla", lambda *a, **k: {"sha256": "t"}), \
                mock.patch.object(hc, "_json", lambda *a, **k: {"ficheros": {"data/201911/sekzioa/01.json": {"sha256": "e"}}, "id": "n", "url": "u/"}), \
                mock.patch.object(hc.json, "loads", lambda *a, **k: {}), \
                mock.patch.object(hc.Path, "write_text", lambda *a, **k: 0), \
                mock.patch.object(hc.Path, "read_text", lambda *a, **k: "{}"):
            try:
                hc.ejecutar("nac01", "01", "201911", self.td / "t", self.td / "s", mapa)
            except Exception:
                pass  # el resto del paso A (M07, lectores) no es objeto de este test
        return pedidos, vivo

    def test_ejecutar_no_baja_ningun_seccionado_del_ine_por_su_cuenta(self):
        for mapa, esperados in (("2023", ["2023"]), ("2025", list(hc.HISTORICOS))):
            pedidos, vivo = self._ejecutar(mapa)
            self.assertEqual([u for u in vivo if "ine.es" in u], [], mapa)
            self.assertEqual([a for a, _ in pedidos][:len(esperados)], esperados, mapa)


if __name__ == "__main__":
    unittest.main()

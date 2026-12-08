"""T-769: el histórico toma el fichero del Observatorio del espejo de R2 (clave y sha256 de fuentes_r2.json) antes que del sitio vivo.
Run 48128077444: el Observatorio cambió 201911/sekzioa/01.json y el histórico cayó con HUELLA_DISTINTA. Sin credenciales de R2: `cp` simulado."""
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor"))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import historico_campana as hc  # noqa: E402

RUTA = "data/201911/sekzioa/01.json"
BUENO = b'{"s": ["PSE-EE (PSOE)"], "f": ["f1"], "r": {"0100100001": [1000, 800, 790, [[0, 790]]]}}'  # Álava (cpro 01)
CAMBIADO = b'{"s": ["PSOE"], "f": ["f1"], "r": {"0100100001": [1000, 800, 790, [[0, 700]]]}}'  # el sitio cambió el contenido
OTRA_PROVINCIA = b'{"s": ["PSOE", "PP"], "f": ["f1", "f2"], "r": {"0400100001": [1000, 800, 790, [[0, 400], [1, 390]]]}}'  # Almería (cpro 04)
SHA = hashlib.sha256(BUENO).hexdigest()
ENV = {"R2_BUCKET": "cubo", "R2_ACCOUNT_ID": "cuenta"}


def sha(b):
    return hashlib.sha256(b).hexdigest()


class EspejoR2Primero(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self.indice = self.td / "fuentes_r2.json"
        self.escribir_indice(SHA)
        self.destino = self.td / "trabajo" / RUTA
        self.sitio = []

    def escribir_indice(self, huella):
        self.indice.write_text(json.dumps({"fuentes": {f"nazioenbehatokia/{RUTA}": {
            "clave": f"arc-e/fuentes/nazioenbehatokia/data/201911/sekzioa/01_{SHA[:12]}.json", "sha256": huella}}}), encoding="utf-8")

    def cp_con(self, contenido):
        def cp(origen, destino, extra=None):
            if contenido is None:
                raise OSError("NoSuchKey")
            Path(destino).write_bytes(contenido)
        return cp

    def sitio_con(self, contenido):
        """Simula el sitio vivo en `_bajar` (la descarga real no existe en el test)."""
        def bajar(url, destino, esperado, headers=None):
            self.sitio.append(url)
            Path(destino).parent.mkdir(parents=True, exist_ok=True)
            Path(destino).write_bytes(contenido)
            if sha(contenido) != esperado:
                raise SystemExit(f"HUELLA_DISTINTA {url}: {sha(contenido)} != {esperado}")
            return Path(destino)
        return mock.patch.object(hc, "_bajar", bajar)

    def llamar(self, cp):
        with mock.patch.dict(os.environ, ENV):
            return hc._bajar_espejo(RUTA, self.destino, SHA, cp=cp, indice=self.indice)

    def test_sitio_cambiado_y_espejo_bueno_usa_el_espejo(self):
        with self.sitio_con(CAMBIADO):
            r = self.llamar(self.cp_con(BUENO))
        self.assertEqual(r.read_bytes(), BUENO)
        self.assertEqual(self.sitio, [], "con el espejo bueno no se toca el sitio vivo")

    def test_espejo_ausente_y_sitio_cambiado_falla_cerrado_con_mensaje(self):
        with self.sitio_con(CAMBIADO), self.assertRaises(SystemExit) as c:
            self.llamar(self.cp_con(None))
        m = str(c.exception)
        for parte in ("ESPEJO_SIN_COPIA_VALIDA", "nazioenbehatokia/" + RUTA, "arc-e/fuentes/nazioenbehatokia/data/201911/sekzioa/01_" + SHA[:12],
                      SHA, sha(CAMBIADO)):
            self.assertIn(parte, m)

    def test_espejo_con_otro_sha_falla_cerrado_sin_probar_el_sitio(self):
        with self.sitio_con(BUENO), self.assertRaises(SystemExit) as c:
            self.llamar(self.cp_con(CAMBIADO))
        self.assertIn("ESPEJO_R2_HUELLA_DISTINTA", str(c.exception))
        self.assertIn(SHA, str(c.exception))
        self.assertEqual(self.sitio, [])
        self.assertFalse(self.destino.exists())

    def test_espejo_ausente_y_sitio_igual_al_fijado_sigue_permitido(self):
        with self.sitio_con(BUENO):
            r = self.llamar(self.cp_con(None))
        self.assertEqual(r.read_bytes(), BUENO)
        self.assertEqual(len(self.sitio), 1)

    def test_sin_credenciales_de_r2_se_comporta_como_espejo_ausente(self):
        with self.sitio_con(BUENO), mock.patch.dict(os.environ, {}, clear=True):
            r = hc._bajar_espejo(RUTA, self.destino, SHA, cp=self.cp_con(CAMBIADO), indice=self.indice)
        self.assertEqual(r.read_bytes(), BUENO)

    def test_indice_de_r2_distinto_del_manifiesto_falla_cerrado(self):
        self.escribir_indice(sha(CAMBIADO))
        with self.sitio_con(BUENO), self.assertRaises(SystemExit) as c:
            self.llamar(self.cp_con(CAMBIADO))
        self.assertIn("ESPEJO_R2_INDICE_DISTINTO", str(c.exception))
        self.assertEqual(self.sitio, [])

    def test_fichero_valido_de_otra_provincia_falla_cerrado_desde_r2(self):
        self.escribir_indice(sha(OTRA_PROVINCIA))
        with self.sitio_con(BUENO), self.assertRaises(SystemExit) as c, mock.patch.dict(os.environ, ENV):
            hc._bajar_espejo(RUTA, self.destino, sha(OTRA_PROVINCIA), cp=self.cp_con(OTRA_PROVINCIA), indice=self.indice)
        m = str(c.exception)
        self.assertIn("FICHERO_DE_OTRA_PROVINCIA", m)
        self.assertIn("provincia pedida 01", m)
        self.assertIn("['04']", m)
        self.assertIn("en 1 secciones", m)

    def test_fichero_valido_de_otra_provincia_falla_cerrado_desde_el_sitio(self):
        self.escribir_indice(sha(OTRA_PROVINCIA))
        with self.sitio_con(OTRA_PROVINCIA), self.assertRaises(SystemExit) as c, mock.patch.dict(os.environ, ENV):
            hc._bajar_espejo(RUTA, self.destino, sha(OTRA_PROVINCIA), cp=self.cp_con(None), indice=self.indice)
        self.assertIn("FICHERO_DE_OTRA_PROVINCIA", str(c.exception))

    def test_fichero_que_no_es_del_observatorio_falla_cerrado(self):
        html = b"<html>Error 503</html>"
        self.escribir_indice(sha(html))
        with self.sitio_con(html), self.assertRaises(SystemExit) as c, mock.patch.dict(os.environ, ENV):
            hc._bajar_espejo(RUTA, self.destino, sha(html), cp=self.cp_con(html), indice=self.indice)
        self.assertIn("FICHERO_ESPEJO_ILEGIBLE", str(c.exception))

    def test_huella_distinta_del_sitio_lleva_el_cuerpo_medido(self):
        class Resp:
            headers = {"Content-Type": "application/json"}
            def __init__(self): self.b = io.BytesIO(CAMBIADO)
            def read(self, n=-1): return self.b.read(n)
            def __enter__(self): return self
            def __exit__(self, *a): return False
        with mock.patch.object(hc.urllib.request, "urlopen", lambda *a, **k: Resp()), self.assertRaises(SystemExit) as c:
            hc._bajar("https://nazioenbehatokia.eus/" + RUTA, self.destino, SHA)
        m = str(c.exception)
        for parte in ("HUELLA_DISTINTA", f"bytes={len(CAMBIADO)}", "content-type=application/json", "primeros80=", sha(CAMBIADO), SHA):
            self.assertIn(parte, m)

    def _ejecutar(self, espejo):
        """Corre `ejecutar` real (paso A 2023) con todo lo demás simulado; `espejo` sustituye a `_bajar_espejo`."""
        vivo = []
        with mock.patch.object(hc, "requisitos", lambda *a, **k: []), \
                mock.patch.object(hc, "tabla_2023", lambda clave: Path(__file__)), \
                mock.patch.object(hc.subprocess, "run", lambda *a, **k: None), \
                mock.patch.object(hc, "_bajar_espejo", espejo), \
                mock.patch.object(hc, "_bajar", lambda url, *a, **k: vivo.append(url)), \
                mock.patch.object(hc, "_m06", lambda *a, **k: self.td / "m06.zip"), \
                mock.patch.object(hc, "_paso_a_2023", lambda *a, **k: 0):
            rc = hc.ejecutar("nac01", "01", "201911", self.td / "trabajo", self.td / "salida")
        return rc, vivo

    def test_ejecutar_pide_el_fichero_al_espejo_con_el_sha_fijado_y_no_toca_el_sitio(self):
        pedidos = []
        rc, vivo = self._ejecutar(lambda ruta, destino, esperado, **k: pedidos.append((ruta, esperado)))
        manifiesto = json.loads((ROOT / "motor/orchestracion/fuente_nazioenbehatokia.json").read_text(encoding="utf-8"))
        fijado = manifiesto["ficheros"][RUTA]["sha256"]
        self.assertTrue(fijado.startswith("922d77186460"), "el sha fijado no cambia")
        self.assertEqual((rc, pedidos), (0, [(RUTA, fijado)]))
        self.assertEqual([u for u in vivo if "nazioenbehatokia" in u], [], "ejecutar no baja el fichero del sitio por su cuenta")

    def test_control_negativo_si_el_espejo_falla_ejecutar_falla_sin_probar_el_sitio(self):
        def espejo(*a, **k):
            raise SystemExit("ESPEJO_R2_HUELLA_DISTINTA simulado")
        with self.assertRaises(SystemExit) as c:
            self._ejecutar(espejo)
        self.assertIn("ESPEJO_R2_HUELLA_DISTINTA", str(c.exception))


if __name__ == "__main__":
    unittest.main()

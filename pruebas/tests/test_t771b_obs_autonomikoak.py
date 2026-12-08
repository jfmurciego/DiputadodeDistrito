"""T-771 (B): historico_autonomico toma `sekzioa/<cca>-<AAAAMM>/<cpro>.json` de la copia fijada de R2 antes que del sitio vivo, con el sha256 del MANIFEST,
y comprueba la provincia. Sin R2 real: `r2` simulado (rc 0 baja, 4 no existe, 3 no se sabe)."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor"))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import historico_autonomico as ha  # noqa: E402
import historico_campana as hc  # noqa: E402

RUTA = "sekzioa/02-202602/22.json"  # Huesca (cpro 22)
BUENO = b'{"s": ["PP"], "f": ["f1"], "r": {"2200100001": [1000, 800, 790, [[0, 790]]]}}'
CAMBIADO = b'{"s": ["PP"], "f": ["f1"], "r": {"2200100001": [1000, 800, 790, [[0, 700]]]}}'
OTRA = b'{"s": ["PP"], "f": ["f1"], "r": {"4400100001": [1000, 800, 790, [[0, 790]]]}}'  # Teruel (cpro 44)
HTML = b"<html>error</html>"


def sha(b):
    return hashlib.sha256(b).hexdigest()


class ObsAutonomikoak(unittest.TestCase):
    def setUp(self):
        self.destino = Path(tempfile.mkdtemp()) / "obs" / RUTA
        self.sitio = []

    def r2(self, contenido, rc=0):
        def f(ruta, destino):
            if rc == 0:
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_bytes(contenido)
            return rc
        return f

    def sitio_con(self, contenido):
        def bajar(url, destino, esperado, headers=None):
            self.sitio.append(url)
            Path(destino).parent.mkdir(parents=True, exist_ok=True)
            Path(destino).write_bytes(contenido)
            if sha(contenido) != esperado:
                raise SystemExit(f"HUELLA_DISTINTA {url}: {sha(contenido)} != {esperado}")
            return Path(destino)
        return mock.patch.object(hc, "_bajar", bajar)

    def test_sitio_republicado_y_r2_bueno_usa_r2(self):
        with self.sitio_con(CAMBIADO):
            r = ha._bajar_obs(RUTA, self.destino, sha(BUENO), r2=self.r2(BUENO))
        self.assertEqual(r.read_bytes(), BUENO)
        self.assertEqual(self.sitio, [])

    def test_r2_con_otro_sha_falla_cerrado_sin_probar_el_sitio(self):
        with self.sitio_con(BUENO), self.assertRaises(SystemExit) as c:
            ha._bajar_obs(RUTA, self.destino, sha(BUENO), r2=self.r2(CAMBIADO))
        m = str(c.exception)
        self.assertIn("OBSERVATORIO_R2_HUELLA_DISTINTA", m)
        self.assertIn(sha(BUENO), m)
        self.assertIn(sha(CAMBIADO), m)
        self.assertEqual(self.sitio, [])
        self.assertFalse(self.destino.exists())

    def test_sin_objeto_y_sitio_republicado_falla_cerrado_con_mensaje(self):
        for rc in (4, 3):
            with self.sitio_con(CAMBIADO), self.assertRaises(SystemExit) as c:
                ha._bajar_obs(RUTA, self.destino, sha(BUENO), r2=self.r2(None, rc))
            m = str(c.exception)
            for parte in ("OBSERVATORIO_SIN_COPIA_VALIDA", RUTA, sha(BUENO), sha(CAMBIADO), f"rc {rc}"):
                self.assertIn(parte, m)

    def test_sin_objeto_y_sitio_igual_al_fijado_sigue_permitido(self):
        with self.sitio_con(BUENO):
            r = ha._bajar_obs(RUTA, self.destino, sha(BUENO), r2=self.r2(None, 4))
        self.assertEqual(r.read_bytes(), BUENO)
        self.assertEqual(len(self.sitio), 1)

    def test_fichero_de_otra_provincia_falla_cerrado_desde_r2_y_desde_el_sitio(self):
        with self.sitio_con(BUENO), self.assertRaises(SystemExit) as c:
            ha._bajar_obs(RUTA, self.destino, sha(OTRA), r2=self.r2(OTRA))
        self.assertIn("FICHERO_DE_OTRA_PROVINCIA", str(c.exception))
        self.assertIn("provincia pedida 22", str(c.exception))
        with self.sitio_con(OTRA), self.assertRaises(SystemExit) as c:
            ha._bajar_obs(RUTA, self.destino, sha(OTRA), r2=self.r2(None, 4))
        self.assertIn("FICHERO_DE_OTRA_PROVINCIA", str(c.exception))

    def test_fichero_ilegible_falla_cerrado(self):
        with self.sitio_con(BUENO), self.assertRaises(SystemExit) as c:
            ha._bajar_obs(RUTA, self.destino, sha(HTML), r2=self.r2(HTML))
        self.assertIn("FICHERO_ESPEJO_ILEGIBLE", str(c.exception))

    def test_sin_huella_en_el_manifest_falla_cerrado(self):
        with self.assertRaises(SystemExit) as c:
            ha._bajar_obs(RUTA, self.destino, None, r2=self.r2(BUENO))
        self.assertIn("SIN_HUELLA", str(c.exception))

    def test_mutacion_sin_el_control_de_sha_entraria_el_cambiado(self):
        """Control de mutación: con el sha del fichero cambiado como esperado SÍ pasa (lo que haría un lector sin huella fija)."""
        r = ha._bajar_obs(RUTA, self.destino, sha(CAMBIADO), r2=self.r2(CAMBIADO))
        self.assertEqual(json.loads(r.read_text())["r"]["2200100001"][3], [[0, 700]])


class ReagregacionControlaProvincia(unittest.TestCase):
    def test_el_bucle_de_provincias_llama_al_control(self):
        """shapely/geopandas no están en todos los entornos: se comprueba que la comprobación precede a leer_provincia en el bucle."""
        t = (ROOT / "motor/herramientas/reagregacion_autonomicas.py").read_text(encoding="utf-8")
        a, b = t.index("hc._comprobar_provincia(a.trabajo"), t.index("v = fnb.leer_provincia(json.loads(crudo))")
        self.assertLess(a, b)


if __name__ == "__main__":
    unittest.main()

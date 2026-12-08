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


def doc(ids, extra=None):
    r = {i: [1000, 800, 790, [[0, 790]]] for i in ids}
    r.update(extra or {})
    return json.dumps({"s": ["PP"], "f": ["f1"], "r": r}).encode()


class ControlDeProvincia(unittest.TestCase):
    """`comprobar_provincia_obs` aislada (sin geopandas): prefijo INE solo a ids de 10 cifras; CERA declarada; resto falla cerrado."""
    RIOJA = "sekzioa/17-202305/26.json"

    def falla(self, datos, ruta, codigo):
        with self.assertRaises(SystemExit) as c:
            ha.comprobar_provincia_obs(datos, ruta)
        self.assertTrue(str(c.exception).startswith(codigo), str(c.exception))
        return str(c.exception)

    def test_la_rioja_con_cera_como_pseudoseccion_pasa(self):
        d = doc(["2600100001", "2600100002"], {"cera": [0, 0, 998, [[0, 998]]]})
        self.assertEqual(ha.comprobar_provincia_obs(d, self.RIOJA), d)

    def test_fichero_de_otra_provincia_falla(self):
        m = self.falla(doc(["4400100001"]), self.RIOJA, "FICHERO_DE_OTRA_PROVINCIA")
        self.assertIn("provincia pedida 26", m)
        self.assertIn("['44']", m)

    def test_otra_provincia_mas_cera_sigue_fallando(self):
        self.falla(doc(["4400100001"], {"cera": [0, 0, 998, [[0, 998]]]}), self.RIOJA, "FICHERO_DE_OTRA_PROVINCIA")

    def test_mezcla_de_provincias_falla(self):
        self.falla(doc(["2600100001", "4400100001"]), self.RIOJA, "FICHERO_DE_OTRA_PROVINCIA")

    def test_solo_cera_sin_ninguna_seccion_real_falla(self):
        m = self.falla(doc([], {"cera": [0, 0, 998, [[0, 998]]]}), self.RIOJA, "FICHERO_DE_OTRA_PROVINCIA")
        self.assertIn("(ninguno)", m)

    def test_clave_desconocida_falla_cerrado(self):
        m = self.falla(doc(["2600100001"], {"exterior": [0, 0, 5, [[0, 5]]]}), self.RIOJA, "FICHERO_CON_CLAVES_DESCONOCIDAS")
        self.assertIn("exterior", m)

    def test_html_de_error_es_ilegible_con_bytes_y_primeros_bytes(self):
        m = self.falla(HTML, self.RIOJA, "FICHERO_ESPEJO_ILEGIBLE")
        self.assertIn("bytes=18", m)
        self.assertIn("primeros80", m)

    def test_acepta_ruta_de_fichero_como_en_bajar_obs(self):
        f = Path(tempfile.mkdtemp()) / "26.json"
        f.write_bytes(doc(["2600100001"]))
        self.assertEqual(ha.comprobar_provincia_obs(f, self.RIOJA), f)


class ReagregacionUsaElControl(unittest.TestCase):
    """Cableado: `procesar()` de reagregacion_autonomicas (con lo demás simulado, sin geopandas) pasa por el control con los bytes de la caché fijada
    (DDD_OBS_SOLO_CACHE=1, como en P77)."""
    def correr(self, contenido, control=None):
        import types
        import reagregacion_autonomicas as ra
        td = Path(tempfile.mkdtemp())
        obs = td / "obs"
        (obs / "hauteskundea").mkdir(parents=True)
        (obs / "sekzioa/17-202305").mkdir(parents=True)
        (obs / "hauteskundea/17-202305.json").write_bytes(b"{}")
        (obs / "sekzioa/17-202305/26.json").write_bytes(contenido)
        mapa = td / "mapa.csv"
        mapa.write_text("seccion,distrito\n2600100001,1\n", encoding="utf-8")
        a = types.SimpleNamespace(salida=td / "salida", trabajo=td)
        filas = [{"cod_ine": "17", "mes": "2023-05", "granularidad": "g", "completitud": "c"}]
        parches = [mock.patch.object(ra, "comunidades_oficiales", lambda *x, **k: False),
                   mock.patch.object(ra, "completar_composicion", lambda comp, v: (comp, [])),
                   mock.patch.object(ra, "total_autonomico", lambda d: {}),
                   mock.patch.dict("os.environ", {"DDD_OBS_SOLO_CACHE": "1"})]
        if control is not None:
            parches.append(mock.patch.object(ha, "comprobar_provincia_obs", control))
        for p in parches:
            p.start()
            self.addCleanup(p.stop)
        ra.procesar("aut17", filas, a, {"sekzioak": {"17-202305": 2023}}, {"26": {}}, {}, {}, {}, set(), mapa=(mapa, "x"))

    def test_fichero_de_otra_provincia_en_la_cache_falla_cerrado_en_procesar(self):
        with self.assertRaises(SystemExit) as c:
            self.correr(doc(["4400100001"]))
        self.assertIn("FICHERO_DE_OTRA_PROVINCIA", str(c.exception))
        self.assertIn("provincia pedida 26", str(c.exception))

    def test_mutacion_sin_la_llamada_al_control_no_falla_por_provincia(self):
        """Control de mutación: si `procesar` no llamara al control (aquí: control neutro), el fichero de otra provincia seguiría adelante y
        el fallo, si lo hay, ya no sería de provincia."""
        try:
            self.correr(doc(["4400100001"]), control=lambda datos, ruta: datos)
        except BaseException as exc:  # noqa: BLE001 - cualquier otro fallo posterior vale; lo que no debe salir es el de provincia
            self.assertNotIn("FICHERO_DE_OTRA_PROVINCIA", str(exc))


if __name__ == "__main__":
    unittest.main()

"""T-771 (A): contrastar_observatorio_2023 toma data/202307/sekzioa/<cpro>.json del espejo de R2 (clave y sha256) antes que del sitio vivo,
y `espejar` avisa sin sobrescribir el manifiesto si el sitio republicó (otro sha). Sin R2 real: `cp` simulado, como en T-769."""
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor"))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import contrastar_observatorio_2023 as co  # noqa: E402
import fuente_nazioenbehatokia as fn  # noqa: E402
import historico_campana as hc  # noqa: E402

RUTA = "data/202307/sekzioa/01.json"
BUENO = b'{"s": ["PSE-EE (PSOE)"], "f": ["f1"], "r": {"0100100001": [1000, 800, 790, [[0, 790]]]}}'
CAMBIADO = b'{"s": ["PSOE"], "f": ["f1"], "r": {"0100100001": [1000, 800, 790, [[0, 700]]]}}'
OTRA = b'{"s": ["PSOE"], "f": ["f1"], "r": {"0400100001": [1000, 800, 790, [[0, 790]]]}}'  # Almería
ENV = {"R2_BUCKET": "cubo", "R2_ACCOUNT_ID": "cuenta"}


def sha(b):
    return hashlib.sha256(b).hexdigest()


class ContrastarEspejoR2(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self.sitio = []
        self.escribir(BUENO)

    def escribir(self, fijado, indice=None):
        """Manifiesto (sha fijado) bajo una raíz temporal e índice de R2 con `indice` (por defecto el mismo sha)."""
        man = self.td / "motor/orchestracion/fuente_nazioenbehatokia.json"
        man.parent.mkdir(parents=True, exist_ok=True)
        man.write_text(json.dumps({"ficheros": {RUTA: {"bytes": 1, "sha256": sha(fijado)}}}), encoding="utf-8")
        self.indice = self.td / "fuentes_r2.json"
        self.indice.write_text(json.dumps({"fuentes": {f"nazioenbehatokia/{RUTA}": {
            "clave": f"arc-e/fuentes/nazioenbehatokia/data/202307/sekzioa/01_{sha(fijado)[:12]}.json",
            "sha256": sha(indice or fijado)}}}), encoding="utf-8")

    def cp_con(self, contenido):
        def cp(origen, destino, extra=None):
            if contenido is None:
                raise OSError("NoSuchKey")
            Path(destino).write_bytes(contenido)
        return cp

    def sitio_con(self, contenido):
        def bajar(url, destino, esperado, headers=None):
            self.sitio.append(url)
            Path(destino).parent.mkdir(parents=True, exist_ok=True)
            Path(destino).write_bytes(contenido)
            if sha(contenido) != esperado:
                raise SystemExit(f"HUELLA_DISTINTA {url}: {sha(contenido)} != {esperado}")
            return Path(destino)
        return mock.patch.object(hc, "_bajar", bajar)

    def leer(self, cp):
        with mock.patch.object(co, "ROOT", self.td), mock.patch.dict(os.environ, ENV):
            return co.observatorio("01", self.td / "cache", cp=cp, indice=self.indice)

    def test_sitio_republicado_y_espejo_bueno_usa_el_espejo(self):
        with self.sitio_con(CAMBIADO):
            d = self.leer(self.cp_con(BUENO))
        self.assertEqual(co.votos_obs(d), {"0100100001": {"PSE-EE (PSOE)": 790}})
        self.assertEqual(self.sitio, [], "con el espejo bueno no se toca el sitio vivo")

    def test_espejo_con_otro_sha_falla_cerrado_sin_probar_el_sitio(self):
        with self.sitio_con(BUENO), self.assertRaises(SystemExit) as c:
            self.leer(self.cp_con(CAMBIADO))
        self.assertIn("ESPEJO_R2_HUELLA_DISTINTA", str(c.exception))
        self.assertEqual(self.sitio, [])

    def test_sin_espejo_y_sitio_republicado_falla_cerrado(self):
        with self.sitio_con(CAMBIADO), self.assertRaises(SystemExit) as c:
            self.leer(self.cp_con(None))
        self.assertIn("ESPEJO_SIN_COPIA_VALIDA", str(c.exception))

    def test_fichero_de_otra_provincia_falla_cerrado(self):
        self.escribir(OTRA)
        with self.sitio_con(BUENO), self.assertRaises(SystemExit) as c:
            self.leer(self.cp_con(OTRA))
        self.assertIn("FICHERO_DE_OTRA_PROVINCIA", str(c.exception))
        self.assertIn("provincia pedida 01", str(c.exception))

    def test_control_positivo_sin_espejo_y_sitio_igual_al_fijado(self):
        with self.sitio_con(BUENO):
            d = self.leer(self.cp_con(None))
        self.assertEqual(len(self.sitio), 1)
        self.assertIn("r", d)

    def test_mutacion_leer_el_sitio_directo_haria_pasar_el_cambiado(self):
        """Control de mutación: sin la función común, el contenido republicado entraría; con ella no."""
        with self.sitio_con(CAMBIADO):
            self.assertEqual(co.votos_obs(json.loads(CAMBIADO))["0100100001"], {"PSOE": 700})  # lo que habría entrado
            with self.assertRaises(SystemExit):
                self.leer(self.cp_con(None))


class ComoScript(unittest.TestCase):
    def test_importa_historico_campana_sin_pythonpath(self):
        """Lanzado como script (sys.path[0] = motor/herramientas, sin PYTHONPATH=motor) el lector debe poder importar historico_campana."""
        import subprocess
        c = ("import sys; sys.path.insert(0, 'motor/herramientas'); import contrastar_observatorio_2023; "
             "import historico_campana; print('ok')")
        r = subprocess.run([sys.executable, "-I", "-c", c], cwd=ROOT, capture_output=True, text=True, env={"PATH": os.environ.get("PATH", "")})
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "ok"), r.stderr[-400:])


class EspejarAvisaSinSobrescribir(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self.manifiesto = self.td / fn.SALIDA
        self.manifiesto.parent.mkdir(parents=True, exist_ok=True)
        self.vigente = {"ficheros": {"data/202307/sekzioa/01.json": {"bytes": 1, "sha256": "a" * 64},
                                     "data/202307/sekzioa/02.json": {"bytes": 1, "sha256": "b" * 64}}}
        self.manifiesto.write_text(json.dumps(self.vigente), encoding="utf-8")

    def correr(self, nuevo, *extra):
        out = io.StringIO()
        with mock.patch.object(fn, "ROOT", self.td), mock.patch.object(fn, "espejar", lambda d: nuevo), \
                mock.patch.object(fn, "contrastar", lambda d: {}), redirect_stdout(out):
            rc = fn.main(["espejar", "--destino", str(self.td / "d"), *extra])
        return rc, out.getvalue()

    def nuevo(self, sha01):
        return {"ficheros": {"data/202307/sekzioa/01.json": {"bytes": 2, "sha256": sha01},
                             "data/202307/sekzioa/02.json": {"bytes": 1, "sha256": "b" * 64}}}

    def test_sitio_republicado_avisa_y_no_sobrescribe(self):
        rc, salida = self.correr(self.nuevo("c" * 64))
        self.assertEqual(rc, 2)
        self.assertIn("AVISO_HUELLAS_DISTINTAS 1", salida)
        self.assertIn("data/202307/sekzioa/01.json", salida)
        self.assertEqual(json.loads(self.manifiesto.read_text(encoding="utf-8")), self.vigente)

    def test_sin_cambios_regenera_como_antes(self):
        rc, _ = self.correr(self.nuevo("a" * 64))
        self.assertEqual(rc, 0)

    def test_aceptar_huellas_nuevas_escribe(self):
        rc, _ = self.correr(self.nuevo("c" * 64), "--aceptar-huellas-nuevas")
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(self.manifiesto.read_text(encoding="utf-8"))["ficheros"]["data/202307/sekzioa/01.json"]["sha256"], "c" * 64)


if __name__ == "__main__":
    unittest.main()

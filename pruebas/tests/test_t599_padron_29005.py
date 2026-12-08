# VERSIÓN: 1.0.3
# CAMBIOS: 1.0.3: T-599 (ensayo 47727356252): subir_fuentes_r2 1.3.1 toma el 29005 de su release aunque no tenga MANIFIESTO.json (el real solo trae el asset) y comprueba la huella del índice; +2 pruebas. 1.0.2: T-599 2e (D-198): huella nueva del 29005 (el INE cambió la tabla), huella de T-364 como histórica, lector con BOM y control de identidad de las cinco tablas (skip declarado sin los insumos). 1.0.1 (T-747c): el índice real trae también 65034.csv.zip como pieza opcional (5 piezas, 4 sin 29005); `subir_fuentes_r2.py` 1.3.0 con copia de la 1.2.0. 1.0.0: fichero nuevo (T-599, PR2d): 29005.csv en el índice de fuentes y en el grupo `padron` de P76, release de espejo propio y guion del Mac.
# ANTERIOR: archivo/legacy/tests/test_t599_padron_29005_v1.0.2_20261207.py
"""T-599 PR2d: `29005.csv` (padrón municipal del INE) en `motor/orchestracion/fuentes_r2.json`, en `subir_fuentes_r2.py` 1.2.0 y su guion del Mac.

Los valores esperados (url, sha256, bytes, clave, tag) son literales del encargo y de archivo/docs/ESTUDIOS/T364_POBLACION_SECCION_INTERPOLADA/SHA256SUMS.txt, no los del código bajo prueba.
"""
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import subir_fuentes_r2 as S  # noqa: E402
from tests.test_t670_subir_fuentes_r2 import R2Falso, Descargas, sha  # noqa: E402
from tests.test_t691_espejo_censo2011 import FAKE_CURL, FAKE_GH  # noqa: E402

URL = "https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/29005.csv"
SHA = "82ec11d6a428cd6605e57f4e3580e5b2940edce6a2317d11fd1f78538382dd3a"
BYTES = 28262006
CLAVE = "arc-e/fuentes/ine/29005_82ec11d6a428.csv"
SHA_T364 = "8d568dbb14ba1e6cd9d5d3f7db6516842806ce3ba4bdf52938482d2adca50635"
BYTES_T364 = 27348525
TAG = "fuente-ine-padron-29005"
DIR = ROOT / "archivo" / "docs" / "ESTUDIOS" / "T599_ESPEJO_PADRON_29005"
SH = (DIR / "espejo_mac.sh").read_text(encoding="utf-8")
FUENTES = json.loads((ROOT / "motor/orchestracion" / "fuentes_r2.json").read_text(encoding="utf-8"))["fuentes"]


class IndiceYGrupo(unittest.TestCase):
    # foto: 2026-12-06 la huella de T-364 es histórica por definición (medida el 16-11, ya no cambia)
    def test_la_huella_de_t364_queda_como_historica(self):
        h = FUENTES["29005.csv"]["huella_historica"]
        self.assertEqual((h["sha256"], h["bytes"]), (SHA_T364, BYTES_T364))
        self.assertNotEqual(FUENTES["29005.csv"]["sha256"], SHA_T364)

    def test_la_ficha_del_indice(self):
        f = FUENTES["29005.csv"]
        self.assertEqual((f["origen_url"], f["sha256"], f["bytes"], f["clave"]), (URL, SHA, BYTES, CLAVE))
        self.assertEqual(f["licencia"]["estado"], "sin acreditar")

    def test_el_grupo_padron_la_toma_y_no_la_exige(self):
        piezas = {p.nombre: p for p in S.seleccionar_piezas({"fuentes": FUENTES})}
        self.assertEqual(piezas["29005.csv"].url, URL)
        self.assertEqual(len(piezas), 5)  # T-747c: 30832, las dos del Censo 2011, 29005 y 65034.csv.zip
        sin = {k: v for k, v in FUENTES.items() if k != "29005.csv"}
        self.assertEqual(len(S.seleccionar_piezas({"fuentes": sin})), 4)  # un índice sin ella sigue valiendo
        con_falta = {k: v for k, v in FUENTES.items() if v.get("origen_url") != S.URLS_PADRON[1]}
        with self.assertRaises(S.FuentesError):  # lo obligatorio sigue siendo obligatorio
            S.seleccionar_piezas({"fuentes": con_falta})

    def test_cada_asset_va_a_su_release(self):
        self.assertEqual(S.tag_de("29005.csv"), TAG)
        self.assertEqual(S.tag_de("cartografia_censo2011_nacional.zip"), "fuente-ine-censo2011-2011")
        self.assertEqual(S.RELEASE_TAG, "fuente-ine-censo2011-2011")

    def test_cabecera_1_3_1_con_copia_anterior(self):
        txt = (ROOT / "motor/herramientas" / "subir_fuentes_r2.py").read_text(encoding="utf-8")
        self.assertIn("VERSIÓN: 1.3.1", txt)
        self.assertIn("ANTERIOR: archivo/legacy/herramientas/subir_fuentes_r2_v1.3.0_20261207.py", txt)
        if (ROOT / "archivo/legacy/herramientas").is_dir():  # la imagen Docker de CI no lleva archivo/legacy/herramientas
            self.assertTrue((ROOT / "archivo/legacy/herramientas/subir_fuentes_r2_v1.3.0_20261207.py").is_file())


class Releases:
    """Sustituto de urlopen para varios releases: tag -> (assets, manifiesto)."""

    def __init__(self, por_tag):
        self.por_tag, self.llamadas = por_tag, []

    def __call__(self, url, cabeceras=None):
        self.llamadas.append(url)
        m = re.search(r"/releases/tags/([^/]+)$", url)
        if m:
            if m.group(1) not in self.por_tag:
                raise urllib.error.HTTPError(url, 404, "no", None, None)
            assets, man = self.por_tag[m.group(1)]
            lista = [{"name": n, "browser_download_url": f"https://dl.falso/{m.group(1)}/{n}"} for n in assets]
            if man is not None:
                lista.append({"name": "MANIFIESTO.json", "browser_download_url": f"https://dl.falso/{m.group(1)}/MANIFIESTO.json"})
            return io.BytesIO(json.dumps({"assets": lista}).encode())
        tag, nombre = url.split("/")[-2:]
        assets, man = self.por_tag[tag]
        return io.BytesIO(json.dumps(man).encode() if nombre == "MANIFIESTO.json" else assets[nombre])


CONT = b"Municipios;Periodo;Total\n28079;2023;3000000\n"


class P76Padron(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pieza = S.Pieza("29005.csv", "arc-e/fuentes/ine/29005_prueba.csv", sha(CONT), len(CONT), URL)
        self.ine = Descargas({URL: CONT})
        self.r2 = R2Falso()

    def correr(self, rel):
        return S.subir_faltantes([self.pieza], self.r2, Path(self.tmp.name) / "w", self.ine, release=S.ReleasesEspejo(abrir=rel))

    def man(self, **cambios):
        return {"piezas": [dict({"asset": "29005.csv", "sha256": sha(CONT), "bytes": len(CONT)}, **cambios)]}

    def test_sube_desde_su_release_sin_ir_al_ine_ni_mirar_el_del_censo(self):
        rel = Releases({TAG: ({"29005.csv": CONT}, self.man())})
        inf = self.correr(rel)
        self.assertEqual((inf.codigo, inf.cuenta("subida")), (0, 1))
        self.assertEqual(self.ine.pedidas, [])
        self.assertEqual(self.r2.objetos["arc-e/fuentes/ine/29005_prueba.csv"], (len(CONT), sha(CONT)))
        self.assertTrue(all(TAG in u for u in rel.llamadas))

    def test_manifiesto_con_otra_huella_para_con_3_y_cita_su_release(self):
        inf = self.correr(Releases({TAG: ({"29005.csv": CONT}, self.man(sha256="0" * 64))}))
        self.assertEqual(inf.codigo, 3)
        self.assertEqual((self.r2.puestos, self.ine.pedidas), ([], []))
        detalle = inf.resultados[0].detalle
        self.assertIn("D-198", detalle)
        self.assertIn(TAG, detalle)

    def test_fichero_del_release_distinto_del_manifiesto_para_con_3(self):
        inf = self.correr(Releases({TAG: ({"29005.csv": CONT + b"x"}, self.man())}))
        self.assertEqual(inf.codigo, 3)
        self.assertEqual(self.r2.puestos, [])

    def test_release_sin_manifiesto_se_toma_igual_y_no_va_al_ine(self):
        """El release real solo tiene el asset 29005.csv (sin MANIFIESTO.json): antes P76 iba al INE y fallaba en TLS."""
        inf = self.correr(Releases({TAG: ({"29005.csv": CONT}, None)}))
        self.assertEqual((inf.codigo, inf.cuenta("subida")), (0, 1))
        self.assertEqual(self.ine.pedidas, [])
        self.assertEqual(self.r2.objetos["arc-e/fuentes/ine/29005_prueba.csv"], (len(CONT), sha(CONT)))

    def test_release_sin_manifiesto_con_otro_contenido_no_sube_ni_va_al_ine(self):
        inf = self.correr(Releases({TAG: ({"29005.csv": CONT + b"x"}, None)}))
        self.assertEqual(inf.codigo, 3)
        self.assertEqual((self.r2.puestos, self.ine.pedidas), ([], []))
        self.assertIn("D-198", inf.resultados[0].detalle)

    def test_sin_release_vuelve_al_ine_como_antes(self):
        inf = self.correr(Releases({}))
        self.assertEqual((inf.codigo, inf.cuenta("subida")), (0, 1))
        self.assertEqual(self.ine.pedidas, [URL])


DATO = b"Municipios;Periodo;Total\n28079;2023;3000001\n"


@unittest.skipUnless(shutil.which("shasum") and shutil.which("sh"), "hace falta shasum y sh")
class GuionMac(unittest.TestCase):
    def test_valores_del_guion_son_los_del_indice_y_los_de_p76(self):
        for v in (URL, SHA, str(BYTES), f'TAG="{TAG}"', f'REPO="{S.REPOSITORIO}"'):
            self.assertIn(v, SH)
        self.assertIn("VERSIÓN: 1.0.1", SH)
        self.assertIn("ANTERIOR: archivo/legacy/espejo_padron29005_mac_t599_v1.0.0_20261206.sh", SH)
        self.assertNotRegex(SH, r"(?i)clobber|-X PATCH|-X DELETE|-X PUT")
        for c in ("NO_DETERMINISTA", "HUELLA_DISTINTA_DEL_INDICE", "ASSET_DISTINTO_DEL_INDICE", "ASSET_DISTINTO_DEL_MANIFIESTO", "ESPEJO_ES_HTML"):
            self.assertIn(c, SH)

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.bin, self.fake, self.home = self.tmp / "bin", self.tmp / "fake", self.tmp / "home"
        for d in (self.bin, self.fake, self.home):
            d.mkdir()
        for nombre, cuerpo in (("curl", FAKE_CURL), ("gh", FAKE_GH)):
            (self.bin / nombre).write_text(cuerpo)
            (self.bin / nombre).chmod(0o755)
        texto = SH.replace(URL, "https://ine.falso/29005.csv").replace(SHA, sha(DATO)).replace(str(BYTES), str(len(DATO)))
        self.script = self.tmp / "f.sh"
        self.script.write_text(texto)
        (self.fake / "data_29005.csv").write_bytes(DATO)
        (self.fake / "existentes").write_text("")
        (self.fake / "publicado").write_text("")
        self.nuevo = self.home / "ddd-espejo-padron29005" / "nuevo"

    def correr(self, *args):
        env = {"PATH": f"{self.bin}:/usr/bin:/bin", "HOME": str(self.home), "FAKE": str(self.fake)}
        return subprocess.run(["sh", str(self.script), *args], capture_output=True, text=True, env=env, timeout=60)

    def posts(self):
        p = self.fake / "posts"
        return [u.rsplit("name=", 1)[-1] for u in p.read_text().split()] if p.exists() else []

    def test_solo_bajar_dos_veces_y_manifiesto_sin_tocar_el_release(self):
        r = self.correr("--solo-bajar")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertEqual(int((self.fake / "n_29005.csv").read_text()), 2)
        self.assertEqual(self.posts(), [])
        m = json.loads((self.nuevo / "MANIFIESTO.json").read_text())
        self.assertEqual([(p["asset"], p["sha256"], p["bytes"]) for p in m["piezas"]], [("29005.csv", sha(DATO), len(DATO))])
        self.assertIn("== FIN ==", r.stdout)

    def test_huella_distinta_para_conserva_el_fichero_y_no_sube(self):
        (self.fake / "data_29005.csv").write_bytes(DATO + b"!")
        r = self.correr()
        self.assertEqual(r.returncode, 1)
        self.assertIn("HUELLA_DISTINTA_DEL_INDICE", r.stderr)
        self.assertEqual((self.nuevo / "29005.csv").read_bytes(), DATO + b"!")
        self.assertIn(sha(DATO + b"!"), (self.nuevo / "diagnostico_HUELLA_DISTINTA_DEL_INDICE.txt").read_text())
        self.assertEqual(self.posts(), [])

    def test_si_las_dos_descargas_difieren_conserva_las_dos(self):
        (self.fake / "data_29005.csv_2").write_bytes(DATO[:-1] + b"X")
        r = self.correr("--solo-bajar")
        self.assertEqual(r.returncode, 1)
        self.assertIn("NO_DETERMINISTA", r.stderr)
        self.assertEqual((self.nuevo / "29005.csv.2").read_bytes(), DATO[:-1] + b"X")
        self.assertFalse((self.nuevo / "MANIFIESTO.json").exists())

    def test_sube_la_tabla_y_el_manifiesto_con_el_token_sin_salto_de_linea(self):
        r = self.correr()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.posts(), ["29005.csv", "MANIFIESTO.json"])
        self.assertEqual((self.fake / "stdin_last").read_bytes(), b"Authorization: Bearer tok")

    def test_repetir_con_todo_en_el_release_no_baja_ni_sube(self):
        (self.fake / "existentes").write_text(f"29005.csv 1 {len(DATO)} sha256:{sha(DATO)}\nMANIFIESTO.json 3 10 -\n")
        (self.fake / "publicado").write_text(json.dumps({"piezas": [{"asset": "29005.csv", "sha256": sha(DATO)}]}))
        r = self.correr()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.posts(), (self.fake / "n_29005.csv").exists()), ([], False))

    def test_asset_del_release_con_otra_huella_para_sin_tocar_nada(self):
        (self.fake / "existentes").write_text(f"29005.csv 1 {len(DATO)} sha256:{'0' * 64}\n")
        r = self.correr()
        self.assertEqual(r.returncode, 1)
        self.assertIn("ASSET_DISTINTO_DEL_INDICE", r.stderr)
        self.assertEqual(self.posts(), [])

    def test_argumento_raro_falla(self):
        self.assertEqual(self.correr("--borrar").returncode, 1)


if __name__ == "__main__":
    unittest.main()


class LectorYControlDeIdentidad(unittest.TestCase):
    """T-599 2e: la tabla nueva trae BOM UTF-8; el lector la lee sin tocar el fichero. El control de identidad (D-198) exige que las
    tablas por época con la tabla nueva den el MISMO sha256 que las de T-364 (README «Tablas completas», herramienta 1.2.0)."""

    TABLAS = {"2011-11": "45aa3552592a8819beab26b2a885551fbe1e8ccba0ec68ac3ccbb7621f0496a3",
              "2015-12": "7d8a67dccaca7dd87fbde6bec8b4a13abed808dd8c028a6a429e00324c7909b3",
              "2016-06": "6941ae4af6b8b58ef31dfd7e1aca56d10632b864d59b8b92c55e3838100cd9a5",
              "2019-04": "55048fe207e6ddc97653aa237f700bfa42800846848682aa59d17119f60677e7",
              "2019-11": "aef26748a31f9500efa8d9c30f9cf7b2e3a7312c41d214906a96141454acf56d"}

    def test_el_lector_acepta_bom_y_crlf(self):
        import poblacion_seccion_historica as P
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "29005.csv"
            f.write_bytes("\ufeffMunicipios;Sexo;Periodo;Total\r\n44001 Ababuj;Total;2020;80\r\n44001 Ababuj;Total;2026;81\r\n44001 Ababuj;Hombres;2020;40\r\n".encode("utf-8"))
            self.assertEqual(P.leer_oficial(f, [2020]), {2020: {"44001": 80}})

    @unittest.skipUnless(__import__("os").environ.get("DDD_CONTROL_T364_DIR"),
                         "control de identidad T-599 2e: define DDD_CONTROL_T364_DIR con 29005.csv (82ec11d6…), 30832.csv, indicadores_seccion_censal_csv.zip y seccionado_AAAA.zip (de R2/CI o del Mac)")
    # foto: 2026-12-06 los sha256 de las cinco tablas son los de T-364 (README), no del contrato vivo
    def test_las_cinco_tablas_dan_el_sha256_de_t364(self):
        import os
        d = Path(os.environ["DDD_CONTROL_T364_DIR"])
        self.assertEqual(sha((d / "29005.csv").read_bytes()), SHA)  # falla cerrado: sin la huella del índice no hay control
        with tempfile.TemporaryDirectory() as out:
            r = subprocess.run([sys.executable, "-I", str(ROOT / "motor/herramientas" / "poblacion_seccion_historica.py"),
                                "--atlas", str(d / "30832.csv"), "--censo", str(d / "indicadores_seccion_censal_csv.zip"), "--oficial", str(d / "29005.csv"),
                                "--seccionados", str(d), "--sumas", str(ROOT / "archivo/docs/ESTUDIOS/T357_PADRON_SECCION_2011_2020/SHA256SUMS.txt"),
                                str(ROOT / "archivo/docs/ESTUDIOS/T364_POBLACION_SECCION_INTERPOLADA/SHA256SUMS.txt"), "--salida", out],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[-800:])
            real = {e: sha((Path(out) / f"poblacion_seccion_{e}.csv").read_bytes()) for e in self.TABLAS}
        self.assertEqual(real, self.TABLAS, "el INE habría revisado datos antiguos: PARAR e informar al propietario (D-198)")

# VERSIÓN: 1.0.1
# CAMBIOS: 1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
# CAMBIOS: 1.0.0: fichero nuevo (T-711): espejo único con un índice falso (faltan unas piezas y otras no; una huella no coincide), ensayo en seco con los índices reales y el guion del Mac ejecutado con `gh` falso.
# ANTERIOR: ninguna (fichero nuevo)
"""T-711: motor/herramientas/espejo_unico.py y los guiones de archivo/docs/ESTUDIOS/T711_ESPEJO_UNICO.

Los valores esperados salen de literales de la prueba (cuerpos y sha256 calculados aquí con hashlib sobre texto escrito a mano), no del código bajo prueba.
"""
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
from herramientas import espejo_ine_ogc as esp  # noqa: E402
from herramientas import espejo_unico as U  # noqa: E402
from herramientas import subir_fuentes_r2 as S  # noqa: E402

DIR = ROOT / "archivo" / "docs" / "ESTUDIOS" / "T711_ESPEJO_UNICO"
MAC = DIR / "espejo_mac.sh"
WIN = DIR / "espejo_windows.ps1"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def prov(cpro: str, ts: str = "2026-12-03T10:00:00Z", extra: str = "") -> bytes:
    return ('{"type":"FeatureCollection","timeStamp":"%s","numberMatched":1,"numberReturned":1,"features":[{"type":"Feature","properties":{"CPRO":"%s"%s}}]}' % (ts, cpro, extra)).encode()


# Forma canónica escrita a mano (claves ordenadas, sin timeStamp): la huella normalizada esperada de prov("02")
CANON_02 = b'{"features":[{"properties":{"CPRO":"02"},"type":"Feature"}],"numberMatched":1,"numberReturned":1,"type":"FeatureCollection"}'
NORMALIZADA_02 = sha(CANON_02)
URL_IND, URL_CAR = S.URLS_PADRON[1], S.URLS_PADRON[2]
IND, CAR = b"zip-indicadores-2011", b"zip-cartografia-2011"
A_IND, A_CAR = "indicadores_seccion_censal_csv.zip", "cartografia_censo2011_nacional.zip"
TAG25, TAG23, TAGC = "fuente-ine-ogc-secciones-2025", "fuente-ine-ogc-secciones-2023", "fuente-ine-censo2011-2011"


def url_ogc(ed: int, cpro: str) -> str:
    return f"https://ine.test/ogc/{ed}/{cpro}"


class EntornoFalso(U.Entorno):
    """Sustituye a gh, curl y el reloj: guarda lo que se sube y deja el release como lo dejaría GitHub."""

    def __init__(self, releases, origen):
        self.releases = releases  # tag -> {"id", "assets": {nombre: {"id","size","digest","datos"}}}
        self.origen = origen  # url -> [bytes de la 1.ª descarga, de la 2.ª, ...]
        self.vistas = {}
        self.subidas, self.creados, self.descargas = [], [], []

    def gh_json(self, args):
        tag = args[0].rsplit("/", 1)[-1]
        rel = self.releases.get(tag)
        if rel is None:
            return None
        return {"id": rel["id"], "assets": [{"name": n, "id": a["id"], "size": a["size"], "digest": a.get("digest")} for n, a in rel["assets"].items()]}

    def gh_fichero(self, args, destino):
        ident = int(args[0].rsplit("/", 1)[-1])
        for rel in self.releases.values():
            for a in rel["assets"].values():
                if a["id"] == ident:
                    destino.write_bytes(a["datos"])
                    return
        raise AssertionError("asset desconocido")

    def descargar_una(self, url, destino, max_seg):
        lista = self.origen[url]
        i = self.vistas.get(url, 0)
        self.vistas[url] = i + 1
        self.descargas.append(url)
        destino.write_bytes(lista[min(i, len(lista) - 1)])
        return True

    def dormir(self, seg):
        pass

    def crear_release(self, tag, cuerpo):
        self.creados.append(tag)
        self.releases[tag] = {"id": 900 + len(self.creados), "assets": {}}
        return self.releases[tag]["id"]

    def subir(self, rel_id, ruta, asset, tipo):
        tag = next(t for t, r in self.releases.items() if r["id"] == rel_id)
        assert asset not in self.releases[tag]["assets"], "sobrescribiría " + asset
        datos = Path(ruta).read_bytes()
        self.subidas.append((tag, asset, datos))
        self.releases[tag]["assets"][asset] = {"id": 5000 + len(self.subidas), "size": len(datos), "digest": sha(datos), "datos": datos}


def asset(datos: bytes, ident: int) -> dict:
    return {"id": ident, "size": len(datos), "digest": sha(datos), "datos": datos}


class Mundo:
    """Índices falsos: 2025 completa y subida; 2023 con 01 subida y 02 por subir; Censo 2011 con indicadores subidos y cartografía por subir."""

    def __init__(self, tmp: Path, sha_carto: str = None, origen_02=None, release_23_manifiesto=None, release_c_manifiesto=None):
        self.raiz = tmp / "raiz"
        (self.raiz / "motor/orchestracion").mkdir(parents=True)
        p01_25, p02_25, p01_23 = prov("01", "t25"), prov("02", "t25"), prov("01")
        ogc = {"schema": "ddd-espejo-ine-ogc/1.3", "repositorio": "o/r", "release_tag": TAG25, "edicion": 2025, "piezas": [
            {"cpro": "01", "asset": "secciones_2025_01.geojson", "url": url_ogc(2025, "01"), "sha256": sha(p01_25), "bytes": len(p01_25), "sha256_normalizado": None},
            {"cpro": "02", "asset": "secciones_2025_02.geojson", "url": url_ogc(2025, "02"), "sha256": sha(p02_25), "bytes": len(p02_25), "sha256_normalizado": None}],
            "ediciones_adicionales": [{"edicion": 2023, "release_tag": TAG23, "piezas": [
                {"cpro": "01", "asset": "secciones_2023_01.geojson", "url": url_ogc(2023, "01"), "sha256": sha(p01_23), "bytes": len(p01_23), "sha256_normalizado": None},
                {"cpro": "02", "asset": "secciones_2023_02.geojson", "url": url_ogc(2023, "02"), "sha256": None, "bytes": None, "sha256_normalizado": None}]}]}
        fuentes = {"fuentes": {
            "tabla30832.csv": {"clave": "arc-e/fuentes/ine/t.csv", "sha256": "a" * 64, "bytes": 3, "origen_url": S.URLS_PADRON[0]},
            A_IND: {"clave": "arc-e/fuentes/ine/i.zip", "sha256": sha(IND), "bytes": len(IND), "origen_url": URL_IND},
            A_CAR: {"clave": "fuentes/ine/2011/c.zip", "sha256": sha_carto or sha(CAR), "bytes": len(CAR), "origen_url": URL_CAR}}}
        (self.raiz / "motor/orchestracion" / "espejo_ine_ogc_secciones.json").write_text(json.dumps(ogc), encoding="utf-8")
        (self.raiz / "motor/orchestracion" / "fuentes_r2.json").write_text(json.dumps(fuentes), encoding="utf-8")
        releases = {
            TAG25: {"id": 1, "assets": {"secciones_2025_01.geojson": asset(p01_25, 11), "secciones_2025_02.geojson": asset(p02_25, 12)}},
            TAG23: {"id": 2, "assets": {"secciones_2023_01.geojson": asset(p01_23, 21)}},
            TAGC: {"id": 3, "assets": {A_IND: asset(IND, 31)}},
        }
        man25 = {"edicion": 2025, "piezas": [{"cpro": c, "asset": f"secciones_2025_{c}.geojson", "sha256": sha(b), "bytes": len(b)} for c, b in (("01", p01_25), ("02", p02_25))]}
        for tag, man in ((TAG25, man25), (TAG23, release_23_manifiesto), (TAGC, release_c_manifiesto)):
            if man is not None:
                releases[tag]["assets"]["MANIFIESTO.json"] = asset(json.dumps(man).encode(), 90 + releases[tag]["id"])
        self.env = EntornoFalso(releases, {url_ogc(2023, "02"): origen_02 or [prov("02")], URL_CAR: [CAR], URL_IND: [IND]})
        self.tmp = tmp

    def correr(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            codigo = U.main([*args, "--trabajo", str(self.tmp / "trabajo")], env=self.env, raiz=self.raiz)
        return codigo, out.getvalue(), err.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self._d = tempfile.TemporaryDirectory()
        self.tmp = Path(self._d.name)
        self.addCleanup(self._d.cleanup)


class EnSeco(Base):
    def test_con_el_indice_real_lista_las_106_piezas_que_faltan_y_nada_mas(self):
        ogc = esp.cargar_indice()
        p25 = {p["asset"]: asset(b"x", 100 + i) for i, p in enumerate(ogc["piezas"])}
        env = EntornoFalso({TAG25: {"id": 1, "assets": p25}}, {})  # 2025 completa en el release; 2023, 2024 y Censo 2011 sin release
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(U.main(["--en-seco", "--trabajo", str(self.tmp)], env=env), 0)
        faltan = [l.split()[1:] for l in out.getvalue().splitlines() if l.startswith("FALTA ")]
        self.assertEqual(len(faltan), 106)  # 52 + 52 + 2 (literal: 52 provincias de dos ediciones y las dos piezas del Censo 2011)
        self.assertEqual(sorted({t for t, _ in faltan}), ["fuente-ine-censo2011-2011", TAG23, "fuente-ine-ogc-secciones-2024"])
        self.assertEqual({a for t, a in faltan if t == TAG23}, {f"secciones_2023_{n:02d}.geojson" for n in range(1, 53)})
        self.assertEqual({a for t, a in faltan if t == "fuente-ine-ogc-secciones-2024"}, {f"secciones_2024_{n:02d}.geojson" for n in range(1, 53)})
        self.assertEqual({a for t, a in faltan if t == "fuente-ine-censo2011-2011"}, {A_IND, A_CAR})
        self.assertFalse(any("2025" in a for _, a in faltan))
        self.assertNotIn("30832", out.getvalue())  # la tabla dinámica no va por release
        self.assertIn("EN SECO: faltan 106 piezas", out.getvalue())
        self.assertEqual((env.subidas, env.creados, env.descargas), ([], [], []))

    def test_con_un_indice_falso_lista_solo_lo_que_falta(self):
        m = Mundo(self.tmp)
        codigo, out, _ = m.correr("--en-seco")
        self.assertEqual(codigo, 0)
        self.assertEqual([l for l in out.splitlines() if l.startswith("FALTA ")], [f"FALTA {TAG23} secciones_2023_02.geojson", f"FALTA {TAGC} {A_CAR}"])
        self.assertEqual((m.env.subidas, m.env.descargas), ([], []))

    def test_solo_un_release(self):
        m = Mundo(self.tmp)
        _, out, _ = m.correr("--en-seco", "--solo", TAGC)
        self.assertEqual([l for l in out.splitlines() if l.startswith("FALTA ")], [f"FALTA {TAGC} {A_CAR}"])
        codigo, _, err = m.correr("--en-seco", "--solo", "fuente-que-no-existe")
        self.assertEqual(codigo, 1)
        self.assertIn("TAG_DESCONOCIDO", err)


class Subida(Base):
    def test_baja_dos_veces_lo_que_falta_sube_solo_eso_y_el_manifiesto_con_las_dos_huellas(self):
        m = Mundo(self.tmp)
        codigo, out, err = m.correr()
        self.assertEqual(codigo, 0, err)
        self.assertEqual([(t, a) for t, a, _ in m.env.subidas], [(TAG23, "secciones_2023_02.geojson"), (TAG23, "MANIFIESTO.json"), (TAGC, A_CAR), (TAGC, "MANIFIESTO.json")])
        self.assertEqual(m.env.vistas[url_ogc(2023, "02")], 2)  # dos descargas
        self.assertEqual(m.env.vistas[URL_CAR], 2)
        self.assertNotIn(URL_IND, m.env.vistas)  # lo que el release ya tiene no se baja otra vez
        man23 = json.loads(next(d for t, a, d in m.env.subidas if t == TAG23 and a == "MANIFIESTO.json"))
        self.assertEqual(man23["edicion"], 2023)
        p02 = next(p for p in man23["piezas"] if p["cpro"] == "02")
        self.assertEqual((p02["sha256"], p02["sha256_normalizado"], p02["bytes"]), (sha(prov("02")), NORMALIZADA_02, len(prov("02"))))
        manc = json.loads(next(d for t, a, d in m.env.subidas if t == TAGC and a == "MANIFIESTO.json"))
        self.assertEqual({p["asset"]: p["sha256"] for p in manc["piezas"]}, {A_IND: sha(IND), A_CAR: sha(CAR)})
        # un único bloque RESUMEN con las 6 piezas del índice falso
        self.assertEqual(out.count("== RESUMEN PARA PEGAR EN EL CHAT"), 1)
        bloque = out.split("== RESUMEN PARA PEGAR EN EL CHAT")[1].split("== FIN ==")[0]
        self.assertEqual(len(re.findall(r"^fuente-ine-\S+ \S+ \S+ [0-9a-f]{64} [0-9a-f]{64} \d+ (subida|en_release)$", bloque, re.M)), 6)
        self.assertIn(f"{TAG23} 02 secciones_2023_02.geojson {sha(prov('02'))} {NORMALIZADA_02} {len(prov('02'))} subida", bloque)

    def test_repetir_no_baja_ni_sube_nada_mas(self):
        m = Mundo(self.tmp)
        m.correr()
        subidas, descargas = list(m.env.subidas), list(m.env.descargas)
        codigo, out, err = m.correr()
        self.assertEqual(codigo, 0, err)
        self.assertEqual((m.env.subidas, m.env.descargas), (subidas, descargas))
        self.assertEqual(m.correr("--en-seco")[1].count("FALTA "), 0)

    def test_solo_bajar_no_toca_ningun_release_y_deja_el_manifiesto_en_disco(self):
        m = Mundo(self.tmp)
        codigo, out, _ = m.correr("--solo-bajar")
        self.assertEqual((codigo, m.env.subidas, m.env.creados), (0, [], []))
        self.assertTrue((self.tmp / "trabajo" / TAG23 / "MANIFIESTO.json").is_file())
        self.assertIn("bajada_ok", out)

    def test_si_el_release_no_existe_se_crea_y_se_sube(self):
        m = Mundo(self.tmp)
        del m.env.releases[TAGC]
        m.env.origen[URL_IND] = [IND]
        codigo, _, err = m.correr("--solo", TAGC)
        self.assertEqual((codigo, m.env.creados), (0, [TAGC]), err)
        self.assertEqual([a for _, a, _ in m.env.subidas], [A_IND, A_CAR, "MANIFIESTO.json"])


class Paradas(Base):
    def test_huella_distinta_del_indice_para_con_motivo_y_no_sube_nada_de_ese_release(self):
        m = Mundo(self.tmp, sha_carto=sha(b"otra cosa"))
        codigo, out, err = m.correr("--solo", TAGC)
        self.assertEqual(codigo, 1)
        self.assertIn("HUELLA_DISTINTA_DEL_INDICE", err)
        self.assertIn(f"sha256={sha(CAR)}", err)  # lo medido
        self.assertIn("PARADA HUELLA_DISTINTA_DEL_INDICE", out)
        self.assertEqual(m.env.subidas, [])
        self.assertTrue((self.tmp / "trabajo" / TAGC / A_CAR).is_file())  # el fichero queda para el diagnóstico

    def test_una_parada_en_un_release_no_impide_haber_subido_el_anterior_pero_si_los_siguientes(self):
        m = Mundo(self.tmp, sha_carto=sha(b"otra cosa"))
        codigo, out, _ = m.correr()
        self.assertEqual(codigo, 1)
        self.assertEqual([(t, a) for t, a, _ in m.env.subidas], [(TAG23, "secciones_2023_02.geojson"), (TAG23, "MANIFIESTO.json")])
        self.assertEqual(out.count("== RESUMEN PARA PEGAR EN EL CHAT"), 1)  # también al parar, con la línea PARADA

    def test_dos_descargas_que_solo_difieren_en_el_timestamp_suben_la_primera_tal_cual(self):
        m = Mundo(self.tmp, origen_02=[prov("02", "2026-12-03T10:00:00Z"), prov("02", "2026-12-03T10:00:07Z")])
        codigo, _, err = m.correr()
        self.assertEqual(codigo, 0, err)
        subido = next(d for t, a, d in m.env.subidas if a == "secciones_2023_02.geojson")
        self.assertEqual(subido, prov("02", "2026-12-03T10:00:00Z"))
        man = json.loads(next(d for t, a, d in m.env.subidas if t == TAG23 and a == "MANIFIESTO.json"))
        p02 = next(p for p in man["piezas"] if p["cpro"] == "02")
        self.assertEqual((p02["comparacion_excluye"], p02["sha256"], p02["sha256_normalizado"]), ("timeStamp", sha(prov("02", "2026-12-03T10:00:00Z")), NORMALIZADA_02))

    def test_dos_descargas_distintas_en_algo_mas_que_el_timestamp_paran_y_conservan_las_dos(self):
        m = Mundo(self.tmp, origen_02=[prov("02"), prov("02", extra=',"NOMBRE":"otro"')])
        codigo, _, err = m.correr("--solo", TAG23)
        self.assertEqual(codigo, 1)
        self.assertIn("NO_DETERMINISTA", err)
        self.assertEqual(m.env.subidas, [])
        carpeta = self.tmp / "trabajo" / TAG23
        self.assertTrue((carpeta / "secciones_2023_02.geojson").is_file() and (carpeta / "secciones_2023_02.geojson.2").is_file())
        self.assertTrue((carpeta / "diagnostico_NO_DETERMINISTA_secciones_2023_02.geojson.txt").is_file())

    def test_respuesta_del_origen_incompleta_o_en_html_no_entra(self):
        m = Mundo(self.tmp, origen_02=[b"<!DOCTYPE html><html>error</html>"])
        codigo, _, err = m.correr("--solo", TAG23)
        self.assertEqual(codigo, 1)
        self.assertIn("ESPEJO_ES_HTML", err)
        m = Mundo(self.tmp / "b", origen_02=[prov("03")])  # provincia equivocada
        self.assertEqual(m.correr("--solo", TAG23)[0], 1)
        self.assertEqual(m.env.subidas, [])

    def test_nunca_sobrescribe_un_asset_con_otra_huella_que_su_manifiesto(self):
        man = {"edicion": 2023, "piezas": [{"cpro": "01", "asset": "secciones_2023_01.geojson", "sha256": "b" * 64, "bytes": len(prov("01"))},
                                          {"cpro": "02", "asset": "secciones_2023_02.geojson", "sha256": sha(prov("02")), "bytes": len(prov("02"))}]}
        m = Mundo(self.tmp, release_23_manifiesto=man)
        m.env.releases[TAG23]["assets"]["secciones_2023_02.geojson"] = asset(prov("02"), 22)
        codigo, _, err = m.correr("--solo", TAG23)
        self.assertEqual(codigo, 1)
        self.assertIn("INDICE_DISTINTO_DEL_MANIFIESTO", err)  # el índice dice sha(01) y el manifiesto otra cosa
        self.assertEqual((m.env.subidas, m.env.descargas), ([], []))

    def test_release_con_manifiesto_publicado_al_que_le_falta_una_pieza_no_se_toca(self):
        man = {"edicion": 2023, "piezas": [{"cpro": "01", "asset": "secciones_2023_01.geojson", "sha256": sha(prov("01")), "bytes": len(prov("01"))}]}
        m = Mundo(self.tmp, release_23_manifiesto=man)
        codigo, _, err = m.correr("--solo", TAG23)
        self.assertEqual(codigo, 1)
        self.assertIn("RELEASE_CON_MANIFIESTO_INCOMPLETO", err)
        self.assertEqual((m.env.subidas, m.env.descargas), ([], []))

    def test_asset_ya_subido_sin_huella_en_el_indice_ni_manifiesto_se_compara_con_el_origen_o_para(self):
        m = Mundo(self.tmp)
        idx = json.loads((m.raiz / "motor/orchestracion" / "espejo_ine_ogc_secciones.json").read_text())
        idx["ediciones_adicionales"][0]["piezas"][0]["sha256"] = None
        (m.raiz / "motor/orchestracion" / "espejo_ine_ogc_secciones.json").write_text(json.dumps(idx))
        m.env.origen[url_ogc(2023, "01")] = [prov("01")]
        self.assertEqual(m.correr("--solo-bajar", "--solo", TAG23)[0], 0)  # igual a lo publicado
        m = Mundo(self.tmp / "b")
        (m.raiz / "motor/orchestracion" / "espejo_ine_ogc_secciones.json").write_text(json.dumps(idx))
        m.env.origen[url_ogc(2023, "01")] = [prov("01", extra=',"NOMBRE":"distinto"')]
        codigo, _, err = m.correr("--solo-bajar", "--solo", TAG23)
        self.assertEqual(codigo, 1)
        self.assertIn("ASSET_SIN_MANIFIESTO_DISTINTO", err)


class TagInexistente(Base):
    """Aviso del Planificador: ante un 404 gh escribe el JSON del error en stdout; ese JSON no puede acabar en una URL ni hacer creer que el release existe."""

    ERROR_404 = '{"message":"Not Found","documentation_url":"https://docs.github.com/rest","status":"404"}'

    def _stub(self, post: str):
        stub = self.tmp / "bin"
        stub.mkdir()
        log = self.tmp / "gh.log"
        (stub / "gh").write_text(f"""#!/bin/sh
echo "$*" >> "{log}"
case "$*" in
  "auth status"*) exit 0 ;;
  *permissions.push*) echo true; exit 0 ;;
  "api -X POST"*releases*)
    case "{post}" in
      ok) case "$*" in *"--jq .id"*) echo 4242 ;; *) echo '{{"id": 4242, "assets": []}}' ;; esac; exit 0 ;;
      error) echo '{{"message":"Validation Failed"}}'; echo "gh: Validation Failed (HTTP 422)" >&2; exit 1 ;;
      sinid) echo '{{"message":"sin id"}}'; exit 0 ;;
    esac ;;
  *releases/tags/*) echo '{self.ERROR_404}'; echo "gh: Not Found (HTTP 404)" >&2; exit 1 ;;
  *releases/4242*) exit 0 ;;
esac
exit 1
""", encoding="utf-8")
        for nombre, cuerpo in (("curl", "exit 1"), ("sleep", "exit 0")):
            (stub / nombre).write_text("#!/bin/sh\n" + cuerpo + "\n", encoding="utf-8")
        for f in stub.iterdir():
            f.chmod(0o755)
        env = dict(os.environ, PATH=f"{stub}{os.pathsep}{os.environ['PATH']}", HOME=str(self.tmp))
        return env, log

    def test_los_guiones_vigentes_del_mac_crean_el_release_y_no_meten_el_json_de_error_en_la_url(self):
        for guion in (ROOT / "archivo/docs/ESTUDIOS/T683_ESPEJO_INE/espejo_mac.sh", ROOT / "archivo/docs/ESTUDIOS/T691_ESPEJO_CENSO2011/espejo_mac.sh"):
            with self.subTest(guion=guion.parent.name):
                shutil.rmtree(self.tmp / "bin", ignore_errors=True)
                env, log = self._stub("ok")
                log.unlink(missing_ok=True)
                r = subprocess.run(["sh", str(guion)], capture_output=True, text=True, env=env, timeout=120)
                llamadas = log.read_text(encoding="utf-8")
                self.assertIn("Creando el release", r.stdout)
                self.assertIn("-X POST", llamadas)
                self.assertIn("releases/4242", llamadas)  # el id numérico, no el JSON
                self.assertNotIn("Not Found", llamadas)
                self.assertNotIn("message", llamadas)

    def test_si_no_puede_crear_el_release_para_con_su_motivo_sin_usar_el_json(self):
        for post in ("error", "sinid"):
            for guion in (ROOT / "archivo/docs/ESTUDIOS/T683_ESPEJO_INE/espejo_mac.sh", ROOT / "archivo/docs/ESTUDIOS/T691_ESPEJO_CENSO2011/espejo_mac.sh"):
                with self.subTest(post=post, guion=guion.parent.name):
                    shutil.rmtree(self.tmp / "bin", ignore_errors=True)
                    env, log = self._stub(post)
                    log.unlink(missing_ok=True)
                    r = subprocess.run(["sh", str(guion)], capture_output=True, text=True, env=env, timeout=120)
                    self.assertEqual(r.returncode, 1)
                    self.assertIn("no pude crear el release", r.stderr)
                    llamadas = log.read_text(encoding="utf-8")
                    self.assertNotIn("Validation", llamadas)
                    self.assertNotIn("sin id", llamadas)
                    self.assertNotIn("releases/{", llamadas)

    def test_el_espejo_unico_con_gh_real_de_stub_trata_el_404_como_release_inexistente_y_no_usa_el_json(self):
        for post, esperado in (("ok", 4242), ("error", None), ("sinid", None)):
            with self.subTest(post=post):
                shutil.rmtree(self.tmp / "bin", ignore_errors=True)
                env, log = self._stub(post)
                viejo = os.environ["PATH"]
                os.environ["PATH"] = env["PATH"]
                try:
                    e = U.Entorno()
                    self.assertIsNone(e.gh_json(["repos/o/r/releases/tags/no-existe"]))
                    if esperado:
                        self.assertEqual(e.crear_release("no-existe", "x"), esperado)
                    else:
                        with self.assertRaises(U.Parada) as cm:
                            e.crear_release("no-existe", "x")
                        self.assertEqual(cm.exception.codigo, "RELEASE_NO_CREADO")
                finally:
                    os.environ["PATH"] = viejo


class Guiones(unittest.TestCase):
    def test_los_ayudantes_y_los_guiones_fijan_los_sha256_de_los_ficheros_del_repositorio(self):
        for ruta, valor in U.AYUDANTES.items():
            self.assertEqual(valor, hashlib.sha256((ROOT / ruta).read_bytes()).hexdigest(), ruta)
        unico = hashlib.sha256((ROOT / "motor/herramientas" / "espejo_unico.py").read_bytes()).hexdigest()
        self.assertIn(f'UNICO_SHA256="{unico}"', MAC.read_text(encoding="utf-8"))
        self.assertIn(f"$UNICO_SHA256 = '{unico}'", WIN.read_text(encoding="utf-8"))

    def test_los_guiones_no_llevan_listas_escritas_a_mano(self):
        for f in (MAC, WIN):
            codigo = re.sub(r"(?s)<#.*?#>", "", f.read_text(encoding="utf-8"))
            codigo = "\n".join(l for l in codigo.splitlines() if not l.lstrip().startswith("#"))
            self.assertNotRegex(codigo, r"ine\.es|secciones_20\d\d|censo2011|\b20(23|24|25)\b")

    def test_sintaxis_del_mac_y_reglas_de_windows(self):
        self.assertEqual(subprocess.run(["sh", "-n", str(MAC)]).returncode, 0)
        ps = WIN.read_text(encoding="utf-8")
        self.assertTrue(ps.isascii())
        codigo = re.sub(r"(?s)<#.*?#>", "", ps)
        self.assertNotRegex(codigo, r"(?i)Invoke-WebRequest|Invoke-RestMethod|\biwr\b|\birm\b")
        self.assertNotRegex(codigo, r"(?i)\$args\b")  # variable automática de PowerShell
        nombres = [m.lower() for m in re.findall(r"\$([A-Za-z_][A-Za-z0-9_]*)\s*=", codigo)]
        self.assertEqual(len(set(nombres)), len({n for n in nombres}))
        self.assertNotIn("path=", MAC.read_text(encoding="utf-8").lower().replace('path="$home', ""))  # zsh: `path` no es una variable
        self.assertNotRegex("\n".join(l for l in MAC.read_text(encoding="utf-8").splitlines() if not l.lstrip().startswith("#")), r"!")

    def _ejecutar(self, gh_unico: str = None):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        stub = tmp / "bin"
        stub.mkdir()
        unico = gh_unico or str(ROOT / "motor/herramientas" / "espejo_unico.py")
        (stub / "gh").write_text(f"""#!/bin/sh
case "$*" in
  "auth status"*) exit 0 ;;
  *contents/motor/herramientas/espejo_unico.py*) cat "{unico}"; exit 0 ;;
  *contents/*) f="$(printf '%s' "$*" | sed 's/.*contents\\/\\([^?]*\\)?ref=main.*/\\1/')"; cat "{ROOT}/$f"; exit 0 ;;
  *releases/tags/*) echo "gh: Not Found (HTTP 404)" >&2; exit 1 ;;
esac
exit 1
""", encoding="utf-8")
        (stub / "gh").chmod(0o755)
        if not shutil.which("curl"):  # la imagen de la CI no lo trae; el guion solo comprueba que exista (el seco no descarga nada)
            (stub / "curl").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
            (stub / "curl").chmod(0o755)
        env = dict(os.environ, PATH=f"{stub}{os.pathsep}{os.environ['PATH']}", DDD_TRABAJO=str(tmp / "t"), HOME=str(tmp))
        return subprocess.run(["sh", str(MAC), "--en-seco"], capture_output=True, text=True, env=env)

    def test_el_guion_del_mac_trae_el_ayudante_y_hace_el_seco_con_el_indice_de_hoy(self):
        r = self._ejecutar()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # sin ningún release (gh falso responde 404 a todos): lo que declaran los índices de hoy, 53 + 52 + 52 + 2
        self.assertEqual(r.stdout.count("\nFALTA ") + (1 if r.stdout.startswith("FALTA ") else 0), 159)
        self.assertIn("EN SECO: faltan 159 piezas", r.stdout)

    def test_si_main_trae_otro_ayudante_el_guion_para_con_su_motivo(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        otro = tmp / "otro.py"
        otro.write_text("print('distinto')\n", encoding="utf-8")
        r = self._ejecutar(str(otro))
        self.assertEqual(r.returncode, 1)
        self.assertIn("UNICO_CAMBIADO", r.stderr)


if __name__ == "__main__":
    unittest.main()

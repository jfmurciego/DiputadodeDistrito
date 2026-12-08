"""T-354: espejo en R2 (ARC-E) de las 4 fuentes de mesas de Galicia; la 03 las lee del espejo con la misma huella que la fuente oficial."""
import hashlib
import json
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest import mock

import yaml

from herramientas import fuente_r2 as f
from herramientas.comprobar_fuente_electoral_oficial import check_declaration

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_130 = ROOT / "pruebas/tests/fixtures/t354_comprobar_fuente_electoral_oficial_v1.3.0.py"
SHA_130 = "1066bf86ccea3085299618bd18253a665d6ca0b72e94fb324300c9d35265f1ec"  # la imagen de CI excluye archivo/legacy/: el checker 1.3.0 vive como fixture (ver t354_LEEME.md)
LEGACY_130 = ROOT / "archivo/legacy/herramientas/comprobar_fuente_electoral_oficial_v1.3.0_20261115.py"
DECL = ROOT / "motor/territorios/aut12/config/elecciones/galicia_parlamento_vigente.yaml"
CSV = b"mesa;censo;votos\n01;100;50\n"


def _decl():
    return yaml.safe_load(DECL.read_text(encoding="utf-8"))


class Resp:
    status = 200

    def __init__(self, data):
        self._d = data
        self.headers = Message()
        self.headers["Content-Type"] = "text/csv"

    def read(self, n=-1):
        return self._d if n < 0 else self._d[:n]

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class EspejoGalicia(unittest.TestCase):
    def test_indice_trae_las_4_fuentes_de_la_declaracion(self):
        d = _decl()
        idx = json.loads((ROOT / "motor/orchestracion/fuentes_r2.json").read_text(encoding="utf-8"))["fuentes"]
        for s in d["sources"]:
            nombre = f"{d['election_id']}_{s['id']}.csv"
            self.assertIn(nombre, idx)
            self.assertEqual(idx[nombre]["origen_url"], s["url"])
        self.assertEqual(d["territory_id"], "aut12")

    # foto: 2026-12-05 huellas del propietario medidas el 2026-11-15 en los cuatro CSV de mesas de la Xunta; fuente oficial inmutable
    def test_huellas_del_propietario_casan_con_los_4_ids_de_la_declaracion(self):
        # literales independientes: huellas medidas por el propietario (Windows, HTTP 200) el 2026-11-15
        esperado = {
            "a_coruna_mesas": (126382, "b763e5648136b80d805378532bd03dfe49025b063c9c17a1b6b1f365148735d1"),
            "lugo_mesas": (42842, "89afa88e7e9e7c7fee09402e98c4abddbfec635c80ea2dc56d37f63e515931b0"),
            "ourense_mesas": (45226, "9e7992fc0665cf485aff13f621470b6cfe73ed814dfcd0627622c197fc1a050d"),
            "pontevedra_mesas": (109012, "aa5be16cb0702ca2315dc0c08c437e296b8dcbf35efe45610818daf01eb8233d"),
        }
        d = _decl()
        self.assertEqual({s["id"] for s in d["sources"]}, set(esperado))
        for sid, (n, sha) in esperado.items():
            e = f.ficha(f"{d['election_id']}_{sid}.csv")
            self.assertEqual((e["bytes"], e["sha256"]), (n, sha))
            self.assertRegex(e["sha256"], r"^[0-9a-f]{64}$")
            self.assertEqual(e["clave"], f"arc-e/fuentes/xunta/{d['election_id']}_{sid}_{sha[:12]}.csv")

    def test_traer_es_fail_closed_con_la_huella_del_indice(self):
        nombre = "galicia_parlamento_2024_lugo_mesas.csv"
        with mock.patch.dict("os.environ", {"R2_BUCKET": "b", "R2_ACCOUNT_ID": "a"}):
            self.assertIsNone(f.traer(nombre, cp=lambda o, dst, e=None: Path(dst).write_bytes(b"otra cosa")))
            self.assertEqual(f.bajar(nombre, Path(tempfile.mkdtemp()) / "x", cp=lambda o, dst, e=None: Path(dst).write_bytes(b"otra cosa")), 53)

    def test_entrada_pendiente_no_se_usa(self):
        with tempfile.TemporaryDirectory() as td, mock.patch.dict("os.environ", {"R2_BUCKET": "b", "R2_ACCOUNT_ID": "a"}):
            idx = Path(td) / "i.json"
            idx.write_text(json.dumps({"fuentes": {"p.csv": {"clave": None, "sha256": None}}}))
            self.assertIsNone(f.traer("p.csv", cp=mock.Mock(side_effect=AssertionError), indice=idx))
            self.assertEqual(f.bajar("p.csv", Path(td) / "x", indice=idx), 3)

    def test_la_03_lee_del_espejo_sin_red_y_con_la_misma_huella(self):
        d = _decl()
        def opener(request, timeout=0):
            raise AssertionError("no debe ir a la Xunta")
        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as td2:
            r_esp = check_declaration(d, td, opener=opener, espejo=lambda n: CSV)
            r_of = check_declaration(d, td2, opener=lambda req, timeout=0: Resp(CSV), espejo=lambda n: None)
        for r, origen in ((r_esp, "r2_mirror"), (r_of, None)):
            self.assertEqual(r["decision"], "READY")
            self.assertEqual(len(r["selected_sources"]), 4)
            self.assertTrue(all(x.get("origin") == origen for x in r["selected_sources"]))
        self.assertEqual([x["sha256"] for x in r_esp["selected_sources"]], [x["sha256"] for x in r_of["selected_sources"]])
        self.assertEqual(r_esp["selected_sources"][0]["sha256"], hashlib.sha256(CSV).hexdigest())

    def test_espejo_pide_el_nombre_election_source(self):
        d = _decl()
        pedidos = []
        with tempfile.TemporaryDirectory() as td:
            check_declaration(d, td, opener=lambda req, timeout=0: Resp(CSV), espejo=lambda n: pedidos.append(n))
        self.assertEqual(pedidos, [f"{d['election_id']}_{s['id']}.csv" for s in d["sources"]])

    def test_fixture_130_es_el_checker_legacy(self):
        self.assertEqual(hashlib.sha256(FIXTURE_130.read_bytes()).hexdigest(), SHA_130)
        if LEGACY_130.exists():
            self.assertEqual(FIXTURE_130.read_bytes(), LEGACY_130.read_bytes())

    def test_sin_entrada_en_el_indice_la_03_es_identica_a_la_1_3_0(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location("comprobar_v130", FIXTURE_130)
        viejo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(viejo)
        d = _decl()
        opener = lambda req, timeout=0: Resp(CSV)
        nombres = [f"{d['election_id']}_{s['id']}.csv" for s in d["sources"]]

        def limpio(r):
            return json.loads(json.dumps(r, default=str).replace(str(tmp_a), "T").replace(str(tmp_b), "T"))

        def con_indice(entradas):
            idx = Path(tempfile.mkdtemp()) / "i.json"
            idx.write_text(json.dumps({"fuentes": entradas}))
            vistos = []
            def cp(o, dst, e=None):
                vistos.append(o)
                Path(dst).write_bytes(CSV)
            return (lambda n: f.traer(n, cp=cp, indice=idx)), vistos

        with mock.patch.dict("os.environ", {"R2_BUCKET": "b", "R2_ACCOUNT_ID": "a"}):
            with tempfile.TemporaryDirectory() as tmp_a, tempfile.TemporaryDirectory() as tmp_b, tempfile.TemporaryDirectory() as tmp_c:
                r_viejo = viejo.check_declaration(d, tmp_a, opener=opener)
                espejo, vistos = con_indice({})  # sin ninguna entrada de Galicia
                r_nuevo = check_declaration(d, tmp_b, opener=opener, espejo=espejo)
                self.assertEqual(vistos, [])  # ni siquiera toca R2
                self.assertEqual(limpio(r_nuevo), limpio(r_viejo))
                # control negativo: con las 4 entradas verificadas el resultado SÍ cambia (origen r2_mirror)
                sha = hashlib.sha256(CSV).hexdigest()
                espejo2, vistos2 = con_indice({n: {"clave": "k/" + n, "sha256": sha} for n in nombres})
                r_esp = check_declaration(d, tmp_c, opener=opener, espejo=espejo2)
                self.assertEqual(len(vistos2), 4)
                self.assertNotEqual(limpio(r_esp), limpio(r_viejo))
                self.assertTrue(all(x.get("origin") == "r2_mirror" for x in r_esp["selected_sources"]))

    def test_espejo_roto_cae_a_la_oficial(self):
        def roto(n):
            raise ImportError("fuente_r2")
        with tempfile.TemporaryDirectory() as td:
            r = check_declaration(_decl(), td, opener=lambda req, timeout=0: Resp(CSV), espejo=roto)
        self.assertEqual(r["decision"], "READY")
        self.assertTrue(all(x.get("origin") is None for x in r["selected_sources"]))

    def test_integrado_espejo_no_verificado_cae_a_la_oficial(self):
        # traer() real: huella del índice distinta de los bytes, y entrada con sha256 null: nunca se mezclan bytes sin verificar
        basura = b"mesa;censo;votos\n99;1;1\n"
        d = _decl()
        for sha in ("0" * 64, None):
            with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as td2, mock.patch.dict("os.environ", {"R2_BUCKET": "b", "R2_ACCOUNT_ID": "a"}):
                idx = Path(td) / "i.json"
                idx.write_text(json.dumps({"fuentes": {f"{d['election_id']}_{s['id']}.csv": {"clave": "k", "sha256": sha} for s in d["sources"]}}))
                espejo = lambda n: f.traer(n, cp=lambda o, dst, e=None: Path(dst).write_bytes(basura), indice=idx)
                r = check_declaration(d, td2, opener=lambda req, timeout=0: Resp(CSV), espejo=espejo)
            self.assertEqual(r["decision"], "READY")
            self.assertTrue(all(x.get("origin") is None and x["sha256"] == hashlib.sha256(CSV).hexdigest() for x in r["selected_sources"]))

    def test_espejo_con_huella_distinta_cae_a_la_oficial(self):
        datos = b"otro"
        with tempfile.TemporaryDirectory() as td, mock.patch.dict("os.environ", {"R2_BUCKET": "b", "R2_ACCOUNT_ID": "a"}):
            idx = Path(td) / "i.json"
            idx.write_text(json.dumps({"fuentes": {"x.csv": {"clave": "k", "sha256": "0" * 64}}}))
            self.assertIsNone(f.traer("x.csv", cp=lambda o, d, e=None: Path(d).write_bytes(datos), indice=idx))

    def test_traer_devuelve_bytes_verificados(self):
        with tempfile.TemporaryDirectory() as td, mock.patch.dict("os.environ", {"R2_BUCKET": "b", "R2_ACCOUNT_ID": "a"}):
            idx = Path(td) / "i.json"
            idx.write_text(json.dumps({"fuentes": {"x.csv": {"clave": "k", "sha256": hashlib.sha256(CSV).hexdigest()}}}))
            self.assertEqual(f.traer("x.csv", cp=lambda o, d, e=None: Path(d).write_bytes(CSV), indice=idx), CSV)


if __name__ == "__main__":
    unittest.main()

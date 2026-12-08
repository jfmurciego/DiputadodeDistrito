"""T-564: generador de los 52 contratos Infoelectoral 2026 (T-90 pasos 3-4), probado sin lanzar nada.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1 · FECHA: 2026-11-29 · ESTADO: candidato
CAMBIOS: 1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: ninguna (fichero nuevo)
QUÉ PRUEBA: (1) con un ZIP sintético de prefijo 02202611 (cifras escritas a mano en el test), el generador da contratos que
  la 03 acepta (resolve + convert), los escribe con VERSIÓN y legacy, y falla cerrado ante un formato que no encaja;
  (2) las siglas BOE 2026 pasan `exigir_siglas_zip` en las 52 provincias y una sigla desconocida lo hace fallar;
  (3) con `DDD_ZIP_INFOELECTORAL_2023` (ZIP oficial de 2023, sha e78fc231…) disfrazado de 2026, salen 52 contratos válidos
  para 2026-11-29 con los mismos totales que los contratos 2023 (verificados contra la JEC) y la 03 + M07/M08 de Huesca
  terminan sin error con la tabla 2026→2023 (sección partida 2221301002 entera a un distrito).
"""
from __future__ import annotations

import csv
import io
import json
import os
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path

import yaml

from herramientas import adaptador_minsait_csv as adaptador
from herramientas import fuente_infoelectoral_mesas as fim
from herramientas import generar_contratos_infoelectoral_2026 as g
from herramientas import homologacion_candidaturas_2026 as hc
from herramientas import resultados_ligeros as rl
from herramientas import resultados_partidos as rp

ROOT = Path(__file__).resolve().parents[2]
ZIP_2023_SHA = "e78fc231326a03cf67bbec87b7100ea0c8c46859daa1b2a631c06daaaf1717f8"
URL = "https://ejemplo.invalid/02202611_MESA.zip"  # no es una URL real: el propietario da la verdadera
CIRC = [{"territory_id": "nac22", "codigo": "22", "election_id": "congreso_huesca_2026-11-29"},
        {"territory_id": "nac42", "codigo": "42", "election_id": "congreso_soria_2026-11-29"}]


def _poner(s: list[str], pos: int, txt: str) -> None:
    s[pos:pos + len(txt)] = list(txt)


def _clave(pref, ccaa, prov, muni, dist, sec, mesa) -> list[str]:
    s = [" "] * 90
    _poner(s, 0, pref); _poner(s, 9, ccaa); _poner(s, 11, prov); _poner(s, 13, muni)
    _poner(s, 16, dist); _poner(s, 18, sec); _poner(s, 22, mesa)
    return s


def _l09(pref, ccaa, prov, muni, dist, sec, mesa, censo, blanco, nulo, cand) -> str:
    s = _clave(pref, ccaa, prov, muni, dist, sec, mesa)
    _poner(s, 23, f"{censo:07d}"); _poner(s, 65, f"{blanco:07d}"); _poner(s, 72, f"{nulo:07d}"); _poner(s, 79, f"{cand:07d}")
    return "".join(s)


def _l10(pref, ccaa, prov, muni, dist, sec, mesa, code, votos) -> str:
    s = _clave(pref, ccaa, prov, muni, dist, sec, mesa)
    _poner(s, 23, code); _poner(s, 29, f"{votos:07d}")
    return "".join(s)


def _zip_sintetico(destino: Path, prefijo: str = "02202611", siglas: dict[str, str] | None = None) -> Path:
    """Dos provincias (22 CCAA 02 y 42 CCAA 08) con cifras fijas; CERA (municipio 999) en las dos."""
    fich = g.ficheros(prefijo)
    siglas = siglas or {"A00001": "SIGLA1", "A00002": "SIGLA2"}
    m09 = [_l09(prefijo, "02", "22", "001", "01", "0001", "A", 90, 3, 2, 100),
           _l09(prefijo, "02", "22", "001", "01", "0002", "U", 60, 1, 1, 50),
           _l09(prefijo, "02", "22", "999", "99", "0000", "A", 10, 1, 0, 5),
           _l09(prefijo, "08", "42", "095", "01", "0001", "U", 90, 0, 0, 80),
           _l09(prefijo, "08", "42", "999", "99", "0000", "A", 10, 0, 0, 0)]
    m10 = [_l10(prefijo, "02", "22", "001", "01", "0001", "A", "A00001", 60),
           _l10(prefijo, "02", "22", "001", "01", "0001", "A", "A00002", 40),
           _l10(prefijo, "02", "22", "001", "01", "0002", "U", "A00001", 50),
           _l10(prefijo, "02", "22", "999", "99", "0000", "A", "A00001", 5),
           _l10(prefijo, "08", "42", "095", "01", "0001", "U", "A00001", 80)]
    m03 = [prefijo + code + nombre.ljust(50) for code, nombre in siglas.items()]
    with zipfile.ZipFile(destino, "w") as z:
        z.writestr(fich["mesas"], "\n".join(m09) + "\n")
        z.writestr(fich["candidaturas_mesa"], "\n".join(m10) + "\n")
        z.writestr(fich["candidaturas"], "\n".join(m03) + "\n")
    return destino


def _disfrazar(origen: Path, destino: Path) -> Path:
    """ZIP 2023 → ZIP con nombres `…2611.DAT` y líneas con prefijo 02202611 (el mismo contenido de 2023)."""
    with zipfile.ZipFile(origen) as a, zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as b:
        for n in a.namelist():
            datos = a.read(n)
            if n.endswith(".DAT") and n[:2] in ("03", "09", "10"):
                datos = b"\n".join(l.replace(b"02202307", b"02202611", 1) if l.startswith(b"02202307") else l
                                   for l in datos.split(b"\n"))
                n = n.replace("2307", "2611")
            b.writestr(n, datos)
    return destino


def _raiz_temporal(td: Path) -> Path:
    (td / "motor/configuracion").mkdir(parents=True)
    shutil.copyfile(ROOT / "motor" / g.CONTRATOS, td / "motor" / g.CONTRATOS)
    # T-594: la carga falla cerrado sin registro; aquí, el registro con los datos ya llegados (sin la marca de pendiente).
    (td / "motor/configuracion/registro_electoral.yaml").write_text(
        (ROOT / "motor/configuracion/registro_electoral.yaml").read_text(encoding="utf-8").replace(", datos_oficiales: PENDIENTES}", "}"),
        encoding="utf-8")
    return td


class FicherosYTotales(unittest.TestCase):
    def test_nombres_de_fichero_por_prefijo(self):
        self.assertEqual(g.ficheros("02202611"), {"mesas": "09022611.DAT", "candidaturas_mesa": "10022611.DAT",
                                                  "candidaturas": "03022611.DAT"})
        c23 = yaml.safe_load((ROOT / "motor" / g.CONTRATOS).read_text(encoding="utf-8"))["contracts"][g.PLANTILLA]
        self.assertEqual(g.ficheros(c23["election_prefix"]), c23["files"])  # misma regla que los contratos 2023 reales

    def test_totales_a_mano_sin_cera(self):
        with tempfile.TemporaryDirectory() as td:
            t = g.totales(_zip_sintetico(Path(td) / "02202611_MESA.zip"))
        self.assertEqual(t["22"], {"ccaa": "02", "sections": 2, "polling_stations": 2, "parties": 2, "candidate_votes": 150,
                                   "blank_votes": 4, "null_votes": 3, "voters": 157, "cera_records": 1})
        self.assertEqual(t["42"], {"ccaa": "08", "sections": 1, "polling_stations": 1, "parties": 1, "candidate_votes": 80,
                                   "blank_votes": 0, "null_votes": 0, "voters": 80, "cera_records": 1})


class ContratosSinteticos(unittest.TestCase):
    def test_la_03_acepta_los_contratos_y_se_escriben_con_version_y_legacy(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            z = _zip_sintetico(td / "02202611_MESA.zip")
            (td / "raiz").mkdir()
            raiz = _raiz_temporal(td / "raiz")
            cs = g.contratos(z, source_url=URL, circ=CIRC, root=ROOT)
            self.assertEqual(sorted(cs), ["congreso_huesca_2026-11-29", "congreso_soria_2026-11-29"])
            c = cs["congreso_huesca_2026-11-29"]
            self.assertEqual((c["election_date"], c["election_prefix"], c["province"]), ("2026-11-29", "02202611", "22"))
            self.assertEqual(c["mirror"], {"release_tag": "fuente-infoelectoral-02202611", "asset": "02202611_MESA.zip"})
            self.assertEqual(c["source_bytes"], z.stat().st_size)
            self.assertEqual(g.verificar(z, cs), {})  # resolve + convert de la 03 sobre los dos
            antes = (raiz / "motor" / g.CONTRATOS).read_text(encoding="utf-8")
            legacy = g.escribir(cs, raiz, hoy="2026-11-29")
            despues = (raiz / "motor" / g.CONTRATOS).read_text(encoding="utf-8")
            self.assertTrue(despues.startswith(antes.split("# VERSIÓN:")[0]))
            self.assertIn("# VERSIÓN: 1.3.0 · FECHA: 2026-11-29", despues)
            self.assertIn(f"# ANTERIOR: archivo/legacy/configuracion/{legacy.name}", despues)
            self.assertEqual(legacy.read_text(encoding="utf-8"), antes)  # la copia es el fichero anterior, intacto
            self.assertTrue(despues.rstrip("\n").endswith("(la Resolución de la JEC con totales con CERA se añade cuando se publique en el BOE)'"))
            for eid, c in cs.items():  # lo escrito lo lee la 03 como cualquier contrato
                got = fim.resolve(election_id=eid, territory_id=c["territory_id"], election_date="2026-11-29",
                                  root_dir=raiz)
                self.assertEqual(got["expected"], c["expected"])
                self.assertEqual(got["source_sha256"], c["source_sha256"])
            with self.assertRaises(ValueError):  # no pisa
                g.escribir(cs, raiz)

    def test_falla_cerrado_si_el_formato_no_encaja(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            z = _zip_sintetico(td / "02202611_MESA.zip")
            with self.assertRaises(g.FormatoNoEncaja):  # prefijo de línea distinto al del ZIP
                g.totales(z, "02202607")
            with self.assertRaises(g.FormatoNoEncaja):  # provincia de la circunscripción ausente del ZIP
                g.contratos(z, source_url=URL, circ=[{"territory_id": "nac01", "codigo": "01", "election_id": "x_2026-11-29"}])
            vacio = td / "vacio.zip"
            with zipfile.ZipFile(vacio, "w") as zz:
                zz.writestr("otro.txt", "x")
            with self.assertRaises(g.FormatoNoEncaja):  # el ZIP no trae 09022611.DAT
                g.totales(vacio)
            with self.assertRaises(ValueError):  # la URL debe acabar en el nombre del ZIP
                g.contratos(z, source_url="https://ejemplo.invalid/otro.zip", circ=CIRC)
            with self.assertRaises(ValueError):  # y ser https
                g.contratos(z, source_url="02202611_MESA.zip", circ=CIRC)


class Siglas(unittest.TestCase):
    def test_las_siglas_boe_2026_pasan_en_las_52_provincias(self):
        boe = hc.candidaturas_boe(ROOT)
        self.assertEqual(len(boe), 52)
        for cod, siglas in boe.items():
            self.assertEqual(hc.siglas_sin_regla(siglas, cod, root=ROOT), [], cod)

    def test_zip_con_siglas_boe_pasa_y_una_desconocida_falla(self):
        boe = sorted(hc.candidaturas_boe(ROOT)["22"])[:2]
        nombres = {"A00001": boe[0], "A00002": boe[1]}
        with tempfile.TemporaryDirectory() as td:
            z = _zip_sintetico(Path(td) / "02202611_MESA.zip", siglas=nombres)
            cs = g.contratos(z, source_url=URL, circ=CIRC)
            self.assertEqual(g.verificar(z, {k: v for k, v in cs.items() if v["province"] == "22"}, con_siglas=True), {})
            (Path(td) / "otro").mkdir()
            z2 = _zip_sintetico(Path(td) / "otro" / "02202611_MESA.zip",
                                siglas={"A00001": boe[0], "A00002": "SIGLA NUEVA DE INTERIOR"})
            cs2 = g.contratos(z2, source_url=URL, circ=CIRC)
            self.assertEqual(g.verificar(z2, {k: v for k, v in cs2.items() if v["province"] == "22"}, con_siglas=True),
                             {"22": ["SIGLA NUEVA DE INTERIOR"]})


@unittest.skipUnless(os.environ.get("DDD_ZIP_INFOELECTORAL_2023"), "ZIP oficial 2023 no disponible (DDD_ZIP_INFOELECTORAL_2023)")
class ZipDe2023DisfrazadoDe2026(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        origen = Path(os.environ["DDD_ZIP_INFOELECTORAL_2023"])
        import hashlib
        assert hashlib.sha256(origen.read_bytes()).hexdigest() == ZIP_2023_SHA, "no es el ZIP oficial 2023"
        cls.td = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.td.name)
        cls.zip = _disfrazar(origen, cls.dir / "02202611_MESA.zip")
        cls.cs = g.contratos(cls.zip, source_url=URL)

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    def test_52_contratos_validos_con_los_totales_de_2023(self):
        self.assertEqual(len(self.cs), 52)
        uni = yaml.safe_load((ROOT / g.UNIVERSO).read_text(encoding="utf-8"))["circunscripciones"]
        self.assertEqual(sorted(self.cs), sorted(c["election_id"] for c in uni))
        c23 = yaml.safe_load((ROOT / "motor" / g.CONTRATOS).read_text(encoding="utf-8"))["contracts"]
        por_prov = {v["province"]: v for k, v in c23.items() if k.startswith("congreso_") and k.endswith("_2023-07-23")}
        self.assertEqual(len(por_prov), 52)
        for c in self.cs.values():
            self.assertEqual(c["election_date"], "2026-11-29")
            ref = por_prov[c["province"]]["expected"]  # totales de 2023 verificados contra la JEC (resolve de la 03)
            self.assertEqual(c["expected"], ref, c["province"])
        self.assertEqual(g.verificar(self.zip, self.cs), {})  # resolve + convert de la 03, las 52

    def test_siglas_de_2023_fallan_cerrado_con_las_reglas_2026(self):
        cs = {k: v for k, v in self.cs.items() if v["province"] == "01"}
        sin = g.verificar(self.zip, cs, con_siglas=True)
        self.assertIn("PSE-EE (PSOE)", sin["01"])  # variante de Interior sin regla (T-197): el chequeo la detiene

    def test_la_03_y_m07_m08_de_huesca_con_la_tabla_2026_a_2023(self):
        circ = [c for c in g.circunscripciones(ROOT) if c["territory_id"] == "nac22"]
        eid = circ[0]["election_id"]
        cs = g.contratos(self.zip, source_url=URL, circ=circ)
        d = self.dir / "h"
        d.mkdir()
        (d / "c.yaml").write_text(yaml.safe_dump({"schema": "ddd-infoelectoral-contracts/1.0", "contracts": cs},
                                                 allow_unicode=True, sort_keys=False), encoding="utf-8")
        ct = fim.resolve(election_id=eid, territory_id="nac22", election_date="2026-11-29", root_dir=d, contract_path=Path("c.yaml"))
        res = fim.convert(self.zip, ct, d / "m.csv")
        self.assertEqual((res["sections"], res["polling_stations"], res["candidate_votes"]), (286, 403, 117735))
        tabla = ROOT / "motor/configuracion/equivalencia_seccionado_ine_2026_a_2023.csv"
        adaptador.build(d / "m.csv", d / "pkg", territory_id="nac22", election_id=eid, election_date="2026-11-29", edition="2025",
                        expected_sha256=res["csv_sha256"], expected_ccaa=ct["expected"]["ccaa"], expected_provinces=1,
                        expected_sections=ct["expected"]["sections"], expected_polling_stations=ct["expected"]["polling_stations"],
                        expected_candidate_votes=ct["expected"]["candidate_votes"], source_url=ct["source_url"],
                        publisher=ct["publisher"], source_status="DEFINITIVE",
                        definitive_reference_publisher=ct["official_totals"]["publisher"], definitive_reference_url=ct["source_url"],
                        definitive_candidate_votes=ct["expected"]["candidate_votes"], expected_delta_definitive_minus_provisional=0,
                        production_eligible=True, source_class="official", adapter_label="infoelectoral_mesas/1.0",
                        section_equivalence=tabla)
        man = json.loads((d / "pkg/manifest.json").read_text(encoding="utf-8"))
        self.assertEqual((man["decision"], man["election_id"]), ("ACQUIRE", eid))
        rec = json.loads((d / "pkg/contract/election_contract.json").read_text(encoding="utf-8"))["section_reconciliation"]
        self.assertEqual(rec["equivalence_table"]["path"], "configuracion/equivalencia_seccionado_ine_2026_a_2023.csv")
        # M07/M08 ligero: ganadores del M08 vigente y composición de Huesca (las rutas de los datos de 2023 siguen vigentes)
        m08 = json.loads((ROOT / "datos/resultados/MANIFEST.json").read_text(encoding="utf-8"))["territorios"]["nac22"]
        gan = rl.ganadores(ROOT / "datos/resultados", "nac22", {"blob_sha": m08["blob_sha"]})
        self.assertIsNotNone(gan)
        comp = rp.leer_composicion(ROOT / "motor/datos/composicion/congreso_huesca.csv")
        cuerpo, inf = rp.agregar_informe(self.zip, {"election_id": eid, **ct}, comp, gan, mayoria=rp.leer_equivalencia_mayoria())
        filas = list(csv.DictReader(io.StringIO(cuerpo.decode("utf-8"))))
        self.assertTrue(filas)
        self.assertEqual([(a["seccion"], a["clase"]) for a in inf["asignaciones"]], [("2221301002", "partida")])  # T-333
        self.assertEqual(inf["votos_por_mayoria_entre_distritos"], 0)


if __name__ == "__main__":
    unittest.main()

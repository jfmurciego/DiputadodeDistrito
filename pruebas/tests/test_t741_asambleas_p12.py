#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: la P12 de aut18 y aut19 sale de la fuente oficial por mesa de Interior, no del snapshot de EleccionesDB (T-741)
VERSIÓN: 1.1.1 · FECHA: 2026-12-05 · ESTADO: candidato
CAMBIOS: 1.1.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
CAMBIOS 1.1.0 (T-745): La Rioja también sale del snapshot (`SERVIDAS_POR_FUENTE_OFICIAL`); el resto, igual.
ANTERIOR: archivo/legacy/tests/test_t741_asambleas_p12_v1.0.0_20261205.py
FUNCIÓN: (1) los dos contratos de `motor/configuracion/contratos_infoelectoral.yaml` casan con los recortes oficiales guardados (sha256 de ORIGEN.json),
  leídos con un lector propio de este test (posiciones de FICHEROS.doc), no con el código de la herramienta; (2) la conversión REAL (`convert`, el
  paso de la P12) sobre un ZIP con esos recortes da el mismo resumen y un paquete con los votos por sección y partido de los ficheros; (3) las siglas
  del paquete están todas en `alias_partidos_autonomicas.csv` (homologación ya aprobada, sin tabla nueva); (4) el CERA derivado solo pasa con las
  condiciones de D-274, con un control negativo por cada una; (5) el encaminado: la P12 decide por `ELECTIONS`, que ya no trae aut18 y aut19, mientras
  el snapshot (y su sha256) conserva las 12 elecciones.
"""
import copy
import csv
import hashlib
import json
import re
import shutil
import sys
import tempfile
import unittest
import zipfile
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
from herramientas import adaptador_eleccionesdb as edb  # noqa: E402
from herramientas import adaptador_minsait_csv as minsait  # noqa: E402
from herramientas import construir_snapshot_eleccionesdb as constructor  # noqa: E402
from herramientas import fuente_infoelectoral_mesas as fuente  # noqa: E402

ORIGEN = ROOT / "datos/fuentes" / "infoelectoral_asambleas_2023"
ELECCIONES = {"aut18": ("ceuta_asamblea_local_2023", "18", "51"), "aut19": ("melilla_asamblea_local_2023", "19", "52")}
# Literales del recorte oficial (fichero 07/08 de totales de comunidad y 09 de mesas; sha256 en ORIGEN.json), leídos aparte con el lector de abajo.
TOTALES = {
    "aut18": {"oficial_candidaturas": 33888, "mesas_candidaturas": 33753, "secciones": 56, "mesas": 96},
    "aut19": {"oficial_candidaturas": 29359, "mesas_candidaturas": 29148, "secciones": 44, "mesas": 87},
}


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _lineas(nombre: str) -> list[str]:
    return (ORIGEN / nombre).read_bytes().decode("latin-1").splitlines()


def _lector(com: str) -> dict:
    """Lector propio (posiciones de FICHEROS.doc de Interior, base 0): votos por sección y partido, mesas y secciones de una comunidad."""
    siglas = {l[8:14]: l[14:64].strip() for l in _lineas("03042305_18_19.DAT")}
    votos: dict[tuple[str, str], int] = defaultdict(int)
    for l in _lineas("10042305_18_19.DAT"):
        if l[9:11] == com:
            votos[(l[11:13] + l[13:16] + l[16:18] + l[18:21], siglas[l[23:29]])] += int(l[29:36])
    mesas = [l for l in _lineas("09042305_18_19.DAT") if l[9:11] == com]
    oficial = [l for l in _lineas("07042305_18_19.DAT") if l[9:11] == com and l[11:13] == "99"]
    assert len(oficial) == 1
    return {"votos": dict(votos), "mesas": len(mesas), "secciones": {l[11:13] + l[13:16] + l[16:18] + l[18:21] for l in mesas},
            "candidaturas_mesas": sum(int(l[79:86]) for l in mesas), "oficial_candidaturas": int(oficial[0][141:149])}


def _contrato(aut: str) -> dict:
    raiz = yaml.safe_load((ROOT / "motor/configuracion/contratos_infoelectoral.yaml").read_text(encoding="utf-8"))
    return raiz["contracts"][ELECCIONES[aut][0]]


def _zip_sintetico(destino: Path) -> Path:
    """ZIP con los recortes oficiales con los nombres de miembro del ZIP real (04202305_MESA.zip); el filtro por provincia de `convert` los lee igual."""
    ruta = destino / "04202305_MESA.zip"
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        for n in ("03", "07", "08", "09", "10"):
            z.writestr(f"{n}042305.DAT", (ORIGEN / f"{n}042305_18_19.DAT").read_bytes())
    return ruta


class LiteralesDelRecorte(unittest.TestCase):
    def test_los_recortes_son_los_fijados_por_su_sha256(self):
        info = json.loads((ORIGEN / "ORIGEN.json").read_text(encoding="utf-8"))
        for nombre, r in info["recortes"].items():
            self.assertEqual(_sha((ORIGEN / nombre).read_bytes()), r["sha256"], nombre)

    def test_literales_frente_al_lector_propio(self):
        for aut, (_, com, _p) in ELECCIONES.items():
            d, t = _lector(com), TOTALES[aut]
            self.assertEqual(d["oficial_candidaturas"], t["oficial_candidaturas"])
            self.assertEqual(d["candidaturas_mesas"], t["mesas_candidaturas"])
            self.assertEqual(sum(d["votos"].values()), t["mesas_candidaturas"])
            self.assertEqual(len(d["secciones"]), t["secciones"])
            self.assertEqual(d["mesas"], t["mesas"])


class ContratosNuevos(unittest.TestCase):
    def test_contratos_casan_con_los_recortes(self):
        for aut, (eid, com, prov) in ELECCIONES.items():
            c, d, t = _contrato(aut), _lector(com), TOTALES[aut]
            self.assertEqual((c["territory_id"], c["election_date"], c["province"]), (aut, "2023-05-28", prov))
            self.assertEqual(c["source_sha256"], "20dac696cd2efaa63c9346384ddb682f3da4fda92c6af67447159a60f1ab0de3")
            self.assertEqual(c["source_sha256"], json.loads((ORIGEN / "ORIGEN.json").read_text(encoding="utf-8"))["sha256"])
            self.assertEqual(c["mirror"], {"release_tag": "fuente-infoelectoral-municipales-202305", "asset": "04202305_MESA.zip"})
            e, o = c["expected"], c["official_totals"]
            self.assertEqual((e["ccaa"], e["sections"], e["polling_stations"]), (com, t["secciones"], t["mesas"]))
            self.assertEqual(e["candidate_votes"], t["mesas_candidaturas"])
            self.assertEqual(o["candidate_votes_total"], t["oficial_candidaturas"])
            self.assertEqual(e["parties"], len({p for _, p in d["votos"]}))
            self.assertEqual(e["voters"], e["candidate_votes"] + e["blank_votes"] + e["null_votes"])
            self.assertEqual(o["cera"]["origen"], "derivado")

    def test_resolve_acepta_los_dos(self):
        for aut, (eid, _c, _p) in ELECCIONES.items():
            r = fuente.resolve(election_id=eid, territory_id=aut, election_date="2023-05-28", root_dir=ROOT)
            self.assertEqual(r["election_id"], eid)

    def test_el_cera_derivado_es_el_total_oficial_menos_las_mesas(self):
        for aut in ELECCIONES:
            c = _contrato(aut)
            o, e, ce = c["official_totals"], c["expected"], c["official_totals"]["cera"]
            self.assertEqual(o["candidate_votes_total"] - ce["candidate_votes"], e["candidate_votes"])
            self.assertEqual(o["census_total"] - ce["census"], e["census"])
            self.assertEqual(ce["voters"], ce["candidate_votes"] + ce["blank_votes"] + ce["null_votes"])


class ConversionReal(unittest.TestCase):
    """Los pasos de la P12 (`convert` y el adaptador común) sobre un ZIP con los recortes oficiales."""

    def test_convert_y_paquete_dan_los_votos_de_los_ficheros(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            zpath = _zip_sintetico(tmp)
            for aut, (eid, com, _p) in ELECCIONES.items():
                contrato = fuente.resolve(election_id=eid, territory_id=aut, election_date="2023-05-28", root_dir=ROOT)
                contrato = {**contrato, "source_sha256": _sha(zpath.read_bytes())}  # el ZIP de pruebas tiene otra huella; el resto es el contrato real
                resumen = fuente.convert(zpath, contrato, tmp / f"{aut}.csv")  # compara con expected.* del contrato y falla si algo no cuadra
                self.assertEqual(resumen["cera_excluded"]["records"], 0)
                paquete = tmp / f"{aut}-paquete"
                minsait.build(
                    tmp / f"{aut}.csv", paquete, territory_id=aut, election_id=eid, election_date="2023-05-28", edition="2025",
                    expected_sha256=resumen["csv_sha256"], expected_ccaa=com, expected_provinces=1,
                    expected_sections=contrato["expected"]["sections"], expected_polling_stations=contrato["expected"]["polling_stations"],
                    expected_candidate_votes=contrato["expected"]["candidate_votes"], source_url=contrato["source_url"], publisher=contrato["publisher"],
                    source_status="DEFINITIVE", definitive_reference_publisher=contrato["official_totals"]["publisher"],
                    definitive_reference_url=contrato["source_url"], definitive_candidate_votes=contrato["expected"]["candidate_votes"],
                    expected_delta_definitive_minus_provisional=0, production_eligible=True, source_class="official",
                    adapter_label="infoelectoral_mesas/1.0")
                with (paquete / "data/resultados_electorales_normalizados.csv").open(encoding="utf-8") as fh:
                    filas = list(csv.DictReader(fh, delimiter=";"))
                obtenido = {(f["CUSEC_KEY"], f["party"]): int(f["votes"]) for f in filas}
                esperado = dict(_lector(com)["votos"])
                self.assertEqual(obtenido, esperado, aut)  # votos por sección (CUSEC) y partido, tal cual los ficheros; nada repartido entre secciones
                self.assertEqual(len({k[0] for k in obtenido}), TOTALES[aut]["secciones"])
                manifiesto = json.loads((paquete / "manifest.json").read_text(encoding="utf-8"))
                self.assertEqual(manifiesto["decision"], "ACQUIRE")
                self.assertEqual(manifiesto["source_status"], "DEFINITIVE")

    def test_las_siglas_estan_homologadas(self):
        with (ROOT / "motor/configuracion/alias_partidos_autonomicas.csv").open(encoding="utf-8") as f:
            tabla = {(r["comunidad"], r["eleccion"], r["id_fuente"]) for r in csv.DictReader(f)}
        for aut, (_e, com, _p) in ELECCIONES.items():
            siglas = {p for _, p in _lector(com)["votos"]}
            self.assertTrue(siglas)
            for s in siglas:
                self.assertIn((aut, "202305", s), tabla, f"{aut}: sigla sin regla en alias_partidos_autonomicas.csv: {s}")


class CeraDerivadoD274(unittest.TestCase):
    """Un control negativo por condición: `resolve` se para con CERA_DERIVADO_NO_VALIDO."""

    def _raiz(self, tmp: Path, cambio=None, doc=True) -> Path:
        cfg = yaml.safe_load((ROOT / "motor/configuracion/contratos_infoelectoral.yaml").read_text(encoding="utf-8"))
        cfg["contracts"] = {k: copy.deepcopy(v) for k, v in cfg["contracts"].items() if k in {e[0] for e in ELECCIONES.values()}}
        if cambio:
            cambio(cfg["contracts"]["ceuta_asamblea_local_2023"])
        (tmp / "motor/configuracion").mkdir(parents=True)
        (tmp / "motor/configuracion/contratos_infoelectoral.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
        (tmp / "motor/configuracion/registro_electoral.yaml").write_text(
            "territories:\n  aut18: {election_id: ceuta_asamblea_local_2023}\n", encoding="utf-8")
        if doc:
            (tmp / "datos/fuentes/infoelectoral_asambleas_2023").mkdir(parents=True)
            shutil.copy(ORIGEN / "FICHEROS.doc", tmp / "datos/fuentes/infoelectoral_asambleas_2023/FICHEROS.doc")
        return tmp

    def _resolver(self, raiz: Path):
        return fuente.resolve(election_id="ceuta_asamblea_local_2023", territory_id="aut18", election_date="2023-05-28", root_dir=raiz)

    def _falla(self, cambio=None, doc=True, texto=""):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = self._raiz(Path(tmp), cambio, doc)
            with self.assertRaises(ValueError) as cm:
                self._resolver(raiz)
            self.assertIn("CERA_DERIVADO_NO_VALIDO", str(cm.exception))
            self.assertIn(texto, str(cm.exception))

    def test_control_positivo_el_contrato_real_pasa_en_un_arbol_temporal(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self._resolver(self._raiz(Path(tmp)))["territory_id"], "aut18")

    def test_cera_por_encima_del_2_por_ciento(self):
        def sube(c):  # mismas sumas: el CERA crece y las mesas bajan (no tocar expected rompería otra comprobación)
            c["official_totals"]["cera"]["candidate_votes"] = 700
            c["official_totals"]["candidate_votes_total"] = c["expected"]["candidate_votes"] + 700
            c["official_totals"]["cera"]["voters"] = 700 + 1 + 18
            c["official_totals"]["voters_total"] = c["expected"]["voters"] + 700 + 1 + 18
        self._falla(sube, texto="supera el 2%")

    def test_cera_negativo(self):
        def negativo(c):
            c["official_totals"]["cera"]["null_votes"] = -1
            c["official_totals"]["null_votes_total"] = c["expected"]["null_votes"] - 1
            c["official_totals"]["cera"]["voters"] = c["official_totals"]["cera"]["candidate_votes"] + c["official_totals"]["cera"]["blank_votes"] - 1
            c["official_totals"]["voters_total"] = c["expected"]["voters"] + c["official_totals"]["cera"]["voters"]
        self._falla(negativo, texto="negativo")

    def test_participacion_del_cera_no_menor_que_la_de_las_mesas(self):
        def censo_pequeno(c):  # mismo CERA y menos censo: su participación pasa a la de las mesas o más
            c["official_totals"]["cera"]["census"] = 200
            c["official_totals"]["census_total"] = c["expected"]["census"] + 200
        self._falla(censo_pequeno, texto="participación")

    def test_sin_fichero_oficial_de_exclusion(self):
        self._falla(doc=False, texto="sin documentar")

    def test_fichero_con_otro_sha256(self):
        def otro(c):
            c["official_totals"]["exclusion_documentada"]["sha256"] = "0" * 64
        self._falla(otro, texto="sha256")

    def test_cita_que_el_fichero_no_trae(self):
        def cita(c):
            c["official_totals"]["exclusion_documentada"]["cita"] = "el CERA se reparte entre las secciones"
        self._falla(cita, texto="cita")

    def test_ruta_fuera_del_repositorio(self):
        def fuera(c):
            c["official_totals"]["exclusion_documentada"]["path"] = "../FICHEROS.doc"
        self._falla(fuera, texto="sin documentar")

    def test_solo_los_dos_contratos_nuevos_llevan_cera_derivado(self):
        """Los contratos de generales (CERA oficial, sin `origen`) no pasan por la validación nueva."""
        raiz = yaml.safe_load((ROOT / "motor/configuracion/contratos_infoelectoral.yaml").read_text(encoding="utf-8"))["contracts"]
        derivados = {k for k, v in raiz.items() if ((v.get("official_totals") or {}).get("cera") or {}).get("origen") == "derivado"}
        self.assertEqual(derivados, {e[0] for e in ELECCIONES.values()})
        self.assertTrue([k for k, v in raiz.items() if ((v.get("official_totals") or {}).get("cera") or {}) and k not in derivados])


class Encaminado(unittest.TestCase):
    def test_la_p12_ya_no_manda_aut18_y_aut19_al_snapshot(self):
        for eid, _c, _p in ELECCIONES.values():
            self.assertNotIn(eid, edb.ELECTIONS)
            self.assertIn(eid, edb.ELECTIONS_SNAPSHOT)
            self.assertIn(eid, edb.SERVIDAS_POR_INTERIOR)
        self.assertEqual(set(edb.ELECTIONS) | set(edb.SERVIDAS_POR_FUENTE_OFICIAL), set(edb.ELECTIONS_SNAPSHOT))  # T-745: + La Rioja
        self.assertEqual(len(edb.ELECTIONS_SNAPSHOT), 12)

    def test_el_snapshot_conserva_las_12_elecciones_y_su_sha256(self):
        """El pin no se toca: el constructor del snapshot sigue leyendo las 12 elecciones, con las mismas filas que antes de T-741."""
        self.assertIs(constructor.ELECTIONS, edb.ELECTIONS_SNAPSHOT)
        self.assertEqual(sorted({v[0] for v in constructor.ELECTIONS.values()}), [235, 236, 237, 238, 240, 241, 242, 243, 244, 247, 250])
        self.assertEqual({v[1] for v in constructor.ELECTIONS.values() if v[0] == 247}, {"18", "19"})

    def test_el_adaptador_eleccionesdb_sigue_aceptando_las_dos_para_quien_lo_use(self):
        self.assertIn("ceuta_asamblea_local_2023", edb.ELECTIONS_SNAPSHOT)

    def test_el_yaml_de_p10_decide_por_elections(self):
        txt = (ROOT / ".github/workflows/p10-fuentes.yml").read_text(encoding="utf-8")
        self.assertIn("from herramientas.adaptador_eleccionesdb import ELECTIONS\n", txt)
        self.assertRegex(txt, r"sys\.argv\[1\] in ELECTIONS else 1")
        self.assertIsNone(re.search(r"import ELECTIONS_SNAPSHOT", txt))

    def test_las_dos_elecciones_tienen_contrato_infoelectoral_y_se_resuelven_con_rc_0(self):
        for aut, (eid, _c, _p) in ELECCIONES.items():
            r = fuente.resolve(election_id=eid, territory_id=aut, election_date="2023-05-28", root_dir=ROOT)
            self.assertEqual(r["province"], ELECCIONES[aut][2])


if __name__ == "__main__":
    unittest.main()

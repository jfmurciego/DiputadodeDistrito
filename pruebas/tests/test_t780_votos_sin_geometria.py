# -*- coding: utf-8 -*-
"""T-780: medición de los votos en secciones sin geometría en el seccionado del año (nac12, 2019-11: 1205002001).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1 · FECHA: 2026-12-09 · ESTADO: candidato
CAMBIOS: 1.0.1 (T-781): dos casos que faltaban, con control negativo: sucesora de otra provincia → apartada; punto fuera de todo el seccionado → excluida.
ANTERIOR: archivo/legacy/tests/test_t780_votos_sin_geometria_v1.0.0_20261209.py
MOTIVO: T-780. Sin red ni ZIP: geometrías sintéticas y el literal del espejo del Observatorio
  (data/201911/sekzioa/12.json, «1205002001»: [723, 532, 523, …] = 523 votos a candidaturas; son los 523 perdidos del run 48195105330).
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import contrato_historico_epoca as che  # noqa: E402
from shapely.geometry import box  # noqa: E402

SECCION = "1205002001"
VOTOS_ESPEJO = 523  # literal del espejo, no calculado


def _seccionado_2020():
    """Dos secciones del año (A a la izquierda, B a la derecha); la 1205002001 no está."""
    return {"1205001001": box(0, 0, 10, 10), "1205001002": box(10, 0, 20, 10)}


def _votos():
    return {"1205001001": 400, "1205001002": 300, SECCION: VOTOS_ESPEJO, "4600000001": 50}


class VotosSinGeometria(unittest.TestCase):
    def test_1205002001_toma_la_geometria_del_donante_mas_cercano(self):
        donante_2019 = {SECCION: box(12, 2, 14, 4), "1205001001": box(0, 0, 10, 10)}  # cae dentro de B
        r = che.votos_sin_geometria(_votos(), _seccionado_2020(), [(2019, lambda: donante_2019)], "12")
        self.assertEqual(r["votos_sin_geometria"], VOTOS_ESPEJO)
        self.assertEqual(len(r["secciones"]), 1)  # la de otra provincia (46) no cuenta
        f = r["secciones"][0]
        self.assertEqual((f["seccion"], f["votos"], f["destino"], f["donante_anio"], f["sucesora"]),
                         (SECCION, VOTOS_ESPEJO, "asignada", 2019, "1205001002"))
        self.assertEqual(r["votos_sin_donante_ni_sucesora"], 0)

    def test_control_negativo_sin_donante_sigue_siendo_perdida_declarada(self):
        r = che.votos_sin_geometria(_votos(), _seccionado_2020(), [(2019, lambda: {}), (2021, lambda: {})], "12")
        f = r["secciones"][0]
        self.assertEqual((f["destino"], f["donante_anio"], f["sucesora"]), ("excluida", None, None))
        self.assertEqual(r["votos_sin_donante_ni_sucesora"], VOTOS_ESPEJO)

    def test_mutacion_la_geometria_del_donante_decide_la_sucesora(self):
        """Si la geometría del donante cae en A en vez de B, la sucesora cambia: el resultado sale de la geometría, no de una constante."""
        donante = {SECCION: box(2, 2, 4, 4)}
        f = che.votos_sin_geometria(_votos(), _seccionado_2020(), [(2019, lambda: donante)], "12")["secciones"][0]
        self.assertEqual(f["sucesora"], "1205001001")
        self.assertNotEqual(f["sucesora"], "1205001002")

    def test_donante_mas_cercano_primero(self):
        """La primera lista que tiene la sección da la geometría (los donantes llegan ordenados por cercanía)."""
        cerca, lejos = {SECCION: box(12, 2, 14, 4)}, {SECCION: box(2, 2, 4, 4)}
        f = che.votos_sin_geometria(_votos(), _seccionado_2020(), [(2019, lambda: cerca), (2016, lambda: lejos)], "12")["secciones"][0]
        self.assertEqual((f["donante_anio"], f["sucesora"]), (2019, "1205001002"))

    def test_sucesora_de_otra_provincia_queda_apartada(self):
        """Si la geometría del donante cae en una sección de OTRA provincia, la sección se aparta (la provincia no se genera); no se reasigna."""
        geo = {**_seccionado_2020(), "4600000001": box(30, 0, 40, 10)}
        votos = {**_votos(), "4600000001": 50}
        fuera = che.votos_sin_geometria(votos, geo, [(2019, lambda: {SECCION: box(32, 2, 34, 4)})], "12")
        f = fuera["secciones"][0]
        self.assertEqual((f["destino"], f["sucesora"], f["donante_anio"]), ("apartada", "4600000001", 2019))
        self.assertEqual(fuera["votos_sin_donante_ni_sucesora"], VOTOS_ESPEJO)
        # control negativo: el mismo donante, pero cayendo en la sección de la propia provincia, la asigna
        dentro = che.votos_sin_geometria(votos, geo, [(2019, lambda: {SECCION: box(12, 2, 14, 4)})], "12")["secciones"][0]
        self.assertEqual((dentro["destino"], dentro["sucesora"]), ("asignada", "1205001002"))

    def test_punto_fuera_de_todo_el_seccionado_queda_excluido(self):
        """Centroide y punto representativo fuera de todas las secciones del año: excluida, con su motivo (no se inventa sucesora)."""
        r = che.votos_sin_geometria(_votos(), _seccionado_2020(), [(2019, lambda: {SECCION: box(100, 100, 102, 102)})], "12")
        f = r["secciones"][0]
        self.assertEqual((f["destino"], f["sucesora"], f["donante_anio"]), ("excluida", None, 2019))
        self.assertIn("fuera del seccionado", f["motivo"])
        self.assertEqual(r["votos_sin_donante_ni_sucesora"], VOTOS_ESPEJO)
        # control negativo: con el punto dentro de B se asigna
        dentro = che.votos_sin_geometria(_votos(), _seccionado_2020(), [(2019, lambda: {SECCION: box(12, 2, 14, 4)})], "12")["secciones"][0]
        self.assertEqual(dentro["destino"], "asignada")

    def test_seccion_en_el_seccionado_no_se_mide(self):
        geo = {**_seccionado_2020(), SECCION: box(15, 2, 16, 3)}
        r = che.votos_sin_geometria(_votos(), geo, [], "12")
        self.assertEqual((r["votos_sin_geometria"], r["secciones"]), (0, []))


class RepartoDeVotos(unittest.TestCase):
    """`repartir_votos_sin_geometria`: los votos de 1205002001 pasan a la sucesora; lo no resoluble queda declarado."""
    SEC = {"1205001001": {"votos": {"A": 300, "B": 100}, "censo": 900, "votantes": 450, "votos_candidaturas": 400},
           "1205001002": {"votos": {"A": 200, "B": 100}, "censo": 700, "votantes": 320, "votos_candidaturas": 300},
           SECCION: {"votos": {"A": 400, "B": 123}, "censo": 723, "votantes": 532, "votos_candidaturas": VOTOS_ESPEJO}}
    VALIDAS = {"1205001001", "1205001002"}

    def _reparto(self, donantes, validas=None):
        return che.repartir_votos_sin_geometria(self.SEC, [SECCION], _seccionado_2020(), donantes, validas or self.VALIDAS, {2019: "sha-2019"})

    def test_los_523_votos_pasan_a_la_sucesora_y_el_total_no_cambia(self):
        nuevo, inf = self._reparto([(2019, lambda: {SECCION: box(12, 2, 14, 4)})])
        self.assertNotIn(SECCION, nuevo)
        self.assertEqual(nuevo["1205001002"]["votos"], {"A": 600, "B": 223})
        self.assertEqual(nuevo["1205001002"]["votos_candidaturas"], 300 + VOTOS_ESPEJO)
        self.assertEqual(nuevo["1205001002"]["censo"], 700 + 723)
        self.assertEqual(sum(sum(v["votos"].values()) for v in nuevo.values()), sum(sum(v["votos"].values()) for v in self.SEC.values()))
        self.assertEqual((inf["votos_reasignados"], inf["votos_no_resueltos"]), (VOTOS_ESPEJO, 0))
        self.assertEqual({k: inf["reasignados"][0][k] for k in ("seccion", "donante_anio", "donante_sha256", "sucesora")},
                         {"seccion": SECCION, "donante_anio": 2019, "donante_sha256": "sha-2019", "sucesora": "1205001002"})

    def test_control_negativo_sin_donante_no_se_mueve_nada(self):
        nuevo, inf = self._reparto([(2019, lambda: {})])
        self.assertEqual(nuevo, self.SEC)
        self.assertEqual((inf["votos_reasignados"], inf["votos_no_resueltos"]), (0, VOTOS_ESPEJO))

    def test_sucesora_fuera_del_m06_no_se_asigna(self):
        nuevo, inf = self._reparto([(2019, lambda: {SECCION: box(12, 2, 14, 4)})], validas={"1205001001"})
        self.assertEqual(nuevo, self.SEC)
        self.assertIn("1205001002", inf["no_resueltos"][0]["motivo"])

    def test_mutacion_otra_geometria_otra_sucesora(self):
        nuevo, inf = self._reparto([(2019, lambda: {SECCION: box(2, 2, 4, 4)})])
        self.assertEqual(inf["reasignados"][0]["sucesora"], "1205001001")
        self.assertEqual(nuevo["1205001001"]["votos"], {"A": 700, "B": 223})
        self.assertEqual(nuevo["1205001002"], self.SEC["1205001002"])


@unittest.skipUnless(importlib.util.find_spec("geopandas"), "sin geopandas")
class ElectoralConSeccionFantasma(unittest.TestCase):
    """`electoral` real (M07/M08) con una sección con votos que no está en el M06 ni en el seccionado: con donante, perdidos=0; sin él, FAIL declarado."""
    SECS = ["2200101001", "2200101002", "2200101003", "2200101004"]
    FANTASMA = "2200101005"

    def _montar(self, d: Path):
        import geopandas as gpd
        import yaml
        distr = {"2200101001": 0, "2200101002": 0, "2200101003": 1, "2200101004": 1}
        root, fuentes, m06d = d / "root", d / "fuentes", d / "m06"
        m06d.mkdir()
        g = gpd.GeoDataFrame({"CUSEC_KEY": self.SECS, "district_id": [distr[s] for s in self.SECS], "POP_2020": [10] * 4, "CPRO": "22"},
                             geometry=[box(i, 0, i + 1, 1) for i in range(4)], crs=4326)
        g.to_file(m06d / "secciones.geojson", driver="GeoJSON")
        g.dissolve("district_id").reset_index()[["district_id", "geometry"]].to_file(m06d / "distritos.geojson", driver="GeoJSON")
        with open(m06d / "composicion.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["CUSEC_KEY", "district_id", "section_pop"])
            w.writerows([s, distr[s], 10] for s in self.SECS)
        r = {s: [100, 50, 40, [[0, 30], [1, 10]]] for s in self.SECS}
        r[self.FANTASMA] = [10, 6, 4, [[0, 3], [1, 1]]]
        ruta = fuentes / "nazioenbehatokia/data/201911/sekzioa/22.json"
        ruta.parent.mkdir(parents=True)
        ruta.write_text(json.dumps({"s": ["A", "B"], "k": [], "f": [], "b": [], "r": r}), encoding="utf-8")
        (fuentes / "seccionado_2020.zip").write_bytes(b"falso")
        (root / "motor/configuracion/historico_epoca").mkdir(parents=True)
        (root / "motor/configuracion/resultados_oficiales_congreso_2019_11.csv").write_text(
            "codigo,provincia,escanos_circunscripcion,partido,votos,escanos\n22,Huesca,2,A,123,2\n22,Huesca,2,B,41,0\n", encoding="utf-8")
        sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()  # noqa: E731
        c = {"eleccion": "2019-11", "fecha": "2019-11-10", "clave_espejo": "201911",
             "seccionado": {"fichero": "seccionado_2020.zip", "sha256": sha(fuentes / "seccionado_2020.zip")},
             "provincias": {"22": {"territorio": "nac22", "K": 2, "estado": "LISTA",
                                   "votos": {"ruta": "data/201911/sekzioa/22.json", "sha256": sha(ruta)}}}}
        che.ruta_contrato("2019-11", root).write_text(json.dumps(c), encoding="utf-8")
        (root / "motor/territorios/nac22/config").mkdir(parents=True)
        params = {"meta": {"run_name": "nac22_h2019_11"}, "io": {"project_root": {"path": str(root)}},
                  "modulos": {"modulo_06_consolidar_distritos": {
                      "out_geojson": str(m06d / "secciones.geojson"), "out_district_geojson": str(m06d / "distritos.geojson"),
                      "out_composition_csv": str(m06d / "composicion.csv"), "id_field": "CUSEC_KEY",
                      "district_field": "district_id", "pop_field": "POP_2020"}}}
        (root / "motor/territorios/nac22/config/nac22_h2019_11.yaml").write_text(yaml.safe_dump(params), encoding="utf-8")
        return root, fuentes

    def _correr(self, donante: dict):
        geo = {s: box(i, 0, i + 1, 1) for i, s in enumerate(self.SECS)}
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            root, fuentes = self._montar(d)
            don = [{"anio": 2019, "fichero": "seccionado_2019.zip", "sha256": "sha-2019", "ruta": Path("2019.zip")}]
            with mock.patch.object(che, "_secciones_seccionado", return_value=set(self.SECS)), \
                    mock.patch.object(che, "_geometrias_plano", side_effect=lambda ruta: geo if ruta.name == "seccionado_2020.zip" else donante), \
                    mock.patch.object(che, "_donantes_del_dir", return_value=don):
                rc = che.electoral("2019-11", "nac22", fuentes, d / "salida", root)
            pu = json.loads((d / "salida/PUERTA_nac22_2019_11.json").read_text(encoding="utf-8"))
            rec = json.loads((d / "salida/2019-11/nac22/reconciliacion.json").read_text(encoding="utf-8"))
            man = json.loads((d / "salida/2019-11/nac22/MANIFEST.json").read_text(encoding="utf-8"))
            return rc, pu, rec, man

    # foto: 2026-12-09 año del donante sintético del propio test (la cadena no lee ficheros vivos)
    def test_con_donante_perdidos_cero_y_el_caso_declarado(self):
        rc, pu, rec, man = self._correr({self.FANTASMA: box(2.2, 0.2, 2.8, 0.8)})  # cae en 2200101003 (distrito 1)
        self.assertEqual((rc, pu["estado"], pu["perdidos"]), (0, "PASS", 0))
        caso = rec["votos_sin_geometria"]["reasignados"][0]
        self.assertEqual((caso["seccion"], caso["votos"], caso["donante_anio"], caso["donante_sha256"], caso["sucesora"]),
                         (self.FANTASMA, 4, 2019, "sha-2019", "2200101003"))
        self.assertEqual(man["votos_sin_geometria"], rec["votos_sin_geometria"])

    def test_control_negativo_sin_geometria_en_el_donante_falla_cerrado(self):
        """Sin la geometría en el donante los 4 votos siguen perdidos (2,4 % de la provincia) y M07 corta: nada se arregla en silencio."""
        with self.assertRaises(SystemExit) as cm:
            self._correr({})
        self.assertIn("4/164", str(cm.exception))


if __name__ == "__main__":
    unittest.main()

# PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ANTERIOR: ninguna (fichero nuevo)
"""T-666b (Deslinde 1.6, D-266 punto 2): componentes físicos, reparto exacto de K y clases insulares con certificado.
Datos sintéticos (objetivo 100, suelo 85, techo 115 salvo que se diga): ninguna cifra oficial.

- clasificar: intervalo normal; «isla menor que un distrito»; intervalo vacío en el orden de D-268 (el primero que
  resuelve): ① «isla entre suelo y techo» (n exentos de suelo) aunque ② se desvíe menos; ② «isla indivisible mayor
  que el techo» solo si es un único municipio indivisible.
- repartir: suma K con desviación máxima mínima; reparto declarado dentro del intervalo respetado y fuera (o sin sumar
  K) falla cerrado con su código; K imposible → certificado; bordes P = suelo y P = techo.
- comprobar_declarado: K por partición con varios componentes y con exenciones declaradas.
- ruta real de M04: provincia con isla sin partición previa (componentes físicos aparte) y declarado que no cabe.
- componentes_fisicos: islas separadas y unidas por un enlace declarado.
- formar (OR-Tools): archipiélago con exenciones por partición → plan válido; sin la exención de la isla pequeña →
  certificado de su clase; isla indivisible sobre el techo con exención → plan, sin ella → certificado.
"""
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motor/paquetes" / "deslinde" / "src"))

from deslinde import componentes as C  # noqa: E402
from deslinde import formacion as F  # noqa: E402

try:
    import ortools  # noqa: F401
    HAY_ORTOOLS = True
except ImportError:
    HAY_ORTOOLS = False

OBJ, SUELO, TECHO, ATOM = Fraction(100), Fraction(85), Fraction(115), Fraction(115)


def _c(cid, *pobs):
    return C.Componente(cid, tuple((f"{cid}-{i}", p) for i, p in enumerate(pobs)))


class Clasificar(unittest.TestCase):
    def test_intervalo_normal(self):
        c = C.clasificar(_c("A", 100, 100, 100), OBJ, SUELO, TECHO, ATOM)
        self.assertEqual((c["permitidos"], c["clase"], c["certificado"]), ([3], None, None))
        self.assertEqual(C.clasificar(_c("A", 200, 200), OBJ, SUELO, TECHO, ATOM)["permitidos"], [4])

    def test_isla_menor(self):
        c = C.clasificar(_c("M", 70), OBJ, SUELO, TECHO, ATOM)
        self.assertEqual((c["permitidos"], c["clase"], c["exencion"]), ([1], C.MENOR, {1: "suelo"}))
        self.assertIn("isla menor que un distrito", c["certificado"]["lectura"])
        self.assertEqual(c["certificado"]["prueba"]["desigualdad"], "70 < 85")

    def test_isla_entre_peldano_1(self):
        c = C.clasificar(_c("E", 80, 80), OBJ, SUELO, TECHO, ATOM)  # 2 → 80 (−0,20); 1 → 160 (+0,60)
        self.assertEqual((c["clase"], c["permitidos"], c["exencion"]), (C.ENTRE, [2], {2: "suelo"}))
        self.assertEqual(c["certificado"]["prueba"]["eleccion"], "peldaño_1")

    def test_isla_entre_peldano_1_aunque_se_desvie_mas(self):
        # 2 → 65 (−0,35); 1 → 130 (+0,30): manda el orden de D-268 (el primero que resuelve), no la desviación
        c = C.clasificar(_c("E", 65, 65), OBJ, SUELO, TECHO, ATOM)
        self.assertEqual((c["clase"], c["permitidos"], c["exencion"]), (C.ENTRE, [2], {2: "suelo"}))
        self.assertEqual(c["certificado"]["prueba"]["eleccion"], "peldaño_1")
        self.assertIn("peldaño_2", c["certificado"]["prueba"]["opciones"])

    def test_isla_indivisible_peldano_2(self):
        # un solo municipio de 130, indivisible (límite atómico 1,75): ① no la puede partir → ②
        c = C.clasificar(_c("I", 130), OBJ, SUELO, TECHO, Fraction(175))
        self.assertEqual((c["clase"], c["permitidos"], c["exencion"]), (C.INDIVISIBLE, [1], {1: "techo"}))
        self.assertEqual(c["certificado"]["prueba"]["eleccion"], "peldaño_2")
        self.assertIn("isla indivisible mayor que el techo", c["certificado"]["lectura"])
        # con el límite atómico del Congreso (1,15 = techo) un municipio sobre el techo es divisible: ①
        self.assertEqual(C.clasificar(_c("I", 130), OBJ, SUELO, TECHO, ATOM)["clase"], C.ENTRE)

    def test_entre_con_tres_o_mas_solo_peldano_1(self):
        # 3 distritos: 85·2=170 < P=260 < 3·85=255? no; P=250: ⌈250/115⌉=3 > ⌊250/85⌋=2
        c = C.clasificar(_c("E", 125, 125), OBJ, SUELO, TECHO, Fraction(175))
        self.assertEqual((c["clase"], c["permitidos"]), (C.ENTRE, [3]))
        self.assertFalse(c["certificado"]["prueba"]["opciones"]["peldaño_2"]["admisible"])


class Repartir(unittest.TestCase):
    def test_suma_k_y_desviacion_minima(self):
        comps = [_c("A", 100, 100, 100, 90), _c("M", 70), _c("E", 80, 80)]
        inf = C.repartir(comps, 7, OBJ, SUELO, TECHO, ATOM)
        self.assertEqual(inf["reparto"], {"A": 4, "M": 1, "E": 2})
        self.assertEqual((inf["exentos_suelo"], inf["exentos_techo"]), (["E", "M"], []))
        self.assertEqual(len(inf["certificados"]), 2)

    def test_elige_el_de_menor_desviacion_maxima(self):
        # A admite 3 o 4 (340/4=85, 340/3=113,3); con K=5 y E fijo en 1 → A=4; con K=4 → A=3
        comps = [_c("A", 100, 100, 70, 70), _c("E", 100)]
        self.assertEqual(C.repartir(comps, 5, OBJ, SUELO, TECHO, ATOM)["reparto"], {"A": 4, "E": 1})
        self.assertEqual(C.repartir(comps, 4, OBJ, SUELO, TECHO, ATOM)["reparto"], {"A": 3, "E": 1})

    def test_declarado_dentro_se_respeta(self):
        comps = [_c("A", 100, 100, 100, 90), _c("M", 70), _c("E", 80, 80)]
        inf = C.repartir(comps, 7, OBJ, SUELO, TECHO, ATOM, declarado={"A": 4, "M": 1, "E": 2})
        self.assertTrue(inf["declarado"]["coincide_con_exacto"])
        # B y D (600) admiten 6 o 7 (⌈600/115⌉ = 6, ⌊600/85⌋ = 7); con K=13 el exacto da 6 a uno y 7 al otro: el
        # declarado al revés está dentro del intervalo, se respeta y el informe dice que no coincide
        comps = [_c("B", *[100] * 6), _c("D", *[100] * 6)]
        exacto = C.repartir(comps, 13, OBJ, SUELO, TECHO, ATOM)["reparto"]
        al_reves = {"B": exacto["D"], "D": exacto["B"]}
        self.assertNotEqual(al_reves, exacto)
        inf = C.repartir(comps, 13, OBJ, SUELO, TECHO, ATOM, declarado=al_reves)
        self.assertFalse(inf["declarado"]["coincide_con_exacto"])
        self.assertEqual(inf["declarado"]["reparto"], al_reves)

    def test_exenciones_declaradas_entran_en_el_exacto(self):
        # L (140) es «entre suelo y techo»: su clase admite 2; con la exención de techo declarada (D-83) también 1.
        # Con K=2 y Q (100) en 1, solo 1 + 1 cabe: el exacto lo halla si recibe los permitidos con la exención
        comps = [_c("L", 70, 70), _c("Q", 100)]
        self.assertIsNone(C.repartir(comps, 2, OBJ, SUELO, TECHO, ATOM)["reparto"])
        per = {"L": C.permitidos_declarados(comps[0], OBJ, SUELO, TECHO, ATOM, exento_techo=True, tope=2), "Q": [1]}
        inf = C.repartir(comps, 2, OBJ, SUELO, TECHO, ATOM, declarado={"L": 1, "Q": 1}, permitidos=per)
        self.assertEqual(inf["reparto"], {"L": 1, "Q": 1})
        self.assertTrue(inf["declarado"]["coincide_con_exacto"])

    def test_declarado_fuera_del_intervalo_falla_cerrado(self):
        comps = [_c("A", 100, 100, 100, 90), _c("M", 70), _c("E", 80, 80)]
        with self.assertRaises(C.RepartoDeclaradoError) as e:  # A=5 (admite 4) y E=1 (admite 2): suma 7
            C.repartir(comps, 7, OBJ, SUELO, TECHO, ATOM, declarado={"A": 5, "M": 1, "E": 1})
        self.assertEqual(e.exception.codigo, C.DECLARADO_FUERA)
        self.assertEqual(sorted(e.exception.detalle["fuera"]), ["A", "E"])

    def test_declarado_que_no_suma_k_falla_cerrado(self):
        comps = [_c("A", 100, 100, 100, 90), _c("M", 70), _c("E", 80, 80)]
        with self.assertRaises(C.RepartoDeclaradoError) as e:
            C.repartir(comps, 7, OBJ, SUELO, TECHO, ATOM, declarado={"A": 4, "M": 1, "E": 1})
        self.assertEqual(e.exception.codigo, C.DECLARADO_SUMA)

    def test_declarado_por_particion_con_exenciones(self):
        # partición P con dos componentes (tierra 200 → [2]; isla 70 → clase menor, [1]); Q: 100 → [1]
        fis = {"P": [_c("P#1", 100, 100), _c("P#2", 70)], "Q": [_c("Q#1", 100)]}
        r = C.comprobar_declarado(fis, {"P": 3, "Q": 1}, 4, OBJ, SUELO, TECHO, ATOM)
        self.assertEqual(r["particiones"]["P"]["alcanzables"], [3])
        with self.assertRaises(C.RepartoDeclaradoError) as e:
            C.comprobar_declarado(fis, {"P": 4, "Q": 0}, 4, OBJ, SUELO, TECHO, ATOM)
        self.assertEqual(e.exception.codigo, C.DECLARADO_FUERA)
        # una exención de suelo declarada quita el límite superior; una de techo admite 1 distrito (D-83)
        r = C.comprobar_declarado(fis, {"P": 4, "Q": 1}, 5, OBJ, SUELO, TECHO, ATOM, exentas_suelo=["P"])
        self.assertIn(4, r["particiones"]["P"]["alcanzables"])
        fis2 = {"L": [_c("L#1", 70, 70)], "Q": [_c("Q#1", 100)]}  # L: 140 → clase entre suelo y techo, [2]
        with self.assertRaises(C.RepartoDeclaradoError):
            C.comprobar_declarado(fis2, {"L": 1, "Q": 1}, 2, OBJ, SUELO, TECHO, ATOM)
        r = C.comprobar_declarado(fis2, {"L": 1, "Q": 1}, 2, OBJ, SUELO, TECHO, ATOM, exentas_techo=["L"])
        self.assertEqual(r["particiones"]["L"]["alcanzables"], [1])

    def test_bordes_suelo_y_techo(self):
        # P = suelo (85): 1 distrito, sin clase; P = techo (115): 1 distrito, sin clase; 2·suelo y 2·techo: 2
        for p in (85, 115):
            c = C.clasificar(_c("X", p), OBJ, SUELO, TECHO, ATOM)
            self.assertEqual((c["permitidos"], c["clase"]), ([1], None), p)
        self.assertEqual(C.clasificar(_c("X", 170), OBJ, SUELO, TECHO, ATOM)["permitidos"], [2])
        self.assertEqual(C.clasificar(_c("X", 230), OBJ, SUELO, TECHO, ATOM)["permitidos"], [2])
        self.assertEqual(C.clasificar(_c("X", 84), OBJ, SUELO, TECHO, ATOM)["clase"], C.MENOR)
        self.assertEqual(C.clasificar(_c("X", 116), OBJ, SUELO, TECHO, Fraction(175))["clase"], C.INDIVISIBLE)

    def test_k_imposible_certificado(self):
        inf = C.repartir([_c("A", 100), _c("M", 70)], 5, OBJ, SUELO, TECHO, ATOM)
        self.assertIsNone(inf["reparto"])
        self.assertEqual(inf["certificado"]["clase"], C.IMPOSIBLE)


class ComponentesFisicos(unittest.TestCase):
    def test_islas_y_enlace_declarado(self):
        secs = [("a1", 10, "07", "07001"), ("a2", 10, "07", "07001"), ("b1", 5, "07", "07002"),
                ("c1", 3, "07", "07003")]
        comps = C.componentes_fisicos(secs, [("a1", "a2")])
        self.assertEqual([(c.id, c.poblacion) for c in comps["07"]], [("07#1", 20), ("07#2", 5), ("07#3", 3)])
        comps = C.componentes_fisicos(secs, [("a1", "a2"), ("b1", "c1")])  # enlace declarado b–c
        self.assertEqual([c.poblacion for c in comps["07"]], [20, 8])


def _cfg_islas(cuotas, exentas=(), techo=(), k=None):
    val = {"expected_districts": k or sum(cuotas.values()), "population_floor_ratio": 0.85,
           "population_cap_ratio": 1.15, "target_tolerance_ratio": 0.15,
           "require_single_province_per_district": True, "province_districts": dict(cuotas),
           "require_municipality_discipline": True, "max_mixed_districts_per_split_municipality": 1,
           "population_floor_exempt_partitions": list(exentas), "require_graph_contiguity": True}
    if techo:
        val["population_cap_exempt_partitions"] = list(techo)
        val["population_cap_exempt_partition_decisions"] = {p: {
            "decided_at": "2026-12-02", "decided_by": "propietario", "decision": "sintético", "reason": "test",
            "evidence": "test"} for p in techo}
    return {"validation": val}


def _archipielago():
    """A: 7 municipios de 110 en línea (K=7); M: 70 (K=1, bajo el suelo); E: 80 + 80 (K=2, peldaño ①).
    Total 1.000 y K=10: objetivo 100, suelo 85, techo 115."""
    secs, aristas = [], []
    for i in range(7):
        secs.append(F.Seccion(f"A{i}", 110, "07-C01", f"0700{i}:07-C01"))
        if i:
            aristas.append((f"A{i - 1}", f"A{i}", 10.0))
    secs.append(F.Seccion("M0", 70, "07-C02", "07100:07-C02"))
    secs += [F.Seccion("E0", 80, "07-G01", "07200:07-G01"), F.Seccion("E1", 80, "07-G01", "07201:07-G01")]
    aristas.append(("E0", "E1", 10.0))
    return secs, aristas


@unittest.skipUnless(HAY_ORTOOLS, "sin OR-Tools")
class FormarIslas(unittest.TestCase):
    def _formar(self, cfg, secs, aristas, atom=1.15):
        total = sum(s.poblacion for s in secs)
        reglas = F.reglas_desde_contrato(cfg, total, atom)
        return F.formar(secs, aristas, reglas, tiempos={"nivel1": 10, "nivel2": 5, "presupuesto": 60, "reloj": 120})

    def test_archipielago_con_exenciones_da_plan_valido(self):
        secs, aristas = _archipielago()
        cfg = _cfg_islas({"07-C01": 7, "07-C02": 1, "07-G01": 2}, exentas=["07-C02", "07-G01"])
        res = self._formar(cfg, secs, aristas)
        self.assertEqual(res.estado, "PLAN", res.motivo)
        self.assertEqual(F.validar(res, secs, aristas, cfg), [])
        self.assertEqual(len(set(res.plan.values())), 10)
        # el reparto exacto de K coincide con el declarado
        comps = [C.Componente(p, tuple(sorted({s.municipio: s.poblacion for s in secs if s.provincia == p}.items())))
                 for p in ("07-C01", "07-C02", "07-G01")]
        inf = C.repartir(comps, 10, OBJ, SUELO, TECHO, ATOM, declarado=cfg["validation"]["province_districts"])
        self.assertTrue(inf["declarado"]["coincide_con_exacto"])
        self.assertEqual(inf["exentos_suelo"], ["07-C02", "07-G01"])

    def test_isla_pequena_sin_exencion_da_certificado_de_su_clase(self):
        secs, aristas = _archipielago()
        cfg = _cfg_islas({"07-C01": 7, "07-C02": 1, "07-G01": 2}, exentas=["07-G01"])
        res = self._formar(cfg, secs, aristas)
        self.assertEqual(res.estado, "CERTIFICADO")
        self.assertEqual((res.certificado["provincia"], res.certificado["clase"]), ("07-C02", "isla_menor_que_distrito"))
        self.assertIn("isla menor que un distrito", res.certificado["lectura"])

    def test_isla_entre_suelo_y_techo_con_un_distrito(self):
        # A: 100 + 100 (K=2); L: 70 + 70 (K=1). Total 340, K=3: objetivo 113,3, suelo 96,3, techo 130,3. Con la
        # exención de techo declarada (D-83) hay plan; sin ella, certificado: D-268 pide ① (2 distritos exentos de
        # suelo), que con K=1 no cabe
        secs = [F.Seccion("A0", 100, "35-C01", "35001:35-C01"), F.Seccion("A1", 100, "35-C01", "35002:35-C01"),
                F.Seccion("L0", 70, "35-G01", "35100:35-G01"), F.Seccion("L1", 70, "35-G01", "35101:35-G01")]
        aristas = [("A0", "A1", 5.0), ("L0", "L1", 5.0)]
        cfg = _cfg_islas({"35-C01": 2, "35-G01": 1}, techo=["35-G01"])
        res = self._formar(cfg, secs, aristas)
        self.assertEqual(res.estado, "PLAN", res.motivo)
        self.assertEqual(F.validar(res, secs, aristas, cfg), [])
        res = self._formar(_cfg_islas({"35-C01": 2, "35-G01": 1}), secs, aristas)
        self.assertEqual((res.estado, res.certificado["clase"]), ("CERTIFICADO", "isla_entre_suelo_y_techo"))
        self.assertEqual(res.certificado["prueba"]["prueba"]["eleccion"], "peldaño_1")

    def test_isla_indivisible_sobre_techo_da_su_certificado(self):
        # L: un solo municipio de 140 con límite atómico 1,75 (objetivo 113,3, techo 130,3): clase indivisible
        secs = [F.Seccion("A0", 100, "35-C01", "35001:35-C01"), F.Seccion("A1", 100, "35-C01", "35002:35-C01"),
                F.Seccion("L0", 140, "35-G01", "35100:35-G01")]
        res = self._formar(_cfg_islas({"35-C01": 2, "35-G01": 1}), secs, [("A0", "A1", 5.0)], atom=1.75)
        self.assertEqual((res.estado, res.certificado["clase"]), ("CERTIFICADO", "isla_indivisible_sobre_techo"))

    def test_techo_exento_con_mas_de_un_distrito_falla_cerrado(self):
        secs, aristas = _archipielago()
        reglas = F.reglas_desde_contrato(_cfg_islas({"07-C01": 7, "07-C02": 1, "07-G01": 2}), 1000, 1.15)
        from dataclasses import replace
        with self.assertRaises(F.FormacionError):
            F.formar(secs, aristas, replace(reglas, exentas_techo_particion=frozenset({"07-G01"})))

@unittest.skipUnless(HAY_ORTOOLS, "sin OR-Tools")
class RutaM04(unittest.TestCase):
    """Ruta real de M04 (ddd_core.m04_formacion_global.formar_global) sobre una provincia con una isla y SIN
    partición previa: los componentes físicos salen del grafo y se clasifican por separado; lo declarado que no cabe
    para con su código."""

    def _montar(self, td, k):
        import json
        try:
            import geopandas as gpd
            import yaml
            from shapely.geometry import box
        except ImportError:
            self.skipTest("sin geopandas")
        ids = ["3600100001", "3600100002", "3600200001"]  # 36001 en tierra (2 secciones); 36002, isla
        g = gpd.GeoDataFrame({"CUSEC": ids, "CPRO": ["36"] * 3, "CUMUN": ["36001", "36001", "36002"],
                              "NMUN": ["Tierra", "Tierra", "Isla"]},
                             geometry=[box(0, 0, 1, 1), box(1, 0, 2, 1), box(5, 5, 6, 6)], crs="EPSG:25829")
        geo, grafo = Path(td) / "m01.geojson", Path(td) / "m03.json"
        g.to_file(geo, driver="GeoJSON")
        grafo.write_text(json.dumps({"nodes": [{"id": i, "pop": 100} for i in ids],
                                     "edges": [{"u": ids[0], "v": ids[1], "shared_border_m": 1.0}]}), encoding="utf-8")
        cfg = _cfg_islas({"36": k})
        cfg["modulos"] = {"modulo_04_generar_semillas": {
            "in_geojson": str(geo), "in_graph_json": str(grafo), "id_field": "CUSEC", "province_field": "CPRO",
            "municipality_field": "CUMUN", "out_geojson": str(Path(td) / "x_m04_semillas.geojson.zip"),
            "out_report": str(Path(td) / "x_m04_informe.json"), "formation": "global"}}
        contrato = Path(td) / "contrato.yaml"
        contrato.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
        return contrato

    def test_isla_sin_particion_se_clasifica_aparte(self):
        import json
        import tempfile
        from ddd_core import m04_formacion_global as G
        with tempfile.TemporaryDirectory() as td:
            via = G.formar_global(str(self._montar(td, 3)), {"entrada": "test", "causa": "test"})
            self.assertEqual(via, "global")
            inf = json.loads((Path(td) / "x_m04_informe.json").read_text(encoding="utf-8"))
            comp = inf["formation"]["deslinde"]["componentes"]
            self.assertEqual([c["componente"] for c in comp["componentes"]], ["36#1", "36#2"])
            self.assertEqual(comp["reparto"], {"36#1": 2, "36#2": 1})
            self.assertEqual(comp["no_conexas"], {"36": [200, 100]})
            self.assertTrue(comp["declarado"]["coincide_con_exacto"])

    def test_declarado_que_no_cabe_falla_cerrado(self):
        # K=4: objetivo 75, techo 86,25 → la isla (100) admite 2 y la tierra (200) 3: la provincia solo admite 5
        import tempfile
        from ddd_core import m04_formacion_global as G
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaisesRegex(SystemExit, "COMPONENTES_DECLARADO_FUERA"):
                G.formar_global(str(self._montar(td, 4)), {"entrada": "test", "causa": "test"})
            self.assertFalse((Path(td) / "x_m04_semillas.geojson.zip").exists())


if __name__ == "__main__":
    unittest.main()

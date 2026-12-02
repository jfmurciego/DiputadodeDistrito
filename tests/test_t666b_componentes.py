# PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ANTERIOR: ninguna (fichero nuevo)
"""T-666b (Deslinde 1.6, D-266 punto 2): componentes físicos, reparto exacto de K y clases insulares con certificado.
Datos sintéticos (objetivo 100, suelo 85, techo 115 salvo que se diga): ninguna cifra oficial.

- clasificar: intervalo normal; «isla menor que un distrito»; intervalo vacío en el orden de D-268 (el primero que
  resuelve): ① «isla entre suelo y techo» (n exentos de suelo) aunque ② se desvíe menos; ② «isla indivisible mayor
  que el techo» solo si es un único municipio indivisible.
- repartir: suma K con desviación máxima mínima; reparto declarado comprobado; K imposible → certificado.
- componentes_fisicos: islas separadas y unidas por un enlace declarado.
- formar (OR-Tools): archipiélago con exenciones por partición → plan válido; sin la exención de la isla pequeña →
  certificado de su clase; isla indivisible sobre el techo con exención → plan, sin ella → certificado.
"""
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "paquetes" / "deslinde" / "src"))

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

    def test_declarado_se_comprueba(self):
        comps = [_c("A", 100, 100, 100, 90), _c("M", 70), _c("E", 80, 80)]
        inf = C.repartir(comps, 7, OBJ, SUELO, TECHO, ATOM, declarado={"A": 4, "M": 1, "E": 2})
        self.assertTrue(inf["declarado"]["coincide_con_exacto"])
        inf = C.repartir(comps, 7, OBJ, SUELO, TECHO, ATOM, declarado={"A": 5, "M": 1, "E": 1})
        self.assertFalse(inf["declarado"]["coincide_con_exacto"])
        self.assertEqual(inf["declarado"]["fuera_de_lo_permitido"], ["A", "E"])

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

if __name__ == "__main__":
    unittest.main()

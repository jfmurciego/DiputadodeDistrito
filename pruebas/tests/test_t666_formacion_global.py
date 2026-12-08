# PROYECTO: Diputado de Distrito · VERSIÓN: 1.2.0 · FECHA: 2026-12-02 · ANTERIOR: archivo/legacy/tests/test_t666_formacion_global_v1.1.0.py
# CAMBIOS 1.2.0 (T-666b, PR-3): el modelo 2.0 admite dos mixtos por municipio partido; fuera de alcance queda > 2.
# CAMBIOS 1.1.0 (T-666b): las islas (exenciones por partición) ya entran en la formación global (Deslinde 1.6); el test
#   que exigía FormacionError pasa a comprobar que las exenciones llegan a las reglas, y la exención de techo con más de
#   un distrito sigue fallando cerrado.
"""T-666 (Deslinde 1.4): formación global exacta. Casos sintéticos por clase y entrada condicional.

- Factible: ciudad divisible entre un pueblo bajo el suelo (con trozo de la ciudad) y otro que va solo.
- Imposible por la regla de un solo mixto (clase «reparto global»): los dos pueblos necesitan trozo de la ciudad.
- Imposible local (clase «enclave bajo el suelo»): pueblo bajo el suelo entre dos indivisibles que suman de más.
- Determinismo: misma entrada, mismo plan.
- Entrada condicional: lo que hoy pasa (formación válida, o reparada por la optimización) no llama a Deslinde; una
  sonda fallida o una parada por datos tampoco.
- Málaga 2025 (fixture con procedencia): sin la exención de Fuengirola, certificado local; con ella, nivel 1 factible.
- Fuera de alcance (más de dos mixtos o sin disciplina municipal): falla cerrado.
"""
import sys
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motor/paquetes" / "deslinde" / "src"))

from deslinde import formacion as F  # noqa: E402

try:
    import ortools  # noqa: F401
    HAY_ORTOOLS = True
except ImportError:
    HAY_ORTOOLS = False


def _cfg(k, max_mixtos=1, exentos=()):
    return {"validation": {"expected_districts": k, "population_floor_ratio": 0.85, "population_cap_ratio": 1.15,
                           "target_tolerance_ratio": 0.15, "require_single_province_per_district": True,
                           "province_districts": {"28": k}, "require_municipality_discipline": True,
                           "max_mixed_districts_per_split_municipality": max_mixtos,
                           "population_floor_exempt_municipalities": list(exentos),
                           "require_graph_contiguity": True}}


def _ciudad_entre_pueblos(pob_pueblo=40, filas=4, cols=5, pob_sec=14, pob_derecha=None):
    """Pueblo 28001 (una sección) | ciudad 28002 (rejilla) | pueblo 28003 (una sección), en línea."""
    secs, aristas = [], []
    cid = lambda f, c: f"2800200{f}{c:02d}"
    for f in range(filas):
        for c in range(cols):
            secs.append(F.Seccion(cid(f, c), pob_sec, "28", "28002"))
            if c + 1 < cols:
                aristas.append((cid(f, c), cid(f, c + 1), 100.0))
            if f + 1 < filas:
                aristas.append((cid(f, c), cid(f + 1, c), 100.0))
    secs += [F.Seccion("2800100001", pob_pueblo, "28", "28001"), F.Seccion("2800300001", pob_derecha or pob_pueblo, "28", "28003")]
    for f in range(filas):
        aristas.append(("2800100001", cid(f, 0), 50.0))
        aristas.append(("2800300001", cid(f, cols - 1), 50.0))
    return secs, aristas


def _reglas(cfg, total):
    return F.reglas_desde_contrato(cfg, total, 1.15)


@unittest.skipUnless(HAY_ORTOOLS, "ortools no instalado")
class FormacionGlobal(unittest.TestCase):
    TIEMPOS = {"nivel1": 20.0, "nivel2": 10.0}

    def test_factible_da_plan_valido(self):
        # pueblo 28001 (40) bajo el suelo necesita un trozo de la ciudad; 28003 (95) va solo
        secs, aristas = _ciudad_entre_pueblos(pob_derecha=95)
        cfg = _cfg(4)
        res = F.formar(secs, aristas, _reglas(cfg, sum(s.poblacion for s in secs)), tiempos=self.TIEMPOS)
        self.assertEqual(res.estado, "PLAN", res.motivo)
        self.assertEqual(F.validar(res, secs, aristas, cfg), [])
        self.assertEqual(len(set(res.plan.values())), 4)
        # los pueblos van enteros y con un trozo de la ciudad; los distritos propios de la ciudad son cerrados
        self.assertTrue(res.unidad["2800100001"].endswith(":M"))
        self.assertTrue(any(u.endswith(":R") for u in res.unidad.values()))
        self.assertTrue(all(res.cerrada[s] == res.unidad[s].split(":")[2].startswith("U") for s in res.plan))

    def test_un_solo_mixto_da_certificado_global(self):
        secs, aristas = _ciudad_entre_pueblos()
        cfg = _cfg(4, max_mixtos=1)
        res = F.formar(secs, aristas, _reglas(cfg, sum(s.poblacion for s in secs)), tiempos=self.TIEMPOS)
        self.assertEqual(res.estado, "CERTIFICADO", res.motivo)
        c = res.certificado
        self.assertEqual(c["schema"], F.ESQUEMA_CERTIFICADO)
        self.assertEqual(c["clase"], "global")
        self.assertEqual(c["prueba"]["tipo"], "cpsat_infactible")
        self.assertTrue(c["prueba"]["familias"])  # núcleo de reglas en conflicto (asunciones de CP-SAT)
        self.assertIn("reparto global", c["lectura"])
        for k in ("huella_entrada", "huella_reglas", "ortools", "modelo", "version"):
            self.assertTrue(c[k])

    def test_enclave_bajo_el_suelo_da_certificado_local(self):
        # 28001 (40) solo linda con 28002 (70) y 28003 (70), indivisibles; K=2 sobre 180: suelo 76,5, techo 103,5
        secs = [F.Seccion("2800100001", 40, "28", "28001"), F.Seccion("2800200001", 70, "28", "28002"),
                F.Seccion("2800300001", 70, "28", "28003")]
        aristas = [("2800100001", "2800200001", 10.0), ("2800100001", "2800300001", 10.0)]
        cfg = _cfg(2)
        res = F.formar(secs, aristas, _reglas(cfg, 180), tiempos=self.TIEMPOS)
        self.assertEqual(res.estado, "CERTIFICADO")
        self.assertEqual(res.certificado["clase"], "enclave_bajo_suelo")
        self.assertEqual(res.certificado["regla"], "R-POB-SUELO")
        self.assertIn("28001", res.certificado["zona"])
        self.assertIn("enclave bajo el suelo", res.certificado["lectura"])

    def test_exencion_declarada_de_suelo_es_entrada_no_relajacion(self):
        # línea A(30)–B(30)–C(80)–D(80), K=3: sin exención, A no llega al suelo (certificado);
        # con la exención declarada de A (clase b), {A,B} {C} {D} es un plan válido
        secs = [F.Seccion(f"2800{i}00001", p, "28", f"2800{i}") for i, p in ((1, 30), (2, 30), (3, 80), (4, 80))]
        aristas = [("2800100001", "2800200001", 1.0), ("2800200001", "2800300001", 1.0),
                   ("2800300001", "2800400001", 1.0)]
        sin = F.formar(secs, aristas, _reglas(_cfg(3), 220), tiempos=self.TIEMPOS)
        self.assertEqual(sin.estado, "CERTIFICADO")
        cfg = _cfg(3, exentos=("28001",))
        res = F.formar(secs, aristas, _reglas(cfg, 220), tiempos=self.TIEMPOS)
        self.assertEqual(res.estado, "PLAN", res.motivo)
        self.assertEqual(F.validar(res, secs, aristas, cfg), [])

    def test_determinista(self):
        secs, aristas = _ciudad_entre_pueblos(pob_derecha=95)
        cfg = _cfg(4)
        r1 = F.formar(secs, aristas, _reglas(cfg, 415), tiempos=self.TIEMPOS)
        r2 = F.formar(list(reversed(secs)), list(reversed(aristas)), _reglas(cfg, 415), tiempos=self.TIEMPOS)
        self.assertEqual(r1.plan, r2.plan)
        self.assertEqual(r1.unidad, r2.unidad)


@unittest.skipUnless(HAY_ORTOOLS, "ortools no instalado")
class Presupuesto(unittest.TestCase):
    def test_presupuesto_agotado_no_es_certificado(self):
        secs, aristas = _ciudad_entre_pueblos(pob_derecha=95)
        res = F.formar(secs, aristas, _reglas(_cfg(4), 415), tiempos={"presupuesto": 0.0, "nivel1": 5.0})
        self.assertIn(res.estado, ("PLAN", "SIN_SOLUCION"))  # la primera resolución siempre se intenta
        self.assertIsNone(res.certificado)


FIXTURE_MALAGA = ROOT / "pruebas/tests" / "fixtures" / "t666_malaga_2025" / "malaga_2025.json"


def _malaga(exento: bool):
    import json
    d = json.loads(FIXTURE_MALAGA.read_text(encoding="utf-8"))
    secs = [F.Seccion(s, p, "29", m) for s, p, m in d["secciones"]]
    cfg = _cfg(15, exentos=("29054",) if exento else ())
    cfg["validation"]["province_districts"] = {"29": 15}
    return secs, [tuple(a) for a in d["aristas"]], d["nombres"], cfg


@unittest.skipUnless(HAY_ORTOOLS, "ortools no instalado")
class MalagaReal(unittest.TestCase):
    """Málaga 2025 (datos oficiales del fixture, con su procedencia y sha256)."""

    def test_sin_la_exencion_de_fuengirola_certificado_local(self):
        secs, aristas, nombres, cfg = _malaga(exento=False)
        res = F.formar(secs, aristas, _reglas(cfg, sum(s.poblacion for s in secs)), nombres=nombres,
                       tiempos={"nivel1": 5.0})
        self.assertEqual(res.estado, "CERTIFICADO")
        self.assertEqual(res.certificado["clase"], "enclave_bajo_suelo")
        self.assertEqual(res.certificado["zona"][0], "29054")
        self.assertIn("Fuengirola (84.857)", res.certificado["lectura"])
        self.assertIn("Mijas", res.certificado["lectura"])
        self.assertIn("Benalmádena", res.certificado["lectura"])

    def test_con_la_exencion_declarada_formar_da_plan_valido(self):
        # camino completo: nivel 1, nivel 2 y reparto de restos con el particionador de la formación de hoy
        from ddd_core.m04_formacion_global import particionador
        secs, aristas, nombres, cfg = _malaga(exento=True)
        reglas = _reglas(cfg, sum(s.poblacion for s in secs))
        res = F.formar(secs, aristas, reglas, nombres=nombres, particionar=particionador(reglas), territorio="nac29")
        self.assertEqual(res.estado, "PLAN", res.motivo)
        self.assertEqual(F.validar(res, secs, aristas, cfg), [])
        self.assertEqual(len(set(res.plan.values())), 15)
        fuengirola = {res.plan[s.id] for s in secs if s.municipio == "29054"}
        self.assertEqual(len(fuengirola), 1)  # entera, en su distrito exento

    def test_con_la_exencion_declarada_el_nivel_1_es_factible(self):
        from collections import defaultdict
        secs, aristas, nombres, cfg = _malaga(exento=True)
        reglas = _reglas(cfg, sum(s.poblacion for s in secs))
        adj = defaultdict(set)
        for u, v, _ in aristas:
            adj[u].add(v)
            adj[v].add(u)
        pv = F._Provincia("29", 15, secs, adj, {}, reglas, nombres)
        self.assertIsNone(pv.prueba_local())
        self.assertEqual(sorted(pv.D), ["29067", "29069"])  # Málaga y Marbella se parten
        n1 = F._Nivel1(pv, Fraction(1, 4))
        _, st = n1.resolver(20.0)
        self.assertIn(st, ("OPTIMAL", "FEASIBLE"))


class ReglasDeFormacion(unittest.TestCase):
    def test_fuera_de_alcance_falla_cerrado(self):
        # el modelo da un trozo por municipio y acota con la disciplina: fuera de eso no habría certificado sano
        with self.assertRaises(F.FormacionError):
            _reglas(_cfg(4, max_mixtos=3), 360)
        self.assertEqual(_reglas(_cfg(4, max_mixtos=2), 360).max_mixtos, 2)  # modelo 2.0
        cfg = _cfg(4)
        cfg["validation"]["require_municipality_discipline"] = False
        with self.assertRaises(F.FormacionError):
            _reglas(cfg, 360)

    def test_rango_municipal_es_el_del_nucleo(self):
        r = _reglas(_cfg(4), 360)
        self.assertEqual(r.objetivo, Fraction(90))
        self.assertEqual(r.rango(280), (3, 4))  # ⌈280/103,5⌉, ⌈280/90⌉

    def test_islas_entran_con_sus_exenciones(self):
        cfg = _cfg(4)
        cfg["validation"]["population_floor_exempt_partitions"] = ["07-C02"]
        self.assertEqual(_reglas(cfg, 360).exentas_suelo_particion, frozenset({"07-C02"}))


class EntradaCondicional(unittest.TestCase):
    """Lo que hoy pasa no llama a Deslinde (criterio b de T-666)."""

    def setUp(self):
        from ddd_core import m04_formacion_global as G
        self.G = G
        self.cfg = {"modulos": {"modulo_04_generar_semillas": {"out_geojson": "x.zip", "out_report": ""}}}

    def _decidir(self, rapida_ok, viol, sonda):
        G = self.G
        with mock.patch.object(G, "violaciones_salida", return_value=viol), \
                mock.patch.object(G, "sondear_optimizacion", return_value=sonda) as s, \
                mock.patch.object(G, "formar_global", return_value="global") as fg:
            via = G.decidir("contrato.yaml", rapida_ok, None if rapida_ok else "M04: bloqueado", cfg=self.cfg)
        return via, s, fg

    def test_formacion_valida_no_entra(self):
        via, sonda, fg = self._decidir(True, [], [])
        self.assertEqual(via, "rapida")
        sonda.assert_not_called()
        fg.assert_not_called()

    def test_formacion_invalida_que_la_optimizacion_repara_no_entra(self):
        via, sonda, fg = self._decidir(True, ["R-POB-TECHO:4 170050 > 140387.5"], [])
        self.assertEqual(via, "rapida_sondeada")
        sonda.assert_called_once()
        fg.assert_not_called()

    def test_salida_no_evaluable_se_conserva(self):
        G = self.G
        with mock.patch.object(G, "violaciones_salida", side_effect=ValueError("faltan campos")), \
                mock.patch.object(G, "formar_global") as fg:
            self.assertEqual(G.decidir("contrato.yaml", True, None, cfg=self.cfg), "rapida_no_evaluable")
        fg.assert_not_called()

    def test_sonda_fallida_conserva_la_rapida(self):
        via, _, fg = self._decidir(True, ["R-POB-TECHO:10 163644 > 137324.0"], None)
        self.assertEqual(via, "rapida_sonda_fallida")
        fg.assert_not_called()

    def test_solo_los_atascos_derivan_a_la_global(self):
        G = self.G
        reales = (  # mensajes literales de parada de la formación rápida (Madrid 2025, run 46834486074, y el código)
            "M04: componente abierto sin cardinalidad factible provincia 28: {'units': 1, 'pop': 75363, 'kmin': 1, "
            "'kmax': 0, 'ids': ['28:28074:R']}",
            "M04: componentes abiertos no admiten need=12 provincia 28; componentes=[{'units': 3}]",
            "M04: provincia 28: need=30 > unidades abiertas=25",
            "M04: SEQUENTIAL_PARTITION_SEARCH_EXHAUSTED 28/28079/Madrid; attempts=3 protected=[]; no structural",
            "M04: crecimiento conexo multistart bloqueado",
            "M04: núcleo 30/30030/Murcia/U2 fuera de suelo/techo: 160000",
        )
        for msg in reales:
            self.assertTrue(G.es_atasco(msg), msg)
        datos = ("M04: falta columna CUMUN", "M04: municipio 28/28079 no conexo en M03",
                 "M04: invalid administrative component source binding: {'present': False}",
                 "M04: lookup de particiones inexistente: x", "M04: cuotas provinciales suman 58, esperado 59",
                 "M04: fuente sin CUSEC/need_municipality para particiones",  # «need» sin el patrón de atasco
                 "M04: INCOMPATIBLE_ATOMIC_POPULATION provincia 35-G01", None, "")
        for msg in datos:
            self.assertFalse(G.es_atasco(msg), msg)

    def test_atasco_entra(self):
        via, _, fg = self._decidir(True, ["R-POB-TECHO:10 163644 > 137324.0"], ["R-POB-TECHO:10"])
        self.assertEqual(via, "global")
        self.assertEqual(fg.call_args[0][1]["entrada"], "optimizacion_no_repara")
        via, _, fg = self._decidir(False, [], [])
        self.assertEqual(via, "global")
        self.assertEqual(fg.call_args[0][1]["entrada"], "formacion_rapida_parada")


if __name__ == "__main__":
    unittest.main()

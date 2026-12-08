# PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ANTERIOR: ninguna (fichero nuevo)
"""T-666b (Deslinde 1.7, D-268): modelo 2.0 (hasta dos mixtos por municipio partido) y escalera de relajaciones.
Datos sintéticos.

- Modelo 2.0: la ciudad entre dos pueblos que con un mixto da certificado «reparto global» tiene plan válido con dos
  (contrato con max_mixed_districts_per_split_municipality = 2); el segundo trozo se llama «:R2».
- Escalera (formar(..., escalera=True)): ① enclave bajo el suelo (local, o enclave conjunto con prueba local ante un
  «reparto global», T-666d); ② indivisible sobre el techo; ③ y ④ encadenados
  (partir un indivisible y darle un segundo mixto). Cada uso queda en el informe con el certificado que lo justifica;
  el plan se valida con el núcleo más esas relajaciones, y solo esas. Sin escalera, el certificado de siempre.
- Adaptador M04 (opción A): un plan con peldaños no es la salida de M04; se guarda aparte y M04 para con el
  certificado y los peldaños usados.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motor/paquetes" / "deslinde" / "src"))

from deslinde import formacion as F  # noqa: E402

try:
    import ortools  # noqa: F401
    HAY_ORTOOLS = True
except ImportError:
    HAY_ORTOOLS = False

TIEMPOS = {"nivel1": 20.0, "nivel2": 10.0}


def _cfg(k, max_mixtos=1, exentos=()):
    return {"validation": {"expected_districts": k, "population_floor_ratio": 0.85, "population_cap_ratio": 1.15,
                           "target_tolerance_ratio": 0.15, "require_single_province_per_district": True,
                           "province_districts": {"28": k}, "require_municipality_discipline": True,
                           "max_mixed_districts_per_split_municipality": max_mixtos,
                           "population_floor_exempt_municipalities": list(exentos),
                           "require_graph_contiguity": True}}


def _ciudad_entre_pueblos(pob_pueblo=40, filas=4, cols=5, pob_sec=14):
    """Pueblo 28001 | ciudad 28002 (rejilla filas×cols) | pueblo 28003, en línea. Total 360 con los valores por
    defecto: K=4 → objetivo 90, suelo 76,5, techo 103,5; los dos pueblos (40) necesitan un trozo de la ciudad."""
    secs, aristas = [], []
    cid = lambda f, c: f"2800200{f}{c:02d}"  # noqa: E731
    for f in range(filas):
        for c in range(cols):
            secs.append(F.Seccion(cid(f, c), pob_sec, "28", "28002"))
            if c + 1 < cols:
                aristas.append((cid(f, c), cid(f, c + 1), 100.0))
            if f + 1 < filas:
                aristas.append((cid(f, c), cid(f + 1, c), 100.0))
    secs += [F.Seccion("2800100001", pob_pueblo, "28", "28001"), F.Seccion("2800300001", pob_pueblo, "28", "28003")]
    for f in range(filas):
        aristas.append(("2800100001", cid(f, 0), 50.0))
        aristas.append(("2800300001", cid(f, cols - 1), 50.0))
    return secs, aristas


def _formar(cfg, secs, aristas, escalera=False, atom=1.15):
    reglas = F.reglas_desde_contrato(cfg, sum(s.poblacion for s in secs), atom)
    return F.formar(secs, aristas, reglas, tiempos=TIEMPOS, escalera=escalera)


def _adj(aristas):
    adj = {}
    for u, v, *_ in aristas:
        adj.setdefault(u, set()).add(v)
        adj.setdefault(v, set()).add(u)
    return adj


def _linea(*pobs):
    secs = [F.Seccion(f"2800{i}00001", p, "28", f"2800{i}") for i, p in enumerate(pobs, 1)]
    aristas = [(secs[i].id, secs[i + 1].id, 1.0) for i in range(len(secs) - 1)]
    return secs, aristas


@unittest.skipUnless(HAY_ORTOOLS, "sin OR-Tools")
class Modelo2(unittest.TestCase):
    def test_un_mixto_certificado_dos_mixtos_plan(self):
        secs, aristas = _ciudad_entre_pueblos()
        self.assertEqual(_formar(_cfg(4, max_mixtos=1), secs, aristas).estado, "CERTIFICADO")
        cfg = _cfg(4, max_mixtos=2)
        res = _formar(cfg, secs, aristas)
        self.assertEqual(res.estado, "PLAN", res.motivo)
        self.assertEqual(F.validar(res, secs, aristas, cfg), [])
        unidades = set(res.unidad.values())
        self.assertIn("28:28002:R", unidades)
        self.assertIn("28:28002:R2", unidades)
        self.assertEqual(len(set(res.plan.values())), 4)

    def test_determinista(self):
        secs, aristas = _ciudad_entre_pueblos()
        a = _formar(_cfg(4, max_mixtos=2), secs, aristas)
        b = _formar(_cfg(4, max_mixtos=2), secs, aristas)
        self.assertEqual((a.plan, a.unidad), (b.plan, b.unidad))



@unittest.skipUnless(HAY_ORTOOLS, "sin OR-Tools")
class Escalera(unittest.TestCase):
    def _peldanos(self, res):
        return [(u["peldaño"], u["unidad"]) for u in res.informe.get("escalera", [])]

    def test_peldano_1_enclave(self):
        # A(30)–B(30)–C(80)–D(80), K=3: A no llega al suelo sin pasar del techo → ① en A → {A,B} {C} {D}
        secs, aristas = _linea(30, 30, 80, 80)
        cfg = _cfg(3)
        self.assertEqual(_formar(cfg, secs, aristas).estado, "CERTIFICADO")
        res = _formar(cfg, secs, aristas, escalera=True)
        self.assertEqual(res.estado, "PLAN", res.motivo)
        self.assertEqual(self._peldanos(res), [(1, "28001")])
        self.assertEqual(res.informe["escalera"][0]["certificado_previo"]["clase"], "enclave_bajo_suelo")
        self.assertEqual(F.validar(res, secs, aristas, cfg), [])
        res.informe.pop("escalera")  # sin la relajación registrada, el núcleo lo da por inválido
        self.assertTrue(any(v.startswith("R-POB-SUELO") for v in F.validar(res, secs, aristas, cfg)))

    def test_peldano_1_enclave_conjunto(self):
        # T-666d (caso Murcia: Águilas y Puerto Lumbreras solo lindan con Lorca). A(30) y P(28) solo lindan con
        # L(60); L–B₁–…–B₅ (102-103), K=7: {A,L} y {P,L} llegan al suelo sin pasar del techo (el paso 0 no ve
        # enclave), pero {A,L,P} (118) pasa del techo → «reparto global». La prueba local de enclave conjunto da
        # {A, P} con L común; ① en el más poblado (A) → {A} {L,P} {B₁}…{B₅}. Antes de T-666d, escalera agotada.
        pobs = {"28001": 30, "28002": 60, "28003": 28, "28004": 102, "28005": 102, "28006": 102, "28007": 103,
                "28008": 103}
        secs = [F.Seccion(f"{m}00001", p, "28", m) for m, p in pobs.items()]
        aristas = [("2800100001", "2800200001", 1.0), ("2800300001", "2800200001", 1.0),
                   ("2800200001", "2800400001", 1.0)] + [(f"2800{i}00001", f"2800{i + 1}00001", 1.0)
                                                         for i in range(4, 8)]
        cfg = _cfg(7)
        sin = _formar(cfg, secs, aristas)
        self.assertEqual((sin.estado, sin.certificado["clase"]), ("CERTIFICADO", "global"))
        res = _formar(cfg, secs, aristas, escalera=True)
        self.assertEqual(res.estado, "PLAN", res.motivo)
        self.assertEqual(self._peldanos(res), [(1, "28001")])
        paso = res.informe["escalera"][0]
        self.assertEqual(paso["enclave_conjunto"]["zona"], ["28001", "28003", "28002"])
        self.assertEqual(paso["enclave_conjunto"]["clase"], "enclave_conjunto")
        self.assertEqual(paso["certificado_previo"]["clase"], "global")
        self.assertEqual(F.validar(res, secs, aristas, cfg), [])
        self.assertEqual({res.plan["2800200001"]}, {res.plan["2800300001"]})
        self.assertNotEqual(res.plan["2800100001"], res.plan["2800200001"])
        otra = _formar(cfg, secs, aristas, escalera=True)  # determinista
        self.assertEqual((otra.plan, otra.informe["escalera"]), (res.plan, res.informe["escalera"]))

    def test_enclave_conjunto_no_con_partido_al_alcance(self):
        # Como el anterior, pero L es un municipio partido (dos secciones, límite atómico 0,5): sus trozos pueden ir
        # en distritos distintos, no hay prueba local (El Puerto de Santa María, que linda con Jerez, no es hoja)
        pobs = {"28001": 30, "28003": 28, "28004": 102}
        secs = [F.Seccion(f"{m}00001", p, "28", m) for m, p in pobs.items()]
        secs += [F.Seccion("2800200001", 30, "28", "28002"), F.Seccion("2800200002", 30, "28", "28002")]
        aristas = [("2800100001", "2800200001", 1.0), ("2800300001", "2800200002", 1.0),
                   ("2800200001", "2800200002", 1.0), ("2800200002", "2800400001", 1.0)]
        reglas = F.reglas_desde_contrato(_cfg(2), sum(s.poblacion for s in secs), 0.5)
        pv = F._Provincia("28", 2, secs, _adj(aristas), {}, reglas, {})
        self.assertIn("28002", pv.D)
        self.assertEqual(pv.enclaves_conjuntos(), [])

    def test_nucleo_global_con_unidad_sobre_el_techo_prueba_2_antes_que_3(self):
        # Criterio del planificador (D-268): A(30) y P(28) solo lindan con L(60, una sección); L–B₁–…–B₄ (95), K=5:
        # objetivo 99,6, suelo 84,7, techo 114,5. {A,L,P} = 118 pasa del techo → «reparto global» cuyo núcleo
        # contiene un enclave bajo el suelo (A, P) y una unidad indivisible sobre el techo ({L+A+P}). ① en A o en P
        # no resuelve (el distrito exento costaría un sexto distrito); ② en L sí: {A,L,P} exento de techo y B₁…B₄.
        # ③ (partir L) daría factible el nivel 1, pero va después.
        pobs = {"28001": 30, "28002": 60, "28003": 28, "28004": 95, "28005": 95, "28006": 95, "28007": 95}
        secs = [F.Seccion(f"{m}00001", p, "28", m) for m, p in pobs.items()]
        aristas = [("2800100001", "2800200001", 1.0), ("2800300001", "2800200001", 1.0),
                   ("2800200001", "2800400001", 1.0)] + [(f"2800{i}00001", f"2800{i + 1}00001", 1.0)
                                                         for i in range(4, 7)]
        cfg = _cfg(5)
        sin = _formar(cfg, secs, aristas)
        self.assertEqual((sin.estado, sin.certificado["clase"]), ("CERTIFICADO", "global"))
        res = _formar(cfg, secs, aristas, escalera=True)
        self.assertEqual(res.estado, "PLAN", res.motivo)
        self.assertEqual(self._peldanos(res), [(2, "28002")])
        paso = res.informe["escalera"][0]
        self.assertEqual(paso["certificado_previo"]["clase"], "global")
        self.assertEqual(len(paso["no_resuelven"]["①"]), 2)  # ① probado en A y en P antes
        self.assertEqual(F.validar(res, secs, aristas, cfg), [])
        self.assertEqual(len({res.plan[s] for s in ("2800100001", "2800200001", "2800300001")}), 1)

    def test_peldano_2_indivisible_sobre_techo(self):
        # Y(90)–X(120)–Z(90), K=3, límite atómico 1,75: X indivisible sobre el techo (115) → ② en X
        secs, aristas = _linea(90, 120, 90)
        cfg = _cfg(3)
        self.assertEqual(_formar(cfg, secs, aristas, atom=1.75).certificado["clase"], "indivisible_sobre_techo")
        res = _formar(cfg, secs, aristas, escalera=True, atom=1.75)
        self.assertEqual(res.estado, "PLAN", res.motivo)
        self.assertEqual(self._peldanos(res), [(2, "28002")])
        self.assertEqual(F.validar(res, secs, aristas, cfg), [])

    def test_peldanos_3_y_4_en_orden(self):
        # A(70)–B(70)–C(70), K=2, todos exentos de suelo (sin enclaves): {A,B} y {B,C} pasan del techo. ③ prueba A
        # (no basta) y parte B; con un solo mixto sigue sin caber → ④ da a B un segundo mixto: {A+B₁} {B₂+C}
        secs = [F.Seccion("2800100001", 70, "28", "28001"), F.Seccion("2800200001", 35, "28", "28002"),
                F.Seccion("2800200002", 35, "28", "28002"), F.Seccion("2800300001", 70, "28", "28003")]
        aristas = [(secs[i].id, secs[i + 1].id, 1.0) for i in range(3)]  # B en dos secciones: A–B₁–B₂–C
        cfg = _cfg(2, exentos=("28001", "28002", "28003"))
        sin = _formar(cfg, secs, aristas)
        self.assertEqual((sin.estado, sin.certificado["clase"]), ("CERTIFICADO", "global"))
        res = _formar(cfg, secs, aristas, escalera=True)
        self.assertEqual(res.estado, "PLAN", res.motivo)
        self.assertEqual(self._peldanos(res), [(3, "28002"), (4, "28002")])
        # núcleo global sin enclave ni unidad sobre el techo: ③ lleva la evidencia de que ① y ② no se aplican
        antes = res.informe["escalera"][0]["antes"]
        self.assertTrue(antes["①"].startswith("no aplicable: no hay enclave bajo el suelo"))
        self.assertTrue(antes["②"].startswith("no aplicable: no hay unidad indivisible sobre el techo"))
        self.assertEqual(F.validar(res, secs, aristas, cfg), [])
        self.assertEqual({res.plan[s.id] for s in secs if s.municipio == "28002"}, {0, 1})

    def test_escalera_agotada_da_certificado(self):
        # dos municipios de una sección y K=3: ninguna relajación de la escalera da tres distritos
        secs, aristas = _linea(10, 10)
        res = _formar(_cfg(3), secs, aristas, escalera=True)
        self.assertEqual((res.estado, res.certificado["clase"]), ("CERTIFICADO", "global"))
        self.assertTrue(res.certificado["escalera_agotada"])



@unittest.skipUnless(HAY_ORTOOLS, "sin OR-Tools")
class AdaptadorM04(unittest.TestCase):
    def test_plan_con_escalera_no_es_la_salida(self):
        import json
        import tempfile
        try:
            import geopandas as gpd
            from shapely.geometry import box
        except ImportError:
            self.skipTest("sin geopandas")
        from ddd_core import m04_formacion_global as G
        secs, aristas = _linea(30, 30, 80, 80)
        res = _formar(_cfg(3), secs, aristas, escalera=True)
        self.assertEqual(res.estado, "PLAN")
        with tempfile.TemporaryDirectory() as td:
            g = gpd.GeoDataFrame({"CUSEC": [s.id for s in secs], "CPRO": ["28"] * 4},
                                 geometry=[box(i, 0, i + 1, 1) for i in range(4)], crs="EPSG:25830")
            grafo = Path(td) / "g.json"
            grafo.write_text(json.dumps({"nodes": [{"id": s.id, "pop": s.poblacion} for s in secs],
                                         "edges": [{"u": u, "v": v} for u, v, _ in aristas]}), encoding="utf-8")
            out, rp = Path(td) / "x_m04_semillas.geojson.zip", Path(td) / "x_m04_informe.json"
            cfg = {**_cfg(3), "modulos": {"modulo_04_generar_semillas": {
                "out_geojson": str(out), "out_report": str(rp), "in_graph_json": str(grafo), "id_field": "CUSEC"}}}
            s4 = cfg["modulos"]["modulo_04_generar_semillas"]
            with self.assertRaisesRegex(SystemExit, "FORMACION_GLOBAL_CERTIFICADO.*escalera"):
                G._plan_con_escalera(cfg, s4, g, "CUSEC", res, secs, aristas, {"entrada": "test"}, {},
                                     res.informe["escalera"])
            self.assertFalse(out.exists())  # la salida de M04 no se escribe
            self.assertTrue((Path(td) / "x_m04_plan_escalera.geojson.zip").exists())
            cert = json.loads((Path(td) / "x_m04_certificado_infactibilidad.json").read_text(encoding="utf-8"))
            self.assertEqual([(u["peldaño"], u["unidad"]) for u in cert["escalera"]], [(1, "28001")])
            self.assertEqual(cert["violaciones_plan"], [])


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: tests de M-A3-04 (auditoría 17-12-2026): en el exacto de Deslinde, «no encontré plan» ya no se declara «sin solución»
VERSIÓN: 1.0.0
FECHA: 2026-12-20
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: fichero nuevo.
MOTIVO: H-A3-04: con 196 átomos, K=7 y un tope determinista pequeño, `exacto.resolver` devolvía SIN_SOLUCION en una instancia que SÍ tiene solución
  (la cadena de 196 unidades de 100 habitantes parte en 7 distritos de 28): el estado decía «no hay plan» cuando solo era «no lo encontré», y quien leía
  el informe no podía distinguirlo de una imposibilidad probada. Ahora SIN_SOLUCION exige que CP-SAT haya probado la imposibilidad (etapa INFEASIBLE);
  sin plan y sin prueba (etapa UNKNOWN, o plan del modelo que el núcleo rechaza) es SIN_CIERRE, con su motivo. Estas pruebas fijan eso, que la huella no cambia donde nada cambió y que el verificador
  independiente (`verificar_exacto`) no confunde los dos estados.
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motor"))

import ddd_motor2  # noqa: E402,F401  (pone motor/paquetes/deslinde/src en el camino, como en test_t503)
from ddd_motor2.reglas import Criterio, Reglas, evaluar  # noqa: E402
from herramientas import verificar_exacto as ve  # noqa: E402
from tests.test_motor2_frontera import _Nat, cadena, contrato  # noqa: E402
from tests.test_verificar_exacto import bloque, rejilla  # noqa: E402

TIENE_ORTOOLS = importlib.util.find_spec("ortools") is not None
LEGACY_120 = ROOT / "archivo/legacy" / "ddd_motor2" / "exacto_v1.2.0_20261220.py"
requiere_ortools = unittest.skipUnless(TIENE_ORTOOLS, "sin ortools (entorno mínimo)")
requiere_anterior = unittest.skipUnless(TIENE_ORTOOLS and LEGACY_120.is_file(), "sin ortools o sin archivo/legacy (imagen de CI)")

UNKNOWN = [["fuera", "UNKNOWN", None, 0]]
INFACTIBLE = [["fuera", "INFEASIBLE", None, None]]


def exacto():
    from deslinde import exacto as modulo
    return modulo


def resultado(bloque_exacto):
    """Un Resultado de la competición con ese bloque «exacto»: solo su huella() interesa."""
    from deslinde.competicion import Candidato, Resultado
    g = Candidato("exacto", "exacto", None, 0)
    return Resultado("t", [g], g, g, "h", {}, 0.0, funcion="D8", exacto=bloque_exacto)


# --------------------------------------------------------------------------- el estado, sin solver
class EstadoSinPlan(unittest.TestCase):
    def test_etapa_infeasible_es_sin_solucion_y_no_lleva_motivo(self):
        self.assertEqual(exacto().estado_sin_plan(INFACTIBLE, 60.0), ("SIN_SOLUCION", None))

    def test_etapa_unknown_es_sin_cierre_con_su_motivo(self):
        self.assertEqual(exacto().estado_sin_plan(UNKNOWN, 60.0),
                         ("SIN_CIERRE", "la etapa fuera terminó UNKNOWN sin plan ni prueba de imposibilidad (tope determinista de 60)"))

    def test_el_tope_va_tal_cual_en_el_motivo(self):
        self.assertTrue(exacto().estado_sin_plan(UNKNOWN, 0.5)[1].endswith("(tope determinista de 0.5)"))
        self.assertTrue(exacto().estado_sin_plan(UNKNOWN, 0.001)[1].endswith("(tope determinista de 0.001)"))

    def test_lo_que_no_es_una_prueba_de_imposibilidad_no_es_sin_solucion(self):
        for estado in ("UNKNOWN", "MODEL_INVALID", "FEASIBLE", "OPTIMAL"):
            with self.subTest(estado):
                self.assertEqual(exacto().estado_sin_plan([["fuera", estado, None, 0]], 60.0)[0], "SIN_CIERRE")

    def test_solo_cuenta_la_etapa_que_fallo(self):
        cerrada = ["fuera", "OPTIMAL", 0, 0]
        self.assertEqual(exacto().estado_sin_plan([cerrada, ["exceso_8", "INFEASIBLE", None, None]], 60.0), ("SIN_SOLUCION", None))
        estado, motivo = exacto().estado_sin_plan([cerrada, ["exceso_8", "UNKNOWN", None, 0]], 60.0)
        self.assertEqual(estado, "SIN_CIERRE")
        self.assertTrue(motivo.startswith("la etapa exceso_8 terminó UNKNOWN"), motivo)

    def test_sin_ninguna_etapa_no_afirma_nada(self):
        estado, motivo = exacto().estado_sin_plan([], 60.0)
        self.assertEqual(estado, "SIN_CIERRE")
        self.assertTrue(motivo.startswith("ninguna etapa llegó a resolverse"), motivo)


# --------------------------------------------------------------------------- la identidad del modelo, sin solver
class _Proto:
    def __init__(self, datos):
        self.datos, self.deterministas = datos, []

    def SerializeToString(self, deterministic=False):  # noqa: N802  (el nombre de protobuf)
        self.deterministas.append(deterministic)
        return self.datos


class _ConPropiedad:
    def __init__(self, datos):
        self.proto = _Proto(datos)


class _ConMetodo:
    def __init__(self, datos):
        self._p = _Proto(datos)

    def Proto(self):  # noqa: N802  (el nombre de OR-Tools)
        return self._p


class ModeloSha256(unittest.TestCase):
    def test_es_el_sha256_de_la_serializacion_determinista(self):
        for fabrica in (_ConPropiedad, _ConMetodo):
            with self.subTest(fabrica.__name__):
                m = fabrica(b"modelo")
                self.assertEqual(exacto().modelo_sha256(m), hashlib.sha256(b"modelo").hexdigest())
                proto = m.proto if hasattr(m, "proto") else m.Proto()
                self.assertEqual(proto.deterministas, [True])  # nunca la serialización «como salga»

    def test_otro_modelo_otro_hash(self):
        self.assertNotEqual(exacto().modelo_sha256(_ConPropiedad(b"a")), exacto().modelo_sha256(_ConPropiedad(b"b")))


# --------------------------------------------------------------------------- resolver(): del resultado del solver al estado
def falso(plan, etapas):
    """Un `_Modelo` que devuelve lo que se le diga: lo único que resolver() usa de él es n, K, m y resolver()."""
    class Falso:
        n, K = 4, 2

        def __init__(self, problema, reglas, natural):
            self.m = _ConPropiedad(b"modelo falso")

        def resolver(self, pista, tiempo_det):
            return plan, etapas
    return Falso


def con_ortools():
    """`resolver` hace `import ortools` antes de construir el modelo: con el modelo falso basta un módulo con versión."""
    if TIENE_ORTOOLS:
        return contextlib.nullcontext()
    return mock.patch.dict(sys.modules, {"ortools": types.SimpleNamespace(__version__="0.0")})


class ResolverDelSolverAlEstado(unittest.TestCase):
    PLAN_VALIDO = {"u0": "X0", "u1": "X0", "u2": "X1", "u3": "X1"}
    CERRADAS = [["fuera", "OPTIMAL", 0, 0], ["exceso_8", "OPTIMAL", 0, 0], ["partidas", "CONSTANTE", 0, 0],
                ["frontera_mm", "CONSTANTE", 0, 0], ["desvio", "OPTIMAL", 0, 0]]

    def resolver(self, plan, etapas, **kw):
        p = cadena(100, 100, 100, 100)
        r = Reglas.desde_contrato(contrato(k=2), Criterio())
        with con_ortools(), mock.patch.object(exacto(), "_Modelo", falso(plan, etapas)):
            return exacto().resolver(p, r, _Nat(4), None, **kw)

    def test_unknown_sin_plan_es_sin_cierre_con_motivo(self):
        plan, info = self.resolver(None, UNKNOWN, tiempo_det=0.5)
        self.assertIsNone(plan)
        self.assertEqual(info["estado"], "SIN_CIERRE")
        self.assertEqual(info["motivo"], "la etapa fuera terminó UNKNOWN sin plan ni prueba de imposibilidad (tope determinista de 0.5)")
        self.assertEqual(info["etapas"], UNKNOWN)
        self.assertIs(info["aplicable"], True)

    def test_infeasible_sin_plan_es_sin_solucion_sin_motivo(self):
        plan, info = self.resolver(None, INFACTIBLE)
        self.assertIsNone(plan)
        self.assertEqual(info["estado"], "SIN_SOLUCION")
        self.assertNotIn("motivo", info)

    def test_plan_que_el_nucleo_rechaza_es_sin_cierre_con_su_motivo(self):
        # el solver halló plan y el núcleo no lo acepta: el modelo y el núcleo discrepan, y nada prueba que no exista otro plan
        plan, info = self.resolver({f"u{i}": "X0" for i in range(4)}, self.CERRADAS)  # un solo distrito con K=2
        self.assertIsNone(plan)
        self.assertEqual((info["estado"], info["motivo"]), ("SIN_CIERRE", "el plan del modelo no cumple el núcleo"))

    def test_con_plan_nada_cambia(self):
        plan, info = self.resolver(self.PLAN_VALIDO, self.CERRADAS)
        self.assertEqual((plan, info["estado"]), (self.PLAN_VALIDO, "OPTIMO"))
        self.assertNotIn("motivo", info)
        plan, info = self.resolver(self.PLAN_VALIDO, [["fuera", "OPTIMAL", 0, 0], ["exceso_8", "FEASIBLE", 5, 3]])
        self.assertEqual((plan, info["estado"]), (self.PLAN_VALIDO, "MEJOR_VALIDO"))
        self.assertNotIn("motivo", info)

    def test_el_hash_del_modelo_consta_aunque_no_haya_plan(self):
        esperado = hashlib.sha256(b"modelo falso").hexdigest()
        for plan, etapas in ((None, UNKNOWN), (None, INFACTIBLE), (self.PLAN_VALIDO, self.CERRADAS)):
            with self.subTest(etapas[0][1]):
                self.assertEqual(self.resolver(plan, etapas)[1]["modelo_sha256"], esperado)

    def test_sin_modelo_no_hay_hash(self):
        p = cadena(100, 100, 100, 100)
        _, info = exacto().resolver(p, Reglas.desde_contrato(contrato(k=1), Criterio()), _Nat(4), None)
        self.assertEqual(info["estado"], "NO_APLICA")
        self.assertNotIn("modelo_sha256", info)


# --------------------------------------------------------------------------- la huella de la competición
class HuellaDeLaCompeticion(unittest.TestCase):
    BASE = {"version": "1.1.0", "aplicable": True, "ortools": "9.14.6206"}

    def huella(self, estado, etapas, **extra):
        return resultado({**self.BASE, "estado": estado, "etapas": etapas, **extra}).huella()

    def test_el_hash_del_modelo_no_entra_en_la_huella(self):
        self.assertEqual(self.huella("SIN_CIERRE", UNKNOWN, modelo_sha256="a" * 64), self.huella("SIN_CIERRE", UNKNOWN, modelo_sha256="b" * 64))
        self.assertEqual(self.huella("SIN_CIERRE", UNKNOWN, modelo_sha256="a" * 64), self.huella("SIN_CIERRE", UNKNOWN))

    def test_el_motivo_de_un_sin_cierre_no_entra_en_la_huella(self):
        self.assertEqual(self.huella("SIN_CIERRE", UNKNOWN, motivo="uno"), self.huella("SIN_CIERRE", UNKNOWN, motivo="otro"))

    def test_la_diferencia_entre_no_encontrado_y_no_hay_si_entra(self):
        # lo único que cambia de huella: el estado de un sin plan que terminó UNKNOWN
        self.assertNotEqual(self.huella("SIN_CIERRE", UNKNOWN), self.huella("SIN_SOLUCION", UNKNOWN))
        self.assertNotEqual(self.huella("SIN_CIERRE", UNKNOWN), self.huella("SIN_SOLUCION", INFACTIBLE))

    def test_la_cota_de_una_etapa_sin_cerrar_sigue_fuera_de_la_huella(self):
        self.assertEqual(self.huella("SIN_CIERRE", [["fuera", "UNKNOWN", None, 0]]), self.huella("SIN_CIERRE", [["fuera", "UNKNOWN", None, 7]]))


# --------------------------------------------------------------------------- con CP-SAT de verdad
@requiere_ortools
class ConElSolverReal(unittest.TestCase):
    # lo que el exacto 1.2.0 daba en estos cuatro casos (etapas completas con sus cotas): su huella no puede cambiar
    DORADOS = [
        ("dos en el límite del techo", [80, 120], dict(suelo="0.50", tol="0.25"), "OPTIMO",
         [["fuera", "OPTIMAL", 0, 0], ["exceso_8", "OPTIMAL", 500, 500], ["partidas", "CONSTANTE", 0, 0], ["frontera_mm", "CONSTANTE", 0, 0],
          ["desvio", "OPTIMAL", 20, 20]]),
        ("dos a un habitante del techo", [79, 121], dict(suelo="0.50", tol="0.25"), "SIN_SOLUCION", INFACTIBLE),
        ("tres con solución", [90, 100, 110], {}, "OPTIMO",
         [["fuera", "OPTIMAL", 0, 0], ["exceso_8", "OPTIMAL", 250, 250], ["partidas", "CONSTANTE", 0, 0], ["frontera_mm", "CONSTANTE", 0, 0],
          ["desvio", "OPTIMAL", 10, 10]]),
        ("dos sin solución", [70, 130], {}, "SIN_SOLUCION", INFACTIBLE),
    ]

    def resolver(self, pobs, tiempo_det=None, k=None, **ratios):
        p = cadena(*pobs)
        r = Reglas.desde_contrato(contrato(k=k or len(pobs), **ratios), Criterio())
        opciones = {} if tiempo_det is None else {"tiempo_det": tiempo_det}
        plan, info = exacto().resolver(p, r, _Nat(len(pobs)), None, **opciones)
        return p, r, plan, info

    def test_instancia_con_solucion_y_tope_diminuto_es_sin_cierre_y_no_sin_solucion(self):
        p, r, plan, info = self.resolver([100] * 196, tiempo_det=0.0001, k=7)
        a_mano = {f"u{i}": f"X{i // 28}" for i in range(196)}  # 7 trozos seguidos de 28 unidades: 2.800 habitantes cada uno
        self.assertTrue(evaluar(p, r, a_mano).valido, "la instancia tiene solución: si no, la prueba no dice nada")
        self.assertIsNone(plan)
        self.assertEqual(info["estado"], "SIN_CIERRE", info)
        self.assertEqual(info["etapas"], UNKNOWN)
        self.assertEqual(info["motivo"], "la etapa fuera terminó UNKNOWN sin plan ni prueba de imposibilidad (tope determinista de 0.0001)")

    def test_la_imposibilidad_probada_sigue_siendo_sin_solucion(self):
        for nombre, pobs, ratios, estado, etapas in self.DORADOS:
            if estado != "SIN_SOLUCION":
                continue
            with self.subTest(nombre):
                _, _, plan, info = self.resolver(pobs, **ratios)
                self.assertIsNone(plan)
                self.assertEqual(info["estado"], "SIN_SOLUCION")
                self.assertEqual(info["etapas"], etapas)
                self.assertNotIn("motivo", info)

    def test_la_huella_de_los_casos_sin_cambio_es_la_de_siempre(self):
        for nombre, pobs, ratios, estado, etapas in self.DORADOS:
            with self.subTest(nombre):
                _, _, _, info = self.resolver(pobs, **ratios)
                antes = {"version": "1.1.0", "aplicable": True, "estado": estado, "etapas": etapas, "ortools": info["ortools"]}
                self.assertEqual(resultado(info).huella(), resultado(antes).huella())

    def test_los_planes_de_los_casos_con_solucion_son_los_de_siempre(self):
        _, _, plan, _ = self.resolver([80, 120], suelo="0.50", tol="0.25")
        self.assertEqual(plan, {"u0": "X0", "u1": "X1"})

    def test_el_hash_del_modelo_es_estable_y_distingue_modelos(self):
        _, _, _, a1 = self.resolver([80, 120], suelo="0.50", tol="0.25")
        _, _, _, a2 = self.resolver([80, 120], suelo="0.50", tol="0.25")
        _, _, _, otra_poblacion = self.resolver([90, 110], suelo="0.50", tol="0.25")
        _, _, _, otro_k = self.resolver([40, 40, 40], suelo="0.50", tol="0.25", k=2)
        for h in (a1["modelo_sha256"], otra_poblacion["modelo_sha256"], otro_k["modelo_sha256"]):
            self.assertRegex(h, r"^[0-9a-f]{64}$")
        self.assertEqual(a1["modelo_sha256"], a2["modelo_sha256"])
        self.assertNotEqual(a1["modelo_sha256"], otra_poblacion["modelo_sha256"])
        self.assertNotEqual(a1["modelo_sha256"], otro_k["modelo_sha256"])

    def test_el_hash_del_modelo_es_el_mismo_con_o_sin_tope(self):
        # el hash es del modelo base, antes de la primera etapa: el tope determinista no lo toca
        _, _, _, corto = self.resolver([100] * 40, tiempo_det=0.0001, k=4)
        _, _, _, largo = self.resolver([100] * 40, tiempo_det=5.0, k=4)
        self.assertEqual(corto["modelo_sha256"], largo["modelo_sha256"])


# --------------------------------------------------------------------------- contra la 1.2.0 archivada
def _exacto_120():
    """La 1.2.0 archivada, cargada como submódulo de deslinde (usa imports relativos)."""
    import deslinde  # noqa: F401
    spec = importlib.util.spec_from_file_location("deslinde._exacto_v120", LEGACY_120)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = "deslinde"
    spec.loader.exec_module(mod)
    return mod


@requiere_anterior
class ContraLaVersionAnterior(unittest.TestCase):
    """Donde nada cambia, nada cambia: con plan y con imposibilidad probada, plan, estado y etapas son los de la 1.2.0; solo cambia el
    estado de un sin plan que terminó UNKNOWN."""
    NUEVAS = {"version_fichero", "modelo_sha256"}

    def casos(self):
        for k in (2, 3, 4, 6):
            yield f"cadena de 12, K={k}", cadena(*[100] * 12), contrato(k=k), _Nat(12)
        yield "dos en el límite", cadena(80, 120), contrato(k=2, suelo="0.50", tol="0.25"), _Nat(2)
        yield "dos a un habitante", cadena(79, 121), contrato(k=2, suelo="0.50", tol="0.25"), _Nat(2)
        yield "tres con solución", cadena(90, 100, 110), contrato(k=3), _Nat(3)
        yield "dos sin solución", cadena(70, 130), contrato(k=2), _Nat(2)
        n = 6
        pj = {f"u{i}": ("A" if i < 3 else "B") for i in range(n)}
        largo = {(f"u{i}", f"u{i + 1}"): 1.5 + i for i in range(n - 1)}
        yield "con partidos y frontera", cadena(*[100] * n), contrato(k=3), _Nat(n, pj=pj, largo=largo)

    def test_plan_estado_y_etapas_iguales(self):
        viejo, nuevo = _exacto_120(), exacto()
        for nombre, p, cfg, nat in self.casos():
            with self.subTest(nombre):
                r = Reglas.desde_contrato(cfg, Criterio())
                pn, inn = nuevo.resolver(p, r, nat, None)
                pv, iv = viejo.resolver(p, r, nat, None)
                self.assertEqual(pn, pv)
                self.assertEqual({k: v for k, v in inn.items() if k not in self.NUEVAS}, {k: v for k, v in iv.items() if k not in self.NUEVAS})

    def test_solo_cambia_un_sin_plan_que_termino_unknown(self):
        viejo, nuevo = _exacto_120(), exacto()
        p = cadena(*[100] * 196)
        r = Reglas.desde_contrato(contrato(k=7), Criterio())
        pv, iv = viejo.resolver(p, r, _Nat(196), None, tiempo_det=0.0001)
        pn, inn = nuevo.resolver(p, r, _Nat(196), None, tiempo_det=0.0001)
        self.assertEqual((pv, pn), (None, None))
        self.assertEqual(iv["etapas"], inn["etapas"])
        self.assertEqual((iv["estado"], "motivo" in iv), ("SIN_SOLUCION", False))  # lo que la auditoría vio: «no encontrado» dicho como «imposible»
        self.assertEqual((inn["estado"], "motivo" in inn), ("SIN_CIERRE", True))
        self.assertNotEqual(resultado(iv).huella(), resultado(inn).huella())


# --------------------------------------------------------------------------- el verificador independiente
class VerificadorDelSinCierre(unittest.TestCase):
    ESTRELLA = None

    @classmethod
    def setUpClass(cls):
        from tests.test_verificar_exacto import inst
        cls.ESTRELLA = inst([100] * 6, [(0, i) for i in range(1, 6)], suelo=255, techo=345, tol=30)  # sin reparto: un distrito sería una hoja sola

    def veredicto(self, datos, etapas, estado="SIN_CIERRE", **opciones):
        return ve.verificar(ve.Instancia(datos), bloque(estado, etapas), None, **opciones)

    def test_con_reparto_valido_no_reproduce_nada_pero_da_el_testigo(self):
        v = self.veredicto(rejilla(), UNKNOWN)
        self.assertEqual((v["codigo"], v["estado_verificado"]), (ve.INDECISO, None))
        self.assertTrue(v["enumeracion"]["completo"])
        self.assertGreater(v["enumeracion"]["factibles"], 0)
        self.assertIsNotNone(v["testigo"])
        self.assertTrue(v["motivo"].startswith("SIN_CIERRE:"), v["motivo"])
        self.assertIn("la instancia tiene solución", v["notas"][0])

    def test_sin_reparto_valido_la_prueba_es_de_la_enumeracion_no_del_solver(self):
        v = self.veredicto(self.ESTRELLA, UNKNOWN)
        self.assertEqual((v["codigo"], v["estado_verificado"]), (ve.INDECISO, None))
        self.assertTrue(v["enumeracion"]["completo"])
        self.assertEqual(v["enumeracion"]["factibles"], 0)
        self.assertIsNone(v["testigo"])
        self.assertIn("la prueba es de la enumeración, no del solver", v["notas"][0])

    def test_un_plan_del_modelo_rechazado_por_el_nucleo_lo_dice_en_las_notas(self):
        declarado = {**bloque("SIN_CIERRE", ResolverDelSolverAlEstado.CERRADAS), "motivo": "el plan del modelo no cumple el núcleo"}
        v = ve.verificar(ve.Instancia(rejilla()), declarado, None)
        self.assertEqual((v["codigo"], v["estado_verificado"]), (ve.INDECISO, None))
        self.assertIn("el modelo y el núcleo discrepan", v["notas"][0])
        sin_motivo = ve.verificar(ve.Instancia(rejilla()), bloque("SIN_CIERRE", ResolverDelSolverAlEstado.CERRADAS), None)
        self.assertNotIn("discrepan", " ".join(sin_motivo["notas"]))

    def test_nunca_sale_con_0(self):
        for nombre, datos, opciones in (("con reparto", rejilla(), {}), ("sin reparto", self.ESTRELLA, {}),
                                        ("más átomos que el límite", rejilla(), {"max_atomos": 5}),
                                        ("presupuesto agotado", rejilla(), {"max_nodos": 3})):
            with self.subTest(nombre):
                self.assertEqual(self.veredicto(datos, UNKNOWN, **opciones)["codigo"], ve.INDECISO)

    def test_con_mas_atomos_que_el_limite_no_enumera(self):
        v = self.veredicto(rejilla(), UNKNOWN, max_atomos=5)
        self.assertEqual(v["codigo"], ve.INDECISO)
        self.assertIsNone(v["enumeracion"])
        self.assertIn("6 átomos > 5", v["motivo"])

    def test_con_el_presupuesto_agotado_no_afirma_nada(self):
        v = self.veredicto(rejilla(), UNKNOWN, max_nodos=3)
        self.assertEqual((v["codigo"], v["estado_verificado"]), (ve.INDECISO, None))
        self.assertFalse(v["enumeracion"]["completo"])
        self.assertIn("presupuesto de 3 nodos agotado", v["motivo"])

    def test_un_sin_cierre_con_la_etapa_infeasible_es_incoherente(self):
        v = self.veredicto(self.ESTRELLA, INFACTIBLE)
        self.assertEqual((v["codigo"], v["estado_verificado"]), (ve.DIFIERE, "INCOHERENTE"))
        self.assertIn("SIN_SOLUCION", v["discrepancias"][0])

    def test_sin_solucion_probada_sigue_reproduciendose(self):
        v = self.veredicto(self.ESTRELLA, INFACTIBLE, estado="SIN_SOLUCION")
        self.assertEqual((v["codigo"], v["estado_verificado"]), (ve.OK, "SIN_SOLUCION"))

    def test_un_estado_que_no_existe_sigue_sin_reconocerse(self):
        v = self.veredicto(rejilla(), UNKNOWN, estado="TAL_VEZ")
        self.assertEqual(v["codigo"], ve.INDECISO)
        self.assertIn("no reconocido", v["motivo"])

    def test_la_linea_de_ordenes_sale_con_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            i, r = Path(tmp) / "instancia.json", Path(tmp) / "COMPETICION.json"
            i.write_text(json.dumps(rejilla()), encoding="utf-8")
            r.write_text(json.dumps({"ganador": "canonico", "exacto": bloque("SIN_CIERRE", UNKNOWN), "candidatos": []}), encoding="utf-8")
            salida = []
            with mock.patch("builtins.print", lambda *a, **k: salida.append(" ".join(map(str, a)))):
                codigo = ve.main(["--instancia", str(i), "--resultado", str(r)])
        self.assertEqual(codigo, 2)
        self.assertTrue(salida and "SIN_CIERRE" in salida[0], salida)


if __name__ == "__main__":
    unittest.main()

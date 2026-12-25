#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
TEST: runner de la mutación nocturna con umbral (`motor/herramientas/mutacion_nocturna.py`, M-A8-02, auditoría 18-12-2026)
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ESTADO: vigente
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: la auditoría midió que la suite solo cazaba 10 de 30 mutantes de frontera (33 %) y nada vigilaba esa tasa. Aquí se prueba el
  RUNNER (no los 38 mutantes reales, que son la tarea nocturna de ~2 min): sobre un árbol de juguete con un mutante de frontera que la
  suite caza, uno que nadie prueba (vivo) y otro que requiere un módulo ausente (omitido) comprueba que mide bien la tasa, que no toca
  el árbol de origen, que falla cerrado (mutante que no aplica, módulo en rojo de base, entorno incompleto, copia dentro del árbol),
  que el tiempo agotado cuenta como detección y que el suelo y los vivos conocidos deciden el código de salida. Y comprueba, sin
  ejecutar nada, que el manifiesto REAL sigue aplicando al código vivo (cada `antes` una sola vez y el mutante compila): si alguien
  cambia una línea mutada, este test pide actualizar el mutante en la misma PR. Valores esperados escritos a mano.
"""
import contextlib
import io
import json
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import mutacion_nocturna as mn  # noqa: E402

DEMO = '''def admite(poblacion, techo):
    """Un distrito cumple si no pasa del techo: el techo mismo es válido."""
    if poblacion > techo:
        return False
    return True


def sin_prueba(x):
    return x + 1


def cuenta_atras(n):
    while n > 0:
        n -= 1
    return n
'''
TEST_DEMO = '''import unittest

import demo


class Frontera(unittest.TestCase):
    def test_justo_en_el_techo_es_valido(self):
        self.assertTrue(demo.admite(100, 100))

    def test_sobre_el_techo_no(self):
        self.assertFalse(demo.admite(101, 100))
'''
TEST_BUCLE = '''import unittest

import demo


class Bucle(unittest.TestCase):
    def test_cuenta_atras_llega_a_cero(self):
        self.assertEqual(demo.cuenta_atras(3), 0)
'''
TEST_ROJO = '''import unittest


class Rojo(unittest.TestCase):
    def test_siempre_falla(self):
        self.fail("rojo de base")
'''


def mutante(id_, antes, despues, tests=("test_demo",), **extra):
    return {"id": id_, "familia": "frontera", "descripcion": f"mutante {id_}", "archivo": "motor/demo.py", "antes": antes,
            "despues": despues, "tests": list(tests), **extra}


M_TECHO = mutante("T-01", "if poblacion > techo:", "if poblacion >= techo:")
M_VIVO = mutante("T-02", "return x + 1", "return x + 2")
M_OMITIDO = mutante("T-03", "return x + 1", "return x + 3", requiere=["modulo_que_no_existe_ddd_xyz"])
M_BUCLE = mutante("T-04", "        n -= 1", "        n += 1", tests=("test_bucle",))
UMBRAL = {"umbral_tasa": 0.5, "meta_tasa": 0.8, "minimo_ejecutados": 2, "vivos_conocidos": {"T-02": "nadie prueba sin_prueba"}}


def arbol(destino: Path, mutantes, umbral=None, extra_tests=None) -> Path:
    for rel, texto in {"motor/demo.py": DEMO, "pruebas/tests/test_demo.py": TEST_DEMO, "pruebas/tests/test_bucle.py": TEST_BUCLE,
                       "pruebas/tests/test_rojo.py": TEST_ROJO, **(extra_tests or {})}.items():
        (destino / rel).parent.mkdir(parents=True, exist_ok=True)
        (destino / rel).write_text(texto, encoding="utf-8")
    (destino / "pruebas/mutacion").mkdir(parents=True, exist_ok=True)
    (destino / mn.MANIFIESTO).write_text(json.dumps({"mutantes": mutantes}), encoding="utf-8")
    (destino / mn.UMBRAL).write_text(json.dumps(UMBRAL if umbral is None else umbral), encoding="utf-8")
    return destino


def foto(raiz: Path) -> dict:
    return {p.relative_to(raiz).as_posix(): p.read_bytes() for p in sorted(raiz.rglob("*")) if p.is_file()}


def correr(raiz: Path, *args, entorno=None):
    """`main` en proceso con la salida capturada: (código, stdout, stderr, informe|None)."""
    informe = raiz.parent / f"{raiz.name}-informe.json"
    informe.unlink(missing_ok=True)
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.dict(os.environ, entorno or {}):
        if "GITHUB_STEP_SUMMARY" not in (entorno or {}):
            os.environ.pop("GITHUB_STEP_SUMMARY", None)  # en la CI lo define el ejecutor y ensuciaría el resumen real
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = mn.main(["--raiz", str(raiz), "--python", sys.executable, "--trabajadores", "1", "--informe", str(informe), *args])
    return rc, out.getvalue(), err.getvalue(), (json.loads(informe.read_text(encoding="utf-8")) if informe.exists() else None)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raiz = Path(self.tmp.name) / "arbol"
        self.raiz.mkdir()


class MideLaTasa(Base):
    def test_caza_el_mutante_de_frontera_deja_vivo_el_que_nadie_prueba_y_omite_el_que_requiere_un_modulo_ausente(self):
        arbol(self.raiz, [M_TECHO, M_VIVO, M_OMITIDO])
        rc, out, _, inf = correr(self.raiz)
        self.assertEqual(rc, 0, out)
        self.assertEqual((inf["ejecutados"], inf["detectados"], inf["vivos"], inf["tasa"]), (2, 1, ["T-02"], 0.5))
        self.assertEqual(inf["omitidos"], {"T-03": "requiere modulo_que_no_existe_ddd_xyz"})
        techo = next(r for r in inf["resultados"] if r["id"] == "T-01")
        self.assertEqual((techo["estado"], techo["detectado_por"], techo["causa"]), ("detectado", "test_demo", "fallo"))
        self.assertIn("Mutación: 1 de 2 mutantes detectados (50,0 %)", out)
        self.assertIn("VIVO T-02", out)
        self.assertNotIn("NUEVO", out)  # T-02 está en vivos_conocidos

    def test_no_toca_el_arbol_de_origen_y_borra_la_copia_temporal(self):
        arbol(self.raiz, [M_TECHO, M_VIVO])
        antes, copias = foto(self.raiz), {n for n in os.listdir(tempfile.gettempdir()) if n.startswith("ddd-mutacion-")}
        rc, _, _, _ = correr(self.raiz)
        self.assertEqual(rc, 0)
        self.assertEqual(foto(self.raiz), antes, "el runner modificó el árbol de origen")
        self.assertEqual({n for n in os.listdir(tempfile.gettempdir()) if n.startswith("ddd-mutacion-")} - copias, set(), "queda una copia temporal")

    def test_el_tiempo_agotado_cuenta_como_deteccion(self):
        arbol(self.raiz, [M_BUCLE], umbral={"umbral_tasa": 1.0, "minimo_ejecutados": 1, "vivos_conocidos": {}})
        rc, out, _, inf = correr(self.raiz, "--timeout", "3")
        self.assertEqual(rc, 0, out)
        r = inf["resultados"][0]
        self.assertEqual((r["estado"], r["causa"], r["detectado_por"]), ("detectado", "tiempo agotado", "test_bucle"))

    def test_un_modulo_en_rojo_de_base_no_cuenta_como_deteccion(self):
        arbol(self.raiz, [mutante("T-05", "return x + 1", "return x + 2", tests=("test_rojo",))])
        rc, out, _, inf = correr(self.raiz)
        self.assertEqual(rc, 2, out)
        self.assertEqual((inf["no_evaluables"], inf["detectados"]), (["T-05"], 0))
        self.assertIn("test_rojo", inf["base_roja"])
        self.assertIn("sin ningún módulo de prueba en verde de base", out)

    def test_con_un_modulo_rojo_y_otro_verde_solo_vale_el_verde(self):
        arbol(self.raiz, [mutante("T-06", "if poblacion > techo:", "if poblacion >= techo:", tests=("test_rojo", "test_demo"))])
        rc, out, _, inf = correr(self.raiz, "--medir")
        self.assertEqual(rc, 0, out)
        self.assertEqual(inf["resultados"][0]["detectado_por"], "test_demo")
        self.assertEqual(inf["resultados"][0]["tests_ejecutados"], ["test_demo"])
        self.assertIn("módulos en rojo SIN mutar", out)

    def test_resumen_markdown_en_github_step_summary(self):
        arbol(self.raiz, [M_TECHO, M_VIVO])
        resumen = Path(self.tmp.name) / "resumen.md"
        rc, _, _, _ = correr(self.raiz, entorno={"GITHUB_STEP_SUMMARY": str(resumen)})
        self.assertEqual(rc, 0)
        texto = resumen.read_text(encoding="utf-8")
        self.assertIn("**50,0 %**", texto)
        self.assertIn("| T-02 | frontera | test_demo | conocido |", texto)


class Decide(Base):
    def test_por_debajo_del_suelo_sale_1(self):
        arbol(self.raiz, [M_TECHO, M_VIVO], umbral={**UMBRAL, "umbral_tasa": 0.6})
        rc, out, _, _ = correr(self.raiz)
        self.assertEqual(rc, 1, out)
        self.assertIn("por debajo del suelo", out)
        self.assertIn("RESULTADO: FALLA", out)

    def test_un_vivo_que_no_estaba_en_vivos_conocidos_es_regresion_aunque_la_tasa_cumpla(self):
        arbol(self.raiz, [M_TECHO, M_VIVO], umbral={**UMBRAL, "vivos_conocidos": {}})
        rc, out, _, _ = correr(self.raiz)
        self.assertEqual(rc, 1, out)
        self.assertIn("regresión): T-02", out)
        self.assertIn("VIVO T-02", out)
        self.assertIn("NUEVO", out)

    def test_menos_mutantes_que_el_minimo_es_entorno_incompleto_y_sale_2(self):
        arbol(self.raiz, [M_TECHO, M_VIVO], umbral={**UMBRAL, "minimo_ejecutados": 3})
        rc, out, _, _ = correr(self.raiz)
        self.assertEqual(rc, 2, out)
        self.assertIn("entorno incompleto", out)

    def test_si_todos_se_omiten_no_hay_medida_y_sale_2(self):
        arbol(self.raiz, [M_OMITIDO])
        rc, out, _, _ = correr(self.raiz)
        self.assertEqual(rc, 2, out)
        self.assertIn("ningún mutante ejecutado", out)

    def test_veredicto_tabla(self):
        base = {"base_roja": {}, "no_evaluables": [], "omitidos": {}, "ejecutados": 10, "detectados": 8, "tasa": 0.8, "vivos": ["A", "B"]}
        u = {"umbral_tasa": 0.8, "minimo_ejecutados": 10, "vivos_conocidos": {"A": "x", "B": "y"}}
        self.assertEqual(mn.veredicto(base, u)[0], 0)
        self.assertEqual(mn.veredicto({**base, "tasa": 0.7, "detectados": 7, "vivos": ["A", "B", "C"]}, {**u, "vivos_conocidos": {"A": "", "B": "", "C": ""}})[0], 1)
        self.assertEqual(mn.veredicto({**base, "vivos": ["A"], "detectados": 9, "tasa": 0.9}, u)[0], 0)
        codigo, lineas = mn.veredicto({**base, "vivos": ["A"], "detectados": 9, "tasa": 0.9}, u)
        self.assertTrue(any("ya se detectan" in l and "B" in l for l in lineas), lineas)  # B murió: hay que subir el suelo
        self.assertEqual(mn.veredicto({**base, "no_evaluables": ["A"]}, u)[0], 2)
        self.assertEqual(mn.veredicto({**base, "ejecutados": 9}, u)[0], 2)

    def test_umbral_medido_redondea_hacia_abajo_y_conserva_la_meta(self):
        inf = {"tasa": 28 / 36, "ejecutados": 36, "detectados": 28, "vivos": ["A"], "omitidos": {"Z": "requiere x"}}
        r = mn.umbral_medido(inf, [{"id": "A", "descripcion": "mutante A"}], {"meta_tasa": 0.8, "nota": "n", "vivos_conocidos": {"A": "motivo escrito"}})
        self.assertEqual((r["umbral_tasa"], r["meta_tasa"], r["nota"], r["minimo_ejecutados"]), (0.777, 0.8, "n", 36))  # 28/36 = 0,7777…
        self.assertEqual(r["vivos_conocidos"], {"A": "motivo escrito"})
        self.assertEqual((r["medido"]["detectados"], r["medido"]["omitidos"]), (28, ["Z"]))


class FallaCerrado(Base):
    def casos(self):
        return {"antes ausente": mutante("X-01", "if poblacion >>> techo:", "if poblacion >= techo:"),
                "antes repetido": mutante("X-02", "return", "return None"),
                "no compila": mutante("X-03", "if poblacion > techo:", "if poblacion > techo"),
                "sin cambio": mutante("X-04", "return x + 1", "return x + 1"),
                "módulo de prueba inexistente": mutante("X-05", "return x + 1", "return x + 2", tests=("test_no_existe",)),
                "archivo inexistente": {**mutante("X-06", "a", "b"), "archivo": "motor/nada.py"}}

    def test_un_manifiesto_que_ya_no_aplica_no_se_ejecuta(self):
        for nombre, m in self.casos().items():
            with self.subTest(nombre), tempfile.TemporaryDirectory() as td:
                (Path(td) / "arbol").mkdir()
                raiz = arbol(Path(td) / "arbol", [M_TECHO, m])
                rc, _, err, inf = correr(raiz)
                self.assertEqual(rc, 2, err)
                self.assertIn("manifiesto no aplicable", err)
                self.assertIn(m["id"], err)
                self.assertIsNone(inf, "no debe ejecutar nada ni escribir informe")

    def test_comprobar_es_estatico_y_acepta_el_manifiesto_bueno(self):
        arbol(self.raiz, [M_TECHO, M_VIVO, M_OMITIDO])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(mn.main(["--raiz", str(self.raiz), "--comprobar"]), 0)
        self.assertIn("3 mutantes", out.getvalue())
        self.assertEqual(mn.comprobar(self.raiz, [M_TECHO, {**M_VIVO, "id": "T-01"}]), ["T-01: id repetido"])

    def test_se_niega_a_trabajar_con_la_copia_dentro_del_arbol(self):
        arbol(self.raiz, [M_TECHO, M_VIVO])
        dentro = self.raiz / "tmp"
        dentro.mkdir()
        antes = foto(self.raiz)
        with mock.patch.object(tempfile, "tempdir", str(dentro)):
            rc, _, err, _ = correr(self.raiz)
        self.assertEqual(rc, 2)
        self.assertIn("dentro del árbol", err)
        self.assertEqual(foto(self.raiz), antes)

    def test_ids_desconocidos_y_subconjunto_sin_suelo(self):
        arbol(self.raiz, [M_TECHO, M_VIVO], umbral={**UMBRAL, "umbral_tasa": 1.0})
        self.assertEqual(correr(self.raiz, "--ids", "NO-EXISTE")[0], 2)
        rc, out, _, inf = correr(self.raiz, "--ids", "T-01")  # con --ids no se compara con el suelo (1,0) ni con el mínimo
        self.assertEqual((rc, inf["ejecutados"], inf["tasa"]), (0, 1, 1.0), out)


class ManifiestoReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mutantes, cls.umbral = mn.cargar(ROOT)

    def test_cada_mutante_aplica_una_vez_compila_y_sus_tests_existen(self):
        self.assertEqual(mn.comprobar(ROOT, self.mutantes), [])

    def test_al_menos_treinta_mutantes_de_las_familias_de_la_auditoria(self):
        self.assertGreaterEqual(len(self.mutantes), 30)
        familias = {m["familia"] for m in self.mutantes}
        self.assertGreaterEqual(familias, {"suelo", "techo", "tolerancia", "cuadre", "sha256", "hamilton", "parseo", "validador"})
        self.assertEqual(len({m["id"] for m in self.mutantes}), len(self.mutantes))

    def test_el_manifiesto_no_toca_ficheros_protegidos(self):
        protegidos = (".github/", ".claude/hooks/", ".claude/settings")
        for m in self.mutantes:
            self.assertFalse(m["archivo"].startswith(protegidos), m["id"])
            self.assertFalse(m["archivo"].startswith(("pruebas/", "archivo/")), f"{m['id']}: se muta código, no tests ni legacy")

    def test_el_umbral_versionado_es_coherente_con_el_manifiesto(self):
        u, ids = self.umbral, {m["id"] for m in self.mutantes}
        self.assertEqual(u["meta_tasa"], 0.8)  # meta de la auditoría: documentada, no es el suelo
        self.assertTrue(0 < u["umbral_tasa"] <= 1, u)
        self.assertLessEqual(u["umbral_tasa"], u["meta_tasa"], "si el suelo supera la meta, sube la meta en el mismo cambio")
        self.assertLessEqual(u["minimo_ejecutados"], len(self.mutantes))
        self.assertGreaterEqual(u["minimo_ejecutados"], 30)
        self.assertLessEqual(set(u["vivos_conocidos"]), ids)
        for mid, motivo in u["vivos_conocidos"].items():
            self.assertGreaterEqual(len(motivo.split()), 2, f"{mid}: motivo legible")
        # el suelo no puede exigir más de lo que el mínimo de mutantes ejecutados permite haber matado con los vivos declarados
        maximo = (u["minimo_ejecutados"] - len(u["vivos_conocidos"])) / u["minimo_ejecutados"]
        self.assertLessEqual(u["umbral_tasa"], math.floor(maximo * 1000) / 1000 + 1e-9)


if __name__ == "__main__":
    unittest.main()

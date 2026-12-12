#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba de la comparativa canónico, GerryChain y redist (T-777)
VERSIÓN: 1.0.0 · FECHA: 2026-12-11 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: camino de 6 nodos de población 10, K=2, tolerancia 0,05, con valores esperados escritos a mano: medidor común
  (desvío, contigüidad, municipios partidos), validación del caso, envoltorio de redist con un Rscript falso (entrada y
  salida por ficheros, ausencia de R y de paquete) y código de salida. La cadena de GerryChain se inyecta: no se ejecuta aquí.
"""
import json
import stat
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import comparativa_smc_gerrychain as cmp  # noqa: E402

NODOS = [{"id": x, "poblacion": 10, "municipio": m} for x, m in zip("ABCDEF", ["m1", "m1", "m2", "m2", "m3", "m3"])]
ARISTAS = [["A", "B"], ["B", "C"], ["C", "D"], ["D", "E"], ["E", "F"]]
CANONICO = dict(zip("ABCDEF", [0, 0, 0, 1, 1, 1]))


def caso(**cambios):
    c = {"id": "camino", "k": 2, "tolerancia": 0.05, "nodos": NODOS, "aristas": ARISTAS, "canonico": CANONICO}
    c.update(cambios)
    return c


class Medidor(unittest.TestCase):
    def test_plan_canonico(self):
        m = cmp.medir(caso(), CANONICO)
        self.assertEqual((m["particion_valida"], m["distritos"], m["contiguo"]), (True, 2, True))
        self.assertEqual((m["desvio_maximo"], m["fuera_de_tolerancia"], m["municipios_partidos"]), (0.0, 0, 1))

    def test_plan_desequilibrado(self):
        plan = dict(zip("ABCDEF", [0, 0, 1, 1, 1, 1]))  # 20 y 40 sobre objetivo 30
        m = cmp.medir(caso(), plan)
        self.assertEqual((m["desvio_maximo"], m["fuera_de_tolerancia"], m["municipios_partidos"]), (0.333333, 2, 0))

    def test_plan_no_contiguo(self):
        plan = dict(zip("ABCDEF", [0, 1, 0, 1, 0, 1]))
        self.assertFalse(cmp.medir(caso(), plan)["contiguo"])

    def test_numero_de_distritos_distinto_de_k(self):
        self.assertFalse(cmp.medir(caso(), dict.fromkeys("ABCDEF", 0))["particion_valida"])

    def test_plan_que_no_cubre_los_nodos(self):
        self.assertFalse(cmp.medir(caso(), {"A": 0})["particion_valida"])


class Caso(unittest.TestCase):
    def cargar(self, c):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "c.json"
            p.write_text(json.dumps(c), encoding="utf-8")
            return cmp.cargar_caso(p)

    def test_valido(self):
        self.assertEqual(self.cargar(caso())["k"], 2)

    def test_falta_clave(self):
        c = caso()
        del c["tolerancia"]
        with self.assertRaises(SystemExit):
            self.cargar(c)

    def test_arista_con_nodo_desconocido(self):
        with self.assertRaises(SystemExit):
            self.cargar(caso(aristas=ARISTAS + [["A", "Z"]]))

    def test_canonico_incompleto(self):
        with self.assertRaises(SystemExit):
            self.cargar(caso(canonico={"A": 0}))


def _rscript_falso(d: Path, cuerpo: str) -> str:
    ruta = d / "Rscript"
    ruta.write_text("#!/bin/sh\n" + cuerpo, encoding="utf-8")
    ruta.chmod(ruta.stat().st_mode | stat.S_IEXEC)
    return str(ruta)


class Redist(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_envoltorio_escribe_entradas_y_lee_la_salida(self):
        # $2 es el directorio; comprueba que están las entradas y escribe un plan 0,0,0,1,1,1
        r = _rscript_falso(self.tmp, 'test -f "$2/nodos.csv" && test -f "$2/aristas.csv" || exit 2\n'
                                     'test "$3" = 2 && test "$4" = 0.05 && test "$5" = 7 && test "$6" = 3 || exit 2\n'
                                     'printf "id,distrito\\nA,1\\nB,1\\nC,1\\nD,2\\nE,2\\nF,2\\n" > "$2/asignacion.csv"\n')
        plan = cmp.ejecutar_redist(caso(), 7, 3, r)
        self.assertEqual(plan, {"A": "1", "B": "1", "C": "1", "D": "2", "E": "2", "F": "2"})

    def test_sin_r(self):
        self.assertIn("sin", cmp.ejecutar_redist(caso(), 1, 1, "Rscript-que-no-existe")["no_disponible"])

    def test_sin_paquete_redist(self):
        r = _rscript_falso(self.tmp, "exit 3\n")
        self.assertEqual(cmp.ejecutar_redist(caso(), 1, 1, r), {"no_disponible": "R sin el paquete redist"})

    def test_fallo_de_r(self):
        r = _rscript_falso(self.tmp, "echo roto >&2\nexit 1\n")
        self.assertIn("código 1", cmp.ejecutar_redist(caso(), 1, 1, r)["no_disponible"])


class Comparar(unittest.TestCase):
    cadena_buena = staticmethod(lambda c, pasos, semilla: dict(zip("ABCDEF", [0, 0, 0, 1, 1, 1])))

    def test_sin_redist_no_falla(self):
        inf = cmp.comparar(caso(), 10, 5, 1, redist=False, cadena=self.cadena_buena)
        self.assertTrue(inf["ok"])
        self.assertEqual(inf["metodos"]["redist"]["estado"], "NO_DISPONIBLE")
        self.assertEqual(inf["metodos"]["gerrychain"]["desvio_maximo"], 0.0)

    def test_gerrychain_k1_no_disponible(self):
        c = caso(k=1, canonico=dict.fromkeys("ABCDEF", 0))
        try:
            import gerrychain  # noqa: F401
        except ImportError:
            self.skipTest("sin gerrychain")
        inf = cmp.comparar(c, 5, 5, 1, redist=False)
        self.assertEqual(inf["metodos"]["gerrychain"]["estado"], "NO_DISPONIBLE")
        self.assertTrue(inf["ok"])

    def test_gerrychain_real_devuelve_plan_por_nodo(self):
        try:
            import gerrychain  # noqa: F401
        except ImportError:
            self.skipTest("sin gerrychain")
        n = 8
        ids = [f"{x}{y}" for x in range(n) for y in range(n)]
        nodos = [{"id": i, "poblacion": 10, "municipio": i[0]} for i in ids]
        ar = [[f"{x}{y}", f"{x+1}{y}"] for x in range(n - 1) for y in range(n)] + \
             [[f"{x}{y}", f"{x}{y+1}"] for x in range(n) for y in range(n - 1)]
        c = {"id": "malla", "k": 4, "tolerancia": 0.2, "nodos": nodos, "aristas": ar,
             "canonico": {i: int(i[0]) // 2 for i in ids}}
        plan = cmp.ejecutar_gerrychain(c, 5, 1)
        self.assertEqual(set(plan), set(ids))
        self.assertTrue(cmp.medir(c, plan)["particion_valida"])

    def test_plan_de_gerrychain_invalido_falla(self):
        inf = cmp.comparar(caso(), 10, 5, 1, redist=False, cadena=lambda c, p, s: dict.fromkeys("ABCDEF", 0))
        self.assertFalse(inf["ok"])

    def test_main_escribe_ficheros_y_codigo_de_salida(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "c.json").write_text(json.dumps(caso()), encoding="utf-8")
        original = cmp.ejecutar_gerrychain
        cmp.ejecutar_gerrychain = lambda c, p, s, cadena=None: dict(zip("ABCDEF", [0, 0, 1, 1, 1, 1]))
        try:
            rc = cmp.main([str(tmp / "c.json"), "--salida", str(tmp / "s"), "--sin-redist"])
        finally:
            cmp.ejecutar_gerrychain = original
        self.assertEqual(rc, 0)
        md = (tmp / "s" / "COMPARATIVA.md").read_text(encoding="utf-8")
        self.assertIn("| gerrychain | 2 | True | 0.333333 | 2 | 0 |", md)
        self.assertIn("| redist | NO_DISPONIBLE: --sin-redist", md)


class Redist_R(unittest.TestCase):
    def test_existe_el_script_de_r_con_los_codigos_de_salida(self):
        texto = cmp.R_SCRIPT.read_text(encoding="utf-8")
        self.assertIn("quit(status = 3)", texto)
        self.assertIn("redist_smc", texto)


if __name__ == "__main__":
    unittest.main()

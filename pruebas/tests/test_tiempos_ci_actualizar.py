#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
TEST: re-medición de los pesos de la CI desde el log de la propia suite (`tiempos_ci.py --actualizar`, M-A8-16, auditoría 18-12-2026)
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ESTADO: vigente
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: `pruebas/tests/tiempos_ci.json` tenía 286 de 738 claves a 0 s y pesos de un run antiguo (H-A8-14); regenerarlo a mano era un paso
  que nadie ejecutaba. Aquí, con un log sintético escrito a mano (los tiempos esperados son literales, no recalculados con el código
  probado): el modo `--actualizar` funde lo medido sin perder claves, descarta lo inexistente, pone un piso, no depende del reloj
  y da los mismos bytes dos veces; y el informe del reparto (concentración y carga del grupo más lento) sale de una partición
  LPT calculada a mano. No toca la partición real de la CI ni lee `pruebas/tests/tiempos_ci.json`.
"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import tiempos_ci  # noqa: E402

# Un grupo: alfa 0,0 (pegado a «Grupo») + 1,5; beta 3,0; gamma 0,0 (un skip en el mismo segundo); delta 8,0; lo de después de «Ran», fuera.
LOG = """\
2026-12-18T02:00:00.0000000Z ##[group]Run docker run --rm ddd-tests
2026-12-18T02:00:00.0000000Z Grupo 1/6: 4 de 700 ficheros, 5 de 4800 tests, ~12 s estimados.test_a (test_alfa.C.test_a) ... ok
2026-12-18T02:00:01.5000000Z test_b (test_alfa.C.test_b) ... ok
2026-12-18T02:00:04.5000000Z test_c (test_beta.C.test_c) ... ok
2026-12-18T02:00:04.5000000Z test_d (test_gamma.C.test_d) ... skipped 'sin node'
2026-12-18T02:00:12.5000000Z test_e (test_delta.C.test_e) ... ok
2026-12-18T02:00:12.6000000Z Ran 5 tests in 12.6s
2026-12-18T02:00:20.0000000Z test_z (test_fuera.C.test_z) ... ok
"""
MEDIDOS = {"test_alfa": 1.5, "test_beta": 3.0, "test_delta": 8.0, "test_gamma": 0.0}


def ejecutar(*args):
    """`tiempos_ci.main` con la salida capturada; devuelve (código, texto impreso)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = tiempos_ci.main([str(a) for a in args])
    return rc, buf.getvalue()


class Entorno(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.tests = self.dir / "carpeta_de_pruebas"
        self.tests.mkdir()
        for nombre in ("test_alfa", "test_beta", "test_gamma", "test_delta", "test_omega", "test_nuevo"):
            (self.tests / f"{nombre}.py").write_text("", encoding="utf-8")
        self.log = self.dir / "suite.log"
        self.log.write_text(LOG, encoding="utf-8")
        self.salida = self.dir / "tiempos.json"

    def previo(self, modulos):
        self.salida.write_text(json.dumps({"_fuente": "previo", "modulos": modulos}), encoding="utf-8")

    def leer(self):
        return json.loads(self.salida.read_text(encoding="utf-8"))


class FundirLoMedido(unittest.TestCase):
    def test_el_log_sintetico_da_los_tiempos_escritos_a_mano(self):
        self.assertEqual(tiempos_ci.sumar([tiempos_ci.tiempos_de_log(LOG)]), MEDIDOS)

    def test_actualizar_toma_lo_medido_conserva_lo_que_el_log_no_trae_y_descarta_lo_inexistente(self):
        previo = {"test_alfa": 100.0, "test_beta": 9.0, "test_omega": 0.0, "test_viejo": 5.0}
        existentes = {"test_alfa", "test_beta", "test_gamma", "test_delta", "test_omega", "test_nuevo"}
        nuevos, resumen = tiempos_ci.actualizar(previo, MEDIDOS, existentes)
        self.assertEqual(nuevos, {"test_alfa": 1.5, "test_beta": 3.0, "test_delta": 8.0, "test_gamma": 0.1, "test_omega": 0.1})
        self.assertEqual(resumen["actualizados"], ["test_alfa", "test_beta", "test_delta", "test_gamma"])
        self.assertEqual(resumen["conservados"], ["test_omega"])
        self.assertEqual(resumen["descartados"], ["test_viejo"])
        self.assertEqual(resumen["sin_peso"], ["test_nuevo"])
        self.assertEqual(resumen["elevados_al_piso"], ["test_gamma", "test_omega"])

    def test_sin_conocer_los_ficheros_no_se_descarta_nada(self):
        nuevos, resumen = tiempos_ci.actualizar({"test_viejo": 5.0}, {"test_alfa": 1.5})
        self.assertEqual(nuevos, {"test_alfa": 1.5, "test_viejo": 5.0})
        self.assertEqual((resumen["descartados"], resumen["sin_peso"]), ([], []))

    def test_ninguna_clave_a_cero_por_defecto(self):
        self.assertEqual(tiempos_ci.con_piso({"a": 0.0, "b": 0.04, "c": 0.1, "d": 2.26}), {"a": 0.1, "b": 0.1, "c": 0.1, "d": 2.3})
        nuevos, _ = tiempos_ci.actualizar({"a": 0.0}, {"b": 0.0})
        self.assertEqual(min(nuevos.values()), tiempos_ci.PISO)
        self.assertGreater(tiempos_ci.PISO, 0)


class Orden(Entorno):
    def test_actualizar_desde_el_log_escribe_el_fichero_fundido(self):
        self.previo({"test_alfa": 100.0, "test_beta": 9.0, "test_omega": 0.0, "test_viejo": 5.0})
        rc, texto = ejecutar("--actualizar", "--logs", self.log, "--salida", self.salida, "--tests", self.tests)
        self.assertEqual(rc, 0, texto)
        d = self.leer()
        self.assertEqual(d["modulos"], {"test_alfa": 1.5, "test_beta": 3.0, "test_delta": 8.0, "test_gamma": 0.1, "test_omega": 0.1})
        self.assertIn("motor/herramientas/tiempos_ci.py", d["_fuente"])  # lo exige test_t583_tiempos_ci.Cobertura
        self.assertIn("conservan su peso previo", d["_fuente"])
        self.assertIn("actualizados 4, conservados 1, descartados 1", texto)
        self.assertIn("sin peso 1", texto)

    def test_el_resultado_es_determinista_y_idempotente(self):
        self.previo({"test_alfa": 100.0, "test_omega": 0.0})
        args = ("--actualizar", "--logs", self.log, "--salida", self.salida, "--tests", self.tests)
        ejecutar(*args)
        primero = self.salida.read_bytes()
        ejecutar(*args)
        self.assertEqual(self.salida.read_bytes(), primero, "la misma entrada debe dar los mismos bytes (sin fechas ni orden de dict)")
        self.assertEqual(list(self.leer()["modulos"]), sorted(self.leer()["modulos"]))
        self.assertTrue(primero.endswith(b"\n"))

    def test_sin_actualizar_reescribe_solo_lo_medido_pero_con_piso(self):
        self.previo({"test_viejo": 5.0})
        rc, _ = ejecutar("--logs", self.log, "--salida", self.salida)
        self.assertEqual(rc, 0)
        self.assertEqual(self.leer()["modulos"], {"test_alfa": 1.5, "test_beta": 3.0, "test_delta": 8.0, "test_gamma": 0.1})

    def test_un_log_sin_paso_de_tests_no_escribe_nada_tampoco_al_actualizar(self):
        self.previo({"test_alfa": 100.0})
        antes = self.salida.read_bytes()
        malo = self.dir / "malo.log"
        malo.write_text(LOG.replace("Grupo 1/6: 4 de 700 ficheros", "Otra cosa"), encoding="utf-8")
        with self.assertRaises(SystemExit):
            ejecutar("--actualizar", "--logs", malo, "--salida", self.salida, "--tests", self.tests)
        self.assertEqual(self.salida.read_bytes(), antes)

    def test_sin_fichero_previo_actualizar_equivale_a_empezar_de_cero(self):
        rc, _ = ejecutar("--actualizar", "--logs", self.log, "--salida", self.salida, "--tests", self.tests)
        self.assertEqual(rc, 0)
        self.assertEqual(self.leer()["modulos"], {"test_alfa": 1.5, "test_beta": 3.0, "test_delta": 8.0, "test_gamma": 0.1})


class Reparto(unittest.TestCase):
    def test_concentracion_y_carga_del_grupo_mas_lento(self):
        # LPT en 2 grupos, a mano: a30→G1, b20→G2, c10→G2 (30), d10→G1 (40), e10→G2 (40), f10→G1 (50): cargas [50, 40], media 45
        pesos = {"a": 30.0, "b": 20.0, "c": 10.0, "d": 10.0, "e": 10.0, "f": 10.0}
        r = tiempos_ci.reparto(pesos, grupos=2, cuantos=2)
        self.assertEqual(r["total_s"], 90.0)
        self.assertEqual(r["mas_pesados"], [("a", 30.0), ("b", 20.0)])
        self.assertAlmostEqual(r["fraccion_mas_pesados"], 50 / 90)
        self.assertEqual(r["cargas_s"], [50.0, 40.0])
        self.assertAlmostEqual(r["mas_lento_sobre_la_media"], 50 / 45)

    def test_el_informe_cuenta_la_medida_sin_decidir_nada(self):
        texto = tiempos_ci.informe({"a": 30.0, "b": 20.0, "c": 10.0, "d": 10.0, "e": 10.0, "f": 10.0}, None, 2)
        self.assertIn("6 módulos, 90 s", texto)
        self.assertIn("1.111 × la media", texto)


if __name__ == "__main__":
    unittest.main()

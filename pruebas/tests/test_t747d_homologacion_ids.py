#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-747d: la tabla de homologación de siglas se busca con el id nuevo (`aut07`) aunque sus filas lleven el nombre viejo (`castilla_y_leon`).

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-06 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)

Causa (P77 47662933638): `homologacion()` indexaba por el texto de la columna `comunidad` (nombres de T-121) y `procesar` busca con `aut07`: ninguna sigla casaba, toda elección salía
«sin homologar» y la P77 paraba. Los valores esperados son literales de las reglas de T-121 (`reglas_autonomicas.json`) y de las siglas de cada fuente, no calculados con el código bajo prueba.
"""
import csv
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
sys.path.insert(0, str(ROOT))
import reagregacion_autonomicas as ra  # noqa: E402

TABLA = ROOT / "datos/homologacion_siglas/homologacion_siglas_autonomicas.csv"
# Siglas de Aragón 2026 (Observatorio, sekzioa/02-202602): las 15 que ha de tener la tabla (T-747d)
ARAGON_2026 = {"CHA", "COALICIÓN ARAGONESA", "EB", "ENTRE TODOS BAJO / BAIX CINCA", "EXISTE", "IU-SUMAR", "PACMA", "PAR", "PCTE", "PODEMOS-AV", "PP", "PSOE", "PUM+J", "SALF", "VOX"}


class IdsDeLaTabla(unittest.TestCase):
    def setUp(self):
        self.hom = ra.homologacion()

    def test_se_busca_con_el_id_nuevo_aunque_la_fila_lleve_el_nombre_viejo(self):
        self.assertEqual(self.hom[("aut07", "202603", "PP")], "PP")  # fila `castilla_y_leon`
        self.assertEqual(self.hom[("aut07", "202603", "IU-MS-VQ")], "IU")
        self.assertEqual(self.hom[("aut12", "202402", "PSdeG-PSOE")], "PSOE")  # fila `galicia`
        self.assertEqual(self.hom[("aut12", "202402", "SUMAR GALICIA")], "Podemos–Sumar")
        self.assertEqual(self.hom[("aut02", "202602", "PODEMOS-AV")], "Podemos–Sumar")  # fila nueva de T-747d

    def test_ninguna_clave_conserva_el_nombre_viejo_y_no_se_pierde_ninguna_fila(self):
        self.assertTrue(all(c.startswith("aut") for c, _, _ in self.hom), sorted({c for c, _, _ in self.hom if not c.startswith("aut")}))
        filas = list(csv.DictReader(TABLA.open(encoding="utf-8", newline="")))
        self.assertEqual(len(self.hom), len(filas))  # dos filas que normalizasen a la misma clave perderían una

    def test_aragon_2026_tiene_todas_sus_siglas(self):
        siglas = {s for (c, e, s) in self.hom if (c, e) == ("aut02", "202602")}
        self.assertEqual(siglas, ARAGON_2026)

    def test_ganador_h_no_marca_sin_homologar_las_siglas_de_la_tabla_y_si_las_que_faltan(self):
        sin = set()
        ra.ganador_h({"PP": 10, "PSOE": 8, "IU-SUMAR": 2}, self.hom, "aut02", "202602", sin)
        self.assertEqual(sin, set())
        ra.ganador_h({"PP": 10, "SIGLA-QUE-NO-EXISTE": 3}, self.hom, "aut02", "202602", sin)  # control negativo
        self.assertEqual(sin, {("aut02", "202602", "SIGLA-QUE-NO-EXISTE")})

    def test_un_id_desconocido_se_conserva_sin_romper(self):
        self.assertEqual(ra._id_nuevo("comunidad_inventada"), "comunidad_inventada")
        self.assertEqual(ra._id_nuevo("aut07"), "aut07")
        self.assertEqual(ra._id_nuevo("castilla_y_leon"), "aut07")


class SalfDecididoPorElPropietario(unittest.TestCase):
    """El propietario decidió el 19-11 SALF → bloque Patriotas (motor/configuracion/bloques_partidos_autonomicas_2026-11-19.csv); la homologación no la deja BAJA sin regla."""

    def test_las_filas_de_salf_son_decididas_con_su_regla(self):
        filas = [r for r in csv.DictReader(TABLA.open(encoding="utf-8", newline="")) if r["sigla_fuente"] == "SALF"]
        self.assertTrue(filas)
        for r in filas:
            self.assertEqual((r["partido_homologado"], r["nivel_certeza"], r["regla"]), ("SALF", "DECIDIDA", "SIGLA:SALF-DECISION-19-11"), r)

    def test_la_decision_de_bloque_existe_en_la_tabla_de_bloques_para_aut01_aut02_y_aut07(self):
        bloques = ROOT / "motor/configuracion/bloques_partidos_autonomicas_2026-11-19.csv"
        salf = {(r["comunidad"], r["eleccion"]): r for r in csv.DictReader(bloques.open(encoding="utf-8", newline="")) if r["siglas"] == "SALF"}
        for clave in (("aut01", "2026-05"), ("aut02", "2026-02"), ("aut07", "2026-03")):
            self.assertEqual(salf[clave]["bloque_propuesto"], "Patriotas", clave)
            self.assertIn("decisión del propietario (19-11)", salf[clave]["motivo"], clave)

    def test_sin_la_regla_vuelve_a_ser_baja_control_negativo(self):
        import homologacion_siglas_autonomicas as h
        r = h.reglas()
        r["siglas"] = [x for x in r["siglas"] if x["id"] != "SALF-DECISION-19-11"]
        self.assertEqual(h.resolver(r, "aut02", "202602", "SALF", "a66")[1], "BAJA")


class ObservatorioSoloCopiaFijada(unittest.TestCase):
    def test_con_solo_cache_no_descarga_del_sitio_vivo_pero_lee_la_copia_fijada(self):
        import os
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, {"DDD_OBS_SOLO_CACHE": "1"}):
            fijada = Path(t) / "sekzioa/02-202602/22.json"
            fijada.parent.mkdir(parents=True)
            fijada.write_bytes(b"fijado")
            with mock.patch.object(ra.urllib.request, "urlopen", side_effect=AssertionError("no debe ir a la red")):
                self.assertEqual(ra.bajar(ra.BASE + "sekzioa/02-202602/22.json", fijada), b"fijado")
                with self.assertRaises(SystemExit) as e:
                    ra.bajar(ra.BASE + "sekzioa/02-202602/44.json", Path(t) / "sekzioa/02-202602/44.json")
            self.assertIn("OBSERVATORIO_FUERA_DE_LA_COPIA_FIJADA", str(e.exception))


if __name__ == "__main__":
    unittest.main()

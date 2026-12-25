#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
TEST: el verificador independiente lee la configuración de cada territorio de su contrato y rechaza el mutante «M4»
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Verificador independiente generalizado (M-A4CERT-07)
FECHA: 2026-12-18
ESTADO: vigente
CAMBIOS: fichero nuevo (auditoría 18-12, M-A4CERT-07).
MOTIVO: el verificador independiente solo cubría tres territorios con una configuración escrita a mano (H-A4CERT-10) y no estaba en CI. Aquí se
  comprueba que `verificar_independiente_territorios.py` genera esa configuración desde el contrato (suelo, techo, tolerancia, atomicidad, K,
  población, secciones y exenciones), que falla cerrado si el contrato no trae una clave, que da PASS a los mapas vigentes de un subconjunto
  representativo y que FALLA con el mutante «M4» (una sección quitada: 4415201001 de Aragón) y con otros mutantes del territorio sintético.
ANTERIOR: ninguna (fichero nuevo)
CRITERIOS: valores esperados LITERALES (K, población, razones, exenciones y huellas de las composiciones), no recalculados con el código bajo
  prueba; cada mutante se rechaza por SU razón y el control sin mutar da PASS; no se cambia ningún criterio del motor: solo se lee el contrato.
"""
from __future__ import annotations

import contextlib
import copy
import csv
import glob
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _territorio_validacion as T  # noqa: E402
from herramientas import verificar_independiente_m03_m06 as V  # noqa: E402
from herramientas import verificar_independiente_territorios as VI  # noqa: E402

MOTOR = VI.MOTOR
NAC42 = ("datos/composicion/runs/nac42_43793874826.csv", "1921c37db90159bfbd5df9a8a025df33688ea1221515ecf2607147406f78fcac")
NAC07 = ("datos/composicion/runs/nac07_43763327156.csv", "bcdca9175ecaead38582a2dfe32f61b60e71b717145968a1382d326f3d7cb0c4")
NAC35 = ("datos/composicion/runs/nac35_43790313521.csv", "5f50662a1f66b0869ad182b0e3a600c7bc954a99ed7f4ac8b063df0f715cda5d")
AUT02 = ("datos/composicion/runs/aut02_47557396352.csv", "2b07bc5cc1e92f45aa4d3ad3cb87c0b730a45a9d71f064bc232933bb8a8f5611")
REPRESENTATIVOS = ["aut01", "aut02", "aut04", "aut05", "aut07", "aut11", "aut19", "nac07", "nac35", "nac42"]


def contrato(territorio: str) -> dict:
    return yaml.safe_load(VI.contrato_de(territorio).read_text(encoding="utf-8"))


def spec(territorio: str, cfg: dict | None = None, composicion: str | None = None, grafo=None) -> dict:
    return VI.spec_desde_contrato(territorio, cfg if cfg is not None else contrato(territorio),
                                  composicion=composicion or VI.composiciones()[territorio][0], grafo=grafo)


def quitar_fila(origen: Path, destino: Path, columna: str, valor: str) -> int:
    """Copia el CSV sin la fila cuyo `columna` es `valor`; devuelve cuántas filas quitó."""
    with origen.open(encoding="utf-8", newline="") as f:
        lector = csv.DictReader(f)
        campos, filas = lector.fieldnames, list(lector)
    quedan = [r for r in filas if r[columna] != valor]
    with destino.open("w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=campos)
        escritor.writeheader()
        escritor.writerows(quedan)
    return len(filas) - len(quedan)


class ConfiguracionDesdeContrato(unittest.TestCase):
    def test_coincide_con_la_configuracion_escrita_a_mano(self):
        """aut02 y aut07 son los literales de `verificacion_independiente_m03_m06.json` (a mano). En aut11 la entrada a mano exige suelo 0.85,
        techo 1.5 y tolerancia 0.10 (más estricta que su contrato, y por eso espera BLOQUEO): el contrato manda, y el contrato dice 0.8, 1.75 y 0.12."""
        esperado = {"aut02": (67, 1364621, 0.8, 1.75, 0.12, 1.75), "aut07": (82, 2401221, 0.8, 1.75, 0.12, 1.12),
                    "aut11": (65, 1053345, 0.8, 1.75, 0.12, 1.1)}
        for t, (k, poblacion, suelo, techo, tolerancia, atomicidad) in esperado.items():
            with self.subTest(t):
                s = spec(t)
                self.assertEqual((s["expected_k"], s["expected_population"], s["floor_ratio"], s["cap_ratio"], s["tolerance_ratio"],
                                  s["atomicity_ratio"]), (k, poblacion, suelo, techo, tolerancia, atomicidad))

    def test_las_exenciones_se_leen_del_contrato(self):
        s = spec("aut01")
        self.assertEqual(s["floor_exempt_municipalities"], ["11001", "11002", "11005", "41001"])
        self.assertEqual(spec("aut14")["floor_exempt_municipalities"], ["30010"])
        self.assertEqual(spec("aut04")["floor_exempt_partitions"], ["07-C02", "07-C03", "07-C04"])
        isla = spec("aut05")
        self.assertEqual(isla["floor_exempt_partitions"], ["35-C02", "35-C04", "38-C01", "38-C02", "38-C04"])
        self.assertEqual(isla["partition_by_section"], {"3502401010": "35-C04"})  # La Graciosa: una sección de Teguise en otra partición
        self.assertTrue(isla["municipality_with_partition"])
        self.assertEqual(spec("aut02")["floor_exempt_municipalities"], [])

    def test_los_contratos_con_unidades_internas_dejan_constancia_de_lo_que_no_se_comprueba(self):
        r = VI.verificar_territorio("aut11", *VI.composiciones()["aut11"])
        self.assertIn("municipal_discipline", r["checks_not_run"])
        self.assertIn("M04_PARTITION_UNIT", r["checks_not_run"]["municipal_discipline"])
        self.assertEqual(r["verification_errors"], [])

    def test_un_contrato_sin_clave_falla_cerrado(self):
        for ruta in ("source_baseline", "population_floor_ratio", "population_cap_ratio", "target_tolerance_ratio", "expected_districts",
                     "require_graph_contiguity", "require_single_province_per_district", "require_municipality_discipline"):
            with self.subTest(ruta):
                cfg = contrato("aut02")
                cfg["validation"].pop(ruta)
                with self.assertRaises(VI.ContratoIncompleto) as cm:
                    spec("aut02", cfg)
                self.assertIn("CLAVE_CONTRATO_AUSENTE", str(cm.exception))
                self.assertIn(ruta, str(cm.exception))

    def test_un_contrato_incoherente_o_con_exencion_invalida_falla_cerrado(self):
        cfg = contrato("aut02")
        cfg["validation"]["municipality_atomicity_limit_ratio"] = 1.2
        cfg["modulos"]["modulo_04_generar_semillas"]["municipality_atomicity_limit_ratio"] = 1.3
        with self.assertRaises(VI.ContratoIncompleto) as cm:
            spec("aut02", cfg)
        self.assertIn("CLAVE_CONTRATO_INCOHERENTE", str(cm.exception))
        cfg = contrato("aut02")
        cfg["validation"]["population_cap_exempt_partitions"] = ["99"]  # sin K=1 en province_districts
        with self.assertRaises(VI.ContratoIncompleto) as cm:
            spec("aut02", cfg)
        self.assertIn("CLAVE_CONTRATO_INVALIDA", str(cm.exception))

    def test_el_contrato_de_cada_mapa_es_la_base_congelada_y_si_no_el_vigente(self):
        """Regla de elección del contrato: la base congelada es el contrato con el que se generó el mapa (su sha256 consta en la evidencia)."""
        self.assertEqual(VI.contrato_de("nac42").as_posix().split("/motor/")[-1], "configuracion/historico_epoca/bases_congeladas/nac42_2025.yaml")
        self.assertEqual(VI.contrato_de("aut02").as_posix().split("/motor/")[-1], "territorios/aut02/config/aut02_2025.yaml")
        sin_evidencia = []
        for ruta in sorted(glob.glob(str(MOTOR / VI.BASES_CONGELADAS / "nac*_2025.yaml"))):
            t = os.path.basename(ruta).split("_")[0]
            huella = hashlib.sha256(Path(ruta).read_bytes()).hexdigest()
            usados = {json.loads(Path(g).read_text(encoding="utf-8"))["contract"]["sha256"]
                      for g in glob.glob(str(MOTOR / "territorios" / t / "evidencia/generaciones_m06/*.json"))}
            if huella not in usados:
                sin_evidencia.append(t)
        self.assertEqual(sin_evidencia, [])


class MapasVigentes(unittest.TestCase):
    def test_un_mapa_valido_da_pass_sin_fallos_tecnicos(self):
        r = VI.verificar_territorio("nac42", *NAC42)
        self.assertEqual((r["decision"], r["technical_failures"], r["verification_errors"]), ("PASS", [], []))
        self.assertEqual((r["sections"], r["population"], r["districts"]), (216, 89528, 1))

    def test_la_tolerancia_se_mide_y_no_bloquea(self):
        r = VI.verificar_territorio("nac07", *NAC07)
        self.assertEqual(r["decision"], "BLOCKED_TARGET_TOLERANCE")
        self.assertEqual(r["outside_target_tolerance"], [9])
        self.assertEqual((r["technical_failures"], r["verification_errors"]), ([], []))
        self.assertEqual((r["sections"], r["population"], r["districts"]), (670, 1209906, 10))

    def test_las_exenciones_del_contrato_se_aplican_y_sin_ellas_el_suelo_falla(self):
        r = VI.verificar_territorio("nac35", *NAC35)
        self.assertEqual((r["technical_failures"], r["floor_exempt_districts"]), ([], [7]))
        s = spec("nac35", composicion=NAC35[0])
        s["floor_exempt_municipalities"], s["floor_exempt_partitions"] = [], []
        sin = V.verify(MOTOR, s)
        self.assertIn("hard_population_violations", sin["technical_failures"])
        self.assertEqual(sin["hard_population_violations"], [7])

    def test_una_huella_declarada_distinta_se_rechaza(self):
        r = VI.verificar_territorio("nac42", NAC42[0], "0" * 64)
        self.assertIn("composition_sha256_mismatch", r["technical_failures"])
        self.assertTrue(r["verification_errors"])

    def test_el_contrato_ilegible_es_un_fallo_del_territorio_no_una_excepcion(self):
        r = VI.verificar_territorio("nac42", "datos/composicion/runs/no_existe.csv", None)
        self.assertEqual(r["decision"], "BLOCKED_NOT_VERIFIED")
        self.assertTrue(r["verification_errors"])

    def test_el_subconjunto_representativo_pasa_y_usa_el_grafo_donde_existe(self):
        informe = VI.verificar_territorios(REPRESENTATIVOS)
        self.assertEqual(informe["decision"], "PASS", informe["summary"])
        self.assertEqual(informe["summary"]["failed"], [])
        self.assertEqual([r["territory_id"] for r in informe["territories"]], REPRESENTATIVOS)
        por_id = {r["territory_id"]: r for r in informe["territories"]}
        for t in ("aut02", "aut07", "aut11"):  # los tres con grafo M03 versionado: contigüidad y universo comprobados
            self.assertIn("contiguity", por_id[t]["checks_run"], t)
            self.assertIn("section_universe_vs_graph", por_id[t]["checks_run"], t)
        self.assertIn("contiguity", por_id["nac42"]["checks_not_run"])  # y sin grafo se dice, no se calla
        self.assertEqual(informe["avisos"], list(VI.AVISOS))


class MutanteM4EnAragon(unittest.TestCase):
    """El hallazgo H-A4CERT-10: la sección 4415201001 (Teruel) quitada del mapa de Aragón (aut02) tiene que dar FALLO."""

    SECCION = "4415201001"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.grafo = VI.grafo_de("aut02")
        self.assertIsNotNone(self.grafo, "aut02 tiene grafo M03 versionado")

    def _verificar(self, composicion: Path) -> dict:
        s = VI.spec_desde_contrato("aut02", contrato("aut02"), composicion=str(composicion), grafo=self.grafo.relative_to(MOTOR).as_posix())
        return V.verify(MOTOR, s)

    def test_control_la_copia_sin_mutar_da_pass(self):
        copia = self.dir / "aut02.csv"
        copia.write_bytes((MOTOR / AUT02[0]).read_bytes())
        r = self._verificar(copia)
        self.assertEqual((r["decision"], r["technical_failures"]), ("PASS", []))
        self.assertEqual((r["sections"], r["population"], r["districts"]), (1463, 1364621, 67))

    def test_sin_la_seccion_4415201001_el_verificador_falla(self):
        # foto: 2026-12-18 composición viva de aut02 (run 47557396352) fijada por su sha256 (AUT02): el mutante M4 se construye sobre esos bytes; si el run cambia, se rehace
        mutante = self.dir / "aut02_m4.csv"
        self.assertEqual(quitar_fila(MOTOR / AUT02[0], mutante, "seccion", self.SECCION), 1)
        r = self._verificar(mutante)
        self.assertNotEqual(r["decision"], "PASS")
        self.assertIn("section_universe_mismatch", r["technical_failures"])
        self.assertIn("section_count_mismatch", r["technical_failures"])
        self.assertIn("total_population_mismatch", r["technical_failures"])
        self.assertEqual((r["sections"], r["population"]), (1462, 1364621 - 83))  # 83 habitantes tenía la sección quitada

    def test_sin_grafo_la_falta_de_una_seccion_la_caza_el_numero_de_secciones_del_contrato(self):
        """La comprobación de K y de secciones no depende del grafo: sirve para los 68 territorios que no lo tienen."""
        # foto: 2026-12-18 composición viva de nac42 (run 43793874826) fijada por su sha256 (NAC42): el mutante quita una sección de esos bytes; si el run cambia, se rehace
        mutante = self.dir / "nac42_m4.csv"
        self.assertEqual(quitar_fila(MOTOR / NAC42[0], mutante, "seccion", "0100100001"), 0)  # una sección que no es de nac42: nada que quitar
        with (MOTOR / NAC42[0]).open(encoding="utf-8", newline="") as f:
            primera = next(csv.DictReader(f))["seccion"]
        self.assertEqual(quitar_fila(MOTOR / NAC42[0], mutante, "seccion", primera), 1)
        r = VI.verificar_territorio("nac42", str(mutante), None)
        self.assertNotEqual(r["decision"], "PASS")
        self.assertIn("section_count_mismatch", r["technical_failures"])
        self.assertIn("total_population_mismatch", r["technical_failures"])
        self.assertTrue(r["verification_errors"])


class MutantesSinteticos(unittest.TestCase):
    """Territorio sintético de 36 secciones y 6 distritos (el de las pruebas del validador) con la configuración sacada de SU contrato."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raiz = Path(self.tmp.name)

    def _verificar(self, filas: list[dict], *, grafo_filas: list[dict] | None = None) -> dict:
        composicion, grafo = self.raiz / "composicion.csv", self.raiz / "grafo.json"
        with composicion.open("w", encoding="utf-8", newline="") as f:
            escritor = csv.DictWriter(f, fieldnames=T.CAMPOS)
            escritor.writeheader()
            escritor.writerows([{k: v for k, v in fila.items() if not k.startswith("_")} for fila in filas])
        grafo.write_text(json.dumps(T.grafo_de(grafo_filas or T.filas_base())), encoding="utf-8")
        s = VI.spec_desde_contrato("sintetico", T.contrato(self.raiz), composicion=str(composicion), grafo=str(grafo), motor=self.raiz)
        return V.verify(self.raiz, s)

    def test_control_el_plan_valido_da_pass_y_la_configuracion_sale_del_contrato(self):
        r = self._verificar(T.filas_base())
        self.assertEqual((r["decision"], r["technical_failures"]), ("PASS", []))
        self.assertEqual((r["sections"], r["population"], r["districts"]), (36, 6000, 6))
        s = VI.spec_desde_contrato("sintetico", T.contrato(self.raiz), composicion=str(self.raiz / "composicion.csv"), motor=self.raiz)
        self.assertEqual((s["expected_k"], s["expected_population"], s["expected_sections"], s["floor_ratio"], s["cap_ratio"],
                          s["tolerance_ratio"], s["atomicity_ratio"], s["expected_province_districts"]),
                         (6, 6000, 36, 0.8, 1.75, 0.12, 1.75, {"01": 3, "02": 3}))

    def test_m1_un_distrito_partido_en_dos_trozos(self):
        filas = T.filas_base()
        a, b = T.seccion(filas, 0, 2), T.seccion(filas, 3, 4)  # cada una con 170 habitantes: solo cambia la contigüidad
        a["district_id"], b["district_id"] = b["district_id"], a["district_id"]
        r = self._verificar(filas)
        self.assertIn("disconnected_districts", r["technical_failures"])
        self.assertEqual(sorted(r["disconnected"]), [1, 5])

    def test_m4_una_seccion_quitada(self):
        filas = T.filas_base()
        r = self._verificar([f for f in filas if (f["_r"], f["_c"]) != (5, 5)], grafo_filas=filas)
        self.assertIn("section_universe_mismatch", r["technical_failures"])
        self.assertIn("section_count_mismatch", r["technical_failures"])
        self.assertIn("total_population_mismatch", r["technical_failures"])

    def test_m5_un_distrito_menos_de_los_que_exige_el_contrato(self):
        filas = T.filas_base()
        for f in filas:
            if f["district_id"] == 5:
                f["district_id"] = 4
        r = self._verificar(filas)
        self.assertIn("k_mismatch", r["technical_failures"])
        self.assertEqual(r["districts"], 5)

    def test_m9_la_poblacion_de_una_seccion_no_cuadra_con_el_grafo(self):
        filas = T.filas_base()
        T.seccion(filas, 2, 1)["POP_2025"] += 1
        r = self._verificar(filas, grafo_filas=T.filas_base())
        self.assertIn("section_population_mismatch", r["technical_failures"])
        self.assertIn("total_population_mismatch", r["technical_failures"])


class LineaDeOrdenes(unittest.TestCase):
    def _main(self, *args) -> tuple[int, str]:
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            rc = VI.main(list(args))
        return rc, err.getvalue()

    def test_rc_0_si_ninguno_falla_y_el_aviso_sale_al_inicio(self):
        with tempfile.TemporaryDirectory() as td:
            salida, configuracion = Path(td) / "informe.json", Path(td) / "configuracion.json"
            rc, err = self._main("--territorios", "nac42,aut02", "--salida", str(salida), "--config-salida", str(configuracion))
            informe = json.loads(salida.read_text(encoding="utf-8"))
            generada = json.loads(configuracion.read_text(encoding="utf-8"))
        self.assertEqual(rc, 0)
        self.assertTrue(err.startswith("AVISO (no bloqueante)"), err)
        self.assertEqual(informe["decision"], "PASS")
        self.assertEqual([r["territory_id"] for r in informe["territories"]], ["nac42", "aut02"])
        self.assertEqual([e["territory_id"] for e in generada["territories"]], ["aut02", "nac42"])
        self.assertEqual(generada["territories"][0]["expected_k"], 67)

    def test_rc_1_si_falla_algun_territorio(self):
        with tempfile.TemporaryDirectory() as td:
            mutante = Path(td) / "nac42_m4.csv"
            with (MOTOR / NAC42[0]).open(encoding="utf-8", newline="") as f:
                primera = next(csv.DictReader(f))["seccion"]
            quitar_fila(MOTOR / NAC42[0], mutante, "seccion", primera)
            with mock.patch.object(VI, "composiciones", return_value={"nac42": (str(mutante), None)}):
                rc, err = self._main("--territorios", "nac42")
        self.assertEqual(rc, 1)
        self.assertTrue(err.startswith("AVISO (no bloqueante)"), err)

    def test_rc_2_si_el_territorio_no_tiene_composicion_versionada(self):
        rc, err = self._main("--territorios", "nac99")
        self.assertEqual(rc, 2)
        self.assertIn("nac99", err)


if __name__ == "__main__":
    unittest.main()

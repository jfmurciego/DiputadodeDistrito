#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-747a: `reagregar_votos_aut` regenera los votos de una autonómica sobre el run vigente con fuentes de R2 (simuladas) y falla cerrado.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-06 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)

R2 y la reagregación se simulan (funciones inyectadas): no hay red, ni llaves, ni INE. Controles negativos: cuadre no válido, run distinto del pedido,
fuente ausente en R2, siglas sin homologar y comunidad oficial sin vía; en todos el destino queda intacto. Los años de seccionado de aut02, aut07 y aut12
se contrastan con los de sus MANIFEST vigentes (historicos: 2024).
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "herramientas"))
import reagregar_votos_aut as rv  # noqa: E402

CAL = ("comunidad,cod_ine,mes,en_alcance,vigente\naut02,02,2026-02,si,si\naut09,09,2024-04,si,si\n")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raiz = Path(self.tmp.name) / "raiz"
        (self.raiz / "configuracion").mkdir(parents=True)
        (self.raiz / "configuracion/calendario_autonomicas.csv").write_text(CAL, encoding="utf-8")
        (self.raiz / "fuentes/observatorio_autonomicas").mkdir(parents=True)
        (self.raiz / "fuentes/observatorio_autonomicas/index.json").write_text(json.dumps({"sekzioak": {"02-202602": 2024, "09-202404": 2024}}), encoding="utf-8")
        self.dest = self.raiz / rv.SALIDA / "aut02" / "202602"
        self.dest.mkdir(parents=True)
        (self.dest / "MANIFEST.json").write_text(json.dumps({"run_m08": "1", "procedencia": "secundaria", "cuadre": {"ok": True}}), encoding="utf-8")
        self.bajadas, self.ordenes = [], []
        self.trabajo = Path(self.tmp.name) / "tr"

    def bajar(self, nombre, destino):
        self.bajadas.append(nombre)
        return 0

    def correr_con(self, run="2", ok=True, siglas=False, aut="aut02"):
        def correr(cmd):
            self.ordenes.append(cmd)
            salida = Path(cmd[cmd.index("--salida") + 1])
            d = salida / aut / "202602"
            d.mkdir(parents=True)
            (d / "MANIFEST.json").write_text(json.dumps({"run_m08": run, "procedencia": "secundaria", "cuadre": {"ok": ok}}), encoding="utf-8")
            (d / f"{aut}_partidos.csv").write_text("nuevo\n", encoding="utf-8")
            if siglas:
                (salida / "siglas_sin_homologar.json").write_text("[]", encoding="utf-8")
            return 0 if ok else 1
        return correr

    def intacto(self):
        self.assertEqual(json.loads((self.dest / "MANIFEST.json").read_text())["run_m08"], "1")
        self.assertFalse((self.dest / "aut02_partidos.csv").exists())


class Regenerar(Base):
    def test_regenera_baja_de_r2_y_copia_solo_si_cuadra(self):
        r = rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con())
        self.assertEqual(r, {"aut": "aut02", "run": "2", "eleccion": "202602", "procedencia": "secundaria"})
        self.assertEqual(sorted(self.bajadas), ["65034.csv.zip", "seccionado_2024.zip", "seccionado_2025.zip"])
        self.assertIn("--mapa-vigente", self.ordenes[0])
        self.assertEqual(json.loads((self.dest / "MANIFEST.json").read_text())["run_m08"], "2")
        self.assertEqual((self.dest / "aut02_partidos.csv").read_text(), "nuevo\n")

    def test_cuadre_no_valido_no_copia_nada(self):
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con(ok=False))
        self.assertIn("CUADRE_NO_OK", str(e.exception))
        self.intacto()

    def test_run_distinto_del_pedido_no_copia_nada(self):
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con(run="9"))
        self.assertIn("RUN_NO_ES_EL_VIGENTE", str(e.exception))
        self.intacto()

    def test_fuente_ausente_en_r2_no_ejecuta_nada(self):
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut02", "2", self.trabajo, self.raiz, lambda n, d: 3, self.correr_con())
        self.assertIn("FUENTE_R2", str(e.exception))
        self.assertEqual(self.ordenes, [])
        self.intacto()

    def test_siglas_sin_homologar_no_copia_nada(self):
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut02", "2", self.trabajo, self.raiz, self.bajar, self.correr_con(siglas=True))
        self.assertIn("SIGLAS_SIN_HOMOLOGAR", str(e.exception))
        self.intacto()

    def test_comunidad_oficial_sin_via_se_rechaza(self):
        d = self.raiz / rv.SALIDA / "aut09" / "202404"
        d.mkdir(parents=True)
        (d / "MANIFEST.json").write_text(json.dumps({"procedencia": "oficial"}), encoding="utf-8")
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut09", "2", self.trabajo, self.raiz, self.bajar, self.correr_con(aut="aut09"))
        self.assertIn("VIA_NO_SOPORTADA", str(e.exception))
        self.assertEqual(self.bajadas, [])

    def test_aut12_usa_el_adaptador_oficial_sin_mapa_vigente(self):
        d = self.raiz / rv.SALIDA / "aut12" / "202402"
        d.mkdir(parents=True)
        (d / "MANIFEST.json").write_text(json.dumps({"procedencia": "oficial"}), encoding="utf-8")
        (self.raiz / "configuracion/calendario_autonomicas.csv").write_text(CAL + "aut12,12,2024-02,si,si\n", encoding="utf-8")
        (self.raiz / "fuentes/observatorio_autonomicas/index.json").write_text(json.dumps({"sekzioak": {"12-202402": 2024}}), encoding="utf-8")

        def correr(cmd):
            self.ordenes.append(cmd)
            s = Path(cmd[cmd.index("--salida") + 1]) / "aut12" / "202402"
            s.mkdir(parents=True)
            (s / "MANIFEST.json").write_text(json.dumps({"run_m08": "2", "procedencia": "oficial", "cuadre": {"ok": True}}), encoding="utf-8")
            return 0
        rv.regenerar("aut12", "2", self.trabajo, self.raiz, self.bajar, correr)
        self.assertTrue(self.ordenes[0][1].endswith("reagregacion_autonomicas_oficial.py"))
        self.assertNotIn("--mapa-vigente", self.ordenes[0])


class AniosReales(unittest.TestCase):
    def test_anios_de_aut02_aut07_y_aut12_son_los_de_sus_manifest_vigentes(self):
        for aut in ("aut02", "aut07", "aut12"):  # sus MANIFEST declaran historicos {"2024": …}
            self.assertEqual(rv._años(aut, ROOT), [2024], aut)

    def test_main_rechaza_un_elemento_mal_formado(self):
        with self.assertRaises(SystemExit):
            rv.main(["--items", "nac01:5", "--trabajo", "x"])


if __name__ == "__main__":
    unittest.main()

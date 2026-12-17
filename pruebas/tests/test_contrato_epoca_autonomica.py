#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba del contrato autonómico por época
VERSIÓN: 1.0.0 · FECHA: 2026-12-14 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: sin red; los contratos versionados deben estar al día y el piloto de Castilla y León 2019-11 (K 81) debe repartir como se espera.
"""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import contrato_epoca_autonomica as cea  # noqa: E402

EPOCAS = ["2011-11", "2015-12", "2016-06", "2019-04", "2019-11"]


def contrato(epoca):
    return json.loads((cea.SALIDA_DIR / f"contrato_{epoca.replace('-', '_')}.json").read_text(encoding="utf-8"))


class Contratos(unittest.TestCase):
    def test_al_dia(self):
        for e in EPOCAS:
            self.assertEqual((cea.SALIDA_DIR / f"contrato_{e.replace('-', '_')}.json").read_text(encoding="utf-8"), cea.texto(cea.construir(e)), e)

    def test_piloto_castilla_y_leon_2019_11(self):
        c = contrato("2019-11")["comunidades"]["aut07"]
        self.assertEqual((c["estado"], c["K"], c["eleccion_autonomica"]), ("LISTA", 81, "2019-05"))
        self.assertEqual(c["cuota"], {"05": 5, "09": 12, "24": 16, "34": 5, "37": 11, "40": 5, "42": 3, "47": 18, "49": 6})
        self.assertEqual(sum(c["cuota"].values()), 81)
        self.assertEqual(len(c["votos"]["sekzioa"]), 9)

    def test_cuota_conserva_k_en_las_listas(self):
        for e in EPOCAS:
            for com, c in contrato(e)["comunidades"].items():
                if c["estado"] == "LISTA":
                    self.assertEqual(sum(c["cuota"].values()), c["K"], (e, com))
                    self.assertEqual(c["k_fuente"]["procedencia"][:10], "secundaria", (e, com))

    def test_estados_declarados(self):
        c = contrato("2019-11")["comunidades"]
        self.assertEqual(c["aut04"]["estado"], "NO_SOPORTADA")     # islas: particiones
        self.assertEqual(c["aut05"]["estado"], "NO_SOPORTADA")
        self.assertEqual(c["aut03"]["estado"], "APROXIMADA")       # D-183
        self.assertEqual(c["aut06"]["estado"], "SIN_VOTOS_POR_SECCION")
        self.assertEqual(c["aut01"]["estado"], "BLOQUEADA_PROVINCIA")
        self.assertIn("18", c["aut01"]["motivo"])

    def test_provincia_bloqueada_en_la_epoca_bloquea_la_comunidad(self):
        nac = json.loads((cea.EPOCA_DIR / "contrato_2019_11.json").read_text(encoding="utf-8"))
        nac["provincias"]["24"]["estado"] = "BLOQUEADA_RELLENO"
        c = self._com(nac)
        self.assertEqual(c["estado"], "BLOQUEADA_PROVINCIA")

    def test_suelo_incumplido_bloquea(self):
        nac = json.loads((cea.EPOCA_DIR / "contrato_2019_11.json").read_text(encoding="utf-8"))
        nac["provincias"]["42"]["poblacion"]["total"] = 20000   # Soria: media por distrito muy bajo el suelo
        self.assertEqual(self._com(nac)["estado"], "BLOQUEADA_SUELO")

    def _com(self, nac):
        ep = {r["comunidad"]: r for r in cea._csv(cea.EPOCA_DIR / "epocas_autonomicas.csv") if r["epoca"] == "2019-11"}
        ks = {(r["comunidad"], r["eleccion"]): r for r in cea._csv(cea.EPOCA_DIR / "escanos_autonomicas.csv")}
        return cea.comunidad("2019-11", "aut07", copy.deepcopy(nac), ep["aut07"], ks[("aut07", ep["aut07"]["eleccion"])], cea._catalogo()["aut07"], "07")


if __name__ == "__main__":
    unittest.main()

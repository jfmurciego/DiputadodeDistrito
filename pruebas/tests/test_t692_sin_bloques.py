#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: P75, comunidad sin filas de bloques (T-692) y bloques de Ceuta y Melilla 2023-05
VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: (también hasta el publicador: se salta con aviso y las demás se publican) una comunidad sin filas de bloques de su elección sale `SIN_BLOQUES` (apartada con motivo, no excepción ni fallo) y las demás siguen;
  la tabla real trae las candidaturas oficiales de aut18 y aut19 (votos de los MANIFEST de T-676, cifras literales de Interior).
"""
import csv
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
sys.path.insert(0, str(ROOT / "pruebas/tests"))
import doble_vuelta as dv  # noqa: E402
import p75_doble_vuelta_r2 as p75  # noqa: E402
import publicar_doble_vuelta as pdv  # noqa: E402
import test_t682_p75_apartadas as t682  # noqa: E402
import test_t427_p75_aut as t427  # noqa: E402

BLOQUES = ROOT / "motor/configuracion/bloques_partidos_autonomicas_2026-11-25.csv"
ALIAS = ROOT / "motor/configuracion/alias_partidos_autonomicas.csv"


class SinBloques(unittest.TestCase):
    def test_comunidad_sin_filas_de_bloques_queda_apartada(self):
        def quitar_aut01(r):
            p = r / "motor/configuracion/bloques_partidos_autonomicas_2026-11-25.csv"
            filas = [l for l in p.read_text(encoding="utf-8").splitlines(True) if not l.startswith("aut01,")]
            p.write_text("".join(filas), encoding="utf-8")
        _, f, zips = t427.P75Aut("test_aut_ok_con_la_tabla_de_su_comunidad").correr(ajuste=quitar_aut01)
        self.assertEqual((f["aut01"]["estado"], p75.clasificar(f["aut01"])), ("SIN_BLOQUES", "apartada"))
        self.assertIn("Sin filas de la elección 2026-05", f["aut01"]["motivo"])
        self.assertNotIn("aut01", zips)

    def test_excepcion_propia_sigue_siendo_valueerror(self):
        self.assertTrue(issubclass(dv.SinFilasBloques, ValueError))
        with self.assertRaises(dv.SinFilasBloques):
            dv.cargar_tabla(BLOQUES, "1999-01", "aut18")


class HastaElPublicador(unittest.TestCase):
    def test_todo_estado_apartado_por_la_p75_lo_acepta_el_publicador(self):
        self.assertEqual(sorted(p75.APARTADAS - {"SIN_VOTOS_AUTONOMICOS"} - set(pdv.ESTADOS_APARTADA)), [])

    def test_publica_las_ok_y_aparta_la_sin_bloques(self):
        ap = {"territorio": "aut19", "run": "3019", "estado": "SIN_BLOQUES", "motivo": "Sin filas de la elección 2023-05 y comunidad aut19 en x.csv"}
        ind, err, out, ficheros = t682.PublicadorAcepta("test_se_publica_la_ok_y_la_apartada_no").correr([ap])
        self.assertEqual(err, "")
        self.assertIn("aut01/resultados_doble_vuelta.csv", ficheros)
        self.assertFalse(any(f.startswith("aut19/") for f in ficheros))
        self.assertEqual([(x["id"], x["estado"]) for x in ind["sin_doble_vuelta"]], [("aut19", "SIN_BLOQUES")])
        self.assertIn("::warning title=DOBLE_VUELTA_APARTADA_SIN_BLOQUES::aut19", out)


class TablaReal(unittest.TestCase):
    def cobertura(self, aut):
        votos = ROOT / p75.VOTOS_AUT / aut / "202305" / f"{aut}_partidos.csv"
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v.csv"
            with open(votos, encoding="utf-8", newline="") as f, open(v, "w", encoding="utf-8", newline="") as g:
                w = csv.writer(g, lineterminator="\n")
                w.writerow(["district_id", "party", "votes"])
                w.writerows((r["distrito"], r["partido"], r["votos"]) for r in csv.DictReader(f))
            return p75._cobertura_aut(str(v), str(BLOQUES), "2023-05", str(ALIAS), aut)

    def test_ceuta(self):
        c = self.cobertura("aut18")
        # votos a candidaturas de MANIFEST (33753); sin bloque: MDYC 3839 + CEUTA YA! 3428 + CS 236 + LB 121
        self.assertEqual((c["votos_total"], c["votos_sin_casar"], c["votos_sin_bloque"]), (33753, 0, 7624))
        t = dv.cargar_tabla(BLOQUES, "2023-05", "aut18")
        self.assertEqual((t["PP"], t["PSOE"], t["VOX"], t["PODEMOS"], t["MDYC"]), ("Derecha nacional", "Izquierdas", "Derecha nacional", "Izquierdas", ""))

    def test_melilla(self):
        c = self.cobertura("aut19")
        # sin bloque: CPM 5557 + SML 1508 + ADEME 74 + CREAME 72
        self.assertEqual((c["votos_total"], c["votos_sin_casar"], c["votos_sin_bloque"]), (29148, 0, 7211))
        t = dv.cargar_tabla(BLOQUES, "2023-05", "aut19")
        self.assertEqual((t["PP"], t["PSOE"], t["VOX"], t["PODEMOS"], t["CPM"]), ("Derecha nacional", "Izquierdas", "Derecha nacional", "Izquierdas", ""))


if __name__ == "__main__":
    unittest.main()

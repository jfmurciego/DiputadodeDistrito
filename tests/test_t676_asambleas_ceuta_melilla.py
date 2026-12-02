#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba de las Asambleas de Ceuta (aut18) y Melilla (aut19) 2023 (T-676)
VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: los valores esperados son literales de los ficheros oficiales (Interior, fichero 08 de totales de comunidad y 09/10 por mesa; BOE),
  contados fuera del código del adaptador; nunca recalculados con él.
"""
import csv
import hashlib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "herramientas"))
import adaptador_infoelectoral_asambleas_2023 as a  # noqa: E402
import calendario_autonomicas as cal  # noqa: E402

ORIGEN = ROOT / "fuentes/infoelectoral_asambleas_2023"
ESTAT = ROOT / "fuentes/estatutos_asambleas"
SALIDA = ROOT / "datos/resultados/doble_vuelta_autonomicas"
ZIP_SHA = "20dac696cd2efaa63c9346384ddb682f3da4fda92c6af67447159a60f1ab0de3"  # 04202305_MESA.zip, 8.503.878 bytes
# literales del fichero oficial: total de comunidad (08/07) y suma de las mesas (09/10), votos a candidaturas
OFICIAL = {"aut18": {"total": 33888, "mesas": 33753, "mesas_n": 96, "distritos": 25},
           "aut19": {"total": 29359, "mesas": 29148, "mesas_n": 87, "distritos": 25}}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class Fuentes(unittest.TestCase):
    def test_origen_del_zip_y_recortes(self):
        o = json.loads((ORIGEN / "ORIGEN.json").read_text(encoding="utf-8"))
        self.assertEqual((o["sha256"], o["bytes"]), (ZIP_SHA, 8503878))
        self.assertEqual(o["release"]["tag"], "fuente-infoelectoral-municipales-202305")
        self.assertIn("Ministerio del Interior", o["organismo"])
        self.assertEqual(sorted(o["recortes"]), [f"{n}042305_18_19.DAT" for n in ("03", "07", "08", "09", "10")])
        for n, r in o["recortes"].items():
            self.assertEqual(sha(ORIGEN / n), r["sha256"], n)

    def test_boe_estatutos(self):
        o = json.loads((ESTAT / "ORIGEN.json").read_text(encoding="utf-8"))["textos"]
        for f, ident, asamblea in (("BOE-A-1995-6358_LO_1_1995_Ceuta.xml", "BOE-A-1995-6358", "Asamblea de Ceuta"),
                                   ("BOE-A-1995-6359_LO_2_1995_Melilla.xml", "BOE-A-1995-6359", "Asamblea de Melilla")):
            self.assertEqual((o[f]["identificador"], sha(ESTAT / f)), (ident, o[f]["sha256"]))
            t = re.sub(r"<[^>]+>", " ", (ESTAT / f).read_text(encoding="utf-8"))
            self.assertIn(f"La {asamblea}, órgano representativo de la Ciudad, estará integrada por 25 miembros", t)
            self.assertIn("La fecha de la celebración de las elecciones será la de las elecciones locales en todo el territorio español", t)


class Votos(unittest.TestCase):
    def man(self, aut):
        return json.loads((SALIDA / aut / "202305/MANIFEST.json").read_text(encoding="utf-8"))

    def test_procedencia_oficial_con_sha256(self):
        for aut in OFICIAL:
            m = self.man(aut)
            self.assertEqual(m["procedencia"], "oficial")
            self.assertEqual(m["fuentes"]["fuente"]["zip_sha256"], ZIP_SHA)
            self.assertEqual(m["nivel"], "seccion")
            self.assertEqual(m["cuadre"]["distritos"], OFICIAL[aut]["distritos"])

    def test_cuadre_d17_contra_el_total_oficial(self):
        for aut, v in OFICIAL.items():
            c = self.man(aut)["cuadre"]
            self.assertEqual((c["total_oficial"], c["votos_entrada"], c["votos_salida"]), (v["total"], v["mesas"], v["mesas"]))
            self.assertEqual(c["fuera_de_distritos"], {"votos_no_desglosados_por_mesa": v["total"] - v["mesas"]})
            self.assertEqual(c["defecto_frente_total"], round((v["total"] - v["mesas"]) / v["total"], 6))
            self.assertEqual(c["tope_d17"], 0.005)

    def test_ceuta_dentro_de_d17_y_melilla_fuera(self):
        """Hallazgo de T-676: 135 votos (0,398 %) en Ceuta caben en D-17; 211 (0,719 %) en Melilla no."""
        self.assertTrue(self.man("aut18")["cuadre"]["ok"])
        self.assertTrue(self.man("aut18")["cuadre"]["dentro_tope_d17"])
        self.assertFalse(self.man("aut19")["cuadre"]["ok"])
        self.assertFalse(self.man("aut19")["cuadre"]["dentro_tope_d17"])
        self.assertIn("motivo", self.man("aut19")["cuadre"])

    def test_csv_suma_las_mesas(self):
        for aut, v in OFICIAL.items():
            with (SALIDA / aut / "202305" / f"{aut}_partidos.csv").open(encoding="utf-8") as f:
                self.assertEqual(sum(int(r["votos"]) for r in csv.DictReader(f)), v["mesas"], aut)

    def test_se_reconstruye_de_los_recortes(self):
        with tempfile.TemporaryDirectory() as td:
            for aut in OFICIAL:
                m = a.construir(aut, ORIGEN, Path(td), ROOT)
                self.assertEqual(m, self.man(aut))
                self.assertEqual((Path(td) / aut / "202305" / f"{aut}_partidos.csv").read_bytes(),
                                 (SALIDA / aut / "202305" / f"{aut}_partidos.csv").read_bytes())

    def test_zip_distinto_se_rechaza(self):
        with tempfile.TemporaryDirectory() as td:
            z = Path(td) / "otro.zip"
            z.write_bytes(b"no es el fichero")
            with self.assertRaises(ValueError):
                a.extraer(z, Path(td) / "x")


class Calendario(unittest.TestCase):
    def test_filas_y_huellas(self):
        filas = {f["comunidad"]: f for f in cal.construir(ROOT) if f["comunidad"] in ("aut18", "aut19")}
        self.assertEqual(sorted(filas), ["aut18", "aut19"])
        for t, boe in (("aut18", "BOE-A-1995-6358"), ("aut19", "BOE-A-1995-6359")):
            f = filas[t]
            self.assertEqual((f["mes"], f["fecha"], f["vigente"], f["granularidad"]), ("2023-05", "2023-05-28", "si", "por mesa"))
            self.assertTrue(f["url_verificacion"].endswith(boe))
            self.assertTrue(f["fuente_sha256"].endswith(ZIP_SHA))
        self.assertEqual(cal.main(["comprobar"]), 0)


if __name__ == "__main__":
    unittest.main()

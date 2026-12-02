#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba de las Asambleas de Ceuta (aut18) y Melilla (aut19) 2023 (T-676)
VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: el cuadre se comprueba LEYENDO los ficheros oficiales de Interior (07 y 08 de totales de comunidad, 09 de mesas) con un lector propio del test
  (posiciones del documento FICHEROS.doc), no con el código del adaptador ni con literales sueltos. El CERA derivado (total oficial − suma de mesas) lo decidió
  el Planificador (T-676/T-681); el MANIFEST lo declara derivado, no oficial.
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
COMUNIDAD = {"aut18": "18", "aut19": "19"}
OFICIAL = {"aut18": {"mesas_n": 96, "distritos": 25}, "aut19": {"mesas_n": 87, "distritos": 25}}  # nº de mesas y de distritos del mapa vigente
DOC_SHA = "b441f5f5f2f3d61943d17f27db8f190b9788cbd1fcaa3976853fb2d98a2d37a5"  # FICHEROS.doc de Interior


def filas(n: str) -> list[str]:
    return (ORIGEN / f"{n}042305_18_19.DAT").read_bytes().decode("latin-1").splitlines()


def del_fichero(com: str) -> dict:
    """Total oficial (07, fila de comunidad: provincia 99; 08 por candidatura) y suma de mesas (09), con posiciones del documento de formatos."""
    f07 = [l for l in filas("07") if l[9:11] == com and l[11:13] == "99"]
    assert len(f07) == 1
    o = f07[0]
    m = [l for l in filas("09") if l[9:11] == com]
    t08 = sum(int(l[20:28]) for l in filas("08") if l[9:11] == com and l[11:13] == "99")
    return {"of": {"cand": int(o[141:149]), "blancos": int(o[125:133]), "nulos": int(o[133:141]), "censo": int(o[85:93])}, "t08": t08, "mesas_n": len(m),
            "me": {"cand": sum(int(l[79:86]) for l in m), "blancos": sum(int(l[65:72]) for l in m), "nulos": sum(int(l[72:79]) for l in m),
                   "censo": sum(int(l[30:37]) for l in m)}}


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
        self.assertEqual((o["documento_formatos"]["sha256"], sha(ORIGEN / "FICHEROS.doc")), (DOC_SHA, DOC_SHA))
        # cita literal de FICHEROS.doc (texto en cp1252, dos veces: ficheros 09 y 10)
        self.assertEqual(o["documento_formatos"]["dice"], "no constarán datos procedentes del C.E.R.A. ni de mesas de municipios de menos de 250 habitantes")
        self.assertEqual((ORIGEN / "FICHEROS.doc").read_bytes().count(o["documento_formatos"]["dice"].encode("cp1252")), 2)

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

    def test_cera_derivado_sale_de_los_ficheros(self):
        """Total oficial (07/08) − suma de mesas (09) = CERA derivado: votos, blancos, nulos, votantes y censo, leídos aquí del fichero."""
        for aut, com in COMUNIDAD.items():
            d = del_fichero(com)
            self.assertEqual(d["t08"], d["of"]["cand"], aut)  # 08 y 07 dicen lo mismo
            self.assertEqual(d["mesas_n"], OFICIAL[aut]["mesas_n"], aut)
            c = self.man(aut)["cuadre"]
            cera = c["cera_derivado"]
            self.assertEqual((c["total_oficial"], c["votos_entrada"], c["votos_salida"]), (d["of"]["cand"], d["me"]["cand"], d["me"]["cand"]))
            for k_m, k_f in (("votos_candidaturas", "cand"), ("blancos", "blancos"), ("nulos", "nulos"), ("censo", "censo")):
                self.assertEqual(cera[k_m], d["of"][k_f] - d["me"][k_f], f"{aut} {k_m}")
            self.assertEqual(cera["votantes"], cera["votos_candidaturas"] + cera["blancos"] + cera["nulos"])
            self.assertEqual(c["fuera_de_distritos"], {"cera_votos_a_candidaturas_excluidos": cera["votos_candidaturas"]})
            self.assertEqual(c["defecto_frente_total_bruto"], round(cera["votos_candidaturas"] / d["of"]["cand"], 6))
            self.assertIn("derivado", cera["nota"])
            self.assertEqual((c["cera_origen"], cera["origen"]), ("derivado", "derivado"))  # no confundir con aut14, donde el CERA es oficial

    def test_cera_derivado_es_coherente_y_el_cuadre_vale(self):
        """Coherente: nada negativo, censo de escrutinio de más y participación menor que la de las mesas. Entonces D-17 se cumple y `ok` es verdadero."""
        for aut, com in COMUNIDAD.items():
            d = del_fichero(com)
            c = self.man(aut)["cuadre"]
            cera = c["cera_derivado"]
            self.assertTrue(cera["votos_candidaturas"] > 0 and cera["blancos"] >= 0 and cera["nulos"] >= 0 and cera["censo"] > 0, aut)
            votantes_mesas = d["me"]["cand"] + d["me"]["blancos"] + d["me"]["nulos"]
            self.assertLess(cera["votantes"] / cera["censo"], votantes_mesas / d["me"]["censo"], aut)
            self.assertEqual((c["defecto_frente_total"], c["dentro_tope_d17"], c["ok"]), (0.0, True, True), aut)
            self.assertEqual(c["tope_d17"], 0.005)
            self.assertIn("CERA derivado = total oficial − suma de mesas (FICHEROS.doc de Interior, sha256 b441f5f5", c["motivo"])
        # el bruto de Melilla superaba D-17 (211 de 29.359): sin la derivación el cuadre no valdría
        self.assertGreater(self.man("aut19")["cuadre"]["defecto_frente_total_bruto"], 0.005)
        self.assertLessEqual(self.man("aut18")["cuadre"]["defecto_frente_total_bruto"], 0.005)

    def test_solo_la_participacion_rompe_el_cuadre(self):
        """CERA con votos y censo positivos y sin negativos: lo único que cambia es la participación (mayor que la de las mesas) y `ok` pasa a falso."""
        def caso(censo_oficial):
            d = {"oficial_08": {"A": 160}, "oficial_07": {"cand": 160, "blancos": 0, "nulos": 0, "censo": censo_oficial}, "por_partido": {"A": 100},
                 "mesas": {"cand": 100, "blancos": 0, "nulos": 0, "censo": 200}}  # mesas: participación 50 %; CERA: 60 votos
            return a.cuadre(d)
        bien, mal = caso(1000), caso(260)  # censo CERA 800 (7,5 %) frente a 60 (100 %)
        for c in (bien, mal):
            cera = c["cera_derivado"]
            self.assertTrue(cera["votos_candidaturas"] > 0 and cera["blancos"] >= 0 and cera["nulos"] >= 0 and cera["censo"] > 0)
        self.assertTrue(bien["dentro_tope_d17"])
        self.assertGreater(mal["cera_derivado"]["participacion"], mal["cera_derivado"]["participacion_mesas"])
        self.assertFalse(mal["dentro_tope_d17"])  # `cuadre.ok` del MANIFEST = ok de la construcción Y dentro_tope_d17

    def test_derivacion_incoherente_no_cuadra(self):
        """Si la fuente trajera MÁS votos en mesas que en el total (CERA negativo), el cuadre no vale."""
        d = {"oficial_08": {"A": 90}, "oficial_07": {"cand": 90, "blancos": 1, "nulos": 1, "censo": 100}, "por_partido": {"A": 100},
             "mesas": {"cand": 100, "blancos": 1, "nulos": 1, "censo": 100}}
        c = a.cuadre(d)
        self.assertFalse(c["dentro_tope_d17"])
        self.assertEqual(c["defecto_frente_total"], c["defecto_frente_total_bruto"])

    def test_csv_suma_las_mesas(self):
        for aut, v in OFICIAL.items():
            with (SALIDA / aut / "202305" / f"{aut}_partidos.csv").open(encoding="utf-8") as f:
                self.assertEqual(sum(int(r["votos"]) for r in csv.DictReader(f)), del_fichero(COMUNIDAD[aut])["me"]["cand"], aut)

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

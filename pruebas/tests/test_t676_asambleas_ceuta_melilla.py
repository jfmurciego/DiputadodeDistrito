#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: prueba de las Asambleas de Ceuta (aut18) y Melilla (aut19) 2023 (T-676)
VERSIÓN: 1.0.1 · FECHA: 2026-12-10 · ESTADO: candidato
CAMBIOS: 1.0.1 (T-785): `homologacion_sha256` es un campo que estampa `reagregar_votos_aut.preparar` al regenerar el MANIFEST, no lo produce el adaptador: se excluye del cotejo con la reconstrucción desde los recortes y se comprueba solo su formato (64 hex). Cualquier otra diferencia sigue fallando.
ANTERIOR: archivo/legacy/tests/test_t676_asambleas_ceuta_melilla_v1.0.0_20261202.py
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

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import adaptador_infoelectoral_asambleas_2023 as a  # noqa: E402
import calendario_autonomicas as cal  # noqa: E402

ORIGEN = ROOT / "datos/fuentes/infoelectoral_asambleas_2023"
ESTAT = ROOT / "datos/fuentes/estatutos_asambleas"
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

    def man_sin_estampa(self, aut):
        """MANIFEST versionado sin `homologacion_sha256` (lo estampa `preparar`, T-785): de ese campo solo se exige el formato (64 hex), si está."""
        m = self.man(aut)
        estampa = m.pop("homologacion_sha256", None)
        self.assertTrue(estampa is None or re.fullmatch(r"[0-9a-f]{64}", estampa), aut)
        return m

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

    def test_cera_derivado_cumple_la_regla_y_el_cuadre_vale(self):
        """Regla del CERA derivado (más estricta que D-17): no negativo, ≤ 2 % del total, participación menor que la de las mesas y exclusión documentada."""
        for aut, com in COMUNIDAD.items():
            d = del_fichero(com)
            c = self.man(aut)["cuadre"]
            cera = c["cera_derivado"]
            self.assertTrue(cera["votos_candidaturas"] > 0 and cera["blancos"] >= 0 and cera["nulos"] >= 0 and cera["censo"] > 0, aut)
            self.assertLessEqual(cera["votos_candidaturas"] / d["of"]["cand"], 0.02, aut)
            votantes_mesas = d["me"]["cand"] + d["me"]["blancos"] + d["me"]["nulos"]
            self.assertLess(cera["votantes"] / cera["censo"], votantes_mesas / d["me"]["censo"], aut)
            self.assertEqual(cera["condiciones"], {"no_negativo": True, "hasta_2_por_ciento": True, "participacion_menor_que_mesas": True,
                                                    "exclusion_documentada": True}, aut)
            self.assertEqual(cera["tope_cera_derivado"], 0.02)
            self.assertEqual((c["defecto_frente_total"], c["dentro_tope_d17"], c["ok"]), (0.0, True, True), aut)
            self.assertEqual(c["tope_d17"], 0.005)
            self.assertIn("CERA derivado = total oficial − suma de mesas (FICHEROS.doc de Interior, sha256 b441f5f5", c["motivo"])
        # el bruto de Melilla superaba D-17 (211 de 29.359): sin la derivación el cuadre no valdría
        self.assertGreater(self.man("aut19")["cuadre"]["defecto_frente_total_bruto"], 0.005)
        self.assertLessEqual(self.man("aut18")["cuadre"]["defecto_frente_total_bruto"], 0.005)

    @staticmethod
    def caso(cand_oficial=1000, censo_oficial=12000, blancos=0, nulos=0, documentado=True):
        """Mesas: 970 votos, censo 2.000 (48,5 %). Oficial: `cand_oficial` votos y `censo_oficial` de censo (CERA = diferencia)."""
        d = {"oficial_08": {"A": cand_oficial}, "oficial_07": {"cand": cand_oficial, "blancos": blancos, "nulos": nulos, "censo": censo_oficial},
             "por_partido": {"A": 970}, "mesas": {"cand": 970, "blancos": 0, "nulos": 0, "censo": 2000}}
        return a.cuadre(d, documentado)

    def test_regla_caso_que_pasa(self):
        self.assertFalse(self.caso(cand_oficial=990)["dentro_tope_d17"])  # 20/990 = 2,02 %: justo por encima del 2 %
        c = self.caso(cand_oficial=985)  # 15/985 = 1,52 %; censo CERA 10.000: participación 0,15 %
        self.assertTrue(c["dentro_tope_d17"])
        self.assertEqual(c["defecto_frente_total"], 0.0)
        self.assertEqual(set(c["cera_derivado"]["condiciones"].values()), {True})

    def test_regla_cera_del_3_por_ciento_no_pasa(self):
        """CERA de 30 votos sobre 1.000 (3 %): es lo único que falla (no negativo, participación baja y documentado)."""
        c = self.caso(cand_oficial=1000)
        self.assertEqual(c["cera_derivado"]["sobre_total_oficial"], 0.03)
        self.assertEqual(c["cera_derivado"]["condiciones"], {"no_negativo": True, "hasta_2_por_ciento": False,
                                                              "participacion_menor_que_mesas": True, "exclusion_documentada": True})
        self.assertFalse(c["dentro_tope_d17"])
        self.assertEqual(c["defecto_frente_total"], 0.03)  # queda el bruto

    def test_regla_solo_la_participacion_falla(self):
        """CERA positivo, 1,5 % del total, censo positivo, pero con más participación que las mesas (100 % frente a 48,5 %)."""
        c = self.caso(cand_oficial=985, censo_oficial=2015)  # censo CERA 15 = 15 votos
        self.assertEqual(c["cera_derivado"]["condiciones"], {"no_negativo": True, "hasta_2_por_ciento": True,
                                                              "participacion_menor_que_mesas": False, "exclusion_documentada": True})
        self.assertFalse(c["dentro_tope_d17"])

    def test_regla_sin_fichero_de_exclusion_falla(self):
        c = self.caso(cand_oficial=985, documentado=False)
        self.assertEqual(c["cera_derivado"]["condiciones"], {"no_negativo": True, "hasta_2_por_ciento": True,
                                                              "participacion_menor_que_mesas": True, "exclusion_documentada": False})
        self.assertFalse(c["dentro_tope_d17"])
        self.assertFalse(a.cuadre({"oficial_08": {"A": 985}, "oficial_07": {"cand": 985, "blancos": 0, "nulos": 0, "censo": 12000},
                                   "por_partido": {"A": 970}, "mesas": {"cand": 970, "blancos": 0, "nulos": 0, "censo": 2000}})["dentro_tope_d17"])  # por defecto, cerrado

    def test_regla_cera_negativo_falla(self):
        c = self.caso(cand_oficial=960, censo_oficial=12000)  # hay más votos en mesas que en el total
        self.assertFalse(c["cera_derivado"]["condiciones"]["no_negativo"])
        self.assertFalse(c["dentro_tope_d17"])

    def test_exclusion_documentada_con_el_fichero_real_y_sin_el(self):
        self.assertTrue(a.exclusion_documentada(ORIGEN))
        with tempfile.TemporaryDirectory() as td:
            self.assertFalse(a.exclusion_documentada(Path(td)))  # sin FICHEROS.doc
            (Path(td) / "FICHEROS.doc").write_bytes(b"otro documento")
            self.assertFalse(a.exclusion_documentada(Path(td)))  # sha256 distinto

    def test_csv_suma_las_mesas(self):
        for aut, v in OFICIAL.items():
            with (SALIDA / aut / "202305" / f"{aut}_partidos.csv").open(encoding="utf-8") as f:
                self.assertEqual(sum(int(r["votos"]) for r in csv.DictReader(f)), del_fichero(COMUNIDAD[aut])["me"]["cand"], aut)

    def test_se_reconstruye_de_los_recortes(self):
        with tempfile.TemporaryDirectory() as td:
            for aut in OFICIAL:
                m = a.construir(aut, ORIGEN, Path(td), ROOT)
                self.assertEqual(m, self.man_sin_estampa(aut))
                otro = self.man_sin_estampa(aut)  # control negativo: una diferencia real en cualquier otro campo sí falla
                otro["run_m08"] = "0"
                self.assertNotEqual(m, otro)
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

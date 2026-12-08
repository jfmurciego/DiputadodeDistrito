#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-747h: lectores oficiales de aut04, aut06, aut10, aut15 y aut16 con control contra los totales de la propia fuente.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-08 · ESTADO: candidato
CAMBIOS: 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: valores esperados LITERALES leídos de los ficheros oficiales (sha256 en FUENTES), no recalculados con el lector.
  Euskadi, Navarra y Cantabria van versionados (pequeños); Baleares y Valencia se leen de DDD_FUENTES_OFICIALES (carpeta con
  baleares_canonico.csv y resultados-elecciones-autonomicas-1-2023.csv; release fuente-*) y se omiten si no está.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "motor" / "herramientas"))
import adaptador_oficial_autonomicas as A  # noqa: E402

FU = ROOT / "datos/fuentes/oficiales_autonomicas"
EXT = Path(os.environ["DDD_FUENTES_OFICIALES"]) if os.environ.get("DDD_FUENTES_OFICIALES") else None
INE = A._municipios_ine()


def _por_partido(sec):
    t = {}
    for d in sec.values():
        for p, v in d.items():
            t[p] = t.get(p, 0) + v
    return t


class Vasco(unittest.TestCase):
    def test_totales_y_escanos_por_provincia(self):
        r = A.leer_vasco(FU / "euskadi_P24_c.zip", INE)
        por_prov = {}
        for c, d in r["secciones"].items():
            for p, v in d.items():
                por_prov.setdefault(A.provincia_vasca(c), {}).setdefault(p, 0)
                por_prov[A.provincia_vasca(c)][p] += v
        # literales de CirPV24_c.csv (votos, escaños): Álava EAJ-PNV 40939/7; Vizcaya EH BILDU 160782/8; Guipúzcoa EH BILDU 136301/11
        self.assertEqual(por_prov["ARABA/ÁLAVA"]["EAJ-PNV"], 40939)
        self.assertEqual(por_prov["BIZKAIA"]["EH BILDU"], 160782)
        self.assertEqual(por_prov["GIPUZKOA"]["EH BILDU"], 136301)
        self.assertEqual(r["control"]["ARABA/ÁLAVA"]["EAJ-PNV"]["escanos"], 7)
        self.assertEqual(r["control"]["BIZKAIA"]["EH BILDU"]["escanos"], 8)
        self.assertEqual(r["control"]["GIPUZKOA"]["EH BILDU"]["escanos"], 11)
        for prov, parts in por_prov.items():
            self.assertEqual({p: v for p, v in parts.items()}, {p: x["votos"] for p, x in r["control"][prov].items() if p in parts})
            self.assertEqual(sum(x["escanos"] for x in r["control"][prov].values()), 25)

    def test_control_negativo_sha(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "x.zip"
            f.write_bytes((FU / "euskadi_P24_c.zip").read_bytes() + b"0")
            with self.assertRaises(ValueError):
                A.construir("vasco", f, Path(t) / "o")

    def test_formato_p77(self):
        with tempfile.TemporaryDirectory() as t:
            man, _ = A.construir("vasco", FU / "euskadi_P24_c.zip", Path(t))
            filas = (Path(t) / "secciones.csv").read_text(encoding="utf-8").splitlines()
            self.assertEqual(filas[0], "section_id,party,votes")
            self.assertTrue(all(len(f.split(",")[0]) == 10 for f in filas[1:]))
            self.assertEqual(man["territory_id"], "aut16")


class Cantabria(unittest.TestCase):
    def test_totales_con_voto_exterior_y_municipio(self):
        r = A.leer_cantabria(FU / "cantabria_mesas.csv", FU / "cantabria_municipios.csv", INE)
        tot = _por_partido(r["secciones"])
        # literal de la fila «Total» de la hoja Municipios: PP 116198, PSC-PSOE 66917; Alfoz de Lloredo (39001) PP 426
        self.assertEqual(tot["PP"] + r["excluidos_por_partido"]["PP"], 116198)
        self.assertEqual(tot["PSC-PSOE"] + r["excluidos_por_partido"]["PSC-PSOE"], 66917)
        self.assertEqual(sum(d["PP"] for s, d in r["secciones"].items() if s.startswith("39001")), 426)
        self.assertEqual(r["control"]["CANTABRIA"]["PP"]["votos"], 116198)
        self.assertEqual(r["excluidos_votos"], 2481)


class Navarra(unittest.TestCase):
    def test_secciones_y_mesas_cuadran(self):
        r = A.leer_navarra(FU / "navarra_escrutinio_parlamento_mesas_2023.csv", INE)
        self.assertEqual(len(r["secciones"]), 578)
        self.assertEqual(sum(sum(d.values()) for d in r["secciones"].values()), 321677)
        self.assertEqual(r["excluidos_votos"], 2324)


@unittest.skipUnless(EXT and (EXT / "baleares_canonico.csv").exists(), "falta DDD_FUENTES_OFICIALES/baleares_canonico.csv")
class Baleares(unittest.TestCase):
    def test_votos_y_escanos_publicados(self):
        r = A.leer_baleares(EXT / "baleares_canonico.csv", INE)
        tot = _por_partido(r["secciones"])
        reg = r["control"]["ES53"]
        # literales del dataset: PP 161267 votos y 25 escaños; PSIB-PSOE 119540 y 18; 59 en total (Mallorca 33, Menorca 13, Ibiza 12, Formentera 1)
        self.assertEqual((reg["PARTIDO_POPULAR_PP"]["votos"], reg["PARTIDO_POPULAR_PP"]["escanos"]), (161267, 25))
        self.assertEqual(reg["PARTIT_SOCIALISTA_ILLES_BALEARS_PSIB_PSOE"]["escanos"], 18)
        self.assertEqual(sum(x["escanos"] for x in reg.values()), 59)
        self.assertEqual(sum(x["escanos"] for t, d in r["control"].items() if t in ("ES531_071", "ES531_072", "ES532", "ES533") for x in d.values()), 59)
        self.assertLess(tot["PARTIDO_POPULAR_PP"], 161267)  # el resto es voto de residentes ausentes (RA)
        self.assertEqual(r["excluidos_votos"], 1514)


@unittest.skipUnless(EXT and (EXT / "resultados-elecciones-autonomicas-1-2023.csv").exists(), "falta DDD_FUENTES_OFICIALES/resultados-elecciones-autonomicas-1-2023.csv")
class Valencia(unittest.TestCase):
    def test_secciones_y_avisos(self):
        with tempfile.TemporaryDirectory() as t:
            man, _ = A.construir("valencia", EXT / "resultados-elecciones-autonomicas-1-2023.csv", Path(t))
        self.assertEqual(man["secciones"], 3507)
        self.assertEqual(len(man["avisos"]["mesas_que_no_cuadran_en_la_fuente"]), 7)
        self.assertEqual(man["votos_a_candidaturas"] + man["votos_exterior_excluidos"], 2435951)


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-747h: lectores oficiales de aut04, aut06, aut10, aut15 y aut16 con control contra los totales de la propia fuente.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.0 · FECHA: 2026-12-08 · ESTADO: candidato
CAMBIOS: 1.1.0: los ficheros oficiales ya no van en el árbol (releases fuente-*); la CI ejerce el lector con muestras sintéticas del mismo formato y controles negativos; los datos reales se leen de DDD_FUENTES_OFICIALES.
  1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: valores esperados LITERALES leídos de los ficheros oficiales (sha256 en FUENTES), no recalculados con el lector.
  Con DDD_FUENTES_OFICIALES (carpeta con los ficheros del release: euskadi_P24_c.zip, navarra_escrutinio_parlamento_mesas_2023.csv,
  cantabria_mesas.csv, cantabria_municipios.csv, baleares_canonico.csv, resultados-elecciones-autonomicas-1-2023.csv) se ejercen los cinco
  contra los datos reales; sin ella, esas clases se omiten (no corren en CI).
"""
import io
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "motor" / "herramientas"))
import adaptador_oficial_autonomicas as A  # noqa: E402

EXT = Path(os.environ["DDD_FUENTES_OFICIALES"]) if os.environ.get("DDD_FUENTES_OFICIALES") else None
INE = A._municipios_ine()


def _por_partido(sec):
    t = {}
    for d in sec.values():
        for p, v in d.items():
            t[p] = t.get(p, 0) + v
    return t


def _escribir(d: Path, nombre: str, texto: str, enc="utf-8") -> Path:
    f = d / nombre
    f.write_bytes(texto.encode(enc))
    return f


class Sinteticas(unittest.TestCase):
    """Muestras mínimas del formato de cada fuente (no son datos oficiales): ejercen el lector y sus controles en CI."""

    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = Path(self._t.name)

    def tearDown(self):
        self._t.cleanup()

    def _vasco(self, votos_cir=36):
        mes = ("LISTADO;;;;;;;;;;;;;A;A;A;B;B;B\nTH;M;C;D;S;Mesa;Censo;V;N;Va;Bl;VC;Ab;v;p;p;v;p;p\n"
               "Álava;AGURAIN;\t051;\t01;\t001;\tA;500;300;1;299;2;297;200;30;1;1;10;1;1\n"
               "Álava;AGURAIN;\t051;\t01;\t001;\tB;500;300;1;299;2;297;200;5;1;1;4;1;1\n"
               "Álava;AGURAIN;\t051;\t01;\t002;\tA;500;300;1;299;2;297;200;1;1;1;1;1;1\n")
        cir = ("LISTADO;;;;;;;;A;A;A;A;B;B;B;B\nTH;C;V;N;Va;Bl;VC;Ab;v;p;p;E;v;p;p;E\n"
               f"ARABA/ÁLAVA;1;1;1;1;1;1;1;{votos_cir};1;1;1;15;1;1;0\n")
        z = self.d / "v.zip"
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("P24_c/MesPV24_c.csv", mes.encode("latin-1"))
            zf.writestr("P24_c/CirPV24_c.csv", cir.encode("latin-1"))
        return z

    def test_vasco_cuadra_y_formato_p77(self):
        man, _ = A.construir("vasco", self._vasco(), self.d / "o", verificar_sha=False)
        self.assertEqual(man["secciones"], 2)
        self.assertEqual(man["votos_por_partido"], {"A": 36, "B": 15})
        filas = (self.d / "o/secciones.csv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(filas[0], "section_id,party,votes")
        self.assertIn("01051" + "01001,A,35", filas)

    def test_vasco_control_negativo_total_y_sha(self):
        with self.assertRaises(ValueError):
            A.construir("vasco", self._vasco(votos_cir=37), self.d / "o", verificar_sha=False)
        with self.assertRaises(ValueError):  # sha256 de la fuente oficial exigido por defecto
            A.construir("vasco", self._vasco(), self.d / "o")

    def test_navarra(self):
        cab = "Codcir,Codmun,Municipio,Mesa,Censo,Certif_Alta,Certif_Correc,Censo_Total,Votos_Electores,Votos_Interventores,Votos_Totales,Votos_Nulos,Votos_Blancos,PPN,UPN\n"
        ok = cab + "31,1,Abáigar,1-001-U,72,0,0,72,54,0,54,2,1,20,31\n31,990,CERA,1-001-U,5,0,0,5,4,0,4,0,0,1,3\n"
        f = _escribir(self.d, "n.csv", ok)
        man, _ = A.construir("navarra", f, self.d / "o", verificar_sha=False)
        self.assertEqual((man["secciones"], man["votos_exterior_excluidos"], man["votos_por_partido"]), (1, 4, {"PPN": 20, "UPN": 31}))
        mal = _escribir(self.d, "m.csv", cab + "31,1,Abáigar,1-001-U,72,0,0,72,54,0,54,2,1,20,32\n")
        with self.assertRaises(ValueError):
            A.construir("navarra", mal, self.d / "o", verificar_sha=False)

    def test_valencia(self):
        cab = "Any,CProv,Desc_Prov,CMun,Codimuni,Desc_municipi,CCom,Desc_Comarca,CodiMesa,Districte,Secció,Mesa,CENS,VOTANTS,V_NULS,V_BLANC,V_CAND,CODI_CANDIDATURA,SIGLES_CANDIDATURA,DESC_CANDIDATURA\n"
        def mesa(v1, v2):
            return (f"2023,3,A,1,3001,X,30,C,01-001-U,1,1,U,304,263,5,7,{v1},1,PP,P\n2023,3,A,1,3001,X,30,C,01-001-U,1,1,U,304,263,5,7,{v2},2,PSOE,P\n")
        f = _escribir(self.d, "v.csv", cab + mesa(100, 151), "latin-1")
        man, _ = A.construir("valencia", f, self.d / "o", verificar_sha=False)
        self.assertEqual((man["secciones"], man["votos_por_partido"]), (1, {"PP": 100, "PSOE": 151}))
        self.assertEqual(man["avisos"]["mesas_que_no_cuadran_en_la_fuente"], {})
        # una mesa descuadrada entre 1 sola supera el 0,5 %: falla
        mala = _escribir(self.d, "w.csv", cab + mesa(100, 160), "latin-1")
        with self.assertRaises(ValueError):
            A.construir("valencia", mala, self.d / "o", verificar_sha=False)

    def _cantabria(self, total_pp=11):
        cab = ["Codcir", "Codmun", "Municipio", "Mesa", "Censo", "CA", "CC", "CT", "VE", "VI", "VT", "VN", "VB", "PP", "PSC"]
        mesas = ",".join(cab) + "\n39.0,1.0,Alfoz,1-001-A,451.0,0.0,0.0,451.0,0.0,0.0,0.0,0.0,0.0,10.0,5.0\n39.0,990.0,Residentes,1-001-A,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,1.0,0.0\nTotal,,,,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0,11.0,5.0\n"
        mun = ",".join(["Codcir", "Codmun", "Municipio", ""] + cab[4:6] + ["Censo Total", "VT", "VN", "VB", "Abst", "VV", "VC", "PP", "PSC"]) + "\n"
        mun = mun.replace("CA,CC,Censo Total", "CA,Censo Total", 1)
        mun = ",".join(["Codcir", "Codmun", "Municipio", "", "Censo", "CA", "CT", "VT", "VN", "VB", "Ab", "VV", "VC", "PP", "PSC"]) + "\n"
        mun += "39.0,1.0,Alfoz,,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,10.0,5.0\n"
        mun += f"Total,,,,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,{total_pp}.0,5.0\n"
        return _escribir(self.d, "mesas.csv", mesas), _escribir(self.d, "mun.csv", mun)

    def test_cantabria(self):
        m, u = self._cantabria()
        man, res = A.construir("cantabria", m, self.d / "o", u, verificar_sha=False)
        self.assertEqual((man["secciones"], man["votos_exterior_excluidos"], man["votos_por_partido"]), (1, 1, {"PP": 10, "PSC": 5}))
        m, u = self._cantabria(total_pp=12)
        with self.assertRaises(ValueError):  # el total publicado no cuadra
            A.construir("cantabria", m, self.d / "o", u, verificar_sha=False)
        with self.assertRaises(ValueError):  # las huellas de los volcados son obligatorias
            A.construir("cantabria", m, self.d / "o", u)

    def _baleares(self, pp_region=130):
        f = [("20230528_07001_D01_S001", "VOTOS_VALIDOS_CANDIDATURA", "PP", "100"), ("20230528_07001_D01_S001_MA", "VOTOS_VALIDOS_CANDIDATURA", "PP", "100"),
             ("ES532_RA", "VOTOS_VALIDOS_CANDIDATURA", "PP", "30"), ("ES53", "VOTOS_VALIDOS_CANDIDATURA", "PP", str(pp_region)),
             ("ES53", "DIPUTADOS_DIPUTADAS_AUTONOMICOS", "PP", "25"), ("ES53", "VOTOS_VALIDOS_CANDIDATURA", "_T", "999")]
        txt = "".join(",".join(r) + "\n" for r in f)
        return _escribir(self.d, "b.csv", txt)

    def test_baleares(self):
        man, _ = A.construir("baleares", self._baleares(), self.d / "o", verificar_sha=False)
        self.assertEqual((man["secciones"], man["votos_exterior_excluidos"], man["escanos_publicados"]), (1, 30, {"region": 25}))
        with self.assertRaises(ValueError):
            A.construir("baleares", self._baleares(pp_region=131), self.d / "o", verificar_sha=False)
        with self.assertRaises(ValueError):  # huella del CSV canónico exigida
            A.construir("baleares", self._baleares(), self.d / "o")


def _real(nombre):
    return unittest.skipUnless(EXT and (EXT / nombre).exists(), f"falta DDD_FUENTES_OFICIALES/{nombre}")


@_real("euskadi_P24_c.zip")
class VascoReal(unittest.TestCase):
    def test_totales_y_escanos_por_provincia(self):
        r = A.leer_vasco(EXT / "euskadi_P24_c.zip", INE)
        por = {}
        for c, d in r["secciones"].items():
            for p, v in d.items():
                por.setdefault(A.provincia_vasca(c), {}).setdefault(p, 0)
                por[A.provincia_vasca(c)][p] += v
        # literales de CirPV24_c.csv (votos, escaños): Álava EAJ-PNV 40939/7; Vizcaya EH BILDU 160782/8; Guipúzcoa EH BILDU 136301/11
        self.assertEqual(por["ARABA/ÁLAVA"]["EAJ-PNV"], 40939)
        self.assertEqual(por["BIZKAIA"]["EH BILDU"], 160782)
        self.assertEqual(por["GIPUZKOA"]["EH BILDU"], 136301)
        self.assertEqual([r["control"][k][p]["escanos"] for k, p in (("ARABA/ÁLAVA", "EAJ-PNV"), ("BIZKAIA", "EH BILDU"), ("GIPUZKOA", "EH BILDU"))], [7, 8, 11])
        with tempfile.TemporaryDirectory() as t:
            man, _ = A.construir("vasco", EXT / "euskadi_P24_c.zip", Path(t))
        self.assertEqual(man["secciones"], 1713)


@_real("cantabria_mesas.csv")
class CantabriaReal(unittest.TestCase):
    def test_totales_con_voto_exterior_y_municipio(self):
        r = A.leer_cantabria(EXT / "cantabria_mesas.csv", EXT / "cantabria_municipios.csv", INE)
        tot = _por_partido(r["secciones"])
        # literal de la fila «Total» de la hoja Municipios: PP 116198, PSC-PSOE 66917; Alfoz de Lloredo (39001) PP 426
        self.assertEqual(tot["PP"] + r["excluidos_por_partido"]["PP"], 116198)
        self.assertEqual(tot["PSC-PSOE"] + r["excluidos_por_partido"]["PSC-PSOE"], 66917)
        self.assertEqual(sum(d["PP"] for s, d in r["secciones"].items() if s.startswith("39001")), 426)
        self.assertEqual(r["excluidos_votos"], 2481)
        with tempfile.TemporaryDirectory() as t:
            man, _ = A.construir("cantabria", EXT / "cantabria_mesas.csv", Path(t), EXT / "cantabria_municipios.csv")
        self.assertEqual(man["secciones"], 460)


@_real("navarra_escrutinio_parlamento_mesas_2023.csv")
class NavarraReal(unittest.TestCase):
    def test_secciones_y_mesas_cuadran(self):
        r = A.leer_navarra(EXT / "navarra_escrutinio_parlamento_mesas_2023.csv", INE)
        self.assertEqual(len(r["secciones"]), 578)
        self.assertEqual(sum(sum(d.values()) for d in r["secciones"].values()), 321677)
        self.assertEqual(r["excluidos_votos"], 2324)


@_real("baleares_canonico.csv")
class BalearesReal(unittest.TestCase):
    def test_votos_y_escanos_publicados(self):
        r = A.leer_baleares(EXT / "baleares_canonico.csv", INE)
        reg = r["control"]["ES53"]
        # literales del dataset: PP 161267 votos y 25 escaños; PSIB-PSOE 18; 59 en total (Mallorca 33, Menorca 13, Ibiza 12, Formentera 1)
        self.assertEqual((reg["PARTIDO_POPULAR_PP"]["votos"], reg["PARTIDO_POPULAR_PP"]["escanos"]), (161267, 25))
        self.assertEqual(reg["PARTIT_SOCIALISTA_ILLES_BALEARS_PSIB_PSOE"]["escanos"], 18)
        self.assertEqual(sum(x["escanos"] for x in reg.values()), 59)
        self.assertEqual(sum(x["escanos"] for t, d in r["control"].items() if t in ("ES531_071", "ES531_072", "ES532", "ES533") for x in d.values()), 59)
        self.assertEqual(r["excluidos_votos"], 1514)
        with tempfile.TemporaryDirectory() as t:
            man, _ = A.construir("baleares", EXT / "baleares_canonico.csv", Path(t))
        self.assertEqual(man["secciones"], 670)


@_real("resultados-elecciones-autonomicas-1-2023.csv")
class ValenciaReal(unittest.TestCase):
    def test_secciones_y_avisos(self):
        with tempfile.TemporaryDirectory() as t:
            man, _ = A.construir("valencia", EXT / "resultados-elecciones-autonomicas-1-2023.csv", Path(t))
        self.assertEqual(man["secciones"], 3507)
        self.assertEqual(len(man["avisos"]["mesas_que_no_cuadran_en_la_fuente"]), 7)
        self.assertEqual(man["votos_a_candidaturas"] + man["votos_exterior_excluidos"], 2435951)


if __name__ == "__main__":
    unittest.main()

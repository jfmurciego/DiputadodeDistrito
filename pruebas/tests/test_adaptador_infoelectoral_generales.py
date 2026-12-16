"""Versión 1.0.0; 2026-12-16; candidato. Adaptador nacional de generales Infoelectoral (todas las provincias, cualquier convocatoria).
Origen: nuevo, sin predecesor. Los registros siguen el ancho fijo real de 02202307_MESA.zip.
La prueba contra el espejo real (release `fuente-infoelectoral-02202307`) corre si se da DDD_ZIP_INFOELECTORAL_2023; si no, se salta.
"""
from __future__ import annotations

import csv
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(ROOT / "motor"))

from herramientas.adaptador_infoelectoral_generales import convertir, nombres_ficheros, prefijo  # noqa: E402

PRE = prefijo(2008, "03")  # 02200803


def r09(prov, mun, dis, sec, mesa, censo, blancos, nulos, cand, ccaa="01"):
    cabeza = f"{PRE}1{ccaa}{prov}{mun}{dis}{sec:<4}{mesa}"
    cuerpo = f"{censo:07d}{censo:07d}{0:07d}{0:07d}{0:07d}{0:07d}{blancos:07d}{nulos:07d}{cand:07d}"
    return (cabeza + cuerpo).ljust(100, "0") + "S"


def r10(prov, mun, dis, sec, mesa, partido, votos, ccaa="01"):
    return f"{PRE}1{ccaa}{prov}{mun}{dis}{sec:<4}{mesa}{partido}{votos:07d}"


def r03(partido, siglas):
    return f"{PRE}{partido}{siglas:<50}{siglas:<150}"


class AdaptadorGeneralesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def _zip(self, r9, r10_, r3=None):
        n = nombres_ficheros(2008, "03")
        p = self.dir / "z.zip"
        with zipfile.ZipFile(p, "w") as zf:
            zf.writestr(n["mesas"], "\r\n".join(r9).encode("iso-8859-1"))
            zf.writestr(n["votos"], "\r\n".join(r10_).encode("iso-8859-1"))
            zf.writestr(n["candidaturas"], "\r\n".join(r3 or [r03("000001", "PSOE"), r03("000002", "PP")]).encode("iso-8859-1"))
        return p

    def _base(self):
        r9 = [r09("22", "001", "01", "001", "A", 200, 3, 2, 100), r09("22", "001", "01", "001", "B", 150, 1, 1, 80),
              r09("44", "002", "01", "002", "U", 90, 0, 1, 50, ccaa="02"), r09("22", "999", "99", "001", "U", 10, 0, 0, 5)]
        r10_ = [r10("22", "001", "01", "001", "A", "000001", 60), r10("22", "001", "01", "001", "A", "000002", 40),
                r10("22", "001", "01", "001", "B", "000001", 80), r10("44", "002", "01", "002", "U", "000002", 50),
                r10("22", "999", "99", "001", "U", "000001", 5)]
        return r9, r10_

    def test_convierte_por_provincia_y_aparta_cera(self):
        m = convertir(self._zip(*self._base()), 2008, "03", self.dir / "o")
        self.assertEqual(sorted(m["provincias"]), ["22", "44"])
        p = m["provincias"]["22"]
        self.assertEqual((p["mesas"], p["secciones"], p["votos_candidaturas"], p["blancos"], p["nulos"], p["votantes"]),
                         (2, 1, 180, 4, 3, 187))
        self.assertEqual(p["cera_excluido"]["registros"], 1)
        self.assertEqual(p["cera_excluido"]["votos_candidaturas"], 5)
        filas = list(csv.DictReader((self.dir / "o" / "generales_2008-03_22.csv").open(encoding="utf-8")))
        self.assertEqual(sum(int(f["votos"]) for f in filas), 180)
        self.assertEqual({f["partido"] for f in filas}, {"PSOE", "PP"})

    def test_filtro_de_provincia(self):
        m = convertir(self._zip(*self._base()), 2008, "03", self.dir / "o", provincias={"44"})
        self.assertEqual(list(m["provincias"]), ["44"])

    def test_sha256_distinto_falla(self):
        with self.assertRaises(ValueError):
            convertir(self._zip(*self._base()), 2008, "03", self.dir / "o", sha256_esperado="0" * 64)

    def test_votos_que_no_suman_fallan(self):
        r9, r10_ = self._base()
        r9[0] = r09("22", "001", "01", "001", "A", 200, 3, 2, 101)
        with self.assertRaises(ValueError):
            convertir(self._zip(r9, r10_), 2008, "03", self.dir / "o")

    def test_mesa_duplicada_y_candidatura_sin_siglas(self):
        r9, r10_ = self._base()
        with self.assertRaises(ValueError):
            convertir(self._zip(r9 + [r9[0]], r10_), 2008, "03", self.dir / "o")
        with self.assertRaises(ValueError):
            convertir(self._zip(r9, r10_, [r03("000001", "PSOE")]), 2008, "03", self.dir / "o")

    @unittest.skipUnless(os.environ.get("DDD_ZIP_INFOELECTORAL_2023"), "sin el espejo de 2023")
    def test_espejo_2023_cuadra_con_el_contrato_de_huesca(self):
        m = convertir(Path(os.environ["DDD_ZIP_INFOELECTORAL_2023"]), 2023, "07", self.dir / "o")
        self.assertEqual(len(m["provincias"]), 52)
        p = m["provincias"]["22"]  # contratos_infoelectoral.yaml: congreso_huesca_2023-07-23
        self.assertEqual((p["secciones"], p["mesas"], p["partidos"], p["votos_candidaturas"], p["blancos"], p["nulos"], p["votantes"]),
                         (286, 403, 13, 117735, 1213, 1242, 120190))
        self.assertEqual(p["cera_excluido"]["registros"], 1)


if __name__ == "__main__":
    unittest.main()

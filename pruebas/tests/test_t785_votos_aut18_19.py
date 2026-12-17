#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-785: `reagregar_votos_aut.preparar` regenera aut18 y aut19 (Asambleas de Ceuta y Melilla) por la vía de ÁRBOL, sin red ni R2.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.2 · FECHA: 2026-12-12 · ESTADO: candidato · ANTERIOR: archivo/legacy/tests/test_t785_votos_aut18_19_v1.0.1_20261212.py
CAMBIOS: 1.0.2 (T-785): la comunidad «sin vía» del ejemplo pasa de aut09 (ya tiene la suya) a aut11.
CAMBIOS: 1.0.1 (T-785 2/2): la raíz de prueba lleva la tabla de homologación vigente y se comprueba que `preparar` estampa su sha256.

Usa los recortes oficiales de Interior ya versionados (datos/fuentes/infoelectoral_asambleas_2023, sha256 de cada recorte en ORIGEN.json) en una raíz
temporal. Los valores esperados son los literales del registro de T-746e (votos de entrada y total oficial de la Asamblea); no se recalculan.
Controles negativos: recorte alterado (sha256 distinto), recorte alterado con su sha corregido (los ficheros ya no cuadran) y run sin composición;
en todos falla cerrado y el destino instalado queda intacto.
"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import reagregar_votos_aut as rv  # noqa: E402

ORIGEN = "datos/fuentes/infoelectoral_asambleas_2023"
RUN = "47598808416"  # foto: 2026-12-10 run M08 vigente de aut18 y aut19 (T-746e); su composición está en motor/datos/composicion/runs/
ESPERADO = {"aut18": (33753, 33888), "aut19": (29148, 29359)}  # foto: 2026-12-10 votos de entrada y total oficial de la Asamblea (registro de T-746e)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raiz = Path(self.tmp.name) / "raiz"
        self.raiz.mkdir()
        os.symlink(ROOT / "motor", self.raiz / "motor")
        shutil.copytree(ROOT / ORIGEN, self.raiz / ORIGEN)
        shutil.copytree(ROOT / "datos/homologacion_siglas", self.raiz / "datos/homologacion_siglas")
        for aut in ESPERADO:
            shutil.copytree(ROOT / rv.SALIDA / aut, self.raiz / rv.SALIDA / aut)
        self.trabajo = Path(self.tmp.name) / "trabajo"

    def lineas(self, nombre):
        return (self.raiz / ORIGEN / nombre).read_bytes().decode("latin-1").splitlines()


class ViaArbol(Base):
    def test_regenera_aut18_y_aut19_sin_red_con_los_literales_del_registro(self):
        for aut, (entrada, oficial) in ESPERADO.items():
            with self.subTest(aut=aut):
                r = rv.preparar(aut, RUN, self.trabajo, self.raiz, bajar=lambda *a: self.fail("la vía de árbol no baja nada de R2"),
                                correr=lambda *a: self.fail("la vía de árbol no ejecuta la reagregación"))
                self.assertEqual((r["aut"], r["run"], r["eleccion"], r["procedencia"]), (aut, RUN, "202305", "oficial"))
                m = json.loads((r["origen"] / "202305/MANIFEST.json").read_text(encoding="utf-8"))
                self.assertEqual(m["run_m08"], RUN)
                self.assertTrue(m["cuadre"]["ok"])
                self.assertEqual(m["homologacion_sha256"], hashlib.sha256((ROOT / rv.HOMOLOGACION).read_bytes()).hexdigest())
                self.assertEqual((m["cuadre"]["votos_entrada"], m["cuadre"]["votos_salida"], m["cuadre"]["total_oficial"]), (entrada, entrada, oficial))
                self.assertEqual((r["origen"] / f"202305/{aut}_partidos.csv").read_bytes(),
                                 (ROOT / rv.SALIDA / aut / f"202305/{aut}_partidos.csv").read_bytes())

    def test_regenerar_instala_y_deja_los_mismos_ficheros(self):
        rv.regenerar("aut18", RUN, self.trabajo, self.raiz)
        self.assertEqual(sorted(p.name for p in (self.raiz / rv.SALIDA / "aut18/202305").iterdir()), ["MANIFEST.json", "aut18_partidos.csv"])

    def test_run_sin_composicion_falla_cerrado_y_no_toca_el_destino(self):
        antes = (self.raiz / rv.SALIDA / "aut18/202305/MANIFEST.json").read_bytes()
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut18", "1", self.trabajo, self.raiz)
        self.assertIn("COMPOSICION_AUSENTE", str(e.exception))
        self.assertEqual((self.raiz / rv.SALIDA / "aut18/202305/MANIFEST.json").read_bytes(), antes)

    def test_recorte_alterado_falla_cerrado_por_sha256(self):
        f = self.raiz / ORIGEN / "10042305_18_19.DAT"
        f.write_bytes(f.read_bytes() + b"\n")
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut19", RUN, self.trabajo, self.raiz)
        self.assertIn("FUENTE_ARBOL", str(e.exception))
        self.assertIn("sha256", str(e.exception))

    def test_recorte_alterado_con_su_sha_corregido_no_cuadra_y_no_se_instala(self):
        f = self.raiz / ORIGEN / "10042305_18_19.DAT"
        filas = self.lineas("10042305_18_19.DAT")
        i = next(k for k, l in enumerate(filas) if l[9:11] == "18")
        filas[i] = filas[i][:29] + "9999999" + filas[i][36:]  # los votos de una mesa suben: la suma de mesas ya no es la de los ficheros 09/08
        f.write_bytes(("\n".join(filas) + "\n").encode("latin-1"))
        o = self.raiz / ORIGEN / "ORIGEN.json"
        info = json.loads(o.read_text(encoding="utf-8"))
        info["recortes"]["10042305_18_19.DAT"]["sha256"] = hashlib.sha256(f.read_bytes()).hexdigest()
        o.write_text(json.dumps(info), encoding="utf-8")
        antes = (self.raiz / rv.SALIDA / "aut18/202305/aut18_partidos.csv").read_bytes()
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut18", RUN, self.trabajo, self.raiz)
        self.assertRegex(str(e.exception), "FUENTE_ARBOL|CUADRE_NO_OK")
        self.assertEqual((self.raiz / rv.SALIDA / "aut18/202305/aut18_partidos.csv").read_bytes(), antes)

    def test_aut11_sigue_sin_via(self):
        d = self.raiz / rv.SALIDA / "aut11/202405"
        d.mkdir(parents=True)
        (d / "MANIFEST.json").write_text(json.dumps({"procedencia": "oficial"}), encoding="utf-8")
        with self.assertRaises(rv.VotosError) as e:
            rv.preparar("aut11", "2", self.trabajo, self.raiz)
        self.assertIn("VIA_NO_SOPORTADA", str(e.exception))


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-785 2/2: una comunidad oficial sin vía en el P77 solo es AL_DIA si se cumplen las TRES condiciones del Planificador.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.1 · FECHA: 2026-12-12 · ESTADO: candidato · ANTERIOR: archivo/legacy/tests/test_t785_al_dia_v1.0.0_20261212.py
CAMBIOS: 1.0.1 (T-785): la comunidad de ejemplo pasa de aut09 (que ya tiene vía, la de la Generalitat) a aut11 (sin vía); sin otro cambio.

(1) run_m08 del MANIFEST == run pedido; (2) procedencia oficial con el sha256 de su fuente registrado; (3) homologacion_sha256 del MANIFEST == sha256 de la tabla
de homologación vigente. Falta o difiere cualquiera → VIA_NO_SOPORTADA con el motivo y sin tocar nada. Todo con una raíz sintética: sin red, sin R2.
Las tres condiciones se prueban POR SEPARADO (cada una es necesaria) y el caso verde no baja, no ejecuta ni instala nada.
"""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import reagregar_votos_aut as rv  # noqa: E402

TABLA = "comunidad,eleccion,sigla_fuente,partido_homologado\naut11,202405,PSC,PSC\n"
RUN = "43748279920"
SHA_FUENTE = "ab" * 32


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raiz = Path(self.tmp.name) / "raiz"
        (self.raiz / "datos/homologacion_siglas").mkdir(parents=True)
        self.tabla = self.raiz / rv.HOMOLOGACION
        self.tabla.write_text(TABLA, encoding="utf-8")
        self.sha_tabla = hashlib.sha256(TABLA.encode("utf-8")).hexdigest()
        self.trabajo = Path(self.tmp.name) / "trabajo"
        self.dest = self.raiz / rv.SALIDA / "aut11" / "202405"
        self.dest.mkdir(parents=True)
        self.llamadas = []

    def manifest(self, **cambios):
        m = {"run_m08": RUN, "procedencia": "oficial", "cuadre": {"ok": True}, "fuentes": {"composicion": "cd" * 32, "epc_2024.csv": {"sha256": SHA_FUENTE}},
             "homologacion_sha256": self.sha_tabla}
        m.update(cambios)
        for k in [k for k, v in m.items() if v is None]:
            del m[k]
        (self.dest / "MANIFEST.json").write_text(json.dumps(m, sort_keys=True), encoding="utf-8")
        self.antes = (self.dest / "MANIFEST.json").read_bytes()

    def bajar(self, *a):
        self.llamadas.append(("bajar", a))
        return 0

    def correr(self, *a):
        self.llamadas.append(("correr", a))
        return 0

    def rechaza(self, run=RUN):
        with self.assertRaises(rv.VotosError) as e:
            rv.regenerar("aut11", run, self.trabajo, self.raiz, self.bajar, self.correr)
        self.assertEqual(self.llamadas, [])
        self.assertEqual((self.dest / "MANIFEST.json").read_bytes(), self.antes)  # el destino queda intacto
        return str(e.exception)


class AlDia(Base):
    def test_las_tres_condiciones_dan_al_dia_sin_bajar_ni_ejecutar_ni_instalar(self):
        self.manifest()
        r = rv.regenerar("aut11", RUN, self.trabajo, self.raiz, self.bajar, self.correr)
        self.assertEqual((r["aut"], r["run"], r["eleccion"], r["procedencia"], r.get("al_dia")), ("aut11", RUN, "202405", "oficial", True))
        self.assertEqual(self.llamadas, [])
        self.assertEqual((self.dest / "MANIFEST.json").read_bytes(), self.antes)
        self.assertFalse((self.raiz / rv.SALIDA / ".aut11.nuevo").exists())

    def test_procesar_cuenta_el_par_como_hecho_y_no_falla(self):
        self.manifest()
        hechos, fallos = rv.procesar([("aut11", RUN)], self.trabajo, self.raiz, self.bajar, self.correr)
        self.assertEqual((len(hechos), fallos), (1, []))
        self.assertTrue(hechos[0]["al_dia"])

    def test_condicion_1_run_distinto_es_via_no_soportada(self):
        self.manifest()
        msg = self.rechaza(run="1")
        self.assertIn("VIA_NO_SOPORTADA", msg)
        self.assertIn(f"run {RUN} y se pidió 1", msg)

    def test_condicion_2_sin_sha_de_fuente_es_via_no_soportada(self):
        self.manifest(fuentes={"composicion": "cd" * 32})  # la composición no cuenta como fuente
        msg = self.rechaza()
        self.assertIn("VIA_NO_SOPORTADA", msg)
        self.assertIn("sha256 de su fuente", msg)

    def test_condicion_2_procedencia_no_oficial_no_es_al_dia(self):
        self.manifest(procedencia="secundaria")  # va por la vía del Observatorio, no por AL_DIA
        with self.assertRaises(Exception) as e:
            rv.preparar("aut11", RUN, self.trabajo, self.raiz, self.bajar, self.correr)
        self.assertNotIn("AL_DIA", str(e.exception))

    def test_condicion_3_sin_sha_de_homologacion_es_via_no_soportada(self):
        self.manifest(homologacion_sha256=None)
        msg = self.rechaza()
        self.assertIn("VIA_NO_SOPORTADA", msg)
        self.assertIn("no registra homologacion_sha256", msg)

    def test_condicion_3_sha_de_homologacion_distinto_es_via_no_soportada(self):
        self.manifest()
        self.tabla.write_text(TABLA + "aut11,202405,JUNTS,JUNTS+\n", encoding="utf-8")  # la tabla vigente cambió (como T-747g)
        msg = self.rechaza()
        self.assertIn("VIA_NO_SOPORTADA", msg)
        self.assertIn("distinto del de la tabla vigente", msg)

    def test_sin_tabla_de_homologacion_falla_cerrado(self):
        self.manifest()
        self.tabla.unlink()
        msg = self.rechaza()
        self.assertIn("HOMOLOGACION_AUSENTE", msg)


if __name__ == "__main__":
    unittest.main()

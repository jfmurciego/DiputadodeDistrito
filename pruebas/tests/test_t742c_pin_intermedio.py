#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: un fijado de autonómicas marcado `intermedio` no se publica (T-742c)
VERSIÓN: 1.0.1 · FECHA: 2026-12-06 · ESTADO: candidato
CAMBIOS: 1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: ninguna (fichero nuevo)
FUNCIÓN: P40 (publicar y promover) rechaza con PIN_INTERMEDIO un fijado `autonomicas.intermedio`; el P75 sigue leyéndolo para su guarda T-742 (PIN_ATRASADO).
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import p75_doble_vuelta_r2 as p75  # noqa: E402
import publicar_doble_vuelta as pdv  # noqa: E402

CLAVE = "interno/doble-vuelta/autonomicas/informe-doble-vuelta.json"
PIN = {"run_p75": "1-1", "informe_clave": CLAVE, "informe_sha256": "a" * 64, "intermedio": True, "nota": "intermedio 17/19, no publicar"}


def _sin_r2(*_a, **_k):
    raise AssertionError("no debe leer R2")


class PinIntermedio(unittest.TestCase):
    def test_publicar_aut_rechaza_intermedio_sin_leer_r2(self):
        with self.assertRaisesRegex(pdv.DobleVueltaError, "PIN_INTERMEDIO"):
            pdv.publicar_aut(PIN, _sin_r2, "b", {})

    def test_promover_aut_rechaza_intermedio_sin_leer_r2(self):
        with self.assertRaisesRegex(pdv.DobleVueltaError, "PIN_INTERMEDIO"):
            pdv._promover_ambito(PIN, "aut", _sin_r2, None, None, "b", "2026-12-06", {})

    def test_p75_sigue_leyendo_el_sha_de_un_fijado_intermedio(self):
        with tempfile.TemporaryDirectory() as td:
            raiz = Path(td)
            (raiz / "motor/configuracion").mkdir(parents=True)
            (raiz / "motor/configuracion/doble_vuelta_publicada.json").write_text(json.dumps({"autonomicas": PIN}), encoding="utf-8")
            self.assertIsNone(p75.pin_atrasado(raiz, CLAVE, "a" * 64))
            self.assertIsNotNone(p75.pin_atrasado(raiz, CLAVE, "d" * 64))

    def test_el_fijado_del_repo_es_coherente(self):
        aut = json.loads((ROOT / "motor/configuracion/doble_vuelta_publicada.json").read_text(encoding="utf-8"))["autonomicas"]
        self.assertRegex(aut["informe_sha256"], r"^[0-9a-f]{64}$")
        if aut.get("intermedio"):
            self.assertIn("no publicar", aut.get("nota", ""))


if __name__ == "__main__":
    unittest.main()

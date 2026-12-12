"""T-646/T-649 (D-257, D-259): el Explorar de la V4 avisa según la `procedencia` de la comunidad en el INDEX de P40: archivo → aviso fuerte, secundaria → aviso suave, oficial o sin campo → nada.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.3.0 · FECHA: 2026-12-12 · ESTADO: candidato · ANTERIOR: archivo/legacy/tests/test_visor_v4_fuente_no_oficial_v1.2.0_20261212.py
CAMBIOS 1.3.0 (T-785): aviso «Sin cuadre oficial: …» (Murcia sola; Valencia sumado al aviso fuerte de archivo).
CAMBIOS 1.2.0 (T-736): Asturias (oficial con `excepcion` cera_sin_evidencia) muestra el aviso suave del voto del extranjero.
Lanza pruebas/tests/test_visor_v4_fuente_no_oficial.js (Chromium de Playwright). Con DDD_EXIGE_PLAYWRIGHT=1 (job `web` de P90) la falta de node o playwright FALLA.
Esperado literal, en escritorio y móvil: Castilla-La Mancha (archivo) con el aviso fuerte; Castilla y León (secundaria) con el suave; Andalucía (oficial) y Canarias (sin campo), sin aviso.
"""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
TEXTO = "Fuente no oficial: copia de archivo"
EXTRANJERO = "Voto del extranjero excluido sin documento oficial de participación"
SIN_CUADRE_MURCIA = "Sin cuadre oficial: 2,2 % de los votos sin desglosar"
SIN_CUADRE_ARCHIVO = TEXTO + " · Sin cuadre oficial: sin total oficial independiente"
SUAVE = "Datos por sección de fuente secundaria (Observatorio Electoral de las Naciones)"


def _medir():
    node = shutil.which("node")
    if not node:
        return None
    r = subprocess.run([node, str(ROOT / "pruebas/tests/test_visor_v4_fuente_no_oficial.js")], capture_output=True, text=True, timeout=300)
    if "Cannot find module 'playwright'" in r.stderr:
        return None
    if r.returncode != 0:
        raise AssertionError(r.stderr[-2000:])
    return json.loads(r.stdout.strip().splitlines()[-1])


class AvisoFuenteNoOficial(unittest.TestCase):
    def test_aviso_solo_en_la_comunidad_marcada(self):
        res = _medir()
        if res is None:
            if os.environ.get("DDD_EXIGE_PLAYWRIGHT") == "1":
                self.fail("DDD_EXIGE_PLAYWRIGHT=1 y no hay node o playwright: el test no puede omitirse en la CI")
            self.skipTest("sin node o playwright")
        self.assertEqual([d["nombre"] for d in res], ["escritorio", "movil"])
        for d in res:
            with self.subTest(d["nombre"]):
                self.assertEqual((d["archivo"]["visible"], d["archivo"]["texto"], d["archivo"]["dentro"]), (True, TEXTO, True))
                self.assertEqual((d["secundaria"]["visible"], d["secundaria"]["texto"], d["secundaria"]["dentro"]), (True, SUAVE, True))
                self.assertEqual((d["asturias"]["visible"], d["asturias"]["texto"], d["asturias"]["dentro"]), (True, EXTRANJERO, True))
                self.assertEqual((d["murcia"]["visible"], d["murcia"]["texto"], d["murcia"]["dentro"]), (True, SIN_CUADRE_MURCIA, True))
                self.assertEqual((d["valencia"]["visible"], d["valencia"]["texto"], d["valencia"]["dentro"]), (True, SIN_CUADRE_ARCHIVO, True))
                self.assertEqual((d["oficial"]["visible"], d["oficial"]["texto"]), (False, ""))
                self.assertEqual((d["sin_campo"]["visible"], d["sin_campo"]["texto"]), (False, ""))


if __name__ == "__main__":
    unittest.main()

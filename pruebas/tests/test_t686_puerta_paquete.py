"""PROYECTO: Diputado de Distrito
PRUEBA: T-686, la puerta de generación de P20 compara la fuente con SOURCE_PACKAGE_*, no el catálogo consigo mismo.
VERSIÓN: 1.0.1
CAMBIOS: 1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
FECHA: 2026-12-07
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: nac43 (catálogo con evidencia 2023 frente a paquete 2025 del run): sin artefacto explícito, la puerta tomaba la
  fuente del propio catálogo y la validaba contra el contrato del mismo catálogo: verde por comparar algo consigo mismo.
QUÉ HACE: ejecuta el bloque `run:` REAL de «Validar puerta efectiva antes de Formación inicial» (bash -eo pipefail, git
  real, repositorio sintético de pruebas/tests/test_t698) sin artefacto explícito. Tabla de caminos (PR): sin artefacto con
  paquete que casa / sin paquete / run, artefacto o sha256 distintos / catálogo 2023 frente a paquete 2025; con artefacto
  explícito, paquete de otro sha256. Catálogo y paquetes sintéticos: ningún estado vivo.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from herramientas.puerta_paquete_p20 import motivo_paquete
from tests.test_pre_m04_evidence_pipeline import SHA_A, SHA_B
from tests.test_t690_ensayo_campana import RUN, paso
from tests.test_t698_habilitacion_campana import PUERTA, ROOT, EscenarioLote, contrato_de

T = "nac43"
CATALOGO = {"run_id": 123, "artifact_name": "ddd-source-package-nac43-2023-123", "artifact_sha256": SHA_A}
PAQUETE = dict(run_id="123", artifact_name="ddd-source-package-nac43-2023-123", artifact_sha256="sha256:" + SHA_A)


class Comparacion(unittest.TestCase):
    def test_coincide(self):
        self.assertIsNone(motivo_paquete(CATALOGO, **PAQUETE))
        self.assertIsNone(motivo_paquete(CATALOGO, **dict(PAQUETE, artifact_sha256=SHA_A.upper())))

    def test_sin_paquete_o_incompleto(self):
        for k in PAQUETE:
            self.assertIn("sin paquete", motivo_paquete(CATALOGO, **dict(PAQUETE, **{k: ""})), k)
        self.assertIn("sin paquete", motivo_paquete(CATALOGO, run_id="", artifact_name="", artifact_sha256=""))

    def test_no_coincide(self):
        self.assertIn("run", motivo_paquete(CATALOGO, **dict(PAQUETE, run_id="124")))
        self.assertIn("artefacto", motivo_paquete(CATALOGO, **dict(PAQUETE, artifact_name="otro")))
        self.assertIn("sha256", motivo_paquete(CATALOGO, **dict(PAQUETE, artifact_sha256="sha256:" + SHA_B)))
        self.assertIn("run", motivo_paquete({}, **PAQUETE))
        self.assertIn("run", motivo_paquete(None, **PAQUETE))


@unittest.skipUnless(shutil.which("git") and shutil.which("bash") and shutil.which("jq"), "git, bash y jq necesarios")
class PuertaReal(unittest.TestCase):
    def _puerta(self, e, paquete: dict, preflight: str = "") -> subprocess.CompletedProcess:
        co = e.checkout(f"puerta-{len(list(e.base.iterdir()))}")
        if preflight:
            shutil.copytree(e.artefactos / preflight, co / ".ddd-generation-preflight")
        env = dict(os.environ, PATH=f"{e.bin}{os.pathsep}{os.environ.get('PATH', '')}", PYTHONPATH=str(ROOT / "motor"),
                   RUNNER_TEMP=str(e.temp("puerta")), GITHUB_OUTPUT=str(e.base / "out"), CAMPANA="", TERRITORY_ID=T,
                   EDITION="2025", GENERATION_PREFLIGHT_ARTIFACT_NAME=preflight,
                   SOURCE_PACKAGE_RUN_ID=paquete.get("run_id", ""), SOURCE_PACKAGE_ARTIFACT_NAME=paquete.get("artifact_name", ""),
                   SOURCE_PACKAGE_ARTIFACT_SHA256=paquete.get("artifact_sha256", ""))
        return subprocess.run(["bash", "-eo", "pipefail", "-c", paso("p20-distritos.yml", "resolver_interfaz", PUERTA)],
                              cwd=co, capture_output=True, text=True, env=env)

    def _salida(self, r):
        return r.stdout + r.stderr

    def test_tabla_de_caminos(self):
        # catálogo del escenario: run 123, ddd-source-package-nac43-2025-123, sha A (fuente 2025 preparada)
        buena = dict(run_id=RUN, artifact_name=f"ddd-source-package-{T}-2025-{RUN}", artifact_sha256="sha256:" + SHA_A)
        casos = {  # nombre: (paquete, ¿debe parar en P20_PUERTA_PAQUETE?)
            "sin sin paquete": ({}, True),
            "sin sha256": (dict(buena, artifact_sha256=""), True),
            "sin run distinto": (dict(buena, run_id="999"), True),
            "sin artefacto distinto": (dict(buena, artifact_name="ddd-source-package-nac43-2023-123"), True),
            "sin sha256 distinto": (dict(buena, artifact_sha256="sha256:" + SHA_B), True),
            # caso real nac43: catálogo con evidencia 2023 frente a un paquete 2025 del run
            "nac43 catálogo 2023 frente a paquete 2025": (dict(buena, artifact_name=f"ddd-source-package-{T}-2023-{RUN}"), True),
            "sin paquete que casa": (buena, False),
        }
        with tempfile.TemporaryDirectory() as td:
            e = EscenarioLote(Path(td), {T: "al_dia"})
            for nombre, (paquete, rojo_por_paquete) in casos.items():
                r = self._puerta(e, paquete)
                self.assertEqual("P20_PUERTA_PAQUETE" in self._salida(r), rojo_por_paquete, f"{nombre}: {self._salida(r)[-800:]}")
                if rojo_por_paquete:
                    self.assertNotEqual(r.returncode, 0, nombre)
                    self.assertIn("GENERATION_CONTRACT_BLOCK", self._salida(r), nombre)

    def test_catalogo_2023_frente_a_paquete_2025_es_rojo(self):
        """Criterio (1): catálogo con evidencia 2023 (run 123, sha A) y paquete 2025 de otro run y sha: rojo con motivo."""
        paquete_2025 = dict(run_id="456", artifact_name=f"ddd-source-package-{T}-2025-456", artifact_sha256="sha256:" + SHA_B)
        with tempfile.TemporaryDirectory() as td:
            e = EscenarioLote(Path(td), {T: "al_dia"})
            r = self._puerta(e, paquete_2025)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("P20_PUERTA_PAQUETE: run de la fuente del catálogo (123) distinto del paquete (456)", self._salida(r))
        self.assertTrue(contrato_de(T))

    def test_con_artefacto_explicito_otro_sha256_es_rojo(self):
        with tempfile.TemporaryDirectory() as td:
            e = EscenarioLote(Path(td), {T: "pendiente"})
            pre = e.cadena(T)
            mal = dict(run_id=RUN, artifact_name=f"ddd-source-package-{T}-2025-{RUN}", artifact_sha256="sha256:" + SHA_B)
            r = self._puerta(e, mal, pre)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("digest de evidencia pre-M04 no coincide", self._salida(r))
            self.assertNotIn("P20_PUERTA_PAQUETE", self._salida(r))


if __name__ == "__main__":
    unittest.main()

"""PROYECTO: Diputado de Distrito
PRUEBA: T-632, P27 audita con el contrato alineado y la puerta de generación avisa de evidencia de otro año.
VERSIÓN: 1.0.3
CAMBIOS: 1.0.3 M-A8-05 (auditoría 18-12-2026): marca «# foto: 2026-12-18 motivo» en las funciones que el guardián T-728 listaba en foto_vivo_pendientes.json (caducaba el 2027-01-15); sin cambio de lógica de las aserciones.
CAMBIOS: 1.0.2 (T-754, D-295): adaptación a motor/ más allá de la reescritura mecánica (rutas de datos del motor, PYTHONPATH o árbol de prueba); sin cambio de lógica. D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t632_p27_puerta_2025_v1.0.2_20261218.py
ANTERIOR (1.0.2): archivo/legacy/tests/test_t632_p27_puerta_2025_v1.0.1_20261207.py
FECHA: 2026-12-18
ANTERIOR (1.0.1): archivo/legacy/tests/test_t632_p27_puerta_2025_v1.0.0_20261202.py
CAMBIOS 1.0.1 (T-637): el contrato de nac43 de partida es el de 2023 congelado antes del cierre de Tarragona
  (pruebas/tests/fixtures/t568_2023_evidencia, 592d78b3^), no el vivo: el cierre de la campaña lo llevó a 2025 y el test dejaba
  de reproducir la incoherencia. Lo que se comprueba no cambia.
MOTIVO: ensayo local de la cadena nac43 (T-629): P27 auditaba con el contrato de 2023 (contract_sha256 de 2023 en el
  informe geométrico) y la puerta de generación acreditaba con la evidencia pre-M04 de 2023 (run 43788811870).
Todo en directorios temporales, salvo la lectura (solo lectura) del catálogo y la declaración reales de nac43.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from tests.test_materializacion_contratos_nacionales import population_package, temp_root
from tests.test_t629_contrato_m01_paquete import DOCKER_FALSO

ROOT = Path(__file__).resolve().parents[2]
REL = "motor/territorios/nac43/config/nac43_2025.yaml"
CONTRATO_2023 = ROOT / "pruebas/tests/fixtures/t568_2023_evidencia" / REL.removeprefix("motor/")  # fixture plana  # T-637: previo al cierre de nac43
WF = ROOT / ".github/workflows/p20-distritos.yml"


def _paso(job: str, nombre: str) -> dict:
    wf = yaml.safe_load(WF.read_text(encoding="utf-8"))
    return next(s for s in wf["jobs"][job]["steps"] if s.get("name") == nombre)


class P27AuditaConContratoAlineado(unittest.TestCase):
    """(a) El bloque `run` real de «Restaurar estado M06», bajo `bash -eo pipefail`."""

    def _raiz(self, td: str, con_fuentes: bool = True) -> Path:
        root = Path(td)
        (root / REL).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(CONTRATO_2023, root / REL)
        state = root / ".ddd-state/in"
        (state / "cache").mkdir(parents=True)
        (state / "run").mkdir(parents=True)
        if con_fuentes:
            package = population_package(root, [("4300101001", 830_000)], population_year=2025, section_year=2025)
            package.rename(state / "sources")
        bin_dir = root / "_bin"
        bin_dir.mkdir()
        (bin_dir / "docker").write_text(DOCKER_FALSO, encoding="utf-8")
        (bin_dir / "sudo").write_text('#!/usr/bin/env bash\n"$@"\n', encoding="utf-8")
        for f in bin_dir.iterdir():
            f.chmod(0o755)
        return root

    def _run(self, root: Path):
        env = dict(os.environ, PATH=f"{root / '_bin'}:{os.environ['PATH']}", PARAMS=REL, GITHUB_SHA="x",
                   CACHE_DIR="cache_out", RUNS_DIR="run_out", PYTHONPATH=str(ROOT / "motor"))
        return subprocess.run(["bash", "-eo", "pipefail", "-c", _paso("auditoria", "Restaurar estado M06")["run"]],
                              cwd=root, env=env, capture_output=True, text=True)

    # foto: 2026-12-18 contrato de nac43 copiado a tmp (temp_root): 2023 es la incoherencia que reproduce el caso y 2025 la edición a la que P27 lo alinea (D-236)
    def test_el_contrato_de_main_es_de_2023_y_p27_lo_alinea_a_2025(self):
        from ddd_core.territory_contract import validate_production_contract

        with temp_root("nac43", "Congreso Tarragona", ["43"]) as td:
            root = self._raiz(td)
            antes = yaml.safe_load((root / REL).read_text(encoding="utf-8"))
            self.assertEqual(antes["meta"]["source_population_year"], 2023)  # la incoherencia de hoy
            sha_antes = validate_production_contract(root / REL, expected_territory="nac43")["contract_sha256"]
            r = self._run(root)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            despues = yaml.safe_load((root / REL).read_text(encoding="utf-8"))
            self.assertEqual((despues["meta"]["source_population_year"], despues["meta"]["source_section_year"]), (2025, 2025))
            self.assertNotEqual(validate_production_contract(root / REL, expected_territory="nac43")["contract_sha256"], sha_antes)

    def test_sin_fuentes_en_el_estado_m06_para(self):
        with temp_root("nac43", "Congreso Tarragona", ["43"]) as td:
            root = self._raiz(td, con_fuentes=False)
            r = self._run(root)
            self.assertEqual(r.returncode, 24)
            self.assertIn("no trae el paquete durable de fuentes", r.stdout + r.stderr)


class PuertaAvisaEvidenciaDeOtroAnio(unittest.TestCase):
    """(b) Detección del desajuste entre la evidencia del catálogo y el producto."""

    def _raiz(self, evid: tuple[int, int], decl: tuple[int, int]) -> tempfile.TemporaryDirectory:
        td = tempfile.TemporaryDirectory()
        root = Path(td.name)
        (root / "motor/configuracion").mkdir(parents=True)
        (root / "motor/configuracion/catalogo_preparacion.yaml").write_text(yaml.safe_dump({"territories": [{
            "territory_id": "nac43", "editions": {"2025": {"preparation_evidence": {
                "run_id": 43788811870, "population_year": evid[0], "section_year": evid[1]}}}}]}), encoding="utf-8")
        d = root / "motor/territorios/nac43/config"
        d.mkdir(parents=True)
        (d / "fuentes_oficiales.yaml").write_text(yaml.safe_dump({"territory": {
            "id": "nac43", "edition": 2025, "population_year": decl[0], "section_year": decl[1]}}), encoding="utf-8")
        return td

    # foto: 2026-12-18 raíces sintéticas en tmp con los pares de años (2023, 2025) que fija el propio caso; no lee estado vivo
    def test_evidencia_2023_con_producto_2025_se_detecta(self):
        from herramientas.anios_evidencia_generacion import desajuste, main

        with self._raiz((2023, 2023), (2025, 2025)) as td:
            found = desajuste(Path(td), "nac43", "2025")
            self.assertEqual(found["code"], "GENERATION_EVIDENCE_YEAR_MISMATCH")
            self.assertEqual((found["evidence_years"], found["product_years"]), ([2023, 2023], [2025, 2025]))
            self.assertEqual(main(["--root-dir", td, "--territory-id", "nac43", "--edition", "2025"]), 0)  # aviso
            self.assertEqual(main(["--root-dir", td, "--territory-id", "nac43", "--edition", "2025", "--estricto"]), 3)
        with self._raiz((2025, 2025), (2025, 2025)) as td:
            self.assertIsNone(desajuste(Path(td), "nac43", "2025"))

    def test_el_aviso_no_es_fatal_si_la_declaracion_es_ilegible(self):
        run = _paso("resolver_interfaz", "Validar puerta efectiva antes de Formación inicial")["run"]
        ini = run.index("python -m herramientas.anios_evidencia_generacion")
        orden = run[ini:]
        with self._raiz((2023, 2023), (2025, 2025)) as td:
            (Path(td) / "motor/territorios/nac43/config/fuentes_oficiales.yaml").write_text("territory: [no: es: yaml", encoding="utf-8")
            env = dict(os.environ, TERRITORY_ID="nac43", EDITION="2025", PYTHONPATH=str(ROOT))
            r = subprocess.run(["bash", "-eo", "pipefail", "-c", orden], cwd=td, env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("::warning::No se pudo comprobar el año de la evidencia", r.stdout)


class EvidenciaDelAnioDelProducto(PuertaAvisaEvidenciaDeOtroAnio):
    """T-632 (b), pendiente: la puerta de generación no debe dejar pasar evidencia de otro año que el producto.

    Datos sintéticos (evidencia 2023, producto 2025) sobre la orden REAL de la puerta en p20-distritos: no depende del
    catálogo de `main`, así que el cierre de una campaña no lo cambia. Hoy la puerta solo avisa (rc 0): falla y es lo
    esperado. El día que la puerta bloquee (plan con acreditación pre-M04 y `generation_preflight_artifact_name` en
    p00-cadena, y el aviso pasado a `--estricto`), deja de fallar y la suite se rompe: entonces se quita la marca.
    """

    @unittest.expectedFailure
    def test_la_puerta_no_deja_pasar_evidencia_de_otro_anio(self):
        run = _paso("resolver_interfaz", "Validar puerta efectiva antes de Formación inicial")["run"]
        orden = run[run.index("python -m herramientas.anios_evidencia_generacion"):]
        with self._raiz((2023, 2023), (2025, 2025)) as td:
            env = dict(os.environ, TERRITORY_ID="nac43", EDITION="2025", PYTHONPATH=str(ROOT))
            r = subprocess.run(["bash", "-eo", "pipefail", "-c", orden], cwd=td, env=env, capture_output=True, text=True)
            self.assertEqual(r.returncode, 3, "la puerta deja pasar evidencia 2023 para un producto 2025")

    # Los tests heredados ya corren en la clase madre.
    test_evidencia_2023_con_producto_2025_se_detecta = None
    test_el_aviso_no_es_fatal_si_la_declaracion_es_ilegible = None


if __name__ == "__main__":
    unittest.main()

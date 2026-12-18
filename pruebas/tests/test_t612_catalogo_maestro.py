"""PROYECTO: Diputado de Distrito
PRUEBA: T-612, la preparación no escribe el catálogo territorial maestro y el 56 no tapa un fallo de registro.
VERSIÓN: 1.0.2
CAMBIOS: 1.0.2 M-A8-05 (auditoría 18-12-2026): marca «# foto: 2026-12-18 motivo» en las funciones que el guardián T-728 listaba en foto_vivo_pendientes.json (caducaba el 2027-01-15); sin cambio de lógica de las aserciones.
CAMBIOS: 1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
FECHA: 2026-12-18
ANTERIOR: archivo/legacy/tests/test_t612_catalogo_maestro_v1.0.1_20261218.py
ANTERIOR (1.0.1): ninguna (fichero nuevo)
MOTIVO: run 46637207433 (nac43, campaña): CAPTURA_RUTA_NO_ROBOT sobre motor/configuracion/catalogo_territorios_espana_2025.yaml
  (la preparación cambiaba su `status`) y, en cascada, código 56 en «Verificar resultado durable de preparación».
Todo en directorios temporales: no escribe en motor/territorios/ ni en motor/configuracion/ reales.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[2]
MASTER_REL = "motor/configuracion/catalogo_territorios_espana_2025.yaml"
MASTER_TXT = (
    "territories:\n"
    "  - {territory_id: demo, name: Demo, status: generation_ready, contract_level: production_m01_m06, "
    "production_authorization: AUTHORIZED, k_districts: 7, k_source: formula, k_rationale: \"Motivo de prueba\"}\n"
)


class MaestroSoloLectura(unittest.TestCase):
    # foto: 2026-12-18 catálogo y raíz sintéticos «demo» en tmp: 2025 es la edición del caso, no un cierre
    def test_registrar_evaluacion_no_toca_el_maestro(self):
        from herramientas.materializar_evidencia_pre_m04 import build_generation_evaluation, register_evidence_path
        from tests.test_source_preparation_generation_decoupling import _write_minimal_prepared_source

        for status in ("PENDING", "BLOCKED"):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                _write_minimal_prepared_source(root)
                master = root / MASTER_REL
                master.write_text(MASTER_TXT, encoding="utf-8")
                with mock.patch("herramientas.materializar_evidencia_pre_m04._git_head", return_value="1" * 40):
                    evaluation = build_generation_evaluation(
                        root_dir=root, territory_id="demo", edition="2025", run_id=999,
                        status=status, stage="TEST", reason="T-612",
                    )
                rel = "territorios/demo/evidencia/catalogo/generation_preflight_2025.json"
                (root / "motor" / rel).parent.mkdir(parents=True, exist_ok=True)  # T-754: rel es relativa a motor/
                (root / "motor" / rel).write_text(json.dumps(evaluation) + "\n", encoding="utf-8")
                register_evidence_path(
                    root_dir=root, territory_id="demo", edition="2025", evidence_path=rel,
                    contract_path="territorios/demo/config/demo_2025.yaml", evidence=evaluation,
                )
                self.assertEqual(master.read_text(encoding="utf-8"), MASTER_TXT)
                catalog = yaml.safe_load((root / "motor/configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8"))
                self.assertFalse(catalog["territories"][0]["editions"]["2025"]["generation_enabled"])

    def test_materializar_contrato_solo_comprueba_el_maestro(self):
        from herramientas.materializar_contrato_generacion import update_master_entry

        with tempfile.TemporaryDirectory() as td:
            master = Path(td) / "maestro.yaml"
            master.write_text(MASTER_TXT, encoding="utf-8")
            update_master_entry(
                master, "demo", status="source_prepared_pending_pre_m04", authorization="AUTHORIZED",
                k=7, k_source="formula", k_rationale="Motivo de prueba",
            )
            self.assertEqual(master.read_text(encoding="utf-8"), MASTER_TXT)
            for campo, kwargs in (
                ("k_districts", dict(k=8, k_source="formula", k_rationale="Motivo de prueba")),
                ("k_rationale", dict(k=7, k_source="formula", k_rationale="Otro motivo")),
            ):
                with self.subTest(campo=campo):
                    with self.assertRaisesRegex(ValueError, f"MASTER_DESALINEADO: demo: .*{campo}"):
                        update_master_entry(master, "demo", authorization="AUTHORIZED", **kwargs)
                    self.assertEqual(master.read_text(encoding="utf-8"), MASTER_TXT)
            alta = Path(td) / "alta.yaml"
            alta.write_text("territories:\n  - {territory_id: nuevo, name: Nuevo, status: bootstrap, contract_level: bootstrap_m01_m03}\n", encoding="utf-8")
            update_master_entry(alta, "nuevo", status="source_prepared_pending_pre_m04", authorization="AUTHORIZED",
                                k=3, k_source="formula", k_rationale="Alta")
            fila = yaml.safe_load(alta.read_text(encoding="utf-8"))["territories"][0]
            self.assertEqual((fila["status"], fila["k_districts"], fila["contract_level"]), ("bootstrap", 3, "production_m01_m06"))
            with self.assertRaisesRegex(ValueError, "ausente"):
                update_master_entry(master, "otro", authorization="AUTHORIZED", k=7, k_source="formula", k_rationale="x")


def _paso_resultado() -> dict:
    wf = yaml.safe_load((ROOT / ".github/workflows/p10-fuentes.yml").read_text(encoding="utf-8"))
    pasos = [s for s in wf["jobs"]["p11_resultado"]["steps"] if s.get("name") == "Exigir registro cuando la persistencia es obligatoria"]
    assert len(pasos) == 1
    return pasos[0]


def _ejecutar(**env_extra) -> subprocess.CompletedProcess:
    env = dict(os.environ, **env_extra)
    return subprocess.run(["bash", "-eo", "pipefail", "-c", _paso_resultado()["run"]], cwd=ROOT, env=env,
                          capture_output=True, text=True)


class Codigo56NoTapaElRegistro(unittest.TestCase):
    def test_registro_fallido_no_da_56(self):
        r = _ejecutar(PREPARATION_RESULT="success", REGISTRATION_RESULT="failure", PERSIST_STATE="true",
                      GENERATION_PENDING_RESULT="skipped")
        salida = r.stdout + r.stderr
        self.assertNotEqual(r.returncode, 0)
        self.assertNotEqual(r.returncode, 56)
        self.assertNotIn("no quedó persistido su estado PENDING", salida)
        self.assertIn("falló su registro", salida)
        self.assertIn("REGISTRATION_FAILURE", salida)

    def test_registro_bien_y_pending_saltado_sigue_dando_56(self):
        r = _ejecutar(PREPARATION_RESULT="success", REGISTRATION_RESULT="success", PERSIST_STATE="true",
                      GENERATION_PENDING_RESULT="skipped")
        self.assertEqual(r.returncode, 56)
        self.assertIn("no quedó persistido su estado PENDING", r.stdout + r.stderr)

    def test_todo_bien_sale_cero(self):
        r = _ejecutar(PREPARATION_RESULT="success", REGISTRATION_RESULT="success", PERSIST_STATE="true",
                      GENERATION_PENDING_RESULT="success")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()

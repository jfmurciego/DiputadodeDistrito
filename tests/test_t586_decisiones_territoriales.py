"""T-586 — la excepción territorial sale de las decisiones registradas, no de territorios escritos en el código.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-11-30 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
QUÉ PRUEBA: con la decisión del Congreso (configuracion/decisiones/congreso_referencia_territorial_2025_2026.json)
  registrada en la política y la elección vigente de 2026 (104 filas de T-568, sin contratos), una provincia (Soria,
  nac42) valida con población y seccionado de 2025 y su plan «desde el principio» no se bloquea; el par lo fija la
  decisión aunque la evidencia temporal ya ofrezca 2026 (D-236 C). Los valores esperados son literales (2025).
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from herramientas.resolver_preparacion_legislatura import validate_matrix  # noqa: E402
from test_t568_vigente_2026 import a_2026, raiz_temporal  # noqa: E402

DECISION = "configuracion/decisiones/congreso_referencia_territorial_2025_2026.json"
MATRIZ = "configuracion/preparacion_legislatura_vigente.yaml"
EVIDENCIA = "configuracion/evidencia_disponibilidad_fuentes_territoriales_2026-09-30.json"


def preparar(r: Path, *, politica: bool = True) -> None:
    """Filas nacNN con el par 2025/2025 de la decisión del Congreso (lo que hará la entrega de las 52 filas)."""
    decisiones = r / "configuracion/decisiones"
    decisiones.unlink()
    shutil.copytree(ROOT / "configuracion/decisiones", decisiones)
    m = yaml.safe_load((r / MATRIZ).read_text(encoding="utf-8"))
    if politica:
        m["population_section_policy"]["territorial_reference_decisions"] = [DECISION]
    for row in m["territories"]:
        if not re.match(r"^nac\d\d$", row["territory_id"]):
            continue
        anio = int(str(row["election_date"])[:4])
        row["territorial"].update(
            population_required_year=anio, population_selected_year=2025, population_lag_years=anio - 2025,
            population_reference_date="2025-01-01", section_required_year=anio, section_selected_year=2025,
            section_lag_years=anio - 2025, section_reference_label="Secciones_2025",
            territorial_reference_decision="CONGRESO-20261111-PAIR-2025",
            electoral_2026_crosswalk_status="ACCEPTED_M07_RECONCILIATION", crosswalk_decided_at="2026-11-30",
            crosswalk_rationale="D-236 D", reason="D-231 y D-236: RD 1117/2025, referencia 1-1-2025.")
    (r / MATRIZ).write_text(yaml.safe_dump(m, allow_unicode=True, sort_keys=False), encoding="utf-8")


class DecisionesTerritoriales(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.r = raiz_temporal(Path(self._td.name))

    def tearDown(self):
        self._td.cleanup()

    def test_decision_del_congreso_registrada(self):
        d = json.loads((ROOT / DECISION).read_text(encoding="utf-8"))
        self.assertEqual(d["status"], "OWNER_APPROVED_TERRITORIAL_REFERENCE_ONLY")
        self.assertIn("D-231", d["approval_basis"])
        self.assertIn("D-236", d["approval_basis"])
        self.assertEqual(len(d["territory_ids"]), 52)

    def test_soria_2026_valida_y_su_plan_desde_el_principio_no_se_bloquea(self):
        a_2026(self.r)
        preparar(self.r)
        fila = {row["territory_id"]: row for row in validate_matrix(self.r)}["nac42"]
        self.assertEqual(fila["territorial"]["population_selected_year"], 2025)
        self.assertEqual(fila["territorial"]["section_selected_year"], 2025)
        p = subprocess.run(
            [sys.executable, "-m", "herramientas.resolver_ejecucion_completa", "--territory", "nac42",
             "--edition", "2025", "--execution-mode", "from_start", "--root-dir", str(self.r),
             "--catalog", str(self.r / "configuracion/catalogo_preparacion.yaml")],
            capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(p.returncode, 0, p.stderr[-400:])
        plan = json.loads(p.stdout)
        self.assertEqual((plan["population_year"], plan["section_year"]), (2025, 2025))
        self.assertTrue(plan["run_prepare_territorial"])
        self.assertTrue(plan["generation_gate"]["allowed"])

    def test_el_par_lo_fija_la_decision_aunque_la_evidencia_ofrezca_2026(self):
        a_2026(self.r)
        preparar(self.r)
        ev = self.r / EVIDENCIA
        datos = json.loads(ev.read_text(encoding="utf-8"))
        ev.unlink()
        datos["checks"]["population_by_section"]["available_years"].append(2026)
        datos["checks"]["population_by_section"]["latest_available_year"] = 2026
        ev.write_text(json.dumps(datos), encoding="utf-8")
        fila = {row["territory_id"]: row for row in validate_matrix(self.r)}["nac42"]
        self.assertEqual(fila["territorial"]["population_selected_year"], 2025)

    def test_sin_la_decision_en_la_politica_no_se_admite(self):
        a_2026(self.r)
        preparar(self.r, politica=False)
        with self.assertRaisesRegex(ValueError, "no autorizada"):
            validate_matrix(self.r)

    def test_eleccion_2023_no_admite_la_decision_de_2026(self):
        preparar(self.r)
        with self.assertRaisesRegex(ValueError, "decisión registrada inconsistente"):
            validate_matrix(self.r)


if __name__ == "__main__":
    unittest.main()

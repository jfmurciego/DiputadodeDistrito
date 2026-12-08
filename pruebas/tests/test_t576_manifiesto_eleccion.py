"""T-576: el manifiesto de la 00 lleva la elección y `territory_state` filtra la 00 completa por ella.

VERSIÓN: 1.0.2 · FECHA: 2026-11-30
CAMBIOS: 1.0.2 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t576_manifiesto_eleccion_v1.0.0_20261130.py
Valores literales: la 00 de 2023 (fecha reciente) no es «completa» para la vigente 2026-11-29 (BOE-A-2026-20742).
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
sys.path.insert(0, str(ROOT))
import legislatura_vigente as lv  # noqa: E402

HOY = date(2026, 11, 30)
WRITER = ROOT / "motor/herramientas/escribir_manifest_ejecucion_completa.py"


def manifiesto(root: Path, extra: dict) -> None:
    d = root / "motor/territorios" / "nac22" / "evidencia" / "ejecuciones_completas"
    d.mkdir(parents=True)
    m = {"status": "SUCCESS", "electoral_status": "COMPLETE", "workflow_run_id": 5, "generated_at": "2026-11-28T10:00:00+00:00", **extra}
    (d / "5.json").write_text(json.dumps(m), encoding="utf-8")


def estado(extra: dict, eleccion_00: str) -> str:
    with tempfile.TemporaryDirectory() as td:
        manifiesto(Path(td), extra)
        return lv.territory_state(Path(td), "nac22", {"products": []}, HOY, eleccion_00, eleccion_00=eleccion_00)["estado"]


class EstadoPorEleccion(unittest.TestCase):
    def test_manifiesto_2023_no_da_completo_con_la_vigente_2026(self):
        m = {"election_id": "congreso_huesca_2023-07-23", "election_date": "2023-07-23"}
        self.assertEqual(estado(m, "2023-07-23"), "COMPLETO_SIN_PUBLICAR")
        self.assertNotIn(estado(m, "2026-11-29"), ("COMPLETO_SIN_PUBLICAR", "COMPLETO_CADUCADO"))

    def test_manifiesto_2026_si_da_completo_con_la_vigente_2026(self):
        m = {"election_id": "x", "election_date": "2026-11-29"}
        self.assertEqual(estado(m, "2026-11-29"), "COMPLETO_SIN_PUBLICAR")

    def test_manifiesto_sin_eleccion_es_de_la_2023_por_defecto(self):  # T-586: antes no se filtraba
        self.assertEqual(estado({}, "2023-07-23"), "COMPLETO_SIN_PUBLICAR")
        self.assertNotIn(estado({}, "2026-11-29"), ("COMPLETO_SIN_PUBLICAR", "COMPLETO_CADUCADO"))


class EscritorDelManifiesto(unittest.TestCase):
    def escribir(self, tid: str) -> dict:
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "motor/configuracion").mkdir(parents=True)
            (Path(td) / "motor/configuracion" / "registro_electoral.yaml").write_text(
                "territories:\n  nac22:\n    election_id: congreso_huesca_2026-11-29\n    election_date: '2026-11-29'\n", encoding="utf-8")
            out = Path(td) / "m.json"
            cmd = [sys.executable, str(WRITER), "--root-dir", td, "--territory-id", tid, "--territory-name", "X", "--edition", "2025",
                   "--execution-mode", "reuse", "--optimization-algorithm", "Canónico", "--workflow-run-id", "9", "--source-sha", "a" * 40,
                   "--publication-mode-requested", "territorial_only", "--publication-mode-effective", "territorial_only",
                   "--publish-requested", "false", "--prepare-territorial-result", "skipped", "--generate-result", "skipped",
                   "--prepare-electoral-result", "skipped", "--incorporate-result", "skipped", "--publish-result", "skipped",
                   "--prepare-territorial-executed", "false", "--generate-executed", "false", "--prepare-electoral-executed", "false",
                   "--incorporate-executed", "false", "--output", str(out)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            return json.loads(out.read_text(encoding="utf-8"))

    def test_lleva_election_id_y_fecha_del_registro(self):
        m = self.escribir("nac22")
        self.assertEqual((m["election_id"], m["election_date"]), ("congreso_huesca_2026-11-29", "2026-11-29"))

    def test_territorio_fuera_del_registro_las_deja_en_null(self):
        m = self.escribir("demo")
        self.assertEqual((m["election_id"], m["election_date"]), (None, None))


if __name__ == "__main__":
    unittest.main()

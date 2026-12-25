"""T-586 — provincias del Congreso con población y seccionado INE 2025 fijados por la decisión registrada (vía b).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.2 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 1.0.2 M-A8-05 (auditoría 18-12-2026): marca «# foto: 2026-12-18 motivo» en las funciones que el guardián T-728 listaba en foto_vivo_pendientes.json (caducaba el 2027-01-15); sin cambio de lógica de las aserciones.
CAMBIOS: 1.0.1 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
ANTERIOR: archivo/legacy/tests/test_t586_decisiones_territoriales_v1.0.1_20261218.py
ANTERIOR (1.0.1): ninguna (fichero nuevo)
QUÉ PRUEBA: la comprobación de años lee las decisiones registradas (sin territorios en el código); las 52 filas validan
  con 2025/2025 y la elección de 2026; el plan «desde el principio» de Soria, Cádiz y Madrid no se bloquea; cada
  provincia usa el contrato `nacNN_2025.yaml` (edición del proyecto); el par lo fija la decisión aunque la evidencia
  ofrezca 2026 (D-236 C); `--escribir` sigue exigiendo los contratos 2026. Valores esperados literales.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pruebas/tests"))
from herramientas.resolver_preparacion_legislatura import validate_matrix  # noqa: E402
from test_t568_vigente_2026 import raiz_temporal  # noqa: E402

DECISION = "motor/configuracion/decisiones/congreso_referencia_territorial_2025_2026.json"
MATRIZ = "motor/configuracion/preparacion_legislatura_vigente.yaml"
EVIDENCIA = "motor/configuracion/evidencia_disponibilidad_fuentes_territoriales_2026-09-30.json"
NAC = [f"nac{i:02d}" for i in range(1, 53)]


def plan(root: Path, tid: str) -> dict:
    p = subprocess.run(
        [sys.executable, "-m", "herramientas.resolver_ejecucion_completa", "--territory", tid, "--edition", "2025",
         "--execution-mode", "from_start", "--root-dir", str(root),
         "--catalog", str(root / "motor/configuracion/catalogo_preparacion.yaml")],
        capture_output=True, text=True, cwd=ROOT)
    assert p.returncode == 0, p.stderr[-400:]
    return json.loads(p.stdout)


class Configuracion(unittest.TestCase):
    def test_decision_del_congreso_registrada(self):
        d = json.loads((ROOT / DECISION).read_text(encoding="utf-8"))
        self.assertEqual(d["status"], "OWNER_APPROVED_TERRITORIAL_REFERENCE_ONLY")
        self.assertIn("D-231", d["approval_basis"])
        self.assertIn("D-236", d["approval_basis"])
        self.assertEqual(sorted(d["territory_ids"]), NAC)

    def test_las_52_filas_validan_con_2025_y_la_eleccion_de_2026(self):
        filas = {r["territory_id"]: r for r in validate_matrix(ROOT)}
        for tid in NAC:
            t = filas[tid]["territorial"]
            self.assertEqual(str(filas[tid]["election_date"]), "2026-11-29", tid)
            self.assertEqual((t["population_selected_year"], t["section_selected_year"]), (2025, 2025), tid)
            self.assertEqual(t["population_reference_date"], "2025-01-01", tid)
            self.assertEqual(t["territorial_reference_decision"], "CONGRESO-20261111-PAIR-2025", tid)

    # foto: 2026-12-18 edición del proyecto 2025 (decisión del propietario D-231/D-236): las 52 fuentes_oficiales.yaml declaran población y sección 2025; cambia solo por decisión
    def test_fuentes_de_las_52_en_2025(self):
        for tid in NAC:
            f = yaml.safe_load((ROOT / f"motor/territorios/{tid}/config/fuentes_oficiales.yaml").read_text(encoding="utf-8"))
            self.assertEqual((f["territory"]["population_year"], f["territory"]["section_year"]), (2025, 2025), tid)
            self.assertIn("inputs/seccionado_2025.zip", yaml.safe_dump(f), tid)

    # foto: 2026-12-18 edición del proyecto 2025 (decisión del propietario D-231/D-236): matriz project_edition y rutas <id>_2025.yaml; cambia solo por decisión
    def test_cada_provincia_usa_el_contrato_de_la_edicion_del_proyecto(self):
        """El catálogo y la adquisición usan `<id>_<edición>.yaml` con la edición del proyecto ('2025'); la
        preparación lo rematerializa con las fuentes 2025. Los `nacNN_2026.yaml` de T-225 no los lee la ejecución."""
        matriz = yaml.safe_load((ROOT / MATRIZ).read_text(encoding="utf-8"))
        self.assertEqual(str(matriz["project_edition"]), "2025")
        cat = yaml.safe_load((ROOT / "motor/configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8"))
        rutas = {t["territory_id"]: t["editions"]["2025"]["contract_path"] for t in cat["territories"]
                 if t["territory_id"] in NAC}
        self.assertEqual(rutas, {tid: f"territorios/{tid}/config/{tid}_2025.yaml" for tid in NAC})
        self.assertEqual(plan(ROOT, "nac42")["contract_path"], "territorios/nac42/config/nac42_2025.yaml")


class PlanEnSeco(unittest.TestCase):
    # foto: 2026-12-18 edición del proyecto 2025 (decisión del propietario D-231/D-236): el plan de Soria, Cádiz y Madrid usa población y sección 2025; cambia solo por decisión
    def test_soria_cadiz_y_madrid_desde_el_principio_no_se_bloquean(self):
        for tid in ("nac42", "nac11", "nac28"):  # Cádiz y Madrid cambian de escaños en 2026
            o = plan(ROOT, tid)
            self.assertEqual((o["population_year"], o["section_year"]), (2025, 2025), tid)
            self.assertTrue(o["run_prepare_territorial"], tid)
            self.assertTrue(o["run_generate"], tid)
            self.assertTrue(o["generation_gate"]["allowed"], tid)


class Temporal(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.r = raiz_temporal(Path(self._td.name))

    def tearDown(self):
        self._td.cleanup()

    def test_el_par_lo_fija_la_decision_aunque_la_evidencia_ofrezca_2026(self):
        ev = self.r / EVIDENCIA
        datos = json.loads(ev.read_text(encoding="utf-8"))
        ev.unlink()
        datos["checks"]["population_by_section"]["available_years"].append(2026)
        datos["checks"]["population_by_section"]["latest_available_year"] = 2026
        ev.write_text(json.dumps(datos), encoding="utf-8")
        fila = {r["territory_id"]: r for r in validate_matrix(self.r)}["nac42"]
        self.assertEqual(fila["territorial"]["population_selected_year"], 2025)

    def test_sin_la_decision_en_la_politica_no_se_admite(self):
        m = yaml.safe_load((self.r / MATRIZ).read_text(encoding="utf-8"))
        del m["population_section_policy"]["territorial_reference_decisions"]
        (self.r / MATRIZ).write_text(yaml.safe_dump(m, allow_unicode=True, sort_keys=False), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "no autorizada"):
            validate_matrix(self.r)

    def test_escribir_sigue_exigiendo_los_contratos_2026(self):
        p = subprocess.run([sys.executable, str(ROOT / "motor/herramientas/vigente_congreso_2026.py"), "--escribir",
                            "--root-dir", str(self.r)], capture_output=True, text=True, cwd=ROOT)
        # T-594: con las filas en 2026 marcadas como pendientes, `--escribir` quitaría la marca y exige los contratos 2026:
        # sin ellos sale con código 3. Además, las dos opciones son excluyentes.
        self.assertEqual(p.returncode, 3, p.stderr)
        self.assertIn("faltan 52 contratos 2026", p.stderr + p.stdout)
        q = subprocess.run([sys.executable, str(ROOT / "motor/herramientas/vigente_congreso_2026.py"), "--escribir",
                            "--solo-filas", "--root-dir", str(self.r)], capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(q.returncode, 2)


class ElectoralSinContratos(unittest.TestCase):
    def test_la_03_se_para_con_mensaje_claro(self):
        from herramientas import fuente_infoelectoral_mesas as fim
        with tempfile.TemporaryDirectory() as td:  # sin la marca de pendiente (T-594) y sin contrato
            r = Path(td)
            (r / "motor/configuracion").mkdir(parents=True)
            (r / "motor/configuracion/contratos_infoelectoral.yaml").write_bytes((ROOT / "motor/configuracion/contratos_infoelectoral.yaml").read_bytes())
            (r / "motor/configuracion/registro_electoral.yaml").write_text(
                (ROOT / "motor/configuracion/registro_electoral.yaml").read_text(encoding="utf-8").replace(", datos_oficiales: PENDIENTES}", "}"),
                encoding="utf-8")
            with self.assertRaises(fim.ContratoAusente) as cm:
                fim.resolve(election_id="congreso_soria_2026-11-29", territory_id="nac42",
                            election_date="2026-11-29", root_dir=r)
        self.assertIsInstance(cm.exception, KeyError)
        self.assertIn("CONTRATO_INFOELECTORAL_AUSENTE: congreso_soria_2026-11-29", str(cm.exception))


if __name__ == "__main__":
    unittest.main()

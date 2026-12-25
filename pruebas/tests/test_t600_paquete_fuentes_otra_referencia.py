"""T-600 — un paquete de fuentes territoriales de otra referencia temporal no se reutiliza, y «Solo comprobar» lo detecta.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.2 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: archivo/legacy/tests/test_t600_paquete_fuentes_otra_referencia_v1.0.1_20261218.py
ANTERIOR (1.0.1): archivo/legacy/tests/test_t600_paquete_fuentes_otra_referencia_v1.0.0_20261202.py
CAMBIOS: 1.0.2 M-A8-05 (auditoría 18-12-2026): marca «# foto: 2026-12-18 motivo» en las funciones que el guardián T-728 listaba en foto_vivo_pendientes.json (caducaba el 2027-01-15); sin cambio de lógica de las aserciones.
CAMBIOS 1.0.1 (T-637): el cierre de Tarragona (P00 46776024414, 592d78b3) dejó nac43 en 2025 en main. Los casos de nac43
  parten de su `preparation_evidence` de 2023 (literal de main antes del cierre, run 43788811870) en una copia temporal, y
  el barrido de las 52 admite las dos situaciones legítimas (pendiente: rechazo del paquete de 2023; regenerada: paquete
  de 2025), nunca la reutilización de un paquete de 2023.
QUÉ PRUEBA: con D-236 (población y seccionado de 2025), el preflight de P10 deja de ofrecer los paquetes de 2023 de las
  52 provincias (run 46592953095, Tarragona: los bajaba y abortaba con exit 2) y los prepara de nuevo; un paquete de 2025
  verificado sí se reutiliza; la comprobación de campaña marca el caso (ámbar si se prepara de nuevo, rojo y parada si se
  fuera a reutilizar). Valores esperados literales. Los tests no escriben en el repositorio: copias temporales.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
from herramientas import campana_estado as ce  # noqa: E402
from herramientas import preflight_preparacion_fuente as pf  # noqa: E402
import legislatura_vigente as lv  # noqa: E402

NAC = [f"nac{i:02d}" for i in range(1, 53)]
AUT = [f"aut{i:02d}" for i in range(1, 20)]


# T-637: `preparation_evidence` de nac43 en main antes del cierre de Tarragona (592d78b3^), literal.
EVIDENCIA_2023_NAC43 = {
    "run_id": 43788811870, "artifact_name": "ddd-source-package-nac43-2025-43788811870",
    "artifact_sha256": "5174b3168e13504c903fcc4af736ed624fb2a068965fd699f8518ff6126620b8",
    "package_sha256": "39e68085a35ac7c4462d05d8c5960eb8dcaf0ab4cd36350153237f5954ee0608",
    "receipt_path": "motor/territorios/nac43/evidencia/fuentes_territoriales/2025/d12abc836856bbc046e1f255d710db720329aa8cc465edb0e6983bdd75ca7cae/43788811870/receipt.json",
    "territorial_identity_sha256": "d12abc836856bbc046e1f255d710db720329aa8cc465edb0e6983bdd75ca7cae",
    "compatibility_report_sha256": "88d633ac2f9eea7b0eb6448693dbde959499453e46382d4bdcb48b2fd2151236",
    "compatibility_identity_sha256": "a1f22be080fa0b3e66cd9138e5bdd58d6c8d60d0dead1ec9c7356d7df3282bb9",
    "compatibility_report_member": "compatibilidad_poblacion_seccionado.json",
    "population_year": 2023, "section_year": 2023, "source_commit": "acb3c4d0e217da69699c72125693e359c0c882db",
}


class PreflightTerritorial(unittest.TestCase):
    def test_las_52_provincias_no_reutilizan_el_paquete_de_2023(self):
        for tid in NAC:
            with self.subTest(territorio=tid):
                r = pf.preflight(ROOT, "territorial", tid, "2025")
                self.assertEqual((r["population_year"], r["section_year"]), (2025, 2025))
                if r["registered"]:  # ya regenerada por su campaña: el paquete ofrecido es de 2025 (años de arriba)
                    self.assertTrue(r["artifact_name"].startswith(f"ddd-source-package-{tid}-2025-"))
                    self.assertNotIn("rejected_reason", r)
                    continue
                self.assertIsNone(r["run_id"])
                self.assertEqual((r["rejected_reason"], r["package_population_year"], r["package_section_year"]),
                                 ("REFERENCIA_TEMPORAL_DISTINTA", 2023, 2023))
                self.assertTrue(r["rejected_artifact_name"].startswith(f"ddd-source-package-{tid}-2025-"))

    def test_las_autonomicas_no_cambian(self):
        for tid in AUT:
            with self.subTest(territorio=tid):
                self.assertNotEqual(pf.preflight(ROOT, "territorial", tid, "2025").get("rejected_reason"),
                                    "REFERENCIA_TEMPORAL_DISTINTA")

    # foto: 2026-12-18 copia en tmp del catálogo con evidencia sintética de nac43 (run 900): 2025 es la edición del caso, no un cierre
    def test_un_paquete_de_2025_verificado_se_reutiliza(self):
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            shutil.copytree(ROOT / "motor/configuracion", r / "motor/configuracion")
            (r / "motor/territorios/nac43/config").mkdir(parents=True)
            shutil.copyfile(ROOT / "motor/territorios/nac43/config/fuentes_oficiales.yaml", r / "motor/territorios/nac43/config/fuentes_oficiales.yaml")
            cat_path = r / "motor/configuracion/catalogo_preparacion.yaml"
            cat = yaml.safe_load(cat_path.read_text(encoding="utf-8"))
            ev = next(t for t in cat["territories"] if t["territory_id"] == "nac43")["editions"]["2025"]["preparation_evidence"]
            ev.update(run_id=900, artifact_name="ddd-source-package-nac43-2025-900", artifact_sha256="a" * 64,
                      population_year=2025, section_year=2025)
            cat_path.write_text(yaml.safe_dump(cat, allow_unicode=True, sort_keys=False), encoding="utf-8")
            out = pf.preflight(r, "territorial", "nac43", "2025")
        self.assertEqual((out["registered"], out["run_id"], out["artifact_name"], out["population_year"], out["section_year"]),
                         (True, 900, "ddd-source-package-nac43-2025-900", 2025, 2025))
        self.assertNotIn("rejected_reason", out)

    def test_la_cli_que_usa_p10_tampoco_lo_ofrece(self):
        with tempfile.TemporaryDirectory() as td:
            r = raiz_con_evidencia(Path(td), EVIDENCIA_2023_NAC43)
            p = subprocess.run([sys.executable, str(ROOT / "motor/herramientas/preflight_preparacion_fuente.py"), "--root-dir", str(r),
                                "--kind", "territorial", "--territory", "nac43", "--edition", "2025"],
                               capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        self.assertEqual((out["registered"], out["rejected_artifact_name"]),
                         (False, "ddd-source-package-nac43-2025-43788811870"))


class SoloComprobar(unittest.TestCase):
    def test_tarragona_se_detecta(self):  # en main salía en verde (run 46592720001)
        with tempfile.TemporaryDirectory() as td:
            fila = ce.comprobar("nac43", "vigente", root=raiz_con_evidencia(Path(td), EVIDENCIA_2023_NAC43))["territorios"][0]
        self.assertEqual((fila["territorio"], fila["color"], fila["causas"]), ("nac43", "ámbar", ["PAQUETE_FUENTES_OTRA_REFERENCIA"]))

    def test_si_se_fuera_a_reutilizar_se_para(self):
        ofrecido = {"registered": True, "population_year": 2025, "section_year": 2025}  # lo que el preflight de main anunciaba
        with mock.patch.object(pf, "preflight", return_value=ofrecido), tempfile.TemporaryDirectory() as td:
            s = ce.comprobar("nac43", "vigente", root=raiz_con_evidencia(Path(td), EVIDENCIA_2023_NAC43))
        self.assertEqual((s["territorios"][0]["color"], s["territorios"][0]["causas"]), ("rojo", ["PAQUETE_FUENTES_REFERENCIA_INCOHERENTE"]))
        self.assertEqual((s["lanzable"], s["lanzados"], s["bloqueos"]), (False, [], ["NINGUN_TERRITORIO_LANZABLE"]))


def raiz_con_evidencia(td: Path, cambios: dict, quitar=(), recibo: str | None = None) -> Path:
    """Copia temporal (sin enlaces) de motor/configuracion/ y de la declaración de nac43, con su preparation_evidence cambiada."""
    shutil.copytree(ROOT / "motor/configuracion", td / "motor/configuracion")
    (td / "motor/territorios/nac43/config").mkdir(parents=True)
    shutil.copyfile(ROOT / "motor/territorios/nac43/config/fuentes_oficiales.yaml", td / "motor/territorios/nac43/config/fuentes_oficiales.yaml")
    cat_path = td / "motor/configuracion/catalogo_preparacion.yaml"
    cat = yaml.safe_load(cat_path.read_text(encoding="utf-8"))
    ev = next(t for t in cat["territories"] if t["territory_id"] == "nac43")["editions"]["2025"]["preparation_evidence"]
    for k in quitar:
        ev.pop(k, None)
    ev.update(cambios)
    if recibo is not None:
        (td / "recibo.json").write_text(recibo, encoding="utf-8")
        ev["receipt_path"] = "recibo.json"
    cat_path.write_text(yaml.safe_dump(cat, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return td


class FallaCerrado(unittest.TestCase):
    """Sin años acreditados del paquete, nunca se toman los de la declaración (revisión de #1131)."""

    CASOS = {
        "años ausentes y sin recibo": dict(cambios={"receipt_path": "no_existe.json"}, quitar=("population_year", "section_year")),
        "valor no numérico": dict(cambios={"population_year": "dos mil veinticinco", "section_year": 2025}),
        "recibo corrupto": dict(cambios={}, quitar=("population_year", "section_year"), recibo="{no es json"),
        "recibo sin años": dict(cambios={}, quitar=("population_year", "section_year"), recibo='{"population_year": null}'),
    }

    def test_el_preflight_no_ofrece_el_paquete(self):
        for nombre, caso in self.CASOS.items():
            with self.subTest(caso=nombre), tempfile.TemporaryDirectory() as td:
                out = pf.preflight(raiz_con_evidencia(Path(td), **caso), "territorial", "nac43", "2025")
                self.assertEqual((out["registered"], out["run_id"], out["rejected_reason"]),
                                 (False, None, "REFERENCIA_TEMPORAL_NO_ACREDITADA"))

    def test_solo_comprobar_da_ambar(self):
        for nombre, caso in self.CASOS.items():
            with self.subTest(caso=nombre), tempfile.TemporaryDirectory() as td:
                fila = ce.comprobar("nac43", "vigente", root=raiz_con_evidencia(Path(td), **caso))["territorios"][0]
                self.assertEqual((fila["color"], fila["causas"]), ("ámbar", ["PAQUETE_FUENTES_SIN_REFERENCIA"]))

    def test_excepcion_del_preflight_da_rojo(self):
        for exc in (ValueError("registro incoherente"), OSError("sin disco"), SystemExit(2), KeyError("x")):
            with self.subTest(excepcion=repr(exc)), mock.patch.object(pf, "preflight", side_effect=exc):
                s = ce.comprobar("nac43", "vigente")
            self.assertEqual((s["territorios"][0]["color"], s["territorios"][0]["causas"]), ("rojo", ["PAQUETE_FUENTES_ILEGIBLE"]))
            self.assertFalse(s["lanzable"])

    def test_paquete_ofrecido_sin_anios_legibles_da_rojo(self):
        ofrecido = {"registered": True, "population_year": 2025, "section_year": 2025}
        with tempfile.TemporaryDirectory() as td, mock.patch.object(pf, "preflight", return_value=ofrecido):
            r = raiz_con_evidencia(Path(td), **self.CASOS["valor no numérico"])
            fila = ce.comprobar("nac43", "vigente", root=r)["territorios"][0]
        self.assertEqual((fila["color"], fila["causas"]), ("rojo", ["PAQUETE_FUENTES_REFERENCIA_INCOHERENTE"]))


class PlanEnSecoTarragona(unittest.TestCase):
    # foto: 2026-12-18 edición del proyecto 2025 (decisión del propietario D-231/D-236): el plan real de Tarragona (nac43), con fecha fijada, usa población y sección 2025; cambia solo por decisión
    def test_nac43_limpio(self):
        fila = lv.build_plan(lv.load_config(ROOT), "provincias", ["Congreso Tarragona"], False, {}, root=ROOT,
                             today=date(2026, 12, 1))["territorios"][0]
        self.assertEqual((fila["territory_id"], fila["accion"], fila["publicar"]), ("nac43", "solo_mapas", False))
        p = subprocess.run([sys.executable, "-m", "herramientas.resolver_ejecucion_completa", "--territory", "nac43", "--edition",
                            "2025", "--execution-mode", "from_start", "--root-dir", str(ROOT),
                            "--catalog", str(ROOT / "motor/configuracion/catalogo_preparacion.yaml")],
                           capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(p.returncode, 0, p.stderr[-400:])
        o = json.loads(p.stdout)
        self.assertEqual((o["population_year"], o["section_year"]), (2025, 2025))
        self.assertTrue(o["run_prepare_territorial"] and o["run_generate"] and o["generation_gate"]["allowed"])


if __name__ == "__main__":
    unittest.main()

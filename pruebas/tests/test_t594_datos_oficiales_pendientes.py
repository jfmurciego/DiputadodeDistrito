"""T-594 — elección de 2026 registrada con «datos oficiales pendientes»: tres cerrojos, plan en seco y tolerancia.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.3 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 1.0.3 M-A8-05 (auditoría 18-12-2026): marca «# foto: 2026-12-18 motivo» en las funciones que el guardián T-728 listaba en foto_vivo_pendientes.json (caducaba el 2027-01-15); sin cambio de lógica de las aserciones.
CAMBIOS: 1.0.2 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
CAMBIOS 1.0.1: T-591a-3c: se retira `lanzar` de legislatura_vigente (solo lo usaba el Gestor, T-591a-2); sus aserciones, con su gemelo en la P00.
ANTERIOR: archivo/legacy/tests/test_t594_datos_oficiales_pendientes_v1.0.2_20261218.py
ANTERIOR (1.0.2): archivo/legacy/tests/test_t594_datos_oficiales_pendientes_v1.0.0_20261130.py
QUÉ PRUEBA (D-237, diseño de T-593): el Gestor solo ofrece rehacer los mapas, sin publicar; la carga de resultados se
  para sin leer contratos, descargar ni escribir; la publicación rechaza el producto; el plan en seco de «solo los mapas»
  en Soria, Cádiz y Madrid (2025/2025, sin parte electoral); la tolerancia aprobada del contraste de población (D-236 B).
  Los tests no escriben en el repositorio: trabajan sobre copias en directorios temporales. Valores esperados literales.
"""
from __future__ import annotations

import csv
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import legislatura_vigente as lv  # noqa: E402
from herramientas import evaluar_publicacion_visor as epv  # noqa: E402
from herramientas import fuente_infoelectoral_mesas as fim  # noqa: E402

HOY = date(2026, 11, 30)
SORIA_CADIZ_MADRID = {"nac42": "Congreso Soria", "nac11": "Congreso Cádiz", "nac28": "Congreso Madrid"}
CONTRASTE = ROOT / "motor/configuracion/contraste_poblacion_seccion_2025_rd1117.csv"
RD1117 = ROOT / "motor/configuracion/poblacion_oficial_provincias_2025-01-01.csv"


def _filas(path: Path) -> list[dict]:
    return list(csv.DictReader(l for l in path.read_text(encoding="utf-8").splitlines() if not l.startswith("#")))


def plan_00(tid: str) -> dict:
    p = subprocess.run([sys.executable, "-m", "herramientas.resolver_ejecucion_completa", "--territory", tid, "--edition",
                        "2025", "--execution-mode", "from_start", "--root-dir", str(ROOT),
                        "--catalog", str(ROOT / "motor/configuracion/catalogo_preparacion.yaml")],
                       capture_output=True, text=True, cwd=ROOT)
    assert p.returncode == 0, p.stderr[-400:]
    return json.loads(p.stdout)


class CerrojoGestor(unittest.TestCase):
    def test_solo_los_mapas_sin_publicar_para_las_52(self):
        p = lv.build_plan(lv.load_config(ROOT), "nacional", [], False, {}, root=ROOT, today=HOY, publicar=True)
        self.assertEqual(p["acciones"], {"solo_mapas": 52})
        self.assertFalse({"publicar", "reutilizar", "nada"} & set(p["acciones"]))
        self.assertEqual({t["publicar"] for t in p["territorios"]}, {False})

    # T-591a-3c: retirado `CerrojoGestor.test_la_00_se_lanza_solo_territorial_y_sin_publicar` (función retirada con el Gestor (T-591a-2, #1148): `legislatura_vigente lanzar` solo lo ejecutaba el Gestor; el lanzamiento es «Comprobar y lanzar» de P00 Campaña; gemelo de «solo los mapas»: tests.test_t613_funciones_p00.TerritorialOnlyP00 (alcance territorial, sin P12 ni P30)).


class CerrojoCargaDeResultados(unittest.TestCase):
    def test_la_03_se_para_sin_leer_contratos_ni_escribir(self):
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            (r / "motor/configuracion").mkdir(parents=True)
            shutil.copyfile(ROOT / "motor/configuracion/registro_electoral.yaml", r / "motor/configuracion/registro_electoral.yaml")
            antes = sorted(p.relative_to(r) for p in r.rglob("*"))  # sin contratos: si los leyera, fallaría de otro modo
            out = r / "contrato.json"
            p = subprocess.run([sys.executable, str(ROOT / "motor/herramientas/fuente_infoelectoral_mesas.py"), "resolve",
                                "--root-dir", str(r), "--election-id", "congreso_soria_2026-11-29", "--territory-id", "nac42",
                                "--election-date", "2026-11-29", "--output", str(out)], capture_output=True, text=True, cwd=r)
            self.assertEqual(p.returncode, 4, p.stderr)
            self.assertIn("DATOS_OFICIALES_PENDIENTES: congreso_soria_2026-11-29", p.stdout)
            self.assertFalse(out.exists())
            self.assertEqual(sorted(p.relative_to(r) for p in r.rglob("*")), antes)
            with self.assertRaises(fim.DatosOficialesPendientes):
                fim.resolve(election_id="congreso_madrid_2026-11-29", territory_id="nac28", election_date="2026-11-29", root_dir=r)

    def test_sin_registro_legible_falla_cerrado(self):
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            (r / "motor/configuracion").mkdir(parents=True)
            shutil.copyfile(ROOT / "motor/configuracion/contratos_infoelectoral.yaml", r / "motor/configuracion/contratos_infoelectoral.yaml")
            with self.assertRaisesRegex(fim.DatosOficialesPendientes, "registro electoral ilegible"):
                fim.resolve(election_id="congreso_huesca_2023-07-23", territory_id="nac22", election_date="2023-07-23", root_dir=r)
            (r / "motor/configuracion/registro_electoral.yaml").write_text("territories: [\n", encoding="utf-8")
            with self.assertRaisesRegex(fim.DatosOficialesPendientes, "registro electoral ilegible"):
                fim.resolve(election_id="congreso_huesca_2023-07-23", territory_id="nac22", election_date="2023-07-23", root_dir=r)

    def test_una_eleccion_con_datos_sigue_resolviendo_su_contrato(self):
        c = fim.resolve(election_id="congreso_huesca_2023-07-23", territory_id="nac22", election_date="2023-07-23", root_dir=ROOT)
        self.assertEqual(c["territory_id"], "nac22")


class CerrojoPublicacion(unittest.TestCase):
    def evaluar(self, registro: Path) -> dict:
        with tempfile.TemporaryDirectory() as td:
            prod = Path(td) / "prod"
            prod.mkdir()
            (prod / "production_status.json").write_text(json.dumps({"run_id": "production-900-1", "territory_id": "nac28"}))
            reg = Path(td) / "viewer-results.json"
            reg.write_text(json.dumps({"results": [{"kind": "canonical_m08", "run_id": "900", "territory_id": "nac28",
                                                    "viewer_path": "mapas/nac28.geojson"}]}))
            return epv.evaluate_publication(requested_run_id="900", production_root=prod, registry_path=reg,
                                            phase="source", territory_id="nac28", election_registry=registro)

    def test_rechaza_el_producto_de_una_eleccion_pendiente(self):
        out = self.evaluar(ROOT / "motor/configuracion/registro_electoral.yaml")
        self.assertEqual(out["status"], "BLOCK")
        self.assertIn("ELECCION_CON_DATOS_OFICIALES_PENDIENTES", out["reasons"])

    def test_sin_registro_legible_falla_cerrado(self):
        with tempfile.TemporaryDirectory() as td:
            roto = Path(td) / "registro.yaml"
            roto.write_text("territories: [\n", encoding="utf-8")
            for registro in (Path(td) / "no_existe.yaml", roto):
                out = self.evaluar(registro)
                self.assertEqual(out["status"], "BLOCK")
                self.assertIn("REGISTRO_ELECTORAL_ILEGIBLE", out["reasons"])

    def test_con_el_registro_de_2023_la_misma_ejecucion_se_acredita(self):
        out = self.evaluar(ROOT / "pruebas/tests/fixtures/t568_2023/registro_electoral.yaml")
        self.assertEqual((out["status"], out["reasons"]), ("READY", []))


class PlanEnSecoSoloLosMapas(unittest.TestCase):
    # foto: 2026-12-18 edición del proyecto 2025 (decisión del propietario D-231/D-236): el plan de Soria, Cádiz y Madrid usa población y sección 2025; cambia solo por decisión
    def test_soria_cadiz_y_madrid(self):
        filas = lv.build_plan(lv.load_config(ROOT), "provincias", list(SORIA_CADIZ_MADRID.values()), False, {}, root=ROOT,
                              today=HOY)["territorios"]
        self.assertEqual({f["territory_id"]: (f["accion"], f["publicar"]) for f in filas},
                         {t: ("solo_mapas", False) for t in SORIA_CADIZ_MADRID})
        from herramientas._resolver_ejecucion_completa_core import resolve_publication_mode
        for tid in SORIA_CADIZ_MADRID:
            o = plan_00(tid)
            self.assertEqual((o["population_year"], o["section_year"]), (2025, 2025), tid)
            self.assertTrue(o["run_prepare_territorial"] and o["run_generate"] and o["generation_gate"]["allowed"], tid)
            self.assertEqual(resolve_publication_mode(o, "territorial_only", root_dir=ROOT), "territorial_only")


class ToleranciaDelContraste(unittest.TestCase):
    """D-236 B con la tolerancia aprobada: secciones = total provincial INE 2025 exacto; |INE − RD| ≤ 1,5 % y ≤ 0,1 % España."""

    def test_huella_del_decreto_citada(self):
        cabecera = CONTRASTE.read_text(encoding="utf-8")
        self.assertIn("c557f3932692291d19956e05748ca5f0aeaeeb5947bf56eeacc361bd11ae3d69", cabecera)
        self.assertEqual(len(hashlib.sha256(RD1117.read_bytes()).hexdigest()), 64)

    def test_las_52_diferencias_dentro_de_la_tolerancia(self):
        filas = _filas(CONTRASTE)
        rd = {f["codigo"]: int(f["poblacion"]) for f in _filas(RD1117)}
        self.assertEqual(len(filas), 52)
        ine_total = rd_total = 0
        for f in filas:
            ine, secc, oficial = (int(f["poblacion_65034_provincia_2025"]), int(f["poblacion_65034_suma_secciones_2025"]),
                                  int(f["poblacion_rd1117_2025"]))
            self.assertEqual(oficial, rd[f["codigo"]], f["codigo"])  # la cifra del decreto, del fichero del BOE
            self.assertEqual(secc, ine, f["codigo"])
            self.assertEqual(int(f["diferencia_65034_menos_rd"]), ine - oficial, f["codigo"])
            self.assertLessEqual(abs(Fraction(ine - oficial, oficial)), Fraction(15, 1000), f["codigo"])
            ine_total += ine
            rd_total += oficial
        self.assertEqual((ine_total, rd_total), (49128297, 49114494))
        self.assertLessEqual(abs(Fraction(ine_total - rd_total, rd_total)), Fraction(1, 1000))


if __name__ == "__main__":
    unittest.main()

"""T-86: legislatura vigente (71 territorios con fuente) y plan/lanzamiento del Gestor de Campañas.

VERSIÓN: 1.2.6 · FECHA: 2026-12-01
CAMBIOS: 1.2.6 (T-754): D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
CAMBIOS 1.2.4: T-591a-3c: se retira `lanzar` de legislatura_vigente (solo lo usaba el Gestor, T-591a-2); sus aserciones, con su gemelo en la P00.
CAMBIOS 1.2.3: T-586, la vigente del Congreso es la elección del 29-11-2026; el plan del Gestor se prueba sobre la vigente
  de 2023 congelada (pruebas/tests/fixtures/t568_2023), cuyos estados y runs son conocidos.
CAMBIOS 1.2.5 (T-730): marca «# foto» / copia congelada.
ANTERIOR: archivo/legacy/tests/test_legislatura_vigente_v1.2.4_20261205.py
CAMBIOS 1.2.1: T-215, títulos simulados de la 05 y la 06 con los nombres v5; un run en curso con el título viejo de la 00 cuenta.
CAMBIOS 1.2.0: T-105, relevo con «@auto» para los iniciados, ensemble tras publicar y formulario 2.0 (D-22).
CAMBIOS 1.1.0: T-102, los 49 gemelos Congreso 350 van aparte (ámbito congreso_350); siguen 71 de la legislatura.
CAMBIOS 1.2.2 (T-220): ids de territorio nuevos de la tabla maestra (aut01…nac52, D-61); el id viejo se lee vía ddd_core.territorio_ids.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import legislatura_vigente as lv  # noqa: E402
from herramientas.rutas_logicas import raiz_motor  # noqa: E402

WF = ROOT / ".github/workflows/p00-campana.yml"  # T-591a-2: antes gestor-campanas.yml


class Configuracion(unittest.TestCase):
    def setUp(self):
        self.cfg = lv.load_config(ROOT)

    def test_coincide_con_las_fuentes(self):
        self.assertEqual((ROOT / lv.CONFIG).read_text(encoding="utf-8"), lv.dump_config(lv.build_config(ROOT)))
        for path, sha in self.cfg["fuentes"].items():
            self.assertEqual(lv._sha(raiz_motor(ROOT) / path), sha, path)

    def test_71_territorios_52_nacionales_19_autonomicas(self):
        rows = [r for r in self.cfg["territorios"] if r["ambito"] != lv.VARIANT]
        self.assertEqual(len(rows), 71)
        self.assertEqual(self.cfg["totales"][lv.VARIANT], 49)
        self.assertEqual(len({r["territory_id"] for r in rows}), 71)
        self.assertEqual(sum(r["ambito"] == "nacional" for r in rows), 52)
        self.assertEqual(sorted(r["codigo"] for r in rows if r["ambito"] == "autonómica"),
                         [f"{i:02d}" for i in range(1, 20)])

    def test_fechas_y_claves_de_los_ficheros_con_fuente(self):
        registry = yaml.safe_load((raiz_motor(ROOT) / lv.REGISTRY).read_text(encoding="utf-8"))["territories"]
        prep = {t["territory_id"]: t for t in
                yaml.safe_load((raiz_motor(ROOT) / lv.PREPARATION).read_text(encoding="utf-8"))["territories"]}
        for r in self.cfg["territorios"]:
            self.assertEqual(r["fecha"], str(registry[r["territory_id"]]["election_date"]), r["territory_id"])
            self.assertEqual(r["fecha"], str(prep[r["territory_id"]]["election_date"]), r["territory_id"])
            self.assertTrue(r["clave"].endswith(r["fecha"].replace("-", "")))
            self.assertNotEqual(r["fuente_resultados"], "sin fuente", r["territory_id"])
        nac = [r for r in self.cfg["territorios"] if r["ambito"] == "nacional"]
        self.assertEqual({r["fecha"] for r in nac}, {"2026-11-29"})  # T-586 (vía b)
        self.assertEqual(self.cfg["nacional"]["escanos_oficiales"]["boe"], "BOE-A-2023-18907")

    # T-591a-3c: retirado `Configuracion.test_selector_existe_en_el_00` (función retirada con la 00: `selector_00` solo servía para lanzar la 00 por su selector; la P00 recibe códigos).


class Plan(unittest.TestCase):
    def setUp(self):
        # Vigente de 2023 congelada: los runs y publicaciones del repositorio son de esa elección.
        self.cfg = yaml.safe_load((ROOT / "pruebas/tests/fixtures/t568_2023/legislatura_vigente.yaml").read_text(encoding="utf-8"))

    def plan(self, ambito="legislatura completa", tokens=(), forzar=False, running=None):
        return lv.build_plan(self.cfg, ambito, list(tokens), forzar, running or {}, ROOT, date(2026, 11, 7))

    def test_ambitos(self):
        self.assertEqual(self.plan()["count"], 71)
        self.assertEqual(self.plan("nacional")["count"], 52)
        self.assertEqual(self.plan("autonómicas")["count"], 19)
        self.assertEqual([r["territory_id"] for r in self.plan("comunidad", ["Aragón"])["territorios"]], ["aut02"])
        self.assertEqual([r["territory_id"] for r in self.plan("comunidad", ["2"])["territorios"]], ["aut02"])
        self.assertEqual([r["territory_id"] for r in self.plan("provincias", ["HU", "50", "Teruel"])["territorios"]],
                         ["nac22", "nac44", "nac50"])
        with self.assertRaises(lv.GestorError):
            self.plan("provincias")
        with self.assertRaises(lv.GestorError):
            self.plan("comunidad", ["Aragón", "Cantabria"])
        with self.assertRaises(lv.GestorError):
            self.plan("provincias", ["Aragón"])

    def test_acciones(self):
        rows = {r["territory_id"]: r for r in self.plan()["territorios"]}
        self.assertEqual(set(r["accion"] for r in rows.values()) - {"nada", "publicar", "reutilizar",
                                                                      "desde_el_principio"}, set())
        for r in rows.values():
            self.assertEqual(r["accion"] == "nada", r["estado"] == "PUBLICADO", r["territory_id"])
        self.assertEqual(rows["nac22"]["accion"], "nada")  # M08 publicado
        forced = self.plan("provincias", ["HU"], forzar=True)["territorios"][0]
        self.assertEqual(forced["accion"], "desde_el_principio")
        busy = self.plan("provincias", ["HU"], forzar=True, running={"Congreso Huesca": "9"})["territorios"][0]
        self.assertEqual((busy["accion"], busy["run_id"]), ("esperar", "9"))

    # foto: 2026-12-05 manifiestos sintéticos en tmp; 2026 son fechas inyectadas, no un cierre
    def test_estado_desde_manifiestos(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = root / "motor/territorios/x/evidencia/ejecuciones_completas"
            d.mkdir(parents=True)
            today = date(2026, 11, 7)
            self.assertEqual(lv.territory_state(root, "x", {}, today)["estado"], "SIN_PRODUCTO")
            (d / "1.json").write_text(json.dumps({"workflow_run_id": 1, "status": "FAILED",
                                                  "territorial_status": "CERTIFIED"}))
            self.assertEqual(lv.territory_state(root, "x", {}, today)["estado"], "TERRITORIAL_CERTIFICADO")
            (d / "2.json").write_text(json.dumps({"workflow_run_id": 2, "status": "SUCCESS",
                                                  "electoral_status": "COMPLETE", "generated_at": "2026-11-01T00:00:00Z"}))
            self.assertEqual(lv.territory_state(root, "x", {}, today), {"estado": "COMPLETO_SIN_PUBLICAR", "run_id": "2"})
            self.assertEqual(lv.territory_state(root, "x", {}, date(2026, 12, 1))["estado"], "COMPLETO_CADUCADO")
            viewer = {"products": [{"territory_id": "x", "kind": "canonical_m08", "run_id": "2"}]}
            self.assertEqual(lv.territory_state(root, "x", viewer, today)["estado"], "PUBLICADO")

    def test_markdown(self):
        md = lv.plan_markdown(self.plan("provincias", ["HU"]))
        self.assertIn("| 1 | ES-NAC-22-20230723 | Congreso Huesca | PUBLICADO |", md)


REGISTRO_VALIDO = {"status": "SUCCESS", "phases": [
    {"name": "02 · G", "validation_decision": "VALIDADO", "phase_decision": "PASS", "run_id": 1, "artifact": "a"},
    {"name": "04 · I", "validation_decision": "VALIDADO", "phase_decision": "PASS_WITH_EXCEPTIONS", "run_id": 1, "artifact": "b"}]}


# T-591a-3c: retirado `Lanzar` (función retirada con el Gestor (T-591a-2, #1148): `legislatura_vigente lanzar` solo lo ejecutaba el Gestor; el lanzamiento es «Comprobar y lanzar» de P00 Campaña; gemelos: tests._test_gestor_campana_core (P40 solo con el sha del cierre), test_t379_3_campana_concurrencia (un territorio apartado no hunde a los demás)).


class Workflow(unittest.TestCase):
    # T-591a-2: el Gestor (gestor-campanas.yml) se retira. Lo que sigue existiendo se comprueba contra la P00 nueva
    # (p00-campana.yml): el plan en seco por defecto («Solo comprobar», antes `solo_plan=true`) y la prueba en cada PR.
    # Se retiran, por función retirada sin uso en 30 días: el orden del formulario del Gestor (el de la P00 lo fija
    # test_t379_3_p00_yaml), `modo=gestor` y el job `preparar` del modo matriz, y el entorno `produccion` (sin efecto, D-127).
    def test_plan_en_seco_por_defecto_y_prueba_en_pr(self):
        data = yaml.safe_load(WF.read_text(encoding="utf-8"))
        disparos = data.get(True, data.get("on"))
        self.assertEqual(disparos["workflow_dispatch"]["inputs"]["modo"]["default"], "Solo comprobar")
        self.assertIn("pull_request", disparos)

    def test_generar_comprobar_coincide_con_sus_fuentes(self):
        # Antes lo ejecutaba el job «legislatura» del Gestor en cada campaña y en cada PR; ahora, la suite.
        r = subprocess.run([sys.executable, "motor/herramientas/legislatura_vigente.py", "generar", "--comprobar"], cwd=ROOT,
                           capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("coincide con sus fuentes", r.stdout)

if __name__ == "__main__":
    unittest.main()

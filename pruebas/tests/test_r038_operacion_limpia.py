"""Trinquetes R038 v1.1.0: interfaz productiva única dentro y fuera del contenedor."""
import os
from pathlib import Path
import subprocess
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"


class R038OperacionLimpia(unittest.TestCase):
    def test_workflows_territoriales_sustituidos_no_siguen_activos(self):
        retired = {
            "preparar-territorio.yml", "optimizar-territorio.yml",
            "consolidar-territorio.yml", "inventario-extremadura.yml",
            "auditar-topologia-extremadura.yml", "f104-extremadura-canonica.yml",
            "procedimiento-ddd.yml", "auditoria-integral-f1-40-controles.yml",
            "lote-autonomo-f1-auditoria-geojson.yml",
            "f106-cierre-complementario-f1.yml",
        }
        self.assertFalse(retired & {path.name for path in WORKFLOWS.glob("*.yml")})

    @unittest.skipIf(os.environ.get("DDD_SKIP_LEGACY_CHECK") == "1", "archivo/legacy/ no está en la imagen de pruebas (.dockerignore): se comprueba en el job guardian")
    def test_workflows_territoriales_sustituidos_estan_en_legacy(self):
        retired = {
            "preparar-territorio.yml", "optimizar-territorio.yml",
            "consolidar-territorio.yml", "inventario-extremadura.yml",
            "auditar-topologia-extremadura.yml", "f104-extremadura-canonica.yml",
            "procedimiento-ddd.yml", "auditoria-integral-f1-40-controles.yml",
            "lote-autonomo-f1-auditoria-geojson.yml",
            "f106-cierre-complementario-f1.yml",
        }
        for name in retired:
            self.assertTrue((ROOT / "archivo/legacy" / "workflows" / "r038" / name).is_file())

    def test_interfaz_productiva_cubre_m01_m08_y_protege_ejecucion(self):
        text = (WORKFLOWS / "p20-distritos.yml").read_text(encoding="utf-8")
        data = yaml.safe_load(text)
        raw_inputs = data[True]["workflow_dispatch"]["inputs"]
        # T-377 (D-139): botón P20 con códigos y «empezar de cero»; los modos viejos se traducen en la matriz.
        self.assertEqual(list(raw_inputs), ["territorio", "empezar_de_cero"])  # D-148
        self.assertIn("execution_mode='Ejecutar desde el principio'; else execution_mode='Reutilizar progreso existente'", text)
        self.assertNotIn("product", raw_inputs)
        self.assertNotIn("publish_result", raw_inputs)
        self.assertNotIn("confirmar_ejecucion", raw_inputs)
        self.assertNotIn("execution_authorization:", raw_inputs)
        self.assertNotIn("ensemble_promotion_authorization:", text)
        self.assertNotIn("operation:", raw_inputs)
        self.assertNotIn("from_stage:", raw_inputs)
        self.assertNotIn("to_stage:", raw_inputs)
        self.assertNotIn("checkpoint_run_id:", raw_inputs)
        self.assertIn("${{ inputs.territory_id }}", text)
        self.assertIn("needs.entrada.outputs.params", text)  # T-377: el motor va dentro (antes llamaba al reutilizable)
        routes = (ROOT / "motor/herramientas" / "resolver_producto_produccion.py").read_text(encoding="utf-8")
        self.assertIn('"Distritos":{"to_stage":"M06"', routes)
        self.assertIn('"Resultados electorales":{"to_stage":"M08","checkpoint_policy":"require_m06"', routes)
        self.assertIn('"Ambos":{"to_stage":"M08"', routes)
        self.assertIn("execution_authorization=EXECUTE_WITH_EXPLICIT_USER_AUTHORIZATION", text)  # job `entrada`
        self.assertNotIn("publish_result:", text)

    def test_lanzador_shell_compila(self):
        result = subprocess.run(
            ["bash", "-n", str(ROOT / "operacion/procedimiento.sh")],
            text=True, capture_output=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


    def test_publicacion_es_un_proceso_independiente(self):
        generation = (WORKFLOWS / "p20-distritos.yml").read_text(encoding="utf-8")
        electoral = (WORKFLOWS / "p30-resultados-electorales.yml").read_text(encoding="utf-8")
        viewer = (WORKFLOWS / "p40-publicacion.yml").read_text(encoding="utf-8")
        manual = (WORKFLOWS / "p40-publicacion.yml").read_text(encoding="utf-8")
        self.assertNotIn('publish_result:', generation)
        self.assertNotIn('publish_result:', electoral)
        self.assertNotIn("p40-publicacion.yml", electoral)
        self.assertIn("workflow_call:", viewer)
        self.assertIn("group: ddd-pages-prod", viewer)
        self.assertIn("cancel-in-progress: false", viewer)
        self.assertIn("workflow_dispatch:", manual)  # T-372: botón y publicador en el mismo fichero
        self.assertIn("workflow_call:", manual)

    def test_no_queda_el_formulario_g10_sustituido(self):
        self.assertFalse((WORKFLOWS / "g10-ejecutar-tramo-certificado.yml").exists())

    @unittest.skipIf(os.environ.get("DDD_SKIP_LEGACY_CHECK") == "1", "archivo/legacy/ no está en la imagen de pruebas (.dockerignore): se comprueba en el job guardian")
    def test_formulario_g10_sustituido_esta_en_legacy(self):
        self.assertTrue((ROOT / "archivo/legacy/workflows/local_first/g10-ejecutar-tramo-certificado_v1.1.0.yml").exists())


if __name__ == "__main__":
    unittest.main()

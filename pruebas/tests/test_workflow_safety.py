"""
PROYECTO: Diputado de Distrito
PRUEBA: seguridad y gobierno de workflows
VERSIÓN: 1.4.0
FECHA: 2026-12-03
CAMBIO: T-707: la comprobación de legacy ausente (DDD_SKIP_LEGACY_CHECK=1) deja de salir en verde sin
comprobar nada: va en tests propios que se marcan skip con su motivo.
ANTERIOR: archivo/legacy/tests/test_workflow_safety_v1.3.0_20261203.py
"""
import os
from pathlib import Path
import unittest
import yaml

ROOT=Path(__file__).resolve().parents[2]
WORKFLOWS=ROOT/".github/workflows"

class WorkflowSafety(unittest.TestCase):
    ARCHIVED_MANUAL={
        "auditar-robustez-semillas-aragon.yml":"auditar-robustez-semillas-aragon_v1.1.0.yml",
        "regresion-m06-aragon.yml":"regresion-m06-aragon_v1.6.1.yml",
        "regresion-m06-castilla-y-leon.yml":"regresion-m06-castilla-y-leon_v1.3.0.yml",
    }
    SUSTITUIDOS={
        "_reutilizable-promocion-m01-m03.yml":"_reutilizable-promocion-m01-m03_v1.0.0.yml",
        "exportar-aragon-flourish.yml":"exportar-aragon-flourish_v1.1.0.yml",
        "publicar-sitio.yml":"publicar-sitio_v2.2.0.yml",
    }
    AUTOMATIC_ONLY={
        "p90-automatico.yml":{"push","pull_request","schedule","workflow_run"},
    }

    def test_pesados_archivados_y_ci_sin_boton_manual(self):
        archived=ROOT/"archivo/legacy/workflows/consolidacion-interfaz"
        for active in self.ARCHIVED_MANUAL:
            self.assertFalse((WORKFLOWS/active).exists(),active)

        for name,required in self.AUTOMATIC_ONLY.items():
            data=yaml.safe_load((WORKFLOWS/name).read_text(encoding="utf-8")) or {}
            triggers=data.get(True,data.get("on",{})) or {}
            trigger_names=set(triggers)
            self.assertNotIn("workflow_dispatch",trigger_names,name)
            self.assertTrue(required.issubset(trigger_names),name)

        viewer=yaml.safe_load((WORKFLOWS/"p40-publicacion.yml").read_text(encoding="utf-8")) or {}
        viewer_triggers=viewer.get(True,viewer.get("on",{})) or {}
        self.assertEqual(set(viewer_triggers),{"workflow_call","workflow_dispatch"})
        manual_inputs=viewer_triggers["workflow_dispatch"]["inputs"]
        self.assertEqual(set(manual_inputs),{"que_publicar","territorios","simular"})  # T-372: botón sin parámetros técnicos; escenario solo por workflow_call
        self.assertEqual(manual_inputs["que_publicar"]["type"],"choice")
        self.assertEqual(manual_inputs["que_publicar"]["options"],["Solo el sitio","Territorios","Volver a la anterior"])  # T-582
        self.assertEqual(manual_inputs["territorios"]["type"],"string")
        self.assertEqual(manual_inputs["simular"]["type"],"boolean")
        self.assertIs(manual_inputs["simular"]["default"],True)
        self.assertFalse({"scenario_id","scenario_strategy"}&set(viewer_triggers["workflow_call"]["inputs"]))  # T-377 (D-138): sin escenarios

    def test_retired_diagnostics_are_not_active_workflows(self):
        # 2026-10-31: diagnósticos, F10, pruebas y smokes retirados a archivo/legacy/workflows/retirados_20261031/.
        for name in (
            "diagnostico-eleccionesdb-grupo-a.yml",
            "diagnostico-fuentes-electorales-pendientes.yml",
            "verificar-cataluna-2024.yml",
            "adquirir-siel-andalucia-2026.yml",
        ):
            self.assertFalse((WORKFLOWS/name).exists(),name)
            self.assertTrue((ROOT/"archivo/legacy/workflows/retirados_20261031"/name).exists(),name)
        self.assertFalse(
            (WORKFLOWS/"verificar-registro-eleccionesdb.yml").exists(),
            "El registro de las doce elecciones se valida dentro del productor del snapshot; no mantener polling cruzado.",
        )
        self.assertFalse(
            (WORKFLOWS/"verificar-bloqueos-definitivos.yml").exists(),
            "Los provisionales y estados pendientes se verifican junto a la muestra SIEL; no duplicar descargas de red.",
        )



    def test_workflows_sustituidos_estan_archivados(self):
        expected=self.SUSTITUIDOS
        for active in expected:
            self.assertFalse((WORKFLOWS/active).exists())


    def _exigir_legacy(self,carpeta):
        """T-707: legacy ausente solo se admite en la imagen (DDD_SKIP_LEGACY_CHECK=1) y entonces el test se marca skip."""
        if carpeta.is_dir():
            return
        if os.environ.get("DDD_SKIP_LEGACY_CHECK")!="1":
            self.fail("legacy ausente fuera del entorno reproducible autorizado")
        self.skipTest("archivo/legacy/ no está en la imagen de pruebas (.dockerignore): se comprueba en el job guardian")

    def test_pesados_archivados_estan_en_legacy(self):
        archived=ROOT/"archivo/legacy/workflows/consolidacion-interfaz"
        self._exigir_legacy(archived)
        for historical in self.ARCHIVED_MANUAL.values():
            self.assertTrue((archived/historical).is_file(),historical)

    def test_workflows_sustituidos_estan_en_legacy(self):
        archived=ROOT/"archivo/legacy/workflows/cleanup_2026-09-14"
        self._exigir_legacy(archived)
        for historical in self.SUSTITUIDOS.values():
            self.assertTrue((archived/historical).is_file(),historical)

    def test_produccion_aplica_politica_geometrica_y_preserva_excepciones(self):
        state_builder=(ROOT/"motor/herramientas/estado_produccion.py").read_text(encoding="utf-8")
        self.assertIn('"PASS_WITH_EXCEPTIONS"', state_builder)
        self.assertIn("geometric_exceptions_causally_governed", state_builder)

    def test_unica_ejecucion_territorial_manual_es_interfaz_institucional(self):
        self.assertTrue((WORKFLOWS/"p20-distritos.yml").is_file())

    def test_orquestacion_no_expone_boton_manual_y_conserva_ci(self):
        self.assertFalse((WORKFLOWS/"g10-control.yml").exists())
        self.assertFalse((WORKFLOWS/"g10-operar-lote.yml").exists())


if __name__=="__main__":unittest.main()

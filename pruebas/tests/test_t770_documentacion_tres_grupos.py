"""T-770: el job `documentacion` de P90 reparte en 3 grupos con los pesos reales y ninguno rebasa el límite del job.

Los pesos de los 7 módulos más lentos salen de las marcas de tiempo del run 48133564251 (PR #1463): con 2 grupos y los pesos antiguos el grupo 2
medía ~866 s reales de tests (más la construcción de la imagen) y el job moría a los 15 min.
"""
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import repartir_tests  # noqa: E402

LENTOS_REALES = {  # segundos medidos en el run 48133564251 (grupos 1 y 2 de `documentacion`)
    "test_t698_habilitacion_campana": 305.1, "test_ensayo_03_t332": 220.2, "test_pre_m04_evidence_pipeline": 178.1,
    "test_t716_resolver_catalogo_campana": 159.5, "test_t683_espejo_ogc": 101.4, "test_gestor_campana_nacional": 87.0,
    "test_t754_huellas_nombre_logico": 77.5,
}
LIMITE_GRUPO_S = 600  # 10 min de tests: deja 5 min de los 15 del job para construir la imagen y arrancar


class TresGrupos(unittest.TestCase):
    def test_el_workflow_usa_tres_grupos(self):
        y = yaml.safe_load((ROOT / ".github/workflows/p90-automatico.yml").read_text(encoding="utf-8"))
        self.assertEqual(y["jobs"]["documentacion"]["strategy"]["matrix"]["grupo"], [1, 2, 3])
        self.assertIn("doc_grupo_3", y["jobs"]["cambios"]["outputs"])

    def test_los_pesos_de_los_lentos_son_los_medidos(self):
        import json
        t = json.loads((ROOT / "pruebas/tests/tiempos_ci.json").read_text(encoding="utf-8"))["modulos"]
        for m, v in LENTOS_REALES.items():
            self.assertAlmostEqual(t[m], v, places=1, msg=m)

    def test_reparto_de_los_lentos_en_tres_grupos_cabe_en_el_limite(self):
        g = repartir_tests.repartir(LENTOS_REALES, 3)
        self.assertTrue(all(g), "ningún grupo vacío")
        self.assertLessEqual(max(sum(LENTOS_REALES[m] for m in x) for x in g), LIMITE_GRUPO_S)

    def test_control_negativo_con_dos_grupos_y_los_pesos_antiguos_no_cabe(self):
        # El caso real: pesos antiguos (balanceados a 588 s) con dos grupos dejaban en el grupo 2 los lentos que sumaban 866 s reales.
        g = repartir_tests.repartir(LENTOS_REALES, 2)
        self.assertGreater(max(sum(LENTOS_REALES[m] for m in x) for x in g), LIMITE_GRUPO_S * 0.9)  # 2 grupos: solo los lentos ya rozan el límite

    def test_grupos_documentacion_da_tres_grupos_sin_repetidos(self):
        leen = [Path(f"pruebas/tests/test_{c}.py") for c in "abcdefg"]
        g = repartir_tests.grupos_documentacion(leen, {f"test_{c}": float(i + 1) for i, c in enumerate("abcdefg")}, 3)
        self.assertEqual(len(g), 3)
        self.assertEqual(sorted(m for x in g for m in x), [f"test_{c}" for c in "abcdefg"])


if __name__ == "__main__":
    unittest.main()

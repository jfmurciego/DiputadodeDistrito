from __future__ import annotations

import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows"


def load(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data


class FullRunSourceShaPinningTests(unittest.TestCase):
    # T-591a-3c: retirado `FullRunSourceShaPinningTests.test_00_pins_checkout_sha_and_separates_prepared_from_enabled_ref` (por diseño, D-251: la cadena usa siempre github.sha).

    def test_nested_reusables_preserve_code_ref_and_01_returns_prepared_not_enabled_ref(self):
        production = load(WF / "p20-distritos.yml")
        incorporation = load(WF / "p30-resultados-electorales.yml")
        preparation = load(WF / "../../tests/fixtures/p10_vistas/_p11-territoriales.yml")
        # T-591a-3c: se retiran las aserciones sobre la 00/Legislatura (por diseño, D-251: la cadena usa siempre github.sha).
        gate = load(WF / "_reutilizable-puerta-validacion.yml")

        entrada = next(s for s in production["jobs"]["resolve"]["steps"] if s.get("id") == "entrada")  # T-715: paso de `resolve`
        self.assertIn('echo "source_ref=$IN_SOURCE_REF"', entrada["run"])  # T-377: `entrada` lo pasa tal cual
        self.assertEqual(entrada["env"]["IN_SOURCE_REF"], "${{ inputs.source_ref }}")
        # T-376: P30 lleva la incorporación dentro; su checkout toma el `source_ref` de la llamada (la 00) o el SHA del workflow
        self.assertEqual(
            incorporation["jobs"]["incorporar"]["steps"][0]["with"]["ref"],
            "${{ inputs.source_ref || github.sha }}",
        )

        self.assertNotIn("pre_m04", preparation["jobs"])
        self.assertIn("generation_pending", preparation["jobs"])
        prep_outputs = (
            ((preparation.get("on") or preparation.get(True) or {}).get("workflow_call") or {})
            .get("outputs")
            or {}
        )
        self.assertEqual(
            prep_outputs["prepared_source_ref"]["value"],
            "${{ jobs.generation_pending.outputs.prepared_source_ref }}",
        )
        self.assertNotIn("enabled_source_ref", prep_outputs)
        self.assertEqual(
            preparation["jobs"]["generation_pending"]["steps"][0]["with"]["ref"],
            # T-379 3b: con campaña, la versión de la campaña (el commit promovido solo existe en el ensayo); sin ella, igual
            "${{ inputs.campana && github.sha || needs.registrar.outputs.promotion_sha }}",
        )


        gate_checkout = next(
            step for step in gate["jobs"]["validar"]["steps"]
            if str(step.get("uses", "")).startswith("actions/checkout@")
        )
        self.assertEqual(
            gate_checkout["with"]["ref"],
            "${{ inputs.source_ref || github.sha }}",
        )


if __name__ == "__main__":
    unittest.main()

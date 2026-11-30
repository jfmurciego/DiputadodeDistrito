"""T-570: el catálogo vivo de las 52 circunscripciones del Congreso no bloquea la 00 «Reutilizar» por linaje.

VERSIÓN: 1.0.0 · FECHA: 2026-11-29
ANTERIOR: ninguna (fichero nuevo)
Causa (nac22): una P10 posterior (45141456090) re-registró el paquete fuente en el catálogo, pero el producto M06 vigente
(43772965482) enlaza el paquete 43772965482 en su manifiesto; `build_plan` daba DURABLE_LINEAGE_INCOMPATIBLE:
territorial_source→territorial_product. El valor esperado es literal: run y sha256 del recibo 43772965482.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from herramientas.resolver_ejecucion_completa import build_plan  # noqa: E402

NAC22_PAQUETE = {
    "run_id": 43772965482,
    "artifact_sha256": "5eb0cd85d8e328aaac758a4a280374e8a3680a548a39003ded7b1b0a7da17eaf",
}


class LinajeCongreso(unittest.TestCase):
    def test_nac22_catalogo_apunta_al_paquete_que_enlaza_su_manifiesto(self):
        cat = yaml.safe_load((ROOT / "configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8"))
        fila = next(t for t in cat["territories"] if t["territory_id"] == "nac22")
        prep = fila["editions"]["2025"]["preparation_evidence"]
        self.assertEqual(int(prep["run_id"]), NAC22_PAQUETE["run_id"])
        self.assertEqual(prep["artifact_sha256"], NAC22_PAQUETE["artifact_sha256"])

    def test_las_52_planifican_sin_bloqueo_de_linaje(self):
        bloqueadas = {}
        for i in range(1, 53):
            t = f"nac{i:02d}"
            try:
                build_plan(territory=t, edition="2025", execution_mode="reuse",
                           catalog=ROOT / "configuracion/catalogo_preparacion.yaml", root_dir=ROOT)
            except ValueError as exc:
                if "DURABLE_LINEAGE" in str(exc):
                    bloqueadas[t] = str(exc)
        self.assertEqual(bloqueadas, {})


if __name__ == "__main__":
    unittest.main()

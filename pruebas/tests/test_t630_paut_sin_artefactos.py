# -*- coding: utf-8 -*-
"""T-630 (D-233, D-242): PAUT (`p90-automatico.yml`) no sube artefactos a GitHub.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-01 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: fichero nuevo.
MOTIVO: los cinco artefactos que subía eran diagnósticos solo en fallo que nadie descarga; se quitan. Falla si vuelve cualquier
`upload-artifact` (también escrito en un comentario), si PAUT pasa a bajar artefactos, o si `pruebas/tests/_t630.py` (que los repone en memoria para
comparar con las copias congeladas) deja de reponer exactamente cinco. Control negativo: un documento con una subida se detecta.
"""
from __future__ import annotations

import copy
import unittest
from pathlib import Path

import yaml

from tests import _t630

ROOT = Path(__file__).resolve().parents[2]
RUTA = ROOT / ".github" / "workflows" / "p90-automatico.yml"
NOMBRES = {
    "n08-cinco-provincias-cusec-original",
    "ci-unittest-",
    "validaciones-contratos-",
    "ddd-documentacion-",
    "visor-publico-verificado-",
}


def usa(doc, prefijo):
    return [(jn, p.get("name", p["uses"])) for jn, job in (doc.get("jobs") or {}).items()
            for p in job.get("steps") or [] if str(p.get("uses", "")).startswith(prefijo)]


class PautSinArtefactos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texto = RUTA.read_text(encoding="utf-8")
        cls.doc = yaml.safe_load(cls.texto)

    def test_cero_upload_artifact(self):
        self.assertEqual([], usa(self.doc, "actions/upload-artifact"))
        self.assertNotIn("upload-artifact", self.texto)  # ni en comentarios: no vuelve sin que lo vea este test

    def test_tampoco_baja_artefactos(self):
        self.assertEqual([], usa(self.doc, "actions/download-artifact"))
        self.assertNotIn("download-artifact", self.texto)

    def test_los_cinco_nombres_ya_no_estan_como_artefacto(self):
        # `with: name:` es donde se nombraba el artefacto; ningún paso lo lleva con `uses: actions/*-artifact`
        for job in self.doc["jobs"].values():
            for paso in job.get("steps") or []:
                nombre = str((paso.get("with") or {}).get("name", ""))
                for n in NOMBRES:
                    self.assertFalse(nombre.startswith(n) and "artifact" in str(paso.get("uses", "")), nombre)

    def test_control_negativo_detecta_una_subida(self):
        d = copy.deepcopy(self.doc)
        d["jobs"]["contratos"]["steps"].append({"uses": "actions/upload-artifact@" + "0" * 40, "with": {"name": "x"}})
        self.assertEqual([("contratos", "actions/upload-artifact@" + "0" * 40)], usa(d, "actions/upload-artifact"))

    def test_t630_reponer_deja_exactamente_cinco(self):
        antes = usa(self.doc, "actions/upload-artifact")
        despues = usa(_t630.deshacer(self.doc), "actions/upload-artifact")
        self.assertEqual(0, len(antes))
        self.assertEqual(5, len(despues))
        self.assertEqual({"suite": 2, "contratos": 1, "docs": 1, "productos": 1},
                         {j: sum(1 for x in despues if x[0] == j) for j in ("suite", "contratos", "docs", "productos")})

    def test_reponer_dos_veces_falla(self):
        with self.assertRaises(AssertionError):
            _t630.deshacer(_t630.deshacer(self.doc))


if __name__ == "__main__":
    unittest.main()

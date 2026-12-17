"""PROYECTO: Diputado de Distrito
PRUEBA: reproducción por un tercero (`motor/herramientas/reproduccion_tercero.py`).
VERSIÓN: 1.0.0
FECHA: 2026-12-12
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: la guía de reproducción manda comparar huellas con esta herramienta; no puede dar por buena una que no midió.
"""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import reproduccion_tercero as rt  # noqa: E402


class ReproduccionTercero(unittest.TestCase):
    def test_esperado_real_huesca(self):
        e = rt.esperado("nac22")
        self.assertEqual(e["distritos"], 2)
        for k in ("commit", "p30_huella_resultado", "geojson_m06_sha256", "fuentes_source_manifest_sha256"):
            self.assertRegex(e[k], r"^[0-9a-f]{40,64}$", k)

    def test_territorio_ajeno(self):
        with self.assertRaises(rt.FaltaDato):
            rt.esperado("aut02")

    def test_comprobar_ok_y_distinta(self):
        e = rt.esperado("nac22")
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "p30_motor2").mkdir()
            (d / "p30_motor2/P30.json").write_text(json.dumps(
                {"huella_resultado": e["p30_huella_resultado"], "motor2": e["p30_motor2_fingerprint"]}))
            filas = rt.comprobar("nac22", d, None)
            self.assertTrue(all(f[3] == "OK" for f in filas))
            gj = b'{"type":"FeatureCollection","features":[]}'
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                z.writestr("x_m06.geojson", gj)
            (d / "m06.zip").write_bytes(buf.getvalue())
            filas = rt.comprobar("nac22", None, d / "m06.zip")
            self.assertEqual(filas[0][3], "DISTINTA")
            self.assertEqual(filas[0][2], rt.sha256(gj))

    def test_sin_medir_no_es_ok(self):
        with self.assertRaises(rt.FaltaDato):
            rt.comprobar("nac22", None, None)
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(rt.FaltaDato):
                rt.comprobar("nac22", Path(d), None)


if __name__ == "__main__":
    unittest.main()

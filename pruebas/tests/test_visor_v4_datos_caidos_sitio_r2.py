"""T-674 (E6 de la lista de corte a Cloudflare): con el servidor de datos caído, el mapa pinta las provincias SOLO con lo que sube `publicar_sitio_r2.py` al bucket ddd-web-sitio.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
Monta un sitio candidato como el de P40 (V4 en la raíz, /v2/, /datos/INDEX.json, mapa/datos.json con el índice remoto), calcula con `plan()` el árbol que
recibiría el bucket, lo materializa en un directorio y lanza pruebas/tests/test_visor_v4_datos_caidos.js con DDD_SITIO_R2=<ese directorio> (Chromium de Playwright;
datos.* cortado por red, formato o huella). Con DDD_EXIGE_PLAYWRIGHT=1 (job `web` de P90) la falta de node o playwright FALLA.
Esperado literal: 52 provincias (50 + Ceuta y Melilla), origen «sitio» y el aviso, en los tres casos.
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from herramientas import publicar_sitio_r2 as s

ROOT = Path(__file__).resolve().parent.parent.parent
ACTUAL = "https://datos.diputadodedistrito.es/web/actual/actual.json"
AVISO = "El servidor de datos no responde; se muestran los datos publicados en este sitio."


def sitio_candidato(destino: Path) -> Path:
    """El sitio que P40 deja en /tmp/site-candidate, en lo que el mapa necesita (visor V4 en la raíz, V2, datos del paquete abierto)."""
    shutil.copytree(ROOT / "web/visor/v4", destino)
    shutil.copytree(ROOT / "web/visor/v2", destino / "v2")
    (destino / "datos").mkdir()
    shutil.copy(ROOT / "datos/abiertos/INDEX.json", destino / "datos/INDEX.json")
    (destino / "datos/calles").mkdir()
    (destino / "datos/calles/municipios.json").write_text("{}", encoding="utf-8")  # Busca tu distrito: no es plan B del mapa
    (destino / "mapa/datos.json").write_text(json.dumps({"actual": ACTUAL}), encoding="utf-8")
    return destino


def arbol_del_bucket(sitio: Path, bucket: Path, tmp: Path) -> dict:
    plan = s.plan(sitio, "", tmp)
    for ruta, (_, origen) in plan.items():
        (bucket / ruta).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(origen, bucket / ruta)
    return plan


def _medir(bucket: Path):
    node = shutil.which("node")
    if not node:
        return None
    r = subprocess.run([node, str(ROOT / "pruebas/tests/test_visor_v4_datos_caidos.js")], capture_output=True, text=True, timeout=300,
                       env={**os.environ, "DDD_SITIO_R2": str(bucket)})
    if "Cannot find module 'playwright'" in r.stderr:
        return None
    if r.returncode != 0:
        raise AssertionError(r.stderr[-2000:])
    return json.loads(r.stdout.strip().splitlines()[-1])


class DatosCaidosSobreElSitioDeR2(unittest.TestCase):
    def test_el_mapa_pinta_las_provincias_con_el_arbol_que_sube_publicar_sitio_r2(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "tmp").mkdir()
            sitio = sitio_candidato(d / "sitio")
            plan = arbol_del_bucket(sitio, d / "bucket", d / "tmp")
            self.assertIn("v2/datos/provincias.json", plan)
            self.assertNotIn("datos/calles/municipios.json", plan)
            res = _medir(d / "bucket")
        if res is None:
            if os.environ.get("DDD_EXIGE_PLAYWRIGHT") == "1":
                self.fail("DDD_EXIGE_PLAYWRIGHT=1 y no hay node o playwright: el test no puede omitirse en la CI")
            self.skipTest("sin node o playwright")
        self.assertEqual([x["caso"] for x in res], ["red", "formato", "huella"])
        for x in res:
            with self.subTest(x["caso"]):
                self.assertTrue(x["listo"], x)
                self.assertEqual(x["provincias"], 52, x)
                self.assertEqual(x["origen"], "sitio", x)
                self.assertIn(AVISO, x["aviso"], x)


if __name__ == "__main__":
    unittest.main()

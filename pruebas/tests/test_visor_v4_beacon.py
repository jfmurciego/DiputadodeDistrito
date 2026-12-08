"""T-665: el beacon de visitas del mapa V4 sale con la ruta /mapa/ y el Worker la acepta.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: sustituye la comprobación que #1210 (T-661) quitó de test_contador_worker (corría fuera del job `web`). Lo recoge el patrón
  `test_visor_v4*` del job `web` de P90 con DDD_EXIGE_PLAYWRIGHT=1 (sin node o playwright falla, no se omite).
Esperados literales. (1) pruebas/tests/test_visor_v4_beacon.js carga /mapa/ en Chromium y captura la petición al contador; (2) el Worker real
(motor/herramientas/contador_worker/worker.js, con una D1 simulada) cuenta esa ruta. Si el beacon cambia de ruta, (1) o (2) fallan.
"""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
NODE = shutil.which("node")

WORKER = """
import { manejar, RUTAS } from %r;
const llamadas = [];
const DB = { prepare: () => ({ bind: (...a) => ({ run: async () => { llamadas.push(a); return { meta: { changes: 1 } }; } }) }) };
const r = await manejar(new Request("https://contador.diputadodedistrito.es/v", { method: "POST", body: process.argv[1],
  headers: { Origin: "https://diputadodedistrito.es" } }), { DB }, new Date("2026-12-02T10:00:00Z"));
console.log(JSON.stringify({ status: r.status, llamadas, rutas: RUTAS }));
"""


def _node(args, **kw):
    r = subprocess.run([NODE, *args], capture_output=True, text=True, timeout=300, **kw)
    return r


class BeaconMapaV4(unittest.TestCase):
    def _beacon(self):
        if not NODE:
            return None
        r = _node([str(ROOT / "pruebas/tests/test_visor_v4_beacon.js")])
        if "Cannot find module 'playwright'" in r.stderr:
            return None
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        return json.loads(r.stdout.strip().splitlines()[-1])

    def test_beacon_con_ruta_mapa_y_worker_que_la_acepta(self):
        pet = self._beacon()
        if pet is None:
            if os.environ.get("DDD_EXIGE_PLAYWRIGHT") == "1":
                self.fail("DDD_EXIGE_PLAYWRIGHT=1 y no hay node o playwright: el test no puede omitirse en la CI")
            self.skipTest("sin node o playwright")
        # (1) una sola petición, sin más datos que la ruta
        self.assertEqual(len(pet), 1, pet)
        b = pet[0]
        self.assertEqual(b["metodo"], "POST")
        self.assertEqual(b["url"], "https://contador.diputadodedistrito.es/v")  # sin parámetros
        self.assertEqual(b["cuerpo"], "/mapa/")
        self.assertNotIn("cookie", b["cabeceras"])
        self.assertNotIn("authorization", b["cabeceras"])
        # (2) el Worker real cuenta esa ruta
        w = _node(["--input-type=module", "-e", WORKER % (ROOT / "motor/herramientas/contador_worker/worker.js").as_uri(), b["cuerpo"]])
        self.assertEqual(w.returncode, 0, w.stderr[-2000:])
        res = json.loads(w.stdout.strip().splitlines()[-1])
        self.assertIn("/mapa/", res["rutas"])
        self.assertEqual(res["status"], 204)
        self.assertEqual([x[1] for x in res["llamadas"]], ["*", "/mapa/"])


if __name__ == "__main__":
    unittest.main()

"""V4 · Explorar: tabla alternativa por distrito (M-A6-16, auditoría 18-12-2026). Lanza pruebas/tests/test_visor_v4_tabla_distritos.js con node.

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: (1) con Huesca abierta la tabla lista sus 2 distritos con 4 columnas (Distrito, Ganador, Población, Desviación) y la de provincias sigue debajo; el ganador es el de la
  capa elegida; abrir un distrito desde su botón no recrea la tabla (el foco sigue en su botón); en el ámbito autonómico lista los distritos de la comunidad; tabla.js se pide al abrir la
  tabla (la lógica, en el .js, con un navegador simulado y esperados literales). (2) lectura estática (solo biblioteca estándar): tabla.js NO está enlazado en mapa/index.html (carga bajo
  demanda, fuera del techo de peso de test_visor_v4_peso), pesa menos de 4 KB comprimido, las cabeceras están escritas a mano, las filas son botones nativos sin manejadores en línea (la CSP de la
  página no los admite) y todo dato dinámico pasa por `esc`.
Solo lee web/visor/v4/. Sin node se omite (el job `web` de P90 lo tiene instalado).
"""
import re
import shutil
import subprocess
import unittest
import zlib
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
EXPLORAR = RAIZ / "web/visor/v4/mapa/explorar.js"
TABLA = RAIZ / "web/visor/v4/mapa/tabla.js"


class TablaDistritos(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_tabla_por_distrito_foco_y_teclado(self):
        r = subprocess.run(["node", str(RAIZ / "pruebas/tests/test_visor_v4_tabla_distritos.js")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_carga_bajo_demanda_cabeceras_y_botones_nativos(self):
        html = (RAIZ / "web/visor/v4/mapa/index.html").read_text(encoding="utf-8")
        self.assertNotIn("tabla.js", html)  # se pide al abrir la tabla: no cuenta en la carga inicial
        js = TABLA.read_text(encoding="utf-8")
        self.assertLess(len(zlib.compress(js.encode("utf-8"), 9)), 4000)  # techo propio del fichero bajo demanda (el de buscar.js es 8 KB)
        self.assertIn('const COLS = ["Distrito", "Ganador", "Población", "Desviación"];', js)
        tabla = js[js.index("function distritos("):js.index("function provincias(")]
        self.assertIn("<button type='button' data-distrito='", tabla)  # botón nativo: Tab y Enter, sin manejadores propios de teclado
        self.assertNotRegex(js, r"onclick\s*=\s*['\"]")  # sin manejadores en línea (CSP)
        self.assertNotIn("keydown", js)
        for dinamico in ("f.distrito", "f.ganador", "f.poblacion", "f.desviacion", "titulo"):
            self.assertRegex(tabla, r"esc\(%s\)" % re.escape(dinamico), dinamico)
        explorar = EXPLORAR.read_text(encoding="utf-8")
        self.assertIn('sc.src="tabla.js"', explorar)
        self.assertRegex(explorar, r"\n  function renderTable\(")  # la V4 conserva todas las funciones de la V3 (test_visor_v4_mapa)


if __name__ == "__main__":
    unittest.main()

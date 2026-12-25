"""V4 · Explorar (T-423): la V3 completa dentro de la V4 con la capa «Doble vuelta».

VERSIÓN: 2.4.0 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 2.4.0 (M-A6-03, auditoría 18-12): la V4 retira la capa `prov-label` y la casilla `#labels` (el estilo no tiene `glyphs`: la capa nunca pintó y MapLibre daba un error en cada carga); la V3 no cambia y los conserva. Motivo del ajuste: lo exigía la lista de capas e ids de la V3, que ya no es la de la V4.
  2.3.2 (T-604): `web/visor/v4/mapa/datos.json` ya no es inerte: lleva la dirección del índice de datos (la guarda de vacío vive en test_visor_v4_datos_json).
  2.3.1 (T-594): nueva huella de web/visor/v3/index.html, cuyo único cambio es la nota del padrón 2026 aprobada (D-236;
  la fija test_t206_texto_padron_2026); el resto de huellas de la V3, igual.
  2.3.0 (T-506): vuelve la galería de fotos al panel (territory-gallery, gallery-title); ya no es id retirado.
  2.2.0: 2.2.0 (T-500): la V4 añade la capa «Situación actual · puntos» (por defecto, con el sistema «Actual proporcional» activo) y carga puntos.js; el resto, igual.
  2.1.0 (T-456): el aviso «Simulación sin valor oficial» ya no está en el HTML (se comprueba que no vuelve).
  2.0.0 (T-423): el mapa simple de T-413 (SVG, un territorio cada vez) se retira; se prueba que la V4 contiene todas las capas,
  niveles, controles y paneles de la V3 (incluida la sección censal), que la capa de doble vuelta cubre los 52 nac (prueba JS), que la V3
  publicada no cambia (sha256 literales de main) y que los datos de ejemplo siguen saliendo igual de la herramienta.
ANTERIOR: archivo/legacy/tests/test_visor_v4_mapa_v2.3.2_20261201.py (2.3.2: archivo/legacy/tests/test_visor_v4_mapa_v2.3.1_20261130.py; 2.3.1: archivo/legacy/tests/test_visor_v4_mapa_v2.3.0_20261130.py; 2.3.0: 2.2.0: archivo/legacy/tests/test_visor_v4_mapa_v2.2.0_20261125.py; 2.1.0: archivo/legacy/tests/test_visor_v4_mapa_v2.1.0_20261124.py; 2.0.0: archivo/legacy/tests/test_visor_v4_mapa_v2.0.0_20261119.py); 1.0.0 en el historial de git.
"""
import json
import hashlib, re, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
V3 = RAIZ / "web/visor/v3"
MAPA = RAIZ / "web/visor/v4/mapa"
# Huellas de web/visor/v3 en main antes de T-423 (git show origin/main:web/visor/v3/<f> | sha256sum). La V3 publicada no se toca.
V3_SHA256 = {
    "index.html": "605b1afb223015f2724c100e2928e5bcb335444414f42e689b6763bbe1e98528",  # T-594: nota del padrón 2026 (D-236)
    "v3.css": "4a8ab8e6f51d45f49cc0eca95d13f4254d6d9e2d4cad4faff3727899aec1a7e0",
    "v3.js": "16fbbefbbf305392287fefa08e32448795ff59e29dd06a63d87d5c3928b7365f",
    "calendario.json": "254e79295e402fbf5d66308c5f2aaeebdb15a39f03441a37c0a3fc8318387d79",
    "README.md": "6dac3e6ebb1b471f208c5020ba41579a4e3c99022c9d9fdf4d4608694ece7216",
}
# Lo que la V3 ofrece y la V4 debe conservar (literal, leído de web/visor/v3/index.html y v3.js a mano).
CAPAS_V3 = ["ganador", "unidades", "poblacion", "desviacion"]
NIVELES_V3 = ["comunidad", "provincia", "distrito", "municipio", "seccion"]
CAPAS_MAPLIBRE_V3 = ["ccaa-fill", "ccaa-line", "prov-fill", "prov-line", "prov-label", "dist-fill", "dist-line", "sec-fill", "sec-line"]
# M-A6-03: la V4 no conserva `prov-label` (símbolo con text-field sin `glyphs` en el estilo: error de MapLibre en cada carga); la V3 sigue con ella.
CAPAS_MAPLIBRE_V4_RETIRADAS = ["prov-label"]


def _txt(p):
    return Path(p).read_text(encoding="utf-8")


def _opciones(html, select_id):
    m = re.search(r'<select id="%s">(.*?)</select>' % select_id, html, re.S)
    return re.findall(r'<option value="([^"]+)"', m.group(1))


class V3NoCambia(unittest.TestCase):
    def test_v3_identica_a_main(self):
        self.assertEqual(sorted(p.name for p in V3.iterdir()), sorted(V3_SHA256))
        for f, h in V3_SHA256.items():
            self.assertEqual(hashlib.sha256((V3 / f).read_bytes()).hexdigest(), h, f"web/visor/v3/{f} ha cambiado")


class V4ContieneV3(unittest.TestCase):
    def setUp(self):
        self.h3, self.h4 = _txt(V3 / "index.html"), _txt(MAPA / "index.html")
        self.j3, self.j4 = _txt(V3 / "v3.js"), _txt(MAPA / "explorar.js")

    def test_capas_y_niveles_de_la_v3_incluida_la_seccion(self):
        self.assertEqual(_opciones(self.h3, "layer"), CAPAS_V3)  # guardia: la lista literal es la de la V3
        self.assertEqual(_opciones(self.h3, "level"), NIVELES_V3)
        self.assertEqual(_opciones(self.h4, "layer"), ["puntos", "doblevuelta"] + CAPAS_V3)
        # T-459 (diseño T-458 1.4.1): la V4 retira el nivel de municipio (secciones) y de sección censal.
        self.assertEqual(_opciones(self.h4, "level"), ["comunidad", "provincia", "distrito"])
        self.assertNotIn('value="seccion"', self.h4)
        for capa in CAPAS_MAPLIBRE_V3:
            self.assertIn('map.addLayer({id:"%s"' % capa, self.j3)
            if capa in CAPAS_MAPLIBRE_V4_RETIRADAS:
                self.assertNotIn('"%s"' % capa, self.j4)
            else:
                self.assertIn('map.addLayer({id:"%s"' % capa, self.j4)

    def test_todos_los_controles_y_paneles_de_la_v3(self):
        ids_v3 = set(re.findall(r'\bid="([^"]+)"', self.h3))
        self.assertGreater(len(ids_v3), 40)
        # T-459: fuera del panel «407 / 350» y la casilla de secciones al acercar.
        # M-A6-03: «labels» (Etiquetas de territorio) también fuera: su capa no pintaba nada.
        retirados = {"ddd-label", "ddd-count", "ddd-unit", "current-label", "current-count", "current-unit", "auto-sections", "labels"}
        self.assertEqual(ids_v3 - set(re.findall(r'\bid="([^"]+)"', self.h4)) - retirados, set())
        for r in retirados:
            self.assertNotIn('id="%s"' % r, self.h4)
        for marca in ('data-panel="territorio"', 'data-panel="resultados"', 'data-panel="comparar"', 'data-panel="evolucion"',
                      'data-value="nacional"', 'data-value="autonomico"', 'data-value="proporcional"', 'data-value="mayoritario"',
                      'data-value="territorial"', 'data-value="electoral"'):
            self.assertIn(marca, self.h4)

    def test_mismo_motor_y_mismas_fuentes(self):
        # MapLibre con la misma integridad SRI; mismas fuentes de datos y a la misma profundidad (/mapa/ en la raíz, como /v3/; T-428)
        for sri in re.findall(r'integrity="(sha384-[^"]+)"', self.h3):
            self.assertIn(sri, self.h4)
        for ruta in ("v2/datos/provincias.json", "v2/datos/comunidades.json", "datos/INDEX.json", "v2/datos/secciones/",
                     "v2/datos/territorial.json", "data/viewer-results.json", "datos/catalogo_procedencia.json"):
            self.assertIn('"../' + ruta, self.j3)
            self.assertIn('"../' + ruta, self.j4)
            self.assertNotIn('"../../' + ruta, self.j4)
        self.assertEqual(_txt(MAPA / "calendario.json"), _txt(V3 / "calendario.json"))
        # funciones de la V3 que siguen en la V4 (vista nacional, provincia, distrito, sección, calendario, paletas, paneles)
        for fn in re.findall(r"\n  (?:async )?function (\w+)\(", self.j3):
            self.assertRegex(self.j4, r"\n  (?:async )?function %s\(" % fn, fn)
        self.assertIn(re.search(r"const PALETA=\{.*?\};", self.j3, re.S).group(0), self.j4)


class CapaDobleVuelta(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_explorar_52_nac_reglas_ficha_y_seccion(self):
        r = subprocess.run(["node", str(RAIZ / "pruebas/tests/test_visor_v4_explorar.js")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_explorar_autonomico_t427(self):
        r = subprocess.run(["node", str(RAIZ / "pruebas/tests/test_visor_v4_explorar_aut.js")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_explorar_datos_remotos_t430(self):
        r = subprocess.run(["node", str(RAIZ / "pruebas/tests/test_visor_v4_explorar_actual.js")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_origen_de_datos_configurado_t604(self):
        # T-604 (R3 de la lista de corte): Explorar lee los datos de datos.diputadodedistrito.es; vacío ya no vale
        self.assertEqual(json.loads((RAIZ / "web/visor/v4/mapa/datos.json").read_text(encoding="utf-8")),
                         {"actual": "https://datos.diputadodedistrito.es/web/actual/actual.json"})

    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_situacion_actual_puntos_t500(self):
        r = subprocess.run(["node", str(RAIZ / "pruebas/tests/test_visor_v4_puntos.js")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_lector_dv(self):
        r = subprocess.run(["node", str(RAIZ / "pruebas/tests/test_visor_v4_mapa.js")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_reglas_aviso_y_datos_de_p40(self):
        h, js = _txt(MAPA / "index.html"), _txt(MAPA / "explorar.js")
        reglas = re.search(r'<div class="segment segment-4" id="regla">(.*?)</div>', h, re.S).group(1)
        self.assertEqual(re.findall(r">([^<]+)</button>", reglas), ["Tres bloques", "Dos bloques", "Sin coaliciones", "Mayoría simple en el distrito"])
        self.assertEqual(re.findall(r'data-value="(\w+)"', reglas), ["tres", "dos", "base", "primero"])
        self.assertIn('<option value="puntos" selected>', h)  # T-500: la situación actual es la capa por defecto
        self.assertIn('<option value="doblevuelta">', h)
        self.assertIn('data-value="proporcional" aria-pressed="true"', h)
        self.assertIn('<script defer src="puntos.js"></script>', h)
        self.assertNotIn("Simulación sin valor oficial.", h)
        self.assertIn('dv:"datos/"', js)  # lo que deja motor/herramientas/publicar_doble_vuelta.py en v4/mapa/datos/ (P40)
        self.assertIn("crypto", js)
        self.assertIn("subtle.digest", js)  # verifica el sha256 antes de mostrar nada
        for s in ('src="dv.js"', 'src="explorar.js"', 'href="../tokens-bloques.css"', 'href="../styles.css"'):
            self.assertIn(s, h)
        self.assertLess(h.index('src="dv.js"'), h.index('src="explorar.js"'))

    def test_mapa_simple_retirado(self):
        for f in ("mapa.js", "geo.js", "mapa.css"):
            self.assertFalse((MAPA / f).exists(), f)
        self.assertNotIn("<svg id=\"mapa\"", _txt(MAPA / "index.html"))

    def test_sin_enlaces_a_v3_ni_externos(self):
        for f in ("index.html", "explorar.js", "dv.js"):
            t = _txt(MAPA / f)
            self.assertNotIn("/v3/", t)
            self.assertIsNone(re.search(r"(src|href)=\"https?://", re.sub(r'<link rel="canonical"[^>]*>', "", t)), f)

    def test_ejemplos_coinciden_con_la_herramienta(self):
        with tempfile.TemporaryDirectory() as d:
            sal, det = Path(d) / "r.csv", Path(d) / "d.csv"
            subprocess.run([sys.executable, str(RAIZ / "motor/herramientas/doble_vuelta.py"), "--votos", str(MAPA / "ejemplo/votos.csv"),
                            "--bloques", str(RAIZ / "motor/configuracion/bloques_partidos_2026-11-25.csv"), "--eleccion", "2023-07",
                            "--salida", str(sal), "--detalle", str(det)], check=True, capture_output=True)
            self.assertEqual(sal.read_bytes(), (MAPA / "ejemplo/resultados_doble_vuelta.csv").read_bytes())
            self.assertEqual(det.read_bytes(), (MAPA / "ejemplo/detalle.csv").read_bytes())


if __name__ == "__main__":
    unittest.main()

"""V4 · Explorar: consola sin errores, CSP en las páginas publicadas y móvil (M-A6-03, M-A6-06, M-A6-09; auditoría 18-12).

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: (1) lectura estática (solo biblioteca estándar): las tres páginas publicadas de la V4 llevan <meta http-equiv="Content-Security-Policy"> con los
  esperados escritos a mano, sin `unsafe-inline` en scripts, sin manejadores `on*=` y con el hash del único script en línea (aviso de visitas); una capa de texto
  exige `glyphs` en el estilo. (2) navegador (Playwright, lo recoge el patrón `test_visor_v4*` del job `web` de P90 con DDD_EXIGE_PLAYWRIGHT=1; sin node o playwright
  se omite o, en CI, falla): pruebas/tests/test_visor_v4_consola_csp_movil.js carga portada, comprender y mapa con la CSP puesta y comprueba 0 `console.error`,
  0 errores de página, 0 peticiones fallidas y 0 violaciones de CSP en carga, búsqueda, capas, ámbito, sistema, vista, nivel y permalink; en 390x844 el mapa
  empieza por encima de y = 600, no hay desbordamiento horizontal, ningún objetivo táctil <24 px ni texto <12 px, y las herramientas se pliegan con su botón.
Esperados literales. Debe fallar si vuelve la capa `prov-label` sin glyphs (error de MapLibre en consola), si se quita la CSP o su hash, o si el mapa vuelve a quedar bajo la primera pantalla.
No importa el motor: lee solo web/visor/v4/.
"""
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
V4 = ROOT / "web/visor/v4"
NODE = shutil.which("node")
PAGINAS = {"portada": "index.html", "comprender": "comprender.html", "mapa": "mapa/index.html"}
# Esperados a mano (no calculados con el código de la página). El hash es el sha256 en base64 del texto del script en línea del aviso de visitas
# (`printf %s '<texto>' | openssl dgst -sha256 -binary | base64`); el del <style> de <noscript> de ".menu-toggle{display:none}".
HASH_AVISO_VISITAS = "'sha256-2YV+r++Lgz2yPnDQg8OI8ZRZxLGqy6+8qrvZ++ug50I='"
HASH_NOSCRIPT_STYLE = "'sha256-H/ZHq0n4kRn+zvWIiHsCEE9TTfZn/LRoZwPV7tbr0sU='"
COMUN = {
    "default-src": ["'self'"],
    "style-src": ["'self'", HASH_NOSCRIPT_STYLE],
    "style-src-attr": ["'unsafe-inline'"],
    "img-src": ["'self'", "data:", "blob:"],
    "connect-src": ["'self'", "https://datos.diputadodedistrito.es", "https://contador.diputadodedistrito.es"],
    "worker-src": ["blob:"],
    "object-src": ["'none'"],
    "base-uri": ["'self'"],
}
ESPERADA = {
    "portada": {**COMUN, "script-src": ["'self'"], "media-src": ["'self'", "https://media.diputadodedistrito.es"]},
    "comprender": {**COMUN, "script-src": ["'self'"]},
    "mapa": {**COMUN, "script-src": ["'self'", HASH_AVISO_VISITAS]},
}


def _html(nombre):
    return (V4 / PAGINAS[nombre]).read_text(encoding="utf-8")


def _politica(html):
    m = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]*)">', html)
    if not m:
        return None, -1
    directivas = {}
    for trozo in m.group(1).split(";"):
        partes = trozo.split()
        if partes:
            directivas[partes[0]] = partes[1:]
    return directivas, m.start()


class CspEstatica(unittest.TestCase):
    def test_cada_pagina_publicada_lleva_su_politica(self):
        for nombre in PAGINAS:
            with self.subTest(nombre):
                politica, _ = _politica(_html(nombre))
                self.assertEqual(politica, ESPERADA[nombre])

    def test_la_politica_va_antes_que_cualquier_recurso(self):
        for nombre in PAGINAS:
            with self.subTest(nombre):
                html = _html(nombre)
                _, pos = _politica(html)
                self.assertGreater(pos, 0)
                for marca in ("<script", "<link", "<style", "<img"):
                    self.assertTrue(html.find(marca) == -1 or html.find(marca) > pos, marca)

    def test_scripts_solo_propios_y_el_hash_es_el_del_aviso_de_visitas(self):
        # foto: 2026-12-18 el mapa tiene un único script en línea (aviso de visitas); si cambia su texto, el hash de la CSP debe cambiar con él
        for nombre in PAGINAS:
            html = _html(nombre)
            en_linea = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S)
            if nombre == "mapa":
                self.assertEqual(len(en_linea), 1)
                self.assertIn("contador.diputadodedistrito.es/v", en_linea[0])
                calculado = "'sha256-" + base64.b64encode(hashlib.sha256(en_linea[0].encode("utf-8")).digest()).decode() + "'"
                self.assertEqual(calculado, HASH_AVISO_VISITAS)
            else:
                self.assertEqual(en_linea, [], nombre)
            self.assertIsNone(re.search(r"""\son[a-z]+\s*=\s*["']""", html), f"{nombre}: manejador on*= en línea (la CSP lo bloquearía)")
            for src in re.findall(r"""<script[^>]*\bsrc=["']([^"']+)""", html):
                self.assertFalse(src.startswith(("http:", "https:", "//")), src)  # solo scripts propios

    def test_ni_unsafe_eval_ni_comodines_ni_unsafe_inline_en_scripts(self):
        for nombre in PAGINAS:
            politica, _ = _politica(_html(nombre))
            for directiva in ("default-src", "script-src", "connect-src", "img-src", "worker-src"):
                for fuente in politica.get(directiva, []):
                    self.assertNotIn(fuente, ("*", "'unsafe-eval'", "'unsafe-inline'", "http:", "https:"), f"{nombre} {directiva}")
            self.assertNotIn("'unsafe-inline'", politica["script-src"] + politica["style-src"])

    def test_la_politica_permite_el_origen_de_datos_y_el_de_los_medios_configurados(self):
        datos = json.loads((V4 / "mapa/datos.json").read_text(encoding="utf-8"))["actual"]
        self.assertTrue(datos.startswith("https://datos.diputadodedistrito.es/"))
        self.assertIn("https://datos.diputadodedistrito.es", ESPERADA["mapa"]["connect-src"])
        politica, _ = _politica(_html("mapa"))
        self.assertIn("https://datos.diputadodedistrito.es", politica["connect-src"])
        medios = json.loads((V4 / "video.json").read_text(encoding="utf-8"))["base"]
        self.assertEqual(medios, "https://media.diputadodedistrito.es/")
        portada, _ = _politica(_html("portada"))
        self.assertIn("https://media.diputadodedistrito.es", portada["media-src"])


class CapaDeEtiquetas(unittest.TestCase):
    def test_una_capa_de_texto_exige_glyphs_y_la_v4_ya_no_la_lleva(self):
        # M-A6-03: `text-field` sin `glyphs` en el estilo hacía que MapLibre registrara un error en cada carga
        js = (V4 / "mapa/explorar.js").read_text(encoding="utf-8")
        codigo = re.sub(r"/\*.*?\*/", "", js, count=1, flags=re.S)  # sin el comentario de cabecera, que cita la capa retirada
        if '"text-field"' in codigo:
            self.assertIn("glyphs:", codigo)
        self.assertFalse('id:"prov-label"' in codigo, "capa prov-label")
        self.assertFalse('id="labels"' in (V4 / "mapa/index.html").read_text(encoding="utf-8"), "casilla #labels")


def _navegador():
    if not NODE:
        return None
    r = subprocess.run([NODE, str(ROOT / "pruebas/tests/test_visor_v4_consola_csp_movil.js")], capture_output=True, text=True, timeout=400)
    if "Cannot find module 'playwright'" in r.stderr:
        return None
    if r.returncode != 0:
        raise AssertionError(r.stderr[-3000:])
    return json.loads(r.stdout.strip().splitlines()[-1])


class Navegador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = _navegador()

    def setUp(self):
        if self.m is None:
            if os.environ.get("DDD_EXIGE_PLAYWRIGHT") == "1":
                self.fail("DDD_EXIGE_PLAYWRIGHT=1 y no hay node o playwright: el test no puede omitirse en la CI")
            self.skipTest("sin node o playwright")

    def test_consola_limpia_y_sin_violaciones_de_csp_en_todas_las_vistas(self):
        for escenario in ("portada", "comprender", "escritorio", "permalink", "movil"):
            with self.subTest(escenario):
                r = self.m[escenario]
                self.assertEqual(r["errores"], [], "console.error")
                self.assertEqual(r["paginas"], [], "errores de página")
                self.assertEqual(r["fallos"], [], "peticiones fallidas o con estado >= 400")
                self.assertEqual(r["csp"], [], "violaciones de CSP")
        self.assertTrue(self.m["portada"]["meta"] and self.m["comprender"]["meta"])

    def test_el_recorrido_de_escritorio_hizo_lo_que_dice(self):
        e = self.m["escritorio"]
        self.assertEqual(e["pasos"]["nombre"], "Huesca")  # la búsqueda seleccionó la provincia
        self.assertEqual(e["pasos"]["capas"], ["puntos", "doblevuelta", "ganador", "unidades", "poblacion", "desviacion"])
        self.assertFalse(e["etiquetas"])  # la casilla retirada no vuelve
        p = self.m["permalink"]
        self.assertEqual((p["ruta"], p["nombre"], p["ventana"], p["url"]), ("España › Huesca › Distrito 1", "Distrito 1", 1, "?t=nac22&d=1&regla=tres"))

    def test_la_csp_se_aplica_de_verdad_un_script_en_linea_inyectado_se_bloquea(self):
        # control negativo: sin él, «0 violaciones» no probaría nada
        self.assertEqual(self.m["escritorio"]["control"], {"inyectado": False, "violaciones": 1})

    def test_movil_390x844_mapa_primero_sin_desbordar_y_objetivos_y_textos_legibles(self):
        m = self.m["movil"]["medidas"]
        self.assertLessEqual(m["anchoPagina"], m["anchoVentana"])  # sin desbordamiento horizontal
        self.assertLess(m["mapaArriba"], 600)  # el mapa empieza en la primera pantalla (antes: y = 934)
        self.assertLess(m["mapaArriba"], m["herramientasArriba"])  # y antes que las herramientas
        self.assertGreaterEqual(m["mapaAlto"], 400)
        self.assertEqual(m["pequenos"], [])  # objetivos táctiles de menos de 24 px
        self.assertEqual(m["textosPequenos"], [])  # textos de menos de 12 px

    def test_movil_las_herramientas_se_pliegan_con_su_boton(self):
        h = self.m["movil"]["medidas"]["herramientas"]
        self.assertEqual((h["visible"], h["expandido"], h["cuerpoVisible"]), (True, "false", False))
        self.assertEqual(h["abierto"], {"expandido": "true", "cuerpoVisible": True})
        self.assertEqual(h["cerrado"], {"expandido": "false", "cuerpoVisible": False})


if __name__ == "__main__":
    unittest.main()

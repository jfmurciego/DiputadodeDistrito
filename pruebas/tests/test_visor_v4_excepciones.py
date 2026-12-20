"""V4 · Explorar: aviso «simulación sin valor oficial» y excepciones al suelo de población en el visor (M-A6-02, auditoría del 20-12-2026).

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-12-20 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0: (1) lectura estática (solo biblioteca estándar): excepciones.js NO está enlazado en mapa/index.html (carga bajo demanda, fuera del techo de peso de test_visor_v4_peso),
  pesa menos de 4 KB comprimido, no lleva manejadores en línea (la CSP de la página no los admite) y todo texto dinámico pasa por `esc`; la franja del aviso es el primer elemento de la
  app y dice lo acordado. (2) paridad con Python (solo node, sin navegador): la frase de cada distrito exento y el resumen de INDEX.json real, los casos sintéticos de
  test_excepciones_texto_publico y los 30.001 ratios de cuatro decimales dan lo mismo en excepciones.js que en motor/herramientas/excepciones_publicas.py; el HTML del panel escapa el texto,
  no dice nada si el INDEX no trae bloques `excepciones` y dice «ningún distrito» para una provincia sin excepciones. (3) navegador (Playwright, lo recoge el patrón `test_visor_v4*`
  del job `web` de P90 con DDD_EXIGE_PLAYWRIGHT=1; sin node o playwright se omite o, en CI, falla): pruebas/tests/test_visor_v4_excepciones.js sirve un INDEX con excepciones fijas y
  comprueba que la franja entra entera en la primera pantalla (escritorio 1280x720 y móvil 390x844) sin que nada la tape, que España, Murcia, Baleares, Pontevedra (dos decisiones) y Huesca
  (ninguna) dicen lo esperado, que la ventana y el cuadro de cifras de Murcia 7 traen la fila «Suelo de población» y las de Murcia 1 no, que el ámbito autonómico no afirma nada del suelo,
  que sin bloques en el INDEX el panel calla, y 0 console.error, 0 errores de página, 0 peticiones fallidas y 0 violaciones de CSP.
Esperados literales. Debe fallar si se quita la franja, si excepciones.js deja de cargarse, si el panel vuelve a quedar vacío al elegir una provincia con la capa de puntos (el caso por defecto:
no fija `S.province`), o si la frase de Python y la del visor se separan.
No importa el motor salvo `excepciones_publicas` (la otra mitad de la paridad); lee web/visor/v4/ y datos/abiertos/INDEX.json.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import excepciones_publicas as ep  # noqa: E402

V4 = ROOT / "web/visor/v4"
MAPA = V4 / "mapa"
NODE = shutil.which("node")
MENOS = "\u2212"
AVISO = "Este mapa es una simulación sin valor oficial."


def exencion(tipo="municipio", codigo="00001", nombre=None, el="2026-11-02", por="propietario", distritos=()):
    ex = {"tipo": tipo, "codigo": codigo, "decidida_el": el, "decidida_por": por,
          "distritos": [{"distrito": d, "poblacion": p, "ratio_media": r} for d, p, r in distritos]}
    if nombre:
        ex["nombre"] = nombre
    return ex


def indice(**territorios):
    """INDEX.json mínimo: cada argumento es `territorio=(circunscripcion, n_distritos, [exenciones])`."""
    return {"territorios": {t: {"provincia": c, "n_distritos": n, "distritos": [{"distrito": i + 1} for i in range(n)],
                                "excepciones": {"circunscripcion": c, "exenciones": exs}} for t, (c, n, exs) in territorios.items()}}


class Estatica(unittest.TestCase):
    def test_excepciones_js_se_pide_bajo_demanda_y_pesa_poco(self):
        html = (MAPA / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("excepciones.js", html)  # se pide al abrir el mapa: no cuenta en la carga inicial (test_visor_v4_peso)
        js = (MAPA / "excepciones.js").read_text(encoding="utf-8")
        self.assertLess(len(zlib.compress(js.encode("utf-8"), 9)), 4000)  # techo propio del fichero bajo demanda (el de buscar.js es 8 KB)
        explorar = (MAPA / "explorar.js").read_text(encoding="utf-8")
        self.assertIn('s.src="excepciones.js"', explorar)
        self.assertRegex(explorar, r"\n  function excepcionesHtml\(")  # la V4 conserva todas las funciones de la V3 (test_visor_v4_mapa)

    def test_sin_manejadores_en_linea_y_todo_dato_dinamico_escapado(self):
        js = (MAPA / "excepciones.js").read_text(encoding="utf-8")
        self.assertNotRegex(js, r"""(?<![\w-])on[a-z]+\s*=\s*['"\\]""")  # sin manejadores en línea (CSP)
        cuerpo = js[js.index("function html("):js.index("const api")]
        for dinamico in ("titulo", "frase(e)"):
            self.assertIn(f"esc({dinamico})", cuerpo, dinamico)
        for crudo in ("e.circunscripcion", "e.distrito", "ex.nombre", "ent.poblacion"):
            self.assertNotIn(crudo, cuerpo, f"{crudo} no debe ir al HTML sin pasar por frase() y esc()")

    def test_la_franja_del_aviso_es_el_primer_elemento_de_la_app(self):
        html = (MAPA / "index.html").read_text(encoding="utf-8")
        self.assertRegex(html, r'<div class="app">\s*<p class="sim-aviso" role="note">' + re.escape(AVISO) + r"</p>")
        self.assertEqual(html.count("sim-aviso"), 1)
        css = (MAPA / "explorar.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"\.sim-aviso\{[^}]*font-size:1[3-9]px")  # legible: nunca por debajo de 12 px


SCRIPT_PARIDAD = r"""
const fs = require("fs"), E = require(process.argv[1]);
const entrada = JSON.parse(fs.readFileSync(0, "utf8"));
const frases = idx => E.lista(idx).map(e => [e.territorio, e.distrito, E.frase(e)]);
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const h = (idx, t, d) => E.html(idx, t, d, esc);
const s = entrada.sintetico, hostil = entrada.hostil, vacio = entrada.sinBloques;
console.log(JSON.stringify({
  real: { frases: frases(entrada.real), resumen: E.resumen(entrada.real) },
  sintetico: { frases: frases(s), resumen: E.resumen(s) },
  barrido: entrada.ratios.map(r => E.desviacion(r)),
  sinRatio: [E.desviacion(null), E.desviacion(undefined), E.desviacion("x")],
  corta: [E.corta(s, "nac01", 3), E.corta(s, "nac01", 1), E.corta(s, "nac99", 3), E.corta(s, "", 3), E.corta(s, null, null)],
  html: { espana: h(s, "", null), provincia: h(s, "nac01", null), sinExcepciones: h(s, "nac03", null), distritoExento: h(s, "nac01", 3), distritoNo: h(s, "nac01", 1),
          hostil: h(hostil, "nac01", null), sinBloques: [h(vacio, "", null), h(vacio, "nac01", null), h(vacio, "nac01", 3)] },
}));
"""


def _node_paridad(entrada: dict) -> dict:
    r = subprocess.run([NODE, "-e", SCRIPT_PARIDAD, str(MAPA / "excepciones.js")], input=json.dumps(entrada), capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise AssertionError(r.stderr[-3000:])
    return json.loads(r.stdout)


def _sintetico():
    """Casos de borde: con y sin nombre, partición, sin ratio, otro autor, dos exenciones sobre un distrito, orden numérico, una exención sin distritos y un territorio sin bloque."""
    idx = indice(
        nac02=("Beta", 12, [exencion(distritos=[(10, 100, 1.0), (2, 1234567, 0.3075), (9, 999, 0.9996)])]),
        nac01=("Alfa", 5, [exencion(nombre="Villa Uno", el="2026-11-02", distritos=[(3, 12345, 0.9)]),
                           exencion(tipo="particion", codigo="01-G01", nombre="No se publica", el="2026-12-05", por="Otra Persona", distritos=[(3, 12345, 0.9), (4, 2000, 1.1)]),
                           exencion(codigo="00002", el="2027-01-09", por="Ana Pérez", distritos=[(5, 1000, None)]),
                           exencion(tipo="particion", codigo="01-G02", distritos=[])]))
    idx["territorios"]["nac03"] = {"provincia": "Gamma", "n_distritos": 3, "distritos": [{}, {}, {}]}  # sin bloque `excepciones` mientras otros territorios sí lo traen
    return idx


class ParidadConPython(unittest.TestCase):
    """La frase y el porcentaje del visor son los de `excepciones_publicas` (dos implementaciones de una misma plantilla)."""

    @classmethod
    def setUpClass(cls):
        cls.real = json.loads((ROOT / "datos/abiertos/INDEX.json").read_text(encoding="utf-8"))
        cls.sintetico = _sintetico()
        hostil = indice(nac01=("A&B <i>", 3, [exencion(nombre="<img src=x onerror=alert(1)>", por="<script>x</script>", distritos=[(2, 500, 0.5)])]))
        sin_bloques = {"territorios": {"nac01": {"provincia": "Alfa", "n_distritos": 3, "distritos": [{}, {}, {}]}}}
        cls.ratios = [k / 10000 for k in range(30001)]
        cls.js = _node_paridad({"real": cls.real, "sintetico": cls.sintetico, "hostil": hostil, "sinBloques": sin_bloques, "ratios": cls.ratios}) if NODE else None

    def setUp(self):
        if self.js is None:
            if os.environ.get("DDD_EXIGE_PLAYWRIGHT") == "1":
                self.fail("DDD_EXIGE_PLAYWRIGHT=1 y no hay node: el test no puede omitirse en la CI")
            self.skipTest("sin node")

    def test_la_frase_de_cada_distrito_exento_de_index_json_es_la_misma(self):
        esperadas = [[e["territorio"], e["distrito"], ep.frase_distrito(e)] for e in ep.excepciones_de(self.real)]
        self.assertGreaterEqual(len(esperadas), 1)
        self.assertEqual(self.js["real"]["frases"], esperadas)
        self.assertEqual(self.js["real"]["resumen"], list(ep.resumen(self.real)))

    def test_los_casos_sinteticos_dan_la_misma_frase_y_el_mismo_orden(self):
        esperadas = [[e["territorio"], e["distrito"], ep.frase_distrito(e)] for e in ep.excepciones_de(self.sintetico)]
        self.assertEqual(self.js["sintetico"]["frases"], esperadas)
        self.assertEqual(self.js["sintetico"]["resumen"], list(ep.resumen(self.sintetico)))
        # y los casos son los que dicen ser (si no, la comparación de arriba no probaría nada)
        self.assertEqual([x[:2] for x in esperadas], [["nac01", 3], ["nac01", 4], ["nac01", 5], ["nac02", 2], ["nac02", 9], ["nac02", 10]])
        self.assertIn("Excepciones decididas por el propietario del proyecto el 2 de noviembre de 2026 y por Otra Persona el 5 de diciembre de 2026.", esperadas[0][2])
        self.assertNotIn("(", esperadas[1][2])  # una partición no lleva nombre
        self.assertTrue(esperadas[2][2].startswith("Alfa, distrito 5: ") and "%" not in esperadas[2][2])  # municipio sin nombre y sin ratio: ni paréntesis ni porcentaje
        self.assertIn(f"{MENOS}69,3 %", esperadas[3][2])  # 0,3075: el 5 redondea por exceso

    def test_el_porcentaje_coincide_en_los_30001_ratios_de_cuatro_decimales(self):
        esperado = [ep._desviacion(r) for r in self.ratios]
        self.assertEqual(self.js["barrido"], esperado)
        self.assertEqual(self.js["sinRatio"], ["", "", ""])
        self.assertEqual(ep._desviacion(None), "")

    def test_la_fila_corta_de_un_distrito(self):
        corta = self.js["corta"]
        self.assertEqual(corta[0], "Exento: " + MENOS + "10,0 % respecto a la media. Excepciones decididas por el propietario del proyecto el 2 de noviembre de 2026 y por Otra Persona el 5 de diciembre de 2026.")
        self.assertEqual(corta[1], "")  # distrito no exento
        self.assertEqual(corta[2:], ["", "", ""])  # territorio desconocido, sin territorio o sin distrito: ninguna afirmación

    def test_el_html_del_panel_para_cada_seleccion(self):
        h = self.js["html"]
        n, total, mapas = ep.resumen(self.sintetico)
        self.assertIn(f"Distritos exentos del suelo de población: {n} de {total} en {mapas} mapas", h["espana"])
        self.assertEqual(h["espana"].count("<li>"), n)
        self.assertIn("Excepción al suelo de población", h["provincia"])
        self.assertEqual(h["provincia"].count("<li>"), 3)  # los distritos 3, 4 y 5 de Alfa
        self.assertIn("Ningún distrito de esta selección está exento del suelo de población.", h["sinExcepciones"])
        self.assertNotIn("<li>", h["sinExcepciones"])
        self.assertEqual(h["distritoExento"].count("<li>"), 1)
        self.assertEqual(h["distritoNo"], "")  # un distrito sin exención no lleva ningún aviso

    def test_el_texto_se_escapa(self):
        hostil = self.js["html"]["hostil"]
        self.assertNotIn("<img", hostil)
        self.assertNotIn("<script", hostil)
        self.assertIn("&lt;img src=x onerror=alert(1)&gt;", hostil)
        self.assertIn("A&amp;B &lt;i&gt;", hostil)
        self.assertEqual(len(re.findall(r"<(?:div|h3|p|ul|li)\b", hostil)), 5)  # solo las etiquetas propias: div, h3, p, ul, li

    def test_sin_bloques_de_excepciones_el_visor_no_afirma_nada(self):
        # un INDEX anterior a M-A4CERT-13 no permite decir «ningún distrito está exento»: no sabe
        self.assertEqual(self.js["html"]["sinBloques"], ["", "", ""])


def _navegador():
    if not NODE:
        return None
    r = subprocess.run([NODE, str(ROOT / "pruebas/tests/test_visor_v4_excepciones.js")], capture_output=True, text=True, timeout=400)
    if "Cannot find module 'playwright'" in r.stderr:
        return None
    if r.returncode != 0:
        raise AssertionError(r.stderr[-3000:])
    return json.loads(r.stdout.strip().splitlines()[-1])


MURCIA = "Murcia, distrito 7 (Águilas): 36.684 habitantes, " + MENOS + "69,3 % respecto a la media de sus distritos. Excepción decidida por el propietario del proyecto el 2 de noviembre de 2026."
BALEARES_9 = "Baleares, distrito 9: 93.601 habitantes, " + MENOS + "22,6 % respecto a la media de sus distritos. Excepción decidida por el propietario del proyecto el 31 de octubre de 2026."
BALEARES_10 = "Baleares, distrito 10: 76.968 habitantes, " + MENOS + "36,5 % respecto a la media de sus distritos. Excepción decidida por el propietario del proyecto el 31 de octubre de 2026."  # 0,6355: empate, redondea por exceso
PONTEVEDRA = ("Pontevedra, distrito 8 (Cangas): 88.197 habitantes, " + MENOS + "25,5 % respecto a la media de sus distritos. "
              "Excepciones decididas por el propietario del proyecto el 1 de noviembre de 2026 y por Ana Pérez el 5 de diciembre de 2026.")
FILA_MURCIA = "Exento: " + MENOS + "69,3 % respecto a la media. Excepción decidida por el propietario del proyecto el 2 de noviembre de 2026."
FILA_PONTEVEDRA = "Exento: " + MENOS + "25,5 % respecto a la media. Excepciones decididas por el propietario del proyecto el 1 de noviembre de 2026 y por Ana Pérez el 5 de diciembre de 2026."


class Navegador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = _navegador()

    def setUp(self):
        if self.m is None:
            if os.environ.get("DDD_EXIGE_PLAYWRIGHT") == "1":
                self.fail("DDD_EXIGE_PLAYWRIGHT=1 y no hay node o playwright: el test no puede omitirse en la CI")
            self.skipTest("sin node o playwright")

    def test_consola_limpia_y_sin_violaciones_de_csp_en_todos_los_recorridos(self):
        for escenario in ("escritorio", "murcia7", "murcia1", "pontevedra8", "sinBloques", "movil"):
            with self.subTest(escenario):
                r = self.m[escenario]
                self.assertEqual(r["errores"], [], "console.error")
                self.assertEqual(r["paginas"], [], "errores de página")
                self.assertEqual(r["fallos"], [], "peticiones fallidas o con estado >= 400")
                self.assertEqual(r["csp"], [], "violaciones de CSP")

    def test_excepciones_js_se_pide_una_sola_vez_al_abrir_el_mapa(self):
        for escenario in ("escritorio", "murcia7", "sinBloques", "movil"):
            self.assertEqual(self.m[escenario]["excepcionesJs"], 1, escenario)

    def test_la_franja_entra_entera_en_la_primera_pantalla_de_escritorio_y_nada_la_tapa(self):
        f = self.m["escritorio"]["franja"]
        self.assertIsNotNone(f, "falta la franja .sim-aviso en el mapa")
        self.assertEqual((f["texto"], f["rol"], f["primero"]), (AVISO, "note", True))
        self.assertTrue(f["visible"] and f["encima"])
        self.assertEqual(f["desplazamiento"], 0)
        self.assertGreaterEqual(f["arriba"], 0)
        self.assertLessEqual(f["abajo"], f["ventanaAlto"])
        self.assertGreaterEqual(f["izquierda"], 0)
        self.assertLessEqual(f["derecha"], f["ventanaAncho"])
        self.assertGreaterEqual(f["fuente"], 13)
        self.assertLessEqual(f["abajo"], f["siguienteArriba"])  # no se solapa con lo que viene debajo
        c = self.m["escritorio"]["control"]  # control negativo: la medida de «dentro de la pantalla» distingue un elemento a 5000 px
        self.assertGreater(c["abajo"], c["ventanaAlto"])

    def test_la_franja_sigue_en_el_ambito_autonomico(self):
        f = self.m["escritorio"]["autonomico"]["franja"]
        self.assertIsNotNone(f, "falta la franja .sim-aviso en el mapa")
        self.assertEqual((f["texto"], f["visible"], f["encima"]), (AVISO, True, True))

    def test_movil_390x844_la_franja_entra_entera_y_el_mapa_sigue_en_la_primera_pantalla(self):
        m = self.m["movil"]
        f = m["franja"]
        self.assertIsNotNone(f, "falta la franja .sim-aviso en el mapa")
        self.assertEqual((f["texto"], f["visible"], f["encima"], f["desplazamiento"]), (AVISO, True, True, 0))
        self.assertGreaterEqual(f["arriba"], 0)
        self.assertLessEqual(f["abajo"], f["ventanaAlto"])
        self.assertGreaterEqual(f["izquierda"], 0)
        self.assertLessEqual(f["derecha"], f["ventanaAncho"])
        self.assertLessEqual(f["abajo"], f["siguienteArriba"])
        self.assertLessEqual(m["medidas"]["anchoPagina"], m["medidas"]["anchoVentana"])  # sin desbordamiento horizontal
        self.assertLess(m["medidas"]["mapaArriba"], 600)  # la franja no empuja el mapa fuera de la primera pantalla (test_visor_v4_consola_csp_movil)
        self.assertTrue(m["medidas"]["textosDelAviso"])
        self.assertGreaterEqual(min(m["medidas"]["textosDelAviso"]), 12)

    def test_espana_lista_los_distritos_exentos_con_las_cifras_del_indice(self):
        e = self.m["escritorio"]["espana"]
        esperado = self.m["esperado"]
        self.assertEqual(e["titulo"], f"Distritos exentos del suelo de población: 4 de {esperado['distritos']} en {esperado['mapas']} mapas")
        self.assertEqual(e["frases"], [BALEARES_9, BALEARES_10, MURCIA, PONTEVEDRA])  # por territorio y número de distrito; Pontevedra 8 una sola vez con sus dos decisiones
        self.assertEqual((e["listas"], e["marcas"], e["nota"]), (1, 1, None))

    def test_cada_provincia_dice_solo_lo_suyo_con_la_capa_de_puntos_de_salida(self):
        # elegir una provincia con la capa de puntos activa no fija `S.province`: la primera versión dejaba el panel vacío
        e = self.m["escritorio"]
        for clave, frases in (("murcia", [MURCIA]), ("baleares", [BALEARES_9, BALEARES_10]), ("pontevedra", [PONTEVEDRA])):
            with self.subTest(clave):
                self.assertEqual(e[clave]["titulo"], "Excepción al suelo de población")
                self.assertEqual(e[clave]["frases"], frases)
        h = e["huesca"]
        self.assertEqual((h["titulo"], h["frases"], h["listas"]), (None, [], 0))
        self.assertEqual(h["nota"], "Ningún distrito de esta selección está exento del suelo de población.")

    def test_el_ambito_autonomico_no_afirma_nada_del_suelo(self):
        # INDEX.json describe los mapas provinciales; con los parlamentos autonómicos el panel no dice nada del suelo
        self.assertEqual(self.m["escritorio"]["autonomico"]["panel"], {"titulo": None, "frases": [], "nota": None, "marcas": 0, "listas": 0})

    def test_un_distrito_exento_trae_su_fila_en_la_ventana_y_en_las_cifras_y_su_frase_en_el_panel(self):
        for clave, fila, frase in (("murcia7", FILA_MURCIA, MURCIA), ("pontevedra8", FILA_PONTEVEDRA, PONTEVEDRA)):
            with self.subTest(clave):
                x = self.m[clave]
                self.assertEqual([f for f in x["filas"] if f[0] == "Suelo de población"], [["Suelo de población", fila]])  # ventana del mapa
                self.assertEqual([f for f in x["cifras"] if f[0] == "Suelo de población"], [["Suelo de población", fila]])  # cuadro de cifras de la selección
                self.assertEqual((x["panel"]["titulo"], x["panel"]["frases"]), ("Excepción al suelo de población", [frase]))  # solo su distrito, no la lista de la provincia

    def test_un_distrito_que_no_es_exento_no_lleva_ni_fila_ni_aviso(self):
        x = self.m["murcia1"]
        self.assertEqual(x["nombre"], "Distrito 1")
        self.assertEqual([f for f in x["filas"] + x["cifras"] if f[0] == "Suelo de población"], [])
        self.assertEqual((x["panel"]["titulo"], x["panel"]["frases"], x["panel"]["nota"], x["panel"]["marcas"]), (None, [], None, 0))

    def test_sin_bloques_de_excepciones_en_el_indice_el_panel_calla(self):
        s = self.m["sinBloques"]
        for clave in ("espana", "murcia"):
            self.assertEqual(s[clave], {"titulo": None, "frases": [], "nota": None, "marcas": 0, "listas": 0}, clave)


if __name__ == "__main__":
    unittest.main()

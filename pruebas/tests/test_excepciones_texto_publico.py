#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pruebas del texto público de las excepciones al suelo de población: «Qué garantías hay» y la frase del visor (M-A6-02).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-20 · ESTADO: candidato
CAMBIOS: 1.0.0 — fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
QUÉ COMPRUEBA: (1) el bloque de excepciones de `garantias.md` es exactamente el que genera `excepciones_publicas.bloque_garantias` desde `datos/abiertos/INDEX.json`
  (si se regenera el paquete y se olvida `python motor/herramientas/excepciones_publicas.py docs`, falla con esa orden); lleva una sola pareja de marcas; cada distrito exento
  de INDEX.json sale con su población y su porcentaje (esperados calculados aparte, recorriendo el JSON a mano y con `Decimal`); sin jerga ni códigos internos; el capítulo 6 de
  `metodo.md` remite a las garantías y no repite cifras. (2) el porcentaje respecto a la media: casos fijos y barrido de los 30.001 ratios de cuatro decimales de 0,0000 a 3,0000
  contra un cálculo con `Decimal` (la implementación del módulo usa enteros). (3) la frase de un distrito con casos sintéticos: municipio con y sin nombre, partición, sin ratio,
  otro autor, dos exenciones sobre el mismo distrito, orden numérico y exención sin distritos. (4) `aplicar_bloque`: sustituye, es idempotente y falla cerrado si faltan, se repiten
  o van al revés las marcas. (5) la línea de órdenes `docs [--comprobar]`: 0 con el bloque al día, 1 con uno desfasado, y sin `--comprobar` lo reescribe.
  La paridad con el visor (excepciones.js: misma frase y mismo porcentaje, con node) está en test_visor_v4_excepciones.py.
MOTIVO: sin estas pruebas, una cifra de excepción escrita a mano en un texto público o un INDEX.json regenerado sin actualizar «Qué garantías hay» dejarían al público leyendo
  un número que ya no es el de los mapas (M-A6-02, auditoría del 20-12-2026). Los números del bloque salen siempre de INDEX.json.
"""
import contextlib
import copy
import io
import json
import re
import sys
import tempfile
import unittest
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import excepciones_publicas as ep  # noqa: E402

INDEX = ROOT / "datos/abiertos/INDEX.json"
DOCS = ROOT / "documentacion/documentacion_publica/docs"
GARANTIAS = DOCS / "garantias.md"
METODO = DOCS / "metodo.md"
MENOS = "\u2212"
ORDEN = "python motor/herramientas/excepciones_publicas.py docs"
# La lista de palabras que veta test_visor_v4_base en los textos para el público general (no se importa: aquí solo importa que el bloque no las use).
JERGA = ["commit", "GerryChain", "GeoJSON", "ZIP", "sha256", "SHA-256", "R2", "workflow", "artefacto", "checkpoint", "ensemble",
         "CRS", "JSON", "CSV", "hash", "run", "grafo", "pipeline", "portfolio", "script", "repositorio", "legacy"]


def indice_real():
    return json.loads(INDEX.read_text(encoding="utf-8"))


def porcentaje_esperado(k: int) -> str:
    """«−69,3 %» para un ratio de k/10000, con `Decimal` y redondeo «mitad hacia fuera»: otra implementación que la del módulo (que usa enteros)."""
    p = (Decimal(k) - Decimal(10000)) / Decimal(100)
    q = p.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    signo = MENOS if q < 0 else ("+" if q > 0 else "")
    return (signo + str(abs(q))).replace(".", ",") + " %"


def miles_esperado(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def exentos_a_mano(idx: dict) -> dict:
    """{(territorio, distrito): (circunscripcion, poblacion, ratio_media, nombre del municipio o '')} leído del JSON sin usar el módulo."""
    salida = {}
    for t, e in idx["territorios"].items():
        blq = e.get("excepciones")
        if not blq:
            continue
        for ex in blq["exenciones"]:
            for d in ex["distritos"]:
                salida[(t, d["distrito"])] = (blq["circunscripcion"], d["poblacion"], d.get("ratio_media"), ex.get("nombre") or "")
    return salida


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


class BloqueDeGarantias(unittest.TestCase):
    """El texto de «Qué garantías hay» frente a INDEX.json real."""

    @classmethod
    def setUpClass(cls):
        cls.idx = indice_real()
        cls.texto = GARANTIAS.read_text(encoding="utf-8")
        cls.generado = ep.bloque_garantias(cls.idx)

    def test_el_bloque_de_garantias_es_el_que_genera_index_json(self):
        self.assertEqual(ep.aplicar_bloque(self.texto, self.generado), self.texto,
                         f"garantias.md no sigue a datos/abiertos/INDEX.json: ejecuta `{ORDEN}` y sube el cambio")

    def test_las_marcas_van_una_vez_y_en_orden(self):
        inicios = ep.RE_INICIO.findall(self.texto)
        self.assertEqual(len(inicios), 1)
        self.assertEqual(self.texto.count(ep.FIN), 1)
        self.assertLess(self.texto.index(inicios[0]), self.texto.index(ep.FIN))
        self.assertIn(ep.INICIO, self.texto)  # con la explicación de quién lo genera: nadie lo edita a mano creyendo que es texto suelto

    def test_el_bloque_va_en_su_seccion_despues_de_la_salvedad(self):
        # el lector no llega a la lista sin haber leído, en la misma sección, que el suelo de población tiene excepciones expresas
        antes = self.texto[:self.texto.index(ep.RE_INICIO.search(self.texto).group(0))]
        seccion = antes[antes.rindex("\n## "):]
        self.assertIn("suelo de población", seccion)
        self.assertRegex(seccion, r"(?i)excepciones expresas")
        despues = self.texto[self.texto.index(ep.FIN):]
        self.assertRegex(despues, r"\n## ")  # y la sección sigue después del bloque: no es el final del documento

    def test_cada_distrito_exento_sale_con_su_poblacion_y_su_porcentaje(self):
        esperados = exentos_a_mano(self.idx)
        self.assertGreaterEqual(len(esperados), 1)  # el paquete publicado tiene excepciones; si algún día no, esta prueba y el bloque hay que revisarlos juntos
        lineas = [x for x in self.generado.splitlines() if x.startswith("- ")]
        self.assertEqual(len(lineas), len(esperados))
        for (t, d), (circ, pob, ratio, nombre) in sorted(esperados.items()):
            with self.subTest(t=t, distrito=d):
                propias = [x for x in lineas if x.startswith(f"- {circ}, distrito {d}:") or x.startswith(f"- {circ}, distrito {d} (")]
                self.assertEqual(len(propias), 1, propias)
                linea = propias[0]
                self.assertIn(f"{miles_esperado(pob)} habitantes", linea)
                self.assertIn(f"{porcentaje_esperado(round(ratio * 10000))} respecto a la media de sus distritos", linea)
                self.assertEqual(f"({nombre})" in linea, bool(nombre))
                self.assertRegex(linea, r"Excepci[oó]n decidida por el propietario del proyecto el \d{1,2} de [a-z]+ de \d{4}\.$")

    def test_las_cifras_del_encabezado_son_las_de_index_json(self):
        exentos = len(exentos_a_mano(self.idx))
        total = sum(len(e["distritos"]) for e in self.idx["territorios"].values())
        mapas = len(self.idx["territorios"])
        self.assertIn(f"En {exentos} de los {total} distritos de los {mapas} mapas", self.generado)
        self.assertEqual(ep.resumen(self.idx), (exentos, total, mapas))

    def test_el_bloque_esta_en_lenguaje_llano(self):
        visible = re.sub(r"<!--.*?-->", " ", self.generado, flags=re.S)  # los comentarios no se ven (el de inicio cita INDEX.json y la herramienta)
        for j in JERGA:
            self.assertIsNone(re.search(r"(?i)\b%s\b" % re.escape(j), visible), j)
        self.assertIsNone(re.search(r"\b[PM]\d{2}\b", visible), "código interno de fase")
        self.assertNotIn("nac", visible)  # ni ids de territorio: solo nombres de provincia y números de distrito

    def test_el_capitulo_de_metodo_remite_a_las_garantias_sin_cifras(self):
        md = re.sub(r"<!--.*?-->", " ", METODO.read_text(encoding="utf-8"), flags=re.S)  # la cabecera de versiones cita la tarea
        parrafos = [x for x in re.split(r"\n\s*\n", md) if "excepciones expresas" in x]
        self.assertEqual(len(parrafos), 1)
        self.assertIn("(garantias.html)", parrafos[0])
        self.assertIsNone(re.search(r"\d", parrafos[0].replace("garantias.html", "")), "el párrafo de metodo.md no lleva cifras: están en «Qué garantías hay»")
        self.assertTrue(re.search(r"(?m)^## 6\. ", md[:md.index(parrafos[0])]) and not re.search(r"(?m)^## 7\. ", md[:md.index(parrafos[0])]),
                        "el párrafo va en el capítulo 6 (comprobación de cada distrito)")


class Porcentaje(unittest.TestCase):
    def test_casos_fijos(self):
        for ratio, esperado in ((0.3073, MENOS + "69,3 %"), (1.0, "0,0 %"), (1.2345, "+23,5 %"), (0.9996, "0,0 %"), (0.9995, MENOS + "0,1 %"), (1.0005, "+0,1 %"),
                                (0.3075, MENOS + "69,3 %"), (0.0, MENOS + "100,0 %"), (2.0, "+100,0 %"), (1, "0,0 %")):
            with self.subTest(ratio=ratio):
                self.assertEqual(ep._desviacion(ratio), esperado)
        self.assertEqual(ep._desviacion(None), "")

    def test_barrido_de_todos_los_ratios_de_cuatro_decimales(self):
        for k in range(0, 30001):
            esperado = porcentaje_esperado(k)
            obtenido = ep._desviacion(k / 10000)
            if obtenido != esperado:  # solo se arma el mensaje al fallar: 30.001 subTest serían lentos
                self.fail(f"ratio {k / 10000}: {obtenido!r} y el cálculo con Decimal da {esperado!r}")

    def test_el_signo_es_el_menos_tipografico_y_el_cero_no_lleva_signo(self):
        self.assertTrue(ep._desviacion(0.5).startswith(MENOS))
        self.assertNotIn("-", ep._desviacion(0.5))
        for k in range(9995, 10005):
            self.assertFalse(ep._desviacion(k / 10000).startswith((MENOS, "+")) and ep._desviacion(k / 10000) == "0,0 %", k)
        self.assertEqual(ep._desviacion(1.0), "0,0 %")


class FraseDeUnDistrito(unittest.TestCase):
    def frases(self, idx):
        return [ep.frase_distrito(e) for e in ep.excepciones_de(idx)]

    def test_municipio_con_nombre(self):
        idx = indice(nac01=("Alfa", 5, [exencion(nombre="Villa Uno", distritos=[(3, 12345, 0.9)])]))
        self.assertEqual(self.frases(idx), [f"Alfa, distrito 3 (Villa Uno): 12.345 habitantes, {MENOS}10,0 % respecto a la media de sus distritos. "
                                            "Excepción decidida por el propietario del proyecto el 2 de noviembre de 2026."])

    def test_municipio_sin_nombre_y_particion_no_llevan_parentesis(self):
        idx = indice(nac01=("Alfa", 5, [exencion(codigo="00001", distritos=[(1, 1000, 1.0)]),
                                        exencion(tipo="particion", codigo="01-G01", nombre="No se publica", distritos=[(2, 2000, 1.1)])]))
        frases = self.frases(idx)
        self.assertEqual(len(frases), 2)
        for f in frases:
            self.assertNotIn("(", f)
        self.assertIn("Alfa, distrito 1: 1.000 habitantes, 0,0 % respecto", frases[0])
        self.assertIn("Alfa, distrito 2: 2.000 habitantes, +10,0 % respecto", frases[1])

    def test_sin_ratio_no_hay_porcentaje(self):
        idx = indice(nac01=("Alfa", 5, [exencion(distritos=[(3, 999, None)])]))
        self.assertEqual(self.frases(idx), ["Alfa, distrito 3: 999 habitantes. Excepción decidida por el propietario del proyecto el 2 de noviembre de 2026."])
        sin_clave = copy.deepcopy(idx)
        del sin_clave["territorios"]["nac01"]["excepciones"]["exenciones"][0]["distritos"][0]["ratio_media"]
        self.assertEqual(self.frases(sin_clave), self.frases(idx))

    def test_otro_autor_se_cita_tal_cual(self):
        idx = indice(nac01=("Alfa", 5, [exencion(por="Ana Pérez", el="2027-01-09", distritos=[(3, 5000, 0.5)])]))
        self.assertTrue(self.frases(idx)[0].endswith("Excepción decidida por Ana Pérez el 9 de enero de 2027."))

    def test_dos_exenciones_sobre_el_mismo_distrito_van_las_dos_por_fecha(self):
        idx = indice(nac01=("Alfa", 5, [exencion(tipo="particion", codigo="01-G01", el="2026-12-05", por="Otra Persona", distritos=[(3, 5000, 0.5)]),
                                        exencion(nombre="Villa Uno", el="2026-11-02", distritos=[(3, 5000, 0.5)])]))
        self.assertEqual(len(ep.excepciones_de(idx)), 1)  # un distrito, no dos líneas
        self.assertEqual(self.frases(idx), [f"Alfa, distrito 3 (Villa Uno): 5.000 habitantes, {MENOS}50,0 % respecto a la media de sus distritos. "
                                            "Excepciones decididas por el propietario del proyecto el 2 de noviembre de 2026 y por Otra Persona el 5 de diciembre de 2026."])

    def test_el_orden_es_por_territorio_y_por_numero_de_distrito(self):
        idx = indice(nac02=("Beta", 12, [exencion(distritos=[(10, 100, 1.0), (2, 100, 1.0), (9, 100, 1.0)])]),
                     nac01=("Alfa", 5, [exencion(distritos=[(5, 100, 1.0)])]))
        self.assertEqual([(e["territorio"], e["distrito"]) for e in ep.excepciones_de(idx)], [("nac01", 5), ("nac02", 2), ("nac02", 9), ("nac02", 10)])

    def test_una_exencion_sin_distritos_no_sale(self):
        idx = indice(nac01=("Alfa", 5, [exencion(tipo="particion", codigo="01-G01", distritos=[])]))
        self.assertEqual(ep.excepciones_de(idx), [])
        self.assertIn("Ninguno de los 5 distritos de los 1 mapas está exento", ep.bloque_garantias(idx))

    def test_sin_bloque_de_excepciones_en_ningun_territorio_el_texto_no_afirma_nada_raro(self):
        idx = {"territorios": {"nac01": {"provincia": "Alfa", "n_distritos": 3, "distritos": [{}, {}, {}]}}}
        self.assertEqual(ep.excepciones_de(idx), [])
        self.assertEqual(ep.resumen(idx), (0, 3, 1))

    def test_miles_y_fechas(self):
        for n, esperado in ((999, "999"), (1000, "1.000"), (1234567, "1.234.567"), (36684, "36.684")):
            idx = indice(nac01=("Alfa", 5, [exencion(distritos=[(1, n, 1.0)])]))
            self.assertIn(f": {esperado} habitantes", self.frases(idx)[0])
        for el, esperado in (("2026-01-01", "1 de enero de 2026"), ("2026-12-31", "31 de diciembre de 2026"), ("2027-02-09", "9 de febrero de 2027")):
            idx = indice(nac01=("Alfa", 5, [exencion(el=el, distritos=[(1, 100, 1.0)])]))
            self.assertIn(f"el {esperado}.", self.frases(idx)[0])

    def test_sin_circunscripcion_en_el_bloque_la_frase_usa_la_clave_del_territorio(self):
        idx = indice(nac01=("Alfa", 5, [exencion(distritos=[(1, 100, 1.0)])]))
        self.assertTrue(self.frases(idx)[0].startswith("Alfa, distrito 1"))
        del idx["territorios"]["nac01"]["excepciones"]["circunscripcion"]
        self.assertTrue(self.frases(idx)[0].startswith("nac01, distrito 1"))  # el bloque de INDEX.json siempre la trae; esto solo evita una frase sin sujeto


class AplicarBloque(unittest.TestCase):
    BASE = f"antes\n\n{ep.INICIO}\n\nviejo\n\n{ep.FIN}\n\ndespués\n"

    def test_sustituye_lo_que_hay_entre_las_marcas_y_deja_el_resto(self):
        nuevo = ep.aplicar_bloque(self.BASE, f"{ep.INICIO}\n\nnuevo\n\n{ep.FIN}\n")
        self.assertEqual(nuevo, f"antes\n\n{ep.INICIO}\n\nnuevo\n\n{ep.FIN}\n\ndespués\n")

    def test_es_idempotente(self):
        bloque = f"{ep.INICIO}\n\nnuevo\n\n{ep.FIN}\n"
        una = ep.aplicar_bloque(self.BASE, bloque)
        self.assertEqual(ep.aplicar_bloque(una, bloque), una)

    def test_la_marca_de_inicio_puede_ir_sin_la_explicacion_la_primera_vez(self):
        texto = "antes\n\n<!-- excepciones:inicio -->\n\n<!-- excepciones:fin -->\n\ndespués\n"
        nuevo = ep.aplicar_bloque(texto, f"{ep.INICIO}\n\nnuevo\n\n{ep.FIN}\n")
        self.assertEqual(nuevo, f"antes\n\n{ep.INICIO}\n\nnuevo\n\n{ep.FIN}\n\ndespués\n")

    def test_un_texto_que_acaba_en_la_marca_de_fin_no_pierde_su_salto_de_linea(self):
        nuevo = ep.aplicar_bloque(f"{ep.INICIO}\nx\n{ep.FIN}", f"{ep.INICIO}\n\nnuevo\n\n{ep.FIN}\n")
        self.assertTrue(nuevo.endswith(ep.FIN + "\n"))

    def test_sin_marcas_repetidas_o_al_reves_falla_cerrado(self):
        malos = {"sin inicio": f"a\n{ep.FIN}\n", "sin fin": f"a\n{ep.INICIO}\n", "ninguna": "a\n",
                 "inicio repetido": f"{ep.INICIO}\n{ep.INICIO}\n{ep.FIN}\n", "fin repetido": f"{ep.INICIO}\n{ep.FIN}\n{ep.FIN}\n",
                 "al revés": f"{ep.FIN}\n{ep.INICIO}\n"}
        for nombre, texto in malos.items():
            with self.subTest(nombre):
                with self.assertRaises(ep.ErrorExcepciones) as cm:
                    ep.aplicar_bloque(texto, "x\n")
                self.assertIn("MARCAS_AUSENTES", str(cm.exception))


class LineaDeOrdenes(unittest.TestCase):
    """`docs [--comprobar] --raiz <carpeta>` con un INDEX.json y un garantias.md sintéticos."""

    def preparar(self, tmp: Path, texto: str) -> Path:
        (tmp / "datos/abiertos").mkdir(parents=True)
        idx = indice(nac01=("Alfa", 5, [exencion(nombre="Villa Uno", distritos=[(3, 12345, 0.9)])]))
        (tmp / "datos/abiertos/INDEX.json").write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")
        ruta = tmp / ep.GARANTIAS
        ruta.parent.mkdir(parents=True)
        ruta.write_text(texto, encoding="utf-8")
        return ruta

    def ejecutar(self, tmp: Path, *args) -> tuple[int, str, str]:
        salida, error = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(error):
            codigo = ep.main(["docs", *args, "--raiz", str(tmp)])
        return codigo, salida.getvalue(), error.getvalue()

    def test_comprobar_da_cero_con_el_bloque_al_dia_y_uno_con_uno_desfasado(self):
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            ruta = self.preparar(tmp, f"# G\n\n{ep.INICIO}\n\nviejo\n\n{ep.FIN}\n\ncola\n")
            codigo, _, error = self.ejecutar(tmp, "--comprobar")
            self.assertEqual(codigo, 1)
            self.assertIn(ORDEN, error)  # el mensaje dice qué ejecutar
            self.assertIn("viejo", ruta.read_text(encoding="utf-8"))  # comprobar no escribe
            codigo, salida, _ = self.ejecutar(tmp)
            self.assertEqual(codigo, 0)
            self.assertIn("escrito:", salida)
            escrito = ruta.read_text(encoding="utf-8")
            self.assertNotIn("viejo", escrito)
            self.assertIn("Alfa, distrito 3 (Villa Uno): 12.345 habitantes", escrito)
            self.assertTrue(escrito.startswith("# G\n\n") and escrito.endswith("\n\ncola\n"))
            codigo, salida, _ = self.ejecutar(tmp, "--comprobar")
            self.assertEqual(codigo, 0)
            self.assertIn("OK:", salida)

    def test_con_las_marcas_mal_puestas_falla_con_el_codigo_de_error_del_modulo(self):
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            self.preparar(tmp, "# G\n\nsin marcas\n")
            with self.assertRaises(ep.ErrorExcepciones):
                self.ejecutar(tmp, "--comprobar")

    def test_el_repositorio_esta_al_dia(self):
        codigo, salida, error = self.ejecutar(ROOT, "--comprobar")  # con --comprobar: una prueba nunca escribe en el repositorio
        self.assertEqual(codigo, 0, f"{error or salida}\nejecuta `{ORDEN}`")
        self.assertIn("OK:", salida)


if __name__ == "__main__":
    unittest.main()

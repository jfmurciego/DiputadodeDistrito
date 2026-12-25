"""Trinquete de acoplamiento a España (auditoría M-A9GOB-03): ninguna cuenta sube respecto a la base y, si baja, hay que bajar la base.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS 1.0.0: fichero nuevo.
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: la auditoría a9 (H-A9GOB-15) midió el motor atado a España: campos del INE (`CPRO`, `CUMUN`, `CUSEC_KEY`…), ids de territorio
  como literales y páginas del visor con el idioma fijo. `motor/herramientas/auditar_acoplamiento_pais.py` cuenta esos tokens en el
  núcleo, los módulos, las herramientas y el visor; este test lo compara con `motor/configuracion/acoplamiento_base.json`.
  Sube una cuenta → falla (no añadas literales: lee el campo o el id del contrato). Baja una cuenta → falla pidiendo bajar la base
  (`python motor/herramientas/auditar_acoplamiento_pais.py --actualizar`) para que la mejora no se pierda.
QUÉ COMPRUEBA: (1) con árboles sintéticos y cuentas escritas a mano, qué cuenta la herramienta y qué no (comentarios, docstrings,
  carpetas excluidas, ella misma); (2) que subir, bajar o dejar igual da los códigos 1, 2 y 0, y que `--actualizar` baja pero
  nunca sube; (3) sobre el repositorio real, que nada sube ni baja y que la base describe los mismos alcances y tokens que la herramienta.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("auditar_acoplamiento_pais", ROOT / "motor/herramientas/auditar_acoplamiento_pais.py")
aud = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(aud)

NUCLEO_PY = '''"""Docstring: CPRO, CUMUN y provincia no cuentan."""
# comentario con CUMUN y "nac01" que no cuenta
CAMPO = "CPRO"
OTRO = "CPRO"  # CPRO en un comentario al final de línea: no cuenta


def f(territory_id):
    if territory_id == "nac99":
        return "aut03"
    return territory_id in ("aut06", "aut04")
'''
MODULO_PY = 'A = "CUSEC_KEY"\nB = "CUSEC"\n'
HERRAMIENTA_PY = "x = 'provincia'\ny = f\"la {'provincia'} y otra provincia\"\n"
PROPIA_PY = 'T = "CPRO CUMUN provincia nac01"\n'


def crear_arbol(raiz: Path) -> None:
    ficheros = {
        "motor/ddd_core/a.py": NUCLEO_PY,
        "motor/ddd_core/__pycache__/cache.py": 'X = "CPRO"\n',
        "motor/modulos/m.py": MODULO_PY,
        "motor/herramientas/h.py": HERRAMIENTA_PY,
        "motor/herramientas/auditar_acoplamiento_pais.py": PROPIA_PY,  # la herramienta no se cuenta a sí misma
        "motor/territorios/aut03/config/aut03_2025.yaml": "province_field: CPRO\n",  # contratos y datos de territorio: fuera
        "archivo/docs/estudio.py": 'X = "CPRO"\n',
        "pruebas/tests/t.py": 'X = "CPRO"\n',
        "documentacion/d.py": 'X = "CPRO"\n',
        "web/visor/index.html": '<html lang="es"><head></head></html>\n',
        "web/visor/otra.html": '<html lang="en"><head></head></html>\n',
        "web/visor/app.js": 'const p = \'<html lang="es">\' + \'<html lang="es">\';\n',
        "web/visor/estilos.css": 'lang="es"\n',  # extensión fuera del alcance
    }
    for rel, texto in ficheros.items():
        ruta = raiz / rel
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, encoding="utf-8")


def ejecutar(*argumentos: str) -> int:
    """Código de salida de la CLI con su salida silenciada."""
    with contextlib.redirect_stdout(io.StringIO()):
        return aud.main(list(argumentos))


def cuenta(medida: dict, alcance: str, token: str) -> tuple[int, int]:
    c = medida[alcance][token]
    return c["apariciones"], c["ficheros"]


class MedidaSobreArbolSintetico(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._tmp.cleanup)
        cls.raiz = Path(cls._tmp.name)
        crear_arbol(cls.raiz)
        cls.m = aud.medir(cls.raiz)

    def test_campos_del_ine_sin_comentarios_ni_docstrings(self):
        # a.py: dos `"CPRO"` en código; el de la línea con comentario es uno solo; los de docstring y comentarios no cuentan.
        self.assertEqual(cuenta(self.m, "nucleo", "CPRO"), (2, 1))
        self.assertEqual(cuenta(self.m, "nucleo", "CUMUN"), (0, 0))
        self.assertEqual(cuenta(self.m, "nucleo", "provincia"), (0, 0))

    def test_cusec_incluye_a_cusec_key_y_son_cuentas_distintas(self):
        self.assertEqual(cuenta(self.m, "modulos", "CUSEC_KEY"), (1, 1))
        self.assertEqual(cuenta(self.m, "modulos", "CUSEC"), (2, 1))  # `CUSEC_KEY` y `CUSEC`
        self.assertEqual(cuenta(self.m, "modulos", "cusec"), (0, 0))  # distingue mayúsculas

    def test_ids_de_territorio_entre_comillas_y_comparados(self):
        # "nac99", "aut03", "aut06", "aut04" (el id del comentario no cuenta)
        self.assertEqual(cuenta(self.m, "nucleo", "id_entre_comillas"), (4, 1))
        # `== "nac99"` y `in ("aut06"`; `return "aut03"` no es una comparación
        self.assertEqual(cuenta(self.m, "nucleo", "comparacion_id_literal"), (2, 1))

    def test_cuenta_texto_de_cadenas_y_fstrings_de_herramientas(self):
        self.assertEqual(cuenta(self.m, "herramientas", "provincia"), (3, 1))

    def test_la_herramienta_no_se_cuenta_a_si_misma_ni_las_carpetas_excluidas(self):
        self.assertEqual(cuenta(self.m, "herramientas", "CPRO"), (0, 0))
        self.assertEqual(cuenta(self.m, "nucleo", "CPRO"), (2, 1))  # __pycache__, archivo/, pruebas/, documentacion/ y territorios no suman

    def test_paginas_con_idioma_fijo_solo_html_y_js(self):
        self.assertEqual(cuenta(self.m, "visor", "lang_es"), (3, 2))  # index.html (1) y app.js (2); otra.html es `en`; el .css no se lee

    def test_con_texto_completo_si_cuenta_comentarios_y_docstrings(self):
        completo = aud.medir(self.raiz, solo_codigo=False)
        # 2 en código + 1 en el docstring + 1 en el comentario final de línea
        self.assertEqual(cuenta(completo, "nucleo", "CPRO"), (4, 1))
        self.assertEqual(cuenta(completo, "nucleo", "CUMUN"), (2, 1))  # docstring y comentario
        self.assertEqual(cuenta(completo, "nucleo", "id_entre_comillas"), (5, 1))  # + "nac01" del comentario

    def test_un_fichero_que_no_se_puede_analizar_se_cuenta_entero(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            (raiz / "motor/ddd_core").mkdir(parents=True)
            (raiz / "motor/ddd_core/roto.py").write_text('def f(:\n    x = "CPRO"  # CPRO\n', encoding="utf-8")
            self.assertEqual(cuenta(aud.medir(raiz), "nucleo", "CPRO"), (2, 1))

    def test_sin_comentarios_ni_docstrings(self):
        texto = 'def f():\n    """CPRO"""\n    return "a"  # CPRO\n'
        self.assertEqual(aud.sin_comentarios_ni_docstrings(texto), 'def f():\n\n    return "a"  \n')


class Trinquete(unittest.TestCase):
    BASE = {"nucleo": {"CPRO": {"apariciones": 5, "ficheros": 2}}, "visor": {"lang_es": {"apariciones": 16, "ficheros": 16}}}

    def test_sube_baja_o_igual(self):
        actual = {"nucleo": {"CPRO": {"apariciones": 6, "ficheros": 2}}, "visor": {"lang_es": {"apariciones": 15, "ficheros": 16}}}
        subidas, bajadas = aud.comparar(self.BASE, actual)
        self.assertEqual(subidas, ["nucleo/CPRO: apariciones 5 -> 6 (+1)"])
        self.assertEqual(bajadas, ["visor/lang_es: apariciones 16 -> 15 (-1)"])  # mudanza:vieja (la clave «visor/lang_es» es la categoría del informe, no una ruta)
        self.assertEqual(aud.comparar(self.BASE, self.BASE), ([], []))

    def test_una_cuenta_que_falta_en_la_base_es_un_error(self):
        with self.assertRaises(KeyError):
            aud.comparar({"nucleo": {}}, {"nucleo": {"CPRO": {"apariciones": 0, "ficheros": 0}}})

    def test_anadir_una_comparacion_de_id_literal_en_el_nucleo_hace_fallar(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            crear_arbol(raiz)
            base = aud.medir(raiz)
            with (raiz / "motor/ddd_core/a.py").open("a", encoding="utf-8") as f:
                f.write('\n\ndef g(territory_id):\n    if territory_id == "nac98":\n        return 1\n')
            subidas, bajadas = aud.comparar(base, aud.medir(raiz))
            self.assertEqual(bajadas, [])
            self.assertEqual(subidas, ["nucleo/id_entre_comillas: apariciones 4 -> 5 (+1)", "nucleo/comparacion_id_literal: apariciones 2 -> 3 (+1)"])

    def test_cli_codigos_de_salida_y_actualizar_solo_baja(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            crear_arbol(raiz)
            (raiz / "motor/configuracion").mkdir(parents=True)
            aud.escribir_base(raiz, {"esquema": aud.ESQUEMA}, aud.medir(raiz))
            self.assertEqual(ejecutar("--raiz", str(raiz)), 0)
            # sube: falla y --actualizar no toca la base
            with (raiz / "motor/modulos/m.py").open("a", encoding="utf-8") as f:
                f.write('C = "CPRO"\n')
            antes = (raiz / aud.BASE).read_text(encoding="utf-8")
            self.assertEqual(ejecutar("--raiz", str(raiz)), 1)
            self.assertEqual(ejecutar("--raiz", str(raiz), "--actualizar"), 1)
            self.assertEqual((raiz / aud.BASE).read_text(encoding="utf-8"), antes)
            # baja: pide bajar la base (2) y --actualizar la baja (0)
            (raiz / "motor/modulos/m.py").write_text("", encoding="utf-8")
            self.assertEqual(ejecutar("--raiz", str(raiz)), 2)
            self.assertEqual(ejecutar("--raiz", str(raiz), "--actualizar"), 0)
            self.assertEqual(ejecutar("--raiz", str(raiz)), 0)
            self.assertEqual(json.loads((raiz / aud.BASE).read_text(encoding="utf-8"))["base"]["modulos"]["CUSEC"], {"apariciones": 0, "ficheros": 0})


class RepositorioReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.datos = aud.cargar_base(ROOT)
        cls.actual = aud.medir(ROOT)

    def test_ninguna_cuenta_de_acoplamiento_sube(self):
        subidas, _ = aud.comparar(self.datos["base"], self.actual)
        self.assertEqual(subidas, [], "Ha SUBIDO el acoplamiento a España. No añadas literales del INE ni ids de territorio al núcleo, los módulos, "
                                      "las herramientas ni el visor: lee el campo o el id del contrato. La base solo puede bajar:\n  " + "\n  ".join(subidas))

    def test_si_baja_alguna_cuenta_hay_que_bajar_la_base(self):
        _, bajadas = aud.comparar(self.datos["base"], self.actual)
        self.assertEqual(bajadas, [], "Ha BAJADO el acoplamiento a España (bien): fija la mejora con "
                                      "`python motor/herramientas/auditar_acoplamiento_pais.py --actualizar` y sube motor/configuracion/acoplamiento_base.json:\n  "
                                      + "\n  ".join(bajadas))

    def test_la_base_describe_los_mismos_alcances_y_tokens_que_la_herramienta(self):
        self.assertEqual(self.datos["alcances"], {n: {"carpetas": list(v["carpetas"]), "extensiones": list(v["extensiones"])} for n, v in aud.ALCANCES.items()})
        self.assertEqual(self.datos["tokens"], {t: rx.pattern for t, rx in aud.TOKENS.items()})
        self.assertEqual({a: list(c) for a, c in self.datos["base"].items()}, {a: list(v["tokens"]) for a, v in aud.ALCANCES.items()})

    def test_los_alcances_no_incluyen_datos_ni_historia_ni_contratos(self):
        prohibidas = ("archivo", "pruebas", "documentacion", "datos", "motor/territorios", "motor/inputs", "motor/datos", "motor/configuracion")
        for nombre, alcance in aud.ALCANCES.items():
            for carpeta in alcance["carpetas"]:
                self.assertFalse(carpeta.startswith(prohibidas), f"{nombre}: {carpeta} es dato o historia de España, no código")

    def test_la_base_es_json_valido_de_la_version_conocida(self):
        self.assertEqual(self.datos["esquema"], aud.ESQUEMA)
        for campo in ("medido_el", "sobre_commit", "comando", "metodo"):
            self.assertTrue(self.datos[campo], campo)
        self.assertIn("auditar_acoplamiento_pais.py", self.datos["comando"])


if __name__ == "__main__":
    unittest.main()

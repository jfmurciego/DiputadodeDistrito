# -*- coding: utf-8 -*-
"""Mapa vivo / solo-test / muerto del motor, retirada de código muerto y tabla de capas de motor/README.md (M-A3-14).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Pruebas del mapa de código vivo y de la tabla de capas
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS: fichero nuevo.
MOTIVO: H-A3-14 (código sin importadores) y H-A3-08 (versiones de los informes distintas de las de las cabeceras). Cada prueba nombra el
  valor esperado por una vía distinta de la herramienta: literales escritos a mano en árboles sintéticos, el sha256 que consta en
  `motor/herramientas/mudanza_base.json` del fichero retirado, los resolvers de huellas que ya usa el motor y la lectura de cabeceras con
  otra expresión regular.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import hashlib
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor"))

from herramientas import mapa_vivo_muerto as mv  # noqa: E402

# sha256 del certificador retirado, tal como lo fijó `motor/herramientas/mudanza_base.json` cuando aún estaba en motor/ddd_core/.
SHA_RETIRADO = "de3f31868230643eab2af7e58403949b84900d8ff836b6bff0b4f58da09b3bb4"
NOMBRE_RETIRADO = "congreso_candidate_" + "certifier"  # partido en dos: este fichero no puede ser una cita viva del retirado
LEGACY_RETIRADO = "archivo/legacy/ddd_core/" + NOMBRE_RETIRADO + "_v0.1.0_20261218.py"
# La base de la mudanza es una instantánea con las rutas de todos los ficheros; el catálogo de preparación es estado vivo que regeneran las
# campañas (abrirlo mete a este módulo en la repetición de T-696).
SIN_ABRIR = {"motor/herramientas/mudanza_base.json", "motor/configuracion/catalogo_preparacion.yaml"}
LEGACY_PRUEBA = "archivo/legacy/tests/test_" + NOMBRE_RETIRADO + "_v0.1.0_20261218.py"


def _escribir(raiz: Path, ficheros: dict[str, str]) -> None:
    for rel, texto in ficheros.items():
        f = raiz / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(texto, encoding="utf-8")


ARBOL = {
    # producción: un módulo del motor que importa de forma normal, perezosa y relativa
    "motor/modulos/01_entrada.py": "from ddd_core import vivo_a\n",
    "motor/ddd_core/__init__.py": "",
    "motor/ddd_core/vivo_a.py": "def f():\n    from ddd_core.perezoso import g\n    from . import hermano\n    return g, hermano\n",
    "motor/ddd_core/perezoso.py": "g = 1\n",
    "motor/ddd_core/hermano.py": "h = 1\n",
    "motor/ddd_core/solo_prueba.py": "x = 1\n",
    "motor/ddd_core/huerfano.py": "x = 2\n",
    "motor/ddd_core/m04_sin_uso.py": "x = 3\n",  # capa M04: entra en la huella aunque nadie lo importe
    "motor/ddd_core/m05_gerrychain_sin_uso.py": "x = 4\n",  # glob dinámico de la huella M05
    "motor/ddd_core/compartido.py": "x = 5\n",
    "motor/ddd_core/de_dos_pruebas.py": "x = 6\n",
    # herramientas: por workflow, por importlib con literal y con argumento dinámico, citada por nombre en una configuración
    "motor/herramientas/por_workflow.py": "import importlib\n\ndef cargar(nombre):\n    return importlib.import_module(nombre)\n",
    "motor/herramientas/por_importlib.py": "import importlib\nm = importlib.import_module('herramientas.cargado')\n",
    "motor/herramientas/cargado.py": "x = 1\n",
    "motor/herramientas/por_ruta.py": "import importlib.util\ns = importlib.util.spec_from_file_location('m', ROOT / 'ddd_core' / 'por_ruta_literal.py')\n",
    "motor/ddd_core/por_ruta_literal.py": "x = 7\n",
    "motor/herramientas/citado.py": "x = 1\n",
    "motor/configuracion/componentes.json": '{"componentes": ["citado"]}\n',
    "motor/herramientas/solo_ellos.py": "from ddd_core import compartido\n",  # no vivo: nadie lo llama
    # herramientas que solo importan las pruebas con un `import x` sin paquete, como hacen las de verdad: la prueba pone la carpeta en `sys.path`
    "motor/herramientas/solo_prueba_a.py": "x = 1\n",
    "motor/herramientas/solo_prueba_b.py": "x = 1\n",
    "motor/herramientas/solo_prueba_c.py": "x = 1\n",
    "motor/herramientas/sin_sys_path.py": "x = 1\n",
    "motor/herramientas/otra_carpeta.py": "x = 1\n",
    "motor/herramientas/citada_en_skill.py": "x = 1\n",
    "motor/herramientas/citada_en_guia.py": "x = 1\n",
    "motor/herramientas/citada_en_historia.py": "x = 1\n",
    ".claude/skills/revisar/SKILL.md": "Ejecuta `python motor/herramientas/citada_en_skill.py`.\n",
    "documentacion/GUIA.md": "Para esto usa citada_en_guia.py.\n",
    "documentacion/registro/2026-12-18_x.md": "## Toqué citada_en_historia.py\n",
    "documentacion/PLAN.md": "- tarea: retirar citada_en_historia.py\n",
    "documentacion/ESTADO.md": "| citada_en_historia.py | pendiente |\n",
    ".github/workflows/w.yml": "jobs:\n  a:\n    steps:\n      - run: python motor/herramientas/por_workflow.py\n      - run: python -m herramientas.por_importlib\n",
    # pruebas
    "pruebas/tests/test_solo.py": "from ddd_core import solo_prueba\n",
    "pruebas/tests/test_a.py": "from ddd_core import compartido\n",
    "pruebas/tests/test_b.py": "from ddd_core import de_dos_pruebas\n",
    "pruebas/tests/test_c.py": "from ddd_core import de_dos_pruebas\nfrom ddd_core import hermano\n",
    "pruebas/tests/test_d.py": "import unittest\n",
    "pruebas/tests/test_sys_path_a.py": ("import sys\nfrom pathlib import Path\nROOT = Path(__file__).resolve().parents[2]\n"
                                         "sys.path.insert(0, str(ROOT / 'motor' / 'herramientas'))\nimport solo_prueba_a\n"),
    "pruebas/tests/test_sys_path_b.py": ("import os\nimport sys\nHERR = os.path.join(os.path.dirname(__file__), '..', '..', 'motor', 'herramientas')\n"
                                         "sys.path.append(HERR)\nfrom solo_prueba_b import x\n"),
    "pruebas/tests/test_sys_path_c.py": ("import sys\nfrom pathlib import Path\nROOT = Path(__file__).resolve().parents[2]\n"
                                         "for p in (ROOT, ROOT / 'motor/herramientas'):\n    sys.path.insert(0, str(p))\nimport solo_prueba_c\n"),
    "pruebas/tests/test_sin_sys_path.py": "import sin_sys_path\n",  # sin la carpeta en sys.path ese import no funcionaría: el mapa no inventa la arista
    "pruebas/tests/test_otra_carpeta.py": ("import sys\nfrom pathlib import Path\nsys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'motor'))\n"
                                           "import otra_carpeta\n"),  # toca sys.path, pero con `motor/`, no con `motor/herramientas`
}


class MapaSintetico(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.raiz = Path(cls._tmp.name)
        _escribir(cls.raiz, ARBOL)
        cls.mapa = mv.construir(cls.raiz)
        cls.f = cls.mapa["ficheros"]

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def clase(self, nombre):
        return self.f[nombre]["clase"]

    def test_importaciones_normales_perezosas_y_relativas_son_vivas(self):
        for n in ("vivo_a", "perezoso", "hermano"):
            self.assertEqual(self.clase(f"motor/ddd_core/{n}.py"), "vivo", n)

    def test_workflow_importlib_con_literal_y_ruta_literal_son_vivos(self):
        self.assertEqual(self.clase("motor/herramientas/por_workflow.py"), "vivo")  # `python motor/herramientas/x.py` en el workflow
        self.assertEqual(self.clase("motor/herramientas/por_importlib.py"), "vivo")  # `python -m herramientas.x`
        self.assertEqual(self.clase("motor/herramientas/cargado.py"), "vivo")  # import_module("herramientas.cargado")
        # el módulo se carga con una ruta construida con una cadena literal: ROOT / 'ddd_core' / 'por_ruta_literal.py' (por_ruta no es
        # vivo, nadie lo llama; lo que se comprueba es que la arista existe, no que sea alcanzable)
        self.assertIn("motor/herramientas/por_ruta.py", self.f["motor/ddd_core/por_ruta_literal.py"]["importadores"])

    def test_solo_prueba_y_muerto(self):
        self.assertEqual(self.clase("motor/ddd_core/solo_prueba.py"), "solo-test")
        self.assertEqual(self.clase("motor/ddd_core/huerfano.py"), "muerto")
        self.assertEqual(self.f["motor/ddd_core/huerfano.py"]["importadores"], [])
        self.assertEqual(self.f["motor/ddd_core/solo_prueba.py"]["importadores"], ["pruebas/tests/test_solo.py"])
        # `solo_ellos.py` no lo llama nadie, pero importa `compartido`: ese fichero solo es alcanzable desde su prueba
        self.assertEqual(self.clase("motor/herramientas/solo_ellos.py"), "muerto")
        self.assertEqual(self.clase("motor/ddd_core/compartido.py"), "solo-test")

    def test_import_sin_paquete_se_resuelve_si_la_prueba_pone_la_carpeta_en_sys_path(self):
        # `Path / "motor" / "herramientas"`, `os.path.join` con una variable del fichero y un `for` sobre una tupla de rutas
        for n, prueba in (("a", "test_sys_path_a"), ("b", "test_sys_path_b"), ("c", "test_sys_path_c")):
            with self.subTest(n=n):
                f = self.f[f"motor/herramientas/solo_prueba_{n}.py"]
                self.assertEqual((f["clase"], f["importadores"]), ("solo-test", [f"pruebas/tests/{prueba}.py"]))

    def test_import_sin_paquete_sin_la_carpeta_en_sys_path_no_inventa_la_arista(self):
        for n in ("sin_sys_path", "otra_carpeta"):  # la prueba no toca sys.path / lo toca con otra carpeta
            with self.subTest(n=n):
                f = self.f[f"motor/herramientas/{n}.py"]
                self.assertEqual((f["clase"], f["importadores"]), ("muerto", []))

    def test_las_instrucciones_y_las_guias_citan_pero_la_historia_y_los_tableros_no(self):
        skill, guia, historia = (self.f[f"motor/herramientas/citada_en_{n}.py"] for n in ("skill", "guia", "historia"))
        self.assertEqual(skill["citas"], [".claude/skills/revisar/SKILL.md"])  # un skill manda ejecutar la herramienta
        self.assertEqual(guia["citas"], ["documentacion/GUIA.md"])
        for f in (skill, guia):
            self.assertEqual((f["clase"], f["no_decidible"], f["candidato_retirada"]), ("muerto", True, False))
        # una entrada de registro, el plan y el tablero nombran lo que tocaron o lo que falta: no son un uso
        self.assertEqual((historia["clase"], historia["citas"], historia["no_decidible"], historia["candidato_retirada"]), ("muerto", [], False, True))

    def test_una_llamada_dinamica_sin_literal_se_lista_aparte(self):
        din = [d for d in self.mapa["dinamicas"] if d["fichero"] == "motor/herramientas/por_workflow.py"]
        self.assertEqual([(d["linea"], d["llamada"], d["argumento"], d["en_vivo"]) for d in din], [(4, "import_module", "nombre", True)])
        # la que lleva una ruta con `.py` literal no es «no decidible», y la de cadena literal tampoco
        self.assertEqual([d["fichero"] for d in self.mapa["dinamicas"]], ["motor/herramientas/por_workflow.py"])

    def test_citado_por_nombre_es_no_decidible_y_no_candidato(self):
        c = self.f["motor/herramientas/citado.py"]
        self.assertEqual((c["clase"], c["no_decidible"], c["candidato_retirada"]), ("muerto", True, False))
        self.assertEqual(c["citas"], ["motor/configuracion/componentes.json"])

    def test_candidato_a_retirada_exige_huella_libre_y_pruebas_propias(self):
        cand = {r: f["candidato_retirada"] for r, f in self.f.items()}
        self.assertTrue(cand["motor/ddd_core/huerfano.py"])  # nadie lo importa
        self.assertTrue(cand["motor/ddd_core/solo_prueba.py"])  # su única importadora es una prueba que no importa nada más de las capas
        self.assertFalse(cand["motor/ddd_core/vivo_a.py"])  # vivo
        self.assertFalse(cand["motor/ddd_core/m04_sin_uso.py"])  # huella de la capa M04
        self.assertEqual(self.f["motor/ddd_core/m04_sin_uso.py"]["huellas"], ["m04"])
        self.assertFalse(cand["motor/ddd_core/m05_gerrychain_sin_uso.py"])  # glob dinámico de la huella M05
        self.assertEqual(self.f["motor/ddd_core/m05_gerrychain_sin_uso.py"]["huellas"], ["m05"])

    def test_una_importadora_que_no_es_prueba_o_no_es_suya_impide_la_retirada(self):
        # compartido.py: lo importan `test_a.py` y `solo_ellos.py` (código, no prueba)
        self.assertEqual(self.f["motor/ddd_core/compartido.py"]["importadores"], ["motor/herramientas/solo_ellos.py", "pruebas/tests/test_a.py"])
        self.assertFalse(self.f["motor/ddd_core/compartido.py"]["candidato_retirada"])
        # de_dos_pruebas.py: `test_c.py` importa además `hermano`: esa prueba no es suya
        self.assertEqual(self.f["motor/ddd_core/de_dos_pruebas.py"]["importadores"], ["pruebas/tests/test_b.py", "pruebas/tests/test_c.py"])
        self.assertFalse(self.f["motor/ddd_core/de_dos_pruebas.py"]["candidato_retirada"])

    def test_tabla_por_capa_cuenta_cada_clase(self):
        fila = {f["capa"]: f for f in mv.tabla_por_capa(self.mapa)}["ddd_core"]
        self.assertEqual((fila["ficheros"], fila["vivos"], fila["solo_test"], fila["muertos"]), (11, 4, 3, 4))
        # vivos: __init__, vivo_a, perezoso, hermano; solo-test: solo_prueba, compartido, de_dos_pruebas;
        # muertos: huerfano, m04_sin_uso, m05_gerrychain_sin_uso, por_ruta_literal (solo la cita un fichero que nadie llama)
        # no decidibles: `compartido` (su nombre aparece en `solo_ellos.py`, código no vivo) y `por_ruta_literal` (lo nombra `por_ruta.py`)
        self.assertEqual(fila["no_decidibles"], 2)


class VersionDeCabecera(unittest.TestCase):
    def test_formatos_de_cabecera(self):
        casos = (
            ('"""\nPROYECTO: X\nVERSIÓN: 7.8.9\nFECHA: 2026-12-18\n"""\n', "7.8.9"),
            ("# VERSIÓN: 1.2.0\n", "1.2.0"),
            ("VERSIÓN DEL ADAPTADOR: 1.4.0 · FECHA: 2026-12-18\n", "1.4.0"),
            ("VERSIÓN PROPUESTA: 2.2.0\n", "2.2.0"),
            ('__version__ = "1.7.0"\n', "1.7.0"),
            ('"""Versión 0.1.0; certificador independiente; 2026-10-13."""\n', "0.1.0"),
            ("import os\n", None),
        )
        for texto, esperado in casos:
            with self.subTest(texto=texto[:30]):
                self.assertEqual(mv.version_de_cabecera(texto), esperado)


class ReadmeSintetico(unittest.TestCase):
    ARBOL = {
        "motor/README.md": "# Motor\n\nTexto a mano.\n",
        "motor/modulos/04_generar_semillas.py": "VERSIÓN: 7.8.0\n",
        "motor/modulos/05_optimizar_distritos.py": "VERSIÓN: 7.8.9\n",
        "motor/ddd_core/m05_opt_engine_v741.py": "VERSIÓN: 7.4.8\n",
        "motor/ddd_core/m05_gerrychain_strategy.py": "VERSIÓN PROPUESTA: 2.2.0\n",
        "motor/paquetes/deslinde/pyproject.toml": '[project]\nname = "deslinde"\nversion = "1.7.0"\n',
        "motor/paquetes/deslinde/src/deslinde/__init__.py": '__version__ = "1.7.0"\n',
    }

    def test_se_regenera_y_falla_cuando_una_cabecera_cambia(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            _escribir(raiz, self.ARBOL)
            self.assertTrue(mv.comprobar_readme(raiz)[0].startswith("motor/README.md no tiene el bloque"))
            self.assertTrue(mv.escribir_readme(raiz))
            self.assertEqual(mv.comprobar_readme(raiz), [])
            self.assertFalse(mv.escribir_readme(raiz))  # idempotente
            texto = (raiz / "motor/README.md").read_text(encoding="utf-8")
            self.assertTrue(texto.startswith("# Motor\n\nTexto a mano.\n"))  # lo escrito a mano se respeta
            self.assertIn("| M05 | `motor/modulos/05_optimizar_distritos.py` | 7.8.9 |", texto)
            self.assertIn("| GerryChain | `motor/ddd_core/m05_gerrychain_strategy.py` | 2.2.0 |", texto)
            self.assertIn("| Deslinde | `motor/paquetes/deslinde/pyproject.toml` | 1.7.0 |", texto)
            # la cabecera de M05 sube: el README envejece y la comprobación lo dice
            (raiz / "motor/modulos/05_optimizar_distritos.py").write_text("VERSIÓN: 7.9.0\n", encoding="utf-8")
            dif = mv.comprobar_readme(raiz)
            self.assertIn("- | M05 | `motor/modulos/05_optimizar_distritos.py` | 7.8.9 |", dif)
            self.assertIn("+ | M05 | `motor/modulos/05_optimizar_distritos.py` | 7.9.0 |", dif)
            mv.escribir_readme(raiz)
            self.assertEqual(mv.comprobar_readme(raiz), [])

    def test_un_readme_editado_a_mano_falla(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            _escribir(raiz, self.ARBOL)
            mv.escribir_readme(raiz)
            f = raiz / "motor/README.md"
            f.write_text(f.read_text(encoding="utf-8").replace("| 7.4.8 |", "| 7.4.6 |"), encoding="utf-8")
            self.assertTrue(mv.comprobar_readme(raiz))


def _version_independiente(texto: str) -> str | None:
    """Otra lectura de la cabecera (no la de la herramienta): primera línea con `VERSIÓN…: x.y.z`, `Version x.y.z`, `__version__` o
    `version = "x.y.z"` entre las primeras 120 líneas; las de estilo `VERSIÓN:` en cabecera mandan sobre la frase de una docstring."""
    lineas = texto.splitlines()[:120]
    for patron in (r"""^\s*#?\s*(?:version|versión)\b[a-záéíóú ]*[:=]\s*v?(\d+\.\d+\.\d+)""", r"""^__version__\s*=\s*['"](\d+\.\d+\.\d+)""",
                   r"""^version\s*=\s*"(\d+\.\d+\.\d+)"""):
        for linea in lineas:
            m = re.search(patron, linea, re.I)
            if m:
                return m.group(1)
    for linea in lineas[:30]:
        m = re.search(r"\bversi[óo]n\s+v?(\d+\.\d+\.\d+)", linea, re.I)
        if m:
            return m.group(1)
    return None


class ArbolReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mapa = mv.construir(ROOT)
        cls.f = cls.mapa["ficheros"]

    def test_todos_los_ficheros_se_analizan(self):
        self.assertEqual(self.mapa["errores"], [])

    def test_las_clases_suman_los_ficheros_de_cada_carpeta(self):
        for fila in mv.tabla_por_capa(self.mapa):
            carpeta = ROOT / mv.CAPAS[fila["capa"]]
            esperado = len([p for p in carpeta.rglob("*.py") if "__pycache__" not in p.parts])  # lectura propia del disco
            with self.subTest(capa=fila["capa"]):
                self.assertEqual(fila["ficheros"], esperado)
                self.assertEqual(fila["vivos"] + fila["solo_test"] + fila["muertos"], esperado)
                self.assertGreater(esperado, 0)

    def test_la_huella_m05_real_esta_viva_y_dentro_de_la_huella_del_mapa(self):
        from herramientas.huella_checkpoint_m05 import engine_files
        real = {"motor/" + f for f in engine_files()}
        self.assertLessEqual(real, set(self.mapa["huellas"]["m05"]))
        for rel in real & set(self.f):
            self.assertEqual(self.f[rel]["clase"], "vivo", rel)

    def test_las_demas_huellas_reales_estan_dentro_de_las_del_mapa(self):
        from herramientas.calcular_clave_preparacion import cierre_de_imports
        from herramientas.huella_checkpoint_motor import ficheros_motor_m04
        prep = {"motor/" + f for f in cierre_de_imports()}
        self.assertLessEqual(prep, set(self.mapa["huellas"]["clave_preparacion"]))
        m04 = {"motor/" + f for f in ficheros_motor_m04(ROOT) if f.endswith(".py")}
        self.assertLessEqual(m04, set(self.mapa["huellas"]["m04"]))

    def test_ningun_muerto_lo_importa_otro_fichero_por_su_nombre(self):
        # Lectura independiente (expresión regular sobre el texto, sin `ast` ni resolución de rutas): quien escribe `import x` o `from x import ...`
        # de un fichero que el mapa llama «muerto» desmiente al mapa. Era el fallo de la primera versión: las pruebas importan las herramientas
        # con `sys.path.insert(0, ".../motor/herramientas")` y 30 de 59 «muertos» tenían su prueba.
        muertos = {rel.rsplit("/", 1)[-1][:-3]: rel for rel, f in self.f.items() if f["clase"] == "muerto"}
        self.assertTrue(muertos)  # si algún día no queda ninguno, esta prueba sobra
        rx = re.compile(r"(?m)^[ \t]*(?:from[ \t]+(?:\w+\.)*(\w+)[ \t]+import\b|import[ \t]+(?:\w+\.)*(\w+)\b)")
        problemas = []
        for tope in ("motor", "pruebas", "operacion"):
            for dirpath, dirnames, nombres in os.walk(ROOT / tope):
                dirnames[:] = [d for d in dirnames if d not in {"__pycache__", "inputs"}]
                for n in nombres:
                    if not n.endswith(".py"):
                        continue
                    f = Path(dirpath) / n
                    rel = f.relative_to(ROOT).as_posix()
                    for m in rx.finditer(f.read_text(encoding="utf-8", errors="ignore")):
                        nombre = m.group(1) or m.group(2)
                        if nombre in muertos and rel != muertos[nombre]:
                            problemas.append(f"{rel} importa {nombre}, que el mapa da por muerto")
        self.assertEqual(problemas, [])

    def test_ningun_fichero_de_huella_es_candidato_a_retirada(self):
        for rel, f in self.f.items():
            if f["huellas"]:
                with self.subTest(rel=rel):
                    self.assertFalse(f["candidato_retirada"])
        # las variantes de `Criterio` (retirarlas exige la aprobación del propietario) están en huellas: nunca salen candidatas
        criterios = self.f["motor/paquetes/deslinde/src/deslinde/reglas/criterios.py"]
        self.assertTrue(criterios["huellas"])
        self.assertFalse(criterios["candidato_retirada"])

    @unittest.skipUnless((ROOT / LEGACY_RETIRADO).is_file(), "archivo/legacy no va en la imagen de la CI (.dockerignore): la copia exacta solo se comprueba con el árbol completo")
    def test_certificador_retirado_conserva_en_legacy_los_mismos_bytes(self):
        # foto: 2026-12-18 el sha256 es el de los bytes que se retiraron de motor/ddd_core (los fijaba mudanza_base.json); archivo/legacy no cambia
        copia = ROOT / LEGACY_RETIRADO
        self.assertEqual(hashlib.sha256(copia.read_bytes()).hexdigest(), SHA_RETIRADO)  # los mismos bytes que tenía en motor/ddd_core
        self.assertTrue((ROOT / LEGACY_PRUEBA).is_file())  # su prueba, la única que lo importaba, se fue con él

    def test_certificador_retirado_ya_no_esta_en_el_motor_y_nadie_lo_cita(self):
        self.assertFalse((ROOT / "motor/ddd_core" / (NOMBRE_RETIRADO + ".py")).exists())
        self.assertFalse((ROOT / "pruebas/tests" / ("test_" + NOMBRE_RETIRADO + ".py")).exists())
        from herramientas.huella_checkpoint_m05 import engine_files
        self.assertNotIn("ddd_core/" + NOMBRE_RETIRADO + ".py", engine_files())
        # ningún fichero vivo del árbol lo cita (código, configuración, workflows y pruebas); la base de la mudanza es una instantánea
        # con las rutas de todos los ficheros y no cuenta (comprobado en el informe de la PR).
        citas = []
        for tope in ("motor", "pruebas", "operacion", ".github", ".claude"):
            for dirpath, dirnames, nombres in os.walk(ROOT / tope):
                dirnames[:] = [d for d in dirnames if d not in {"__pycache__", "inputs"}]
                for n in nombres:
                    f = Path(dirpath) / n
                    rel = f.relative_to(ROOT).as_posix()
                    if rel in SIN_ABRIR or not rel.endswith((".py", ".json", ".yml", ".yaml", ".sh", ".toml", ".txt")):
                        continue
                    if f.stat().st_size <= 2_000_000 and NOMBRE_RETIRADO in f.read_text(encoding="utf-8", errors="ignore"):
                        citas.append(rel)
        self.assertEqual(citas, [])


class ReadmeReal(unittest.TestCase):
    def test_el_readme_esta_al_dia(self):
        self.assertEqual(mv.comprobar_readme(ROOT), [], "regenera con: python motor/herramientas/mapa_vivo_muerto.py --escribir-readme")

    def test_cada_version_del_readme_es_la_de_la_cabecera(self):
        texto = (ROOT / "motor/README.md").read_text(encoding="utf-8")
        filas = re.findall(r"^\| (M04|M05|GerryChain|Deslinde) \| `([^`]+)` \| ([^|]+) \|$", texto, re.M)
        self.assertGreater(len(filas), 30)
        for capa, ruta, celda in filas:
            with self.subTest(ruta=ruta):
                esperado = _version_independiente((ROOT / ruta).read_text(encoding="utf-8")) or "sin cabecera de versión"
                self.assertEqual(celda.strip(), esperado, f"{capa}: {ruta}")
        rutas = {r for _, r, _ in filas}
        for imprescindible in ("motor/modulos/04_generar_semillas.py", "motor/modulos/05_optimizar_distritos.py", "motor/ddd_core/m05_opt_engine_v741.py",
                               "motor/ddd_core/m05_gerrychain_strategy.py", "motor/paquetes/deslinde/pyproject.toml"):
            self.assertIn(imprescindible, rutas)
        self.assertEqual({c for c, _, _ in filas}, {"M04", "M05", "GerryChain", "Deslinde"})

    def test_la_linea_de_ordenes_imprime_el_bloque_y_comprueba(self):
        import io
        from contextlib import redirect_stdout
        salida = io.StringIO()
        with redirect_stdout(salida):
            self.assertEqual(mv.main(["--readme"]), 0)
            self.assertEqual(mv.main(["--comprobar-readme"]), 0)
        self.assertIn(mv.README_INICIO, salida.getvalue())
        self.assertIn("motor/README.md al día", salida.getvalue())


if __name__ == "__main__":
    unittest.main()

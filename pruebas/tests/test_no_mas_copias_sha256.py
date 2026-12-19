#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROYECTO: Diputado de Distrito
COMPONENTE: trinquete «no más copias» de sha256 y migración de las primeras herramientas (M-A8-11 fase 1, M-A5-16)
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Las copias locales de sha256 solo pueden bajar
FECHA: 2026-12-18
ESTADO: candidato
QUÉ COMPRUEBA: (1) con un árbol sintético y cuentas escritas a mano, qué cuenta `motor/herramientas/contar_copias_sha256.py` (funciones, métodos,
  funciones anidadas y `async`, sin distinguir mayúsculas) y qué no (importaciones con alias, asignaciones, comentarios y cadenas, `ddd_comun`,
  `pruebas/`, `archivo/`, cachés, carpetas fuera de alcance); (2) que subir, bajar, compensar una subida con una bajada, un fichero que no se
  puede analizar y una base mal formada dan los códigos 1, 2, 1, 1 y error, que `--actualizar` baja pero nunca sube y que dice qué fichero
  sube; (3) sobre el repositorio real, que ninguna cuenta sube respecto a `motor/configuracion/copias_sha256_base.json`, que si baja hay que
  bajar la base y que la base es coherente (carpetas, suma por fichero); (4) que las herramientas ya migradas no vuelven a definir su propia
  función sha256, que importan `ddd_comun.hashing` y que las que se lanzan por ruta (`python motor/herramientas/x.py`) siguen arrancando sin
  `PYTHONPATH`; (5) que ninguna capa que decide el resultado (`ddd_core`, `modulos`, `ddd_motor2`, `ddd_ensemble`, Deslinde) importa `ddd_comun`
  mientras la fase 2 no decida si entra en las huellas del motor (el detector, con casos escritos a mano, y el árbol real).
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: la auditoría a8 (H-A8-03) midió 112 `def *sha256*` locales con 55 cuerpos distintos; un arreglo transversal (p. ej. el sha ausente o el
  descuadre de un voto que se acepta) exigía tocar decenas de ficheros. La implementación común es `motor/ddd_comun/hashing.py`; este test
  y su base impiden que las copias vuelvan a crecer mientras se migran las demás.
ANTERIOR: ninguna (fichero nuevo)
"""
from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("contar_copias_sha256", ROOT / "motor/herramientas/contar_copias_sha256.py")
cc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cc)

# Herramientas migradas en la fase 1: (ruta, nombres que siguen disponibles en el módulo como importación de `ddd_comun.hashing`, se lanza por ruta sin PYTHONPATH).
# `correspondencia_puentes_2025.py` no arranca por ruta sin PYTHONPATH por un import anterior a su `sys.path` (`herramientas.rutas_logicas`, T-754): no es de esta fase.
MIGRADAS = (
    ("motor/herramientas/auditar_filas_vacias_ine_65034.py", ("sha256_bytes", "sha256_file"), True),
    ("motor/herramientas/auditar_universo_valencia_2023.py", ("sha256",), True),
    ("motor/herramientas/correspondencia_puentes_2025.py", ("sha256_fichero",), False),
    ("motor/herramientas/generar_datos_ensayo_congreso.py", ("sha256",), True),
    ("motor/herramientas/recuperar_composicion_ine.py", ("sha256",), True),
)

HERRAMIENTA_PY = '''"""Docstring: def sha256_en_docstring(): no cuenta."""
import hashlib
from ddd_comun.hashing import sha256_fichero as sha256_alias  # una importación con alias es justo la migración: no cuenta
# def sha256_en_comentario(): no cuenta
sha256_lambda = lambda p: hashlib.sha256(p).hexdigest()  # una asignación no es una definición de función
CADENA = "def sha256_en_cadena(): pass"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _sha256_hex(datos):
    return hashlib.sha256(datos).hexdigest()


async def sha256_async():
    return None


class Resumen:
    def sha256_de(self):
        return None


def externa():
    def sha256_interna():
        return None
    return sha256_interna


def SHA256_EN_MAYUSCULAS():
    return None


def hash_sha1():
    return hashlib.sha1(b"").hexdigest()


def calcular_hash():
    return None
'''
NUCLEO_PY = "import hashlib\n\n\ndef canonical_sha256(x):\n    return hashlib.sha256(x).hexdigest()\n\n\ndef _sha256(x):\n    return canonical_sha256(x)\n"
MODULO_PY = "def sha256(x):\n    return x\n"
ENSEMBLE_PY = "def _sha256(x):\n    return x\n"
UNA_COPIA_PY = "def sha256(x):\n    return x\n"


def crear_arbol(raiz: Path, extra: dict[str, str] | None = None) -> None:
    ficheros = {
        "motor/herramientas/a.py": HERRAMIENTA_PY,
        "motor/herramientas/limpia.py": "from ddd_comun.hashing import sha256_fichero\n",
        "motor/herramientas/__pycache__/x.py": UNA_COPIA_PY,  # cachés: fuera
        "motor/herramientas/notas.txt": "def sha256(x): pass\n",  # no es .py
        "motor/ddd_core/b.py": NUCLEO_PY,
        "motor/modulos/m.py": MODULO_PY,
        "motor/ddd_motor2/c.py": "x = 1\n",
        "motor/ddd_ensemble/d.py": ENSEMBLE_PY,
        "motor/ddd_comun/hashing.py": "def sha256_bytes(x):\n    return x\n\n\ndef sha256_fichero(x):\n    return x\n",  # la implementación común no es una copia
        "motor/paquetes/deslinde/src/deslinde/e.py": UNA_COPIA_PY,  # fuera de las carpetas medidas
        "pruebas/tests/t.py": UNA_COPIA_PY,
        "archivo/docs/estudio.py": UNA_COPIA_PY,  # lo archivado queda fuera
    }
    ficheros.update(extra or {})
    for rel, texto in ficheros.items():
        ruta = raiz / rel
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, encoding="utf-8")


def ejecutar(*argumentos: str) -> tuple[int, str]:
    """(código de salida, salida) de la CLI."""
    salida = io.StringIO()
    with contextlib.redirect_stdout(salida):
        codigo = cc.main(list(argumentos))
    return codigo, salida.getvalue()


def base_de(total: int, por_carpeta: dict[str, int], por_fichero: dict[str, int]) -> dict:
    return {"nota": "base sintética", "esquema": cc.ESQUEMA, "base": {"total": total, "por_carpeta": por_carpeta, "por_fichero": por_fichero}}


# Lo que hay en el árbol sintético, contado a mano: a.py tiene 6 (sha256, _sha256_hex, sha256_async, sha256_de, sha256_interna, SHA256_EN_MAYUSCULAS).
POR_CARPETA = {"motor/herramientas": 6, "motor/ddd_core": 2, "motor/modulos": 1, "motor/ddd_motor2": 0, "motor/ddd_ensemble": 1}
POR_FICHERO = {"motor/ddd_core/b.py": 2, "motor/ddd_ensemble/d.py": 1, "motor/herramientas/a.py": 6, "motor/modulos/m.py": 1}


class ArbolSintetico(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raiz = Path(self.tmp.name)
        crear_arbol(self.raiz)

    def escribir_base(self, datos: dict) -> None:
        ruta = self.raiz / cc.BASE
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps(datos), encoding="utf-8")

    def leer_base(self) -> dict:
        return json.loads((self.raiz / cc.BASE).read_text(encoding="utf-8"))["base"]


class Conteo(ArbolSintetico):
    def test_cuenta_lo_que_es_una_definicion_de_funcion_con_sha256_en_el_nombre(self):
        medida = cc.medir(self.raiz)
        self.assertEqual(medida["por_carpeta"], POR_CARPETA)
        self.assertEqual(medida["por_fichero"], POR_FICHERO)
        self.assertEqual(medida["total"], 10)
        self.assertEqual(medida["errores"], [])

    def test_copias_de_un_fichero_da_los_nombres_en_orden_de_linea(self):
        nombres = [n for n, _ in cc.copias_de_un_fichero(HERRAMIENTA_PY)]
        self.assertEqual(nombres, ["sha256", "_sha256_hex", "sha256_async", "sha256_de", "sha256_interna", "SHA256_EN_MAYUSCULAS"])

    def test_la_importacion_con_alias_no_cuenta_y_la_definicion_si(self):
        self.assertEqual(cc.copias_de_un_fichero("from ddd_comun.hashing import sha256_fichero as sha256\n"), [])
        self.assertEqual(cc.copias_de_un_fichero("def sha256(p):\n    return p\n"), [("sha256", 1)])

    def test_un_fichero_que_no_se_puede_analizar_es_un_error_no_un_cero(self):
        crear_arbol(self.raiz, {"motor/herramientas/roto.py": "def sha256(:\n"})
        medida = cc.medir(self.raiz)
        self.assertEqual(len(medida["errores"]), 1)
        self.assertIn("motor/herramientas/roto.py", medida["errores"][0])
        self.assertIn("SyntaxError", medida["errores"][0])
        self.escribir_base(base_de(10, POR_CARPETA, POR_FICHERO))
        codigo, salida = ejecutar("--raiz", str(self.raiz))
        self.assertEqual(codigo, 1)
        self.assertIn("no se puede analizar motor/herramientas/roto.py", salida)

    def test_json_imprime_la_medida(self):
        codigo, salida = ejecutar("--raiz", str(self.raiz), "--json")
        self.assertEqual(codigo, 0)
        impreso = json.loads(salida)
        self.assertEqual((impreso["total"], impreso["por_carpeta"], impreso["por_fichero"]), (10, POR_CARPETA, POR_FICHERO))


class Trinquete(ArbolSintetico):
    def test_sin_cambios_sale_con_0(self):
        self.escribir_base(base_de(10, POR_CARPETA, POR_FICHERO))
        codigo, salida = ejecutar("--raiz", str(self.raiz))
        self.assertEqual(codigo, 0)
        self.assertIn("sin cambios", salida)

    def test_una_copia_nueva_sube_y_sale_con_1_diciendo_donde(self):
        self.escribir_base(base_de(9, {**POR_CARPETA, "motor/herramientas": 5}, {**POR_FICHERO, "motor/herramientas/a.py": 5}))
        codigo, salida = ejecutar("--raiz", str(self.raiz))
        self.assertEqual(codigo, 1)
        self.assertIn("total: 9 -> 10 (+1)", salida)
        self.assertIn("motor/herramientas: 5 -> 6 (+1)", salida)
        self.assertIn("motor/herramientas/a.py: 5 -> 6", salida)
        self.assertIn("ddd_comun.hashing", salida)

    def test_un_fichero_nuevo_con_copia_se_lista(self):
        self.escribir_base(base_de(10, POR_CARPETA, POR_FICHERO))
        crear_arbol(self.raiz, {"motor/herramientas/nueva.py": UNA_COPIA_PY})
        codigo, salida = ejecutar("--raiz", str(self.raiz))
        self.assertEqual(codigo, 1)
        self.assertIn("motor/herramientas/nueva.py: 0 -> 1", salida)

    def test_bajar_pide_bajar_la_base_con_2_y_no_la_toca(self):
        self.escribir_base(base_de(12, {**POR_CARPETA, "motor/herramientas": 8}, {**POR_FICHERO, "motor/herramientas/a.py": 8}))
        antes = (self.raiz / cc.BASE).read_text(encoding="utf-8")
        codigo, salida = ejecutar("--raiz", str(self.raiz))
        self.assertEqual(codigo, 2)
        self.assertIn("total: 12 -> 10 (-2)", salida)
        self.assertIn("--actualizar", salida)
        self.assertEqual((self.raiz / cc.BASE).read_text(encoding="utf-8"), antes)

    def test_actualizar_baja_la_base_a_lo_medido(self):
        self.escribir_base(base_de(12, {**POR_CARPETA, "motor/herramientas": 8}, {**POR_FICHERO, "motor/herramientas/a.py": 8}))
        codigo, _ = ejecutar("--raiz", str(self.raiz), "--actualizar")
        self.assertEqual(codigo, 0)
        self.assertEqual(self.leer_base(), {"total": 10, "por_carpeta": POR_CARPETA, "por_fichero": POR_FICHERO})
        self.assertEqual(ejecutar("--raiz", str(self.raiz))[0], 0)  # y ahora cuadra

    def test_actualizar_se_niega_a_subir_la_base(self):
        self.escribir_base(base_de(9, {**POR_CARPETA, "motor/herramientas": 5}, {**POR_FICHERO, "motor/herramientas/a.py": 5}))
        antes = (self.raiz / cc.BASE).read_text(encoding="utf-8")
        codigo, _ = ejecutar("--raiz", str(self.raiz), "--actualizar")
        self.assertEqual(codigo, 1)
        self.assertEqual((self.raiz / cc.BASE).read_text(encoding="utf-8"), antes)

    def test_una_subida_en_una_carpeta_no_se_compensa_con_una_bajada_en_otra(self):
        # El total no cambia (10), pero `ddd_core` sube de 1 a 2 y `modulos` baja de 2 a 1.
        self.escribir_base(base_de(10, {**POR_CARPETA, "motor/ddd_core": 1, "motor/modulos": 2}, POR_FICHERO))
        codigo, salida = ejecutar("--raiz", str(self.raiz))
        self.assertEqual(codigo, 1)
        self.assertIn("motor/ddd_core: 1 -> 2 (+1)", salida)

    def test_base_sin_una_carpeta_o_con_otro_esquema_no_se_acepta(self):
        incompleta = {k: v for k, v in POR_CARPETA.items() if k != "motor/modulos"}
        self.escribir_base(base_de(9, incompleta, POR_FICHERO))
        codigo, salida = ejecutar("--raiz", str(self.raiz))
        self.assertEqual(codigo, 1)
        self.assertIn("la base no tiene la carpeta motor/modulos", salida)
        self.escribir_base({**base_de(10, POR_CARPETA, POR_FICHERO), "esquema": "otro/9"})
        with self.assertRaises(ValueError):
            cc.cargar_base(self.raiz)


class RepositorioReal(unittest.TestCase):
    """El árbol real no puede tener más copias que la base, y si tiene menos hay que bajarla."""

    @classmethod
    def setUpClass(cls):
        cls.base = cc.cargar_base(ROOT)
        cls.medida = cc.medir(ROOT)

    def test_todo_el_motor_se_puede_analizar(self):
        self.assertEqual(self.medida["errores"], [])

    def test_ninguna_cuenta_sube(self):
        subidas, _ = cc.comparar(self.base["base"], self.medida)
        detalle = "\n".join(cc.ficheros_que_suben(self.base["base"], self.medida))
        self.assertEqual(subidas, [], "Hay copias nuevas de sha256: usa `from ddd_comun.hashing import …` en lugar de definir otra.\n" + detalle)

    def test_si_baja_hay_que_bajar_la_base(self):
        _, bajadas = cc.comparar(self.base["base"], self.medida)
        self.assertEqual(bajadas, [], "Han bajado las copias de sha256: `python motor/herramientas/contar_copias_sha256.py --actualizar` y sube la base.")

    def test_la_base_es_coherente(self):
        base = self.base["base"]
        self.assertEqual(list(base["por_carpeta"]), list(cc.CARPETAS))
        self.assertEqual(sum(base["por_carpeta"].values()), base["total"])
        self.assertEqual(sum(base["por_fichero"].values()), base["total"])
        for ruta in base["por_fichero"]:
            self.assertTrue((ROOT / ruta).is_file(), f"la base cita un fichero que no existe: {ruta}")
            self.assertTrue(any(ruta.startswith(c + "/") for c in cc.CARPETAS), ruta)
        self.assertEqual(list(base["por_fichero"]), sorted(base["por_fichero"]), "la base lista los ficheros en orden")
        self.assertEqual((ROOT / cc.BASE).read_text(encoding="utf-8"), cc.serializar(self.base), "la base no tiene el formato que escribe --actualizar")

    def test_la_implementacion_comun_no_cuenta_como_copia(self):
        self.assertTrue((ROOT / "motor/ddd_comun/hashing.py").is_file())
        self.assertFalse(any(ruta.startswith("motor/ddd_comun/") for ruta in self.medida["por_fichero"]))


CAPAS_QUE_DECIDEN = ("motor/ddd_core", "motor/modulos", "motor/ddd_motor2", "motor/ddd_ensemble", "motor/paquetes/deslinde/src")
_CARGADORES = ("import_module", "__import__", "find_spec", "spec_from_file_location", "run_module", "load_module")


def importaciones_de_ddd_comun(fuente: str) -> list[int]:
    """Líneas que importan `ddd_comun`: `import ddd_comun[.x]`, `from ddd_comun[.x] import …`, `from . import ddd_comun` y una cadena literal `ddd_comun…`
    pasada a un cargador dinámico (`importlib.import_module`, `__import__`, `find_spec`…); también dentro de funciones (importaciones perezosas)."""
    lineas = []
    for nodo in ast.walk(ast.parse(fuente)):
        if isinstance(nodo, ast.Import):
            if any(a.name == "ddd_comun" or a.name.startswith("ddd_comun.") for a in nodo.names):
                lineas.append(nodo.lineno)
        elif isinstance(nodo, ast.ImportFrom):
            if (nodo.module or "") == "ddd_comun" or (nodo.module or "").startswith("ddd_comun.") or any(a.name == "ddd_comun" for a in nodo.names):
                lineas.append(nodo.lineno)
        elif isinstance(nodo, ast.Call):
            nombre = nodo.func.attr if isinstance(nodo.func, ast.Attribute) else getattr(nodo.func, "id", "")
            if nombre in _CARGADORES and any(isinstance(a, ast.Constant) and isinstance(a.value, str)
                                             and (a.value == "ddd_comun" or a.value.startswith(("ddd_comun.", "ddd_comun/"))) for a in nodo.args):
                lineas.append(nodo.lineno)
    return sorted(set(lineas))


class CapasDelMotorNoImportanDddComun(unittest.TestCase):
    """La huella de M05 es el cierre de imports de `ddd_core` y las de motor2 y de preparación listan ficheros: lo que una de esas capas importe de `ddd_comun`
    quedaría fuera de la huella y cambiarlo no invalidaría ningún checkpoint. Hasta que la fase 2 decida si `ddd_comun` entra, no se importa desde ellas."""

    def test_el_detector_ve_cada_forma_de_importar(self):
        malas = {"import": "import ddd_comun\n", "import punteado": "import ddd_comun.hashing as h\n", "from": "from ddd_comun.hashing import sha256_fichero\n",
                 "from paquete": "from ddd_comun import hashing\n", "relativa": "from . import ddd_comun\n",
                 "perezosa": "def f():\n    from ddd_comun.hashing import sha256_fichero\n    return sha256_fichero\n",
                 "import_module": "import importlib\nm = importlib.import_module('ddd_comun.hashing')\n", "__import__": "m = __import__('ddd_comun')\n",
                 "find_spec": "import importlib.util\ns = importlib.util.find_spec('ddd_comun.hashing')\n"}
        for nombre, fuente in malas.items():
            with self.subTest(nombre):
                self.assertTrue(importaciones_de_ddd_comun(fuente), nombre)
        buenas = ("import ddd_comunes\n", "from ddd_core import ddd_comun_no\n", "# import ddd_comun\n", '"""import ddd_comun"""\n', "x = 'ddd_comun.hashing'\n",
                  "import hashlib\nfrom ddd_core.config import X\n")
        for fuente in buenas:
            with self.subTest(fuente):
                self.assertEqual(importaciones_de_ddd_comun(fuente), [], fuente)
        self.assertEqual(importaciones_de_ddd_comun("import os\n\nimport ddd_comun\n"), [3])

    def test_ninguna_capa_que_decide_el_resultado_lo_importa(self):
        halladas = []
        analizados = 0
        for capa in CAPAS_QUE_DECIDEN:
            for ruta in sorted((ROOT / capa).rglob("*.py")):
                if "__pycache__" in ruta.parts:
                    continue
                analizados += 1
                for linea in importaciones_de_ddd_comun(ruta.read_text(encoding="utf-8")):
                    halladas.append(f"{ruta.relative_to(ROOT)}:{linea}")
        self.assertGreater(analizados, 50, "no se analizó casi nada: ¿se movieron las capas?")
        self.assertEqual(halladas, [], "una capa que decide el resultado importa `ddd_comun`, que no está en ninguna huella del motor (decisión de la fase 2 de M-A8-11)")


class HerramientasMigradas(unittest.TestCase):
    def test_no_vuelven_a_definir_su_propia_funcion_sha256(self):
        for rel, _, _ in MIGRADAS:
            with self.subTest(herramienta=rel):
                self.assertEqual(cc.copias_de_un_fichero((ROOT / rel).read_text(encoding="utf-8")), [])

    def test_importan_la_implementacion_comun_y_conservan_sus_nombres(self):
        for rel, nombres, _ in MIGRADAS:
            with self.subTest(herramienta=rel):
                arbol = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
                importados = {
                    (alias.asname or alias.name)
                    for n in ast.walk(arbol)
                    if isinstance(n, ast.ImportFrom) and n.module == "ddd_comun.hashing" and not n.level
                    for alias in n.names
                }
                self.assertEqual(importados & set(nombres), set(nombres), f"{rel} debe traer {nombres} de ddd_comun.hashing")

    def test_las_que_se_lanzan_por_ruta_arrancan_sin_pythonpath(self):
        # `sys.path[0]` es motor/herramientas/, no motor/: el guion debe poner `motor/` él mismo antes de importar `ddd_comun`.
        entorno = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
        with tempfile.TemporaryDirectory() as otro_directorio:
            for rel, _, por_ruta in MIGRADAS:
                if not por_ruta:
                    continue
                with self.subTest(herramienta=rel):
                    res = subprocess.run([sys.executable, "-E", str(ROOT / rel), "--help"], cwd=otro_directorio, env=entorno,
                                         capture_output=True, text=True, timeout=120)
                    self.assertEqual(res.returncode, 0, res.stderr[-800:])
                    self.assertIn("usage:", res.stdout)
                    self.assertNotIn("ModuleNotFoundError", res.stderr)


if __name__ == "__main__":
    unittest.main()

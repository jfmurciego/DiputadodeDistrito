#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""M-A8-09 — lint mínimo de Python orientado a fallos reales, con línea base que solo baja (trinquete), sin instalar ruff en la CI.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: la auditoría (a8) contó ≈130 hallazgos de ruff que son fallos o riesgos reales (imports y variables sin usar, `raise` sin `from`,
  `except Exception: pass`, `shell=True`, sha1/md5 sin `usedforsecurity=False`, argumento mutable) y ninguna puerta que impida añadir más.
  `motor/herramientas/lint_minimo.py` los cuenta con `ast` sobre `motor/**/*.py`; la línea base (`motor/configuracion/lint_minimo_base.json`)
  fija las cuentas de hoy por fichero y regla. Esta prueba falla si una cuenta SUBE, si aparece un fichero nuevo con cuenta mayor que 0,
  y TAMBIÉN si una cuenta BAJA sin actualizar la base (la mejora queda fijada).
  Los casos sintéticos (un caso por regla y los que NO deben contarse) prueban el detector con valores escritos a mano; el contraste con ruff
  0.16.9 sobre `motor/` (131 hallazgos, mismas líneas por fichero y regla) se hizo a mano y consta en `_fuente` de la base.
"""
from __future__ import annotations

import json
import tempfile
import tomllib
import unittest
from pathlib import Path

from herramientas import lint_minimo as lm

ROOT = Path(__file__).resolve().parents[2]


def lineas(texto: str, regla: str, **kw) -> list:
    """Líneas (1-based) en las que `lint_minimo` marca `regla` en un fuente sintético."""
    return [ln for ln, _ in lm.medir_texto(texto, **kw)[regla]]


class F401(unittest.TestCase):
    def test_import_sin_usar(self):
        self.assertEqual(lineas("import os\nimport sys\nprint(sys.argv)\n", "F401"), [1])
        self.assertEqual(lineas("from a import b, c\nprint(c)\n", "F401"), [1])
        self.assertEqual(lineas("import a.b.c\n", "F401"), [1])

    def test_import_usado(self):
        self.assertEqual(lineas("import os.path\nprint(os.path.sep)\n", "F401"), [])
        self.assertEqual(lineas("from a import b\n\n\ndef f():\n    return b\n", "F401"), [])
        self.assertEqual(lineas("import a\nx = f'{a.y}'\n", "F401"), [])

    def test_no_cuenta_con_noqa_all_future_alias_redundante_ni_init(self):
        self.assertEqual(lineas("from x import y  # noqa: F401\n", "F401"), [])
        self.assertEqual(lineas("from x import y  # noqa\n", "F401"), [])
        self.assertEqual(lineas("from x import (\n    a,\n    b,\n)  # noqa: F401\n", "F401"), [])
        self.assertEqual(lineas("from x import y  # noqa: E501\n", "F401"), [1])  # otro código no cubre F401
        self.assertEqual(lineas("from x import y\n__all__ = ['y']\n", "F401"), [])
        self.assertEqual(lineas("from __future__ import annotations\n", "F401"), [])
        self.assertEqual(lineas("from x import y as y\nimport z as z\n", "F401"), [])
        self.assertEqual(lineas("from x import y\n", "F401", es_init=True), [])

    def test_anotacion_en_cadena_cuenta_como_uso(self):
        self.assertEqual(lineas("from x import Foo\n\n\ndef f(a: 'Foo') -> 'list[Foo]':\n    return a\n", "F401"), [])

    def test_una_importacion_opcional_que_se_reasigna_no_cuenta_pero_si_la_que_no_se_toca(self):
        self.assertEqual(lineas("try:\n    import a\nexcept ImportError:\n    a = None\n", "F401"), [])
        self.assertEqual(lineas("try:\n    import a\nexcept ImportError:\n    pass\n", "F401"), [2])

    def test_import_dentro_de_una_funcion_se_mide_en_su_ambito(self):
        fuente = "import os\nprint(os.sep)\n\n\ndef f():\n    import os\n    return 1\n"
        self.assertEqual(lineas(fuente, "F401"), [6])

    def test_importacion_en_try_except_de_dos_ramas_se_cuenta_una_vez(self):
        fuente = "try:\n    from a import x\nexcept ImportError:\n    from b import x\n"
        self.assertEqual(lineas(fuente, "F401"), [4])


class F841(unittest.TestCase):
    def test_variable_local_sin_usar(self):
        self.assertEqual(lineas("def f():\n    x = 1\n    return 2\n", "F841"), [2])
        self.assertEqual(lineas("def f():\n    x: int = 1\n", "F841"), [2])
        self.assertEqual(lineas("def f(p):\n    with open(p) as fh:\n        pass\n", "F841"), [2])
        self.assertEqual(lineas("def f():\n    a, b = 1, 2\n    return a\n", "F841"), [2])  # desempaquetado de literal: b sin usar

    def test_excepcion_ligada_y_no_usada(self):
        self.assertEqual(lineas("try:\n    pass\nexcept ValueError as e:\n    pass\n", "F841"), [3])
        self.assertEqual(lineas("try:\n    pass\nexcept ValueError as e:\n    print(e)\n", "F841"), [])

    def test_lo_que_no_cuenta(self):
        casos = [
            "def f():\n    x = 1\n    return x\n",                       # usada
            "def f():\n    _x = 1\n",                                      # nombre descartable
            "def f(g):\n    a, b = g()\n    return a\n",                  # desempaquetado de una llamada
            "def f():\n    x = 1  # noqa: F841\n",                         # noqa
            "def f():\n    global X\n    X = 1\n",                         # global
            "def f():\n    x = 1\n    return locals()\n",                 # locals()
            "def f():\n    x = 1\n\n    def g():\n        return x\n    return g\n",  # la usa una función anidada
            "def f():\n    x = 0\n    x += 1\n",                           # `+=` lee x
            "x = 1\n",                                                     # a nivel de módulo no se mide
        ]
        for c in casos:
            self.assertEqual(lineas(c, "F841"), [], c)

    def test_solo_cuenta_la_ultima_asignacion_de_un_nombre(self):
        self.assertEqual(lineas("def f():\n    x = 1\n    x = 2\n", "F841"), [3])


class B006(unittest.TestCase):
    def test_argumento_mutable(self):
        for d in ("[]", "{}", "set()", "list(x)", "{1}", "[i for i in range(2)]", "collections.deque()"):
            self.assertEqual(lineas(f"import collections\n\n\ndef f(a={d}):\n    return a\n", "B006"), [4], d)
        self.assertEqual(lineas("def f(*, a=[]):\n    return a\n", "B006"), [1])

    def test_argumento_inmutable(self):
        for d in ("None", "()", "(1, 2)", "frozenset()", "'x'", "0"):
            self.assertEqual(lineas(f"def f(a={d}):\n    return a\n", "B006"), [], d)


class B904(unittest.TestCase):
    def test_raise_sin_from_en_except(self):
        self.assertEqual(lineas("try:\n    pass\nexcept A:\n    raise B()\n", "B904"), [4])
        self.assertEqual(lineas("try:\n    pass\nexcept A:\n    if x:\n        with y:\n            raise B('m')\n", "B904"), [6])

    def test_lo_que_no_cuenta(self):
        casos = [
            "try:\n    pass\nexcept A as e:\n    raise B() from e\n",
            "try:\n    pass\nexcept A:\n    raise B() from None\n",
            "try:\n    pass\nexcept A:\n    raise\n",
            "try:\n    pass\nexcept A as e:\n    raise e\n",
            "try:\n    pass\nexcept A:\n    def g():\n        raise B()\n",
            "try:\n    raise B()\nexcept A:\n    pass\n",
            "try:\n    pass\nexcept A:\n    raise B()  # noqa: B904\n",
        ]
        for c in casos:
            self.assertEqual(lineas(c, "B904"), [], c)


class S602(unittest.TestCase):
    def test_shell_true(self):
        self.assertEqual(lineas("import subprocess\nsubprocess.run('x', shell=True)\n", "S602"), [2])
        self.assertEqual(lineas("from subprocess import Popen\nPopen('x', shell=True)\n", "S602"), [2])
        self.assertEqual(lineas("import subprocess as sp\nsp.check_output('x', shell=True)\n", "S602"), [2])

    def test_lo_que_no_cuenta(self):
        casos = ["import subprocess\nsubprocess.run(['x'], shell=False)\n", "import subprocess\nsubprocess.run(['x'])\n",
                 "import subprocess\nsubprocess.run('x', shell=True)  # noqa: S602\n", "otra.run('x', shell=True)\n"]
        for c in casos:
            self.assertEqual(lineas(c, "S602"), [], c)


class S324(unittest.TestCase):
    def test_hash_debil_sin_usedforsecurity(self):
        for llamada in ("hashlib.md5(b'x')", "hashlib.sha1()", "hashlib.new('MD5')", "hashlib.md5(b'x', usedforsecurity=True)"):
            self.assertEqual(lineas(f"import hashlib\nh = {llamada}\n", "S324"), [2], llamada)
        self.assertEqual(lineas("from hashlib import md5\nh = md5(b'x')\n", "S324"), [2])

    def test_lo_que_no_cuenta(self):
        casos = ["import hashlib\nh = hashlib.md5(b'x', usedforsecurity=False)\n", "import hashlib\nh = hashlib.sha256(b'x')\n",
                 "import hashlib\nh = hashlib.new('sha256')\n", "import hashlib\nh = hashlib.sha1()  # noqa: S324\n", "h = md5()\n"]
        for c in casos:
            self.assertEqual(lineas(c, "S324"), [], c)


class S110(unittest.TestCase):
    def test_except_amplio_con_pass(self):
        for cab in ("except Exception:", "except:", "except BaseException:", "except (ValueError, Exception):"):
            self.assertEqual(lineas(f"try:\n    pass\n{cab}\n    pass\n", "S110"), [3], cab)

    def test_lo_que_no_cuenta(self):
        casos = ["try:\n    pass\nexcept ValueError:\n    pass\n", "try:\n    pass\nexcept Exception:\n    log()\n",
                 "try:\n    pass\nexcept Exception:\n    pass  # noqa: S110\n", "try:\n    pass\nexcept Exception:\n    log()\n    pass\n"]
        for c in casos:
            self.assertEqual(lineas(c, "S110"), [], c)


class TrinqueteSintetico(unittest.TestCase):
    def test_cuentas_iguales_pasan(self):
        self.assertEqual(lm.comparar({"a.py": {"F401": 2}}, {"a.py": {"F401": 2}}), [])
        self.assertEqual(lm.comparar({}, {}), [])

    def test_una_cuenta_que_sube_falla(self):
        self.assertEqual(lm.comparar({"a.py": {"F401": 3}}, {"a.py": {"F401": 2}}), ["a.py: F401 sube a 3 (base 2)"])
        self.assertEqual(lm.comparar({"a.py": {"F401": 2, "B904": 1}}, {"a.py": {"F401": 2}}), ["a.py: B904 sube a 1 (base 0)"])

    def test_un_fichero_nuevo_con_cuenta_mayor_que_cero_falla(self):
        self.assertEqual(lm.comparar({"nuevo.py": {"F841": 1}}, {}), ["nuevo.py: F841 sube a 1 (base 0) — fichero nuevo: debe empezar en 0"])

    def test_una_cuenta_que_baja_sin_actualizar_la_base_falla(self):
        p = lm.comparar({"a.py": {"F401": 1}}, {"a.py": {"F401": 2}})
        self.assertEqual(len(p), 1)
        self.assertIn("baja a 1 (base 2)", p[0])
        self.assertEqual(len(lm.comparar({}, {"a.py": {"F401": 2}})), 1)  # arreglado del todo (o borrado) y la base lo sigue citando

    def test_regla_desconocida_en_la_base_falla(self):
        self.assertEqual(len(lm.comparar({}, {"a.py": {"E501": 1}})), 2)

    def test_de_extremo_a_extremo_en_una_carpeta_temporal(self):
        with tempfile.TemporaryDirectory() as td:
            raiz = Path(td)
            (raiz / "motor/paquete").mkdir(parents=True)
            (raiz / "motor/paquete/__init__.py").write_text("from .x import y\n", encoding="utf-8")
            (raiz / "motor/paquete/limpio.py").write_text("import os\nprint(os.sep)\n", encoding="utf-8")
            (raiz / "motor/paquete/sucio.py").write_text("import os\n\n\ndef f():\n    t = 1\n", encoding="utf-8")
            (raiz / "motor/paquete/roto.py").write_text("def f(:\n", encoding="utf-8")
            cuentas, errores, detalle = lm.medir(raiz)
            self.assertEqual(cuentas, {"motor/paquete/sucio.py": {"F401": 1, "F841": 1}})
            self.assertEqual(errores, ["motor/paquete/roto.py: no se puede analizar (SyntaxError)"])
            self.assertEqual(sorted(detalle["motor/paquete/sucio.py"]), ["F401", "F841"])
            self.assertEqual(lm.comparar(cuentas, {"motor/paquete/sucio.py": {"F401": 1, "F841": 1}}), [])
            (raiz / "motor/paquete/sucio.py").write_text("import os\n\n\ndef f():\n    return 1\n", encoding="utf-8")
            self.assertEqual(len(lm.comparar(lm.medir(raiz)[0], {"motor/paquete/sucio.py": {"F401": 1, "F841": 1}})), 1)  # baja F841


class Repositorio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = lm.cargar_base(ROOT)
        cls.cuentas, cls.errores, cls.detalle = lm.medir(ROOT)

    def test_todos_los_ficheros_de_motor_se_pueden_analizar(self):
        self.assertEqual(self.errores, [])

    def test_las_cuentas_reales_coinciden_con_la_linea_base(self):
        """Trinquete: sube = falla; baja sin actualizar `motor/configuracion/lint_minimo_base.json` = falla."""
        self.assertEqual(lm.comparar(self.cuentas, self.base["ficheros"]), [])

    def test_las_herramientas_de_esta_puerta_estan_limpias(self):
        for rel in ("motor/herramientas/lint_minimo.py", "motor/herramientas/lint_workflows.py"):
            self.assertNotIn(rel, self.cuentas, rel)

    def test_la_base_declara_las_reglas_y_como_se_midio(self):
        self.assertEqual(self.base["reglas"], lm.REGLAS)
        self.assertIn("2026-12-18", self.base["_fuente"])
        self.assertTrue(all(isinstance(n, int) and n > 0 for c in self.base["ficheros"].values() for n in c.values()))

    def test_ruff_toml_activa_las_reglas_de_la_auditoria(self):
        cfg = tomllib.loads((ROOT / "ruff.toml").read_text(encoding="utf-8"))
        self.assertEqual(sorted(cfg["lint"]["select"]), sorted(["F401", "F841", "B006", "B904", "S602", "S324"]))
        self.assertTrue(set(cfg["lint"]["select"]) <= set(lm.REGLAS))
        self.assertTrue({"archivo", "pruebas"} <= set(cfg["extend-exclude"]))


if __name__ == "__main__":
    unittest.main()

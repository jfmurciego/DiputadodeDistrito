"""T-548 (D1 lote 2): las aserciones «este literal está en este texto» no pueden crecer en proporción.

Criterio de T-548 (informe T-509, apartado 4): aserciones de texto < 10 % (el 30-11 eran el 18,6 %). Bajar de golpe
exige reescribir unas 1.600 aserciones (el inventario `archivo/docs/ESTUDIOS/T-548_TESTS_Y_CODIGO_SIN_USO_2026-11-30.md` las
reparte: 25 ficheros suman el 29 %); este test impide que el porcentaje suba y se baja `LIMITE_PORCENTAJE` a mano cada
vez que un lote de reescrituras lo permite. No lo subas: si un test nuevo necesita un literal, comprueba además
comportamiento. Cuenta los `pruebas/tests/test_*.py` y `pruebas/tests/_test_*.py` descubiertos (`pruebas/tests/legacy/` no se ejecuta).
"""
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TESTS = ROOT / "pruebas/tests"
# Medido el 05-12 sobre origin/main: 3.437 de 19.242 (17,9 %). Solo se baja.
LIMITE_PORCENTAJE = 18.0
OBJETIVO_PORCENTAJE = 10.0
ASSERT_TXT = {"assertIn", "assertNotIn", "assertRegex", "assertNotRegex", "assertRegexpMatches"}


def _es_str(n):
    return isinstance(n, ast.JoinedStr) or (isinstance(n, ast.Constant) and isinstance(n.value, str))


def _de_texto(n):
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ASSERT_TXT:
        return bool(n.args) and (_es_str(n.args[0]) or n.func.attr.endswith(("Regex", "RegexpMatches")))
    test = n.test if isinstance(n, ast.Assert) else (
        n.args[0] if isinstance(n, ast.Call) and n.args and isinstance(n.func, ast.Attribute)
        and n.func.attr in ("assertTrue", "assertFalse") else None)
    return isinstance(test, ast.Compare) and isinstance(test.ops[0], (ast.In, ast.NotIn)) and _es_str(test.left)


def _es_asercion(n):
    return isinstance(n, ast.Assert) or (
        isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr.startswith("assert"))


def medir():
    total = texto = 0
    for f in sorted(TESTS.glob("*test_*.py")):
        try:
            arbol = ast.parse(f.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            continue
        for fn in ast.walk(arbol):
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and fn.name.startswith("test"):
                for n in ast.walk(fn):
                    if _es_asercion(n):
                        total += 1
                        texto += _de_texto(n)
    return texto, total


class AsercionesDeTexto(unittest.TestCase):
    def test_el_porcentaje_de_aserciones_de_texto_no_sube(self):
        texto, total = medir()
        self.assertGreater(total, 10000, "la medida no encuentra los tests")
        porcentaje = 100.0 * texto / total
        self.assertLessEqual(
            porcentaje, LIMITE_PORCENTAJE,
            f"aserciones de texto: {texto} de {total} ({porcentaje:.1f} %), tope {LIMITE_PORCENTAJE} % (objetivo "
            f"{OBJETIVO_PORCENTAJE} %). Añade comprobaciones de comportamiento en el test nuevo, o sustituye literales "
            "por una comprobación estructural en uno viejo; no subas el tope.")

    def test_el_tope_no_queda_holgado(self):
        """Si un lote de reescrituras baja el porcentaje más de un punto, hay que bajar el tope (si no, la mejora se pierde)."""
        texto, total = medir()
        porcentaje = 100.0 * texto / total
        self.assertGreaterEqual(
            porcentaje, LIMITE_PORCENTAJE - 1.0,
            f"el porcentaje real ({porcentaje:.1f} %) está más de un punto bajo el tope: baja LIMITE_PORCENTAJE.")


if __name__ == "__main__":
    unittest.main()

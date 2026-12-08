"""T-707: ningún test se salta (skip, skipTest, expectedFailure) sin estar declarado en `pruebas/tests/skips_declarados.json`.

Un test que no comprueba nada no sale en verde: se marca skip con su motivo, y esa lista es explícita. Un skip nuevo
exige declarar su fichero y motivo (o subir `n`) en el JSON en la misma PR, a la vista del revisor.
Cuenta por fichero con una regex sobre el texto (sin importar los módulos, que pueden necesitar dependencias ausentes).
"""
import json
import re
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
DECLARADOS = TESTS / "skips_declarados.json"
RX = re.compile(r"skip(?:If|Unless|Test)?\(|SkipTest|expectedFailure")
PROPIO = Path(__file__).name


def contar(texto: str) -> int:
    return sum(1 for linea in texto.splitlines() if RX.search(linea))


def encontrados(carpeta: Path = TESTS) -> dict:
    res = {}
    for p in sorted(carpeta.glob("*.py")):
        if p.name == PROPIO:
            continue
        n = contar(p.read_text(encoding="utf-8"))
        if n:
            res[p.name] = n
    return res


CODIGO = re.compile(r"[{}]|>/dev/null|\bis None\b|shutil\.|importlib|^\W")


def motivo_legible(motivo: str) -> bool:
    """Texto para personas: empieza por letra, tiene al menos dos palabras y no es un trozo de código."""
    motivo = str(motivo).strip()
    return len(motivo.split()) >= 2 and motivo[0].isalpha() and not CODIGO.search(motivo) \
        and motivo.count("(") == motivo.count(")")


def diferencias(hallados: dict, declarados: dict) -> list:
    malos = []
    for f, n in hallados.items():
        if f not in declarados:
            malos.append(f"{f}: {n} skip sin declarar")
        elif n > declarados[f]["n"]:
            malos.append(f"{f}: {n} skip, declarados {declarados[f]['n']}")
    for f, d in declarados.items():
        if f not in hallados:
            malos.append(f"{f}: declarado pero ya no tiene skips (quítalo del JSON)")
        elif hallados[f] < d["n"]:
            malos.append(f"{f}: {hallados[f]} skip, declarados {d['n']} (baja `n`)")
        if not motivo_legible(d.get("motivo", "")):
            malos.append(f"{f}: motivo ilegible o sin motivo: {d.get('motivo')!r}")
    return malos


class SkipsDeclarados(unittest.TestCase):
    def test_todo_skip_esta_declarado_con_su_motivo(self):
        declarados = json.loads(DECLARADOS.read_text(encoding="utf-8"))
        self.assertEqual(diferencias(encontrados(), declarados), [])

    def test_control_negativo_un_skip_nuevo_se_detecta(self):
        declarados = {"a.py": {"n": 1, "motivo": "sin node instalado"}}
        self.assertTrue(diferencias({"a.py": 2}, declarados))
        self.assertTrue(diferencias({"b.py": 1, "a.py": 1}, declarados))
        self.assertTrue(diferencias({}, declarados))
        self.assertTrue(diferencias({"a.py": 1}, {"a.py": {"n": 1, "motivo": " "}}))
        for basura in (") is None, ", ") and shutil.which(", "importlib", "gerrychain", "command -v jq >/dev/null 2>&1", "{t}: sin x"):
            self.assertFalse(motivo_legible(basura), basura)
        self.assertTrue(motivo_legible("sin geopandas (entorno mínimo)"))
        self.assertEqual(diferencias({"a.py": 1}, declarados), [])
        self.assertEqual(contar("    self.skipTest('x')\n@unittest.skipIf(a, 'b')\nx = 1"), 2)


if __name__ == "__main__":
    unittest.main()

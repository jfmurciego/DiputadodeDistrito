"""T-728: un test que lee un fichero vivo solo comprueba invariantes; las cifras de un cierre van a un fixture o con marca.

Tres veces en 24 h (T-722 cuentas por edición, T-723 años, T-727 package_sha256) un test con valores vivos puso `main` en
rojo tras un cierre de campaña. Este guardián lo comprueba con análisis estático (ast + regex), sin ejecutar los tests:
falla si UNA función de `tests/test_*.py`
  (a) lee un fichero vivo (territorios/*/config/*.yaml, configuracion/catalogo_*.yaml, orchestracion/*.json,
      datos/composicion/**, territorios/*/evidencia/**, docs/ESTUDIOS/**), y
  (b) compara en ella contra un literal de cierre: sha256 (64 hex), año/edición (20xx) o conteo fijo `len(...) == N`,
  (c) sin la marca de foto congelada: un comentario `# foto: <fecha> <motivo>` dentro de la función, en la línea previa
      a su `def`/decorador, o en la cabecera de su clase (cubre la clase entera). Alternativa: leer de tests/fixtures/.
Invariantes estructurales permitidos (lista blanca corta): ver `CONTEOS_ESTRUCTURALES`. Casos preexistentes no triviales:
`tests/foto_vivo_pendientes.json` (solo puede bajar). Límite: análisis por función; una lectura viva hecha en un
helper de otro módulo no se ve.
"""
from __future__ import annotations

import ast
import json
import re
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
PROPIO = Path(__file__).name

# Ficheros vivos (sobre el texto unido de las constantes de cadena de la función, con «/» entre ellas).
VIVO = re.compile(
    r"territorios/[^\s'\"]*(?:config|evidencia)"
    r"|configuracion/catalogo_[A-Za-z0-9_]*\.ya?ml|\bcatalogo_[A-Za-z0-9_]*\.ya?ml"
    r"|orchestracion/[^\s'\"]*\.json"
    r"|datos/composicion"
    r"|docs/ESTUDIOS"
)
SHA = re.compile(r"(?<![0-9a-fA-F])[0-9a-f]{64}(?![0-9a-fA-F])")
ANIO = re.compile(r"^20\d\d$")
MARCA = re.compile(r"#\s*foto:\s*\d{4}-\d{2}-\d{2}\s+\S")
# Conteos que son invariantes del dominio, no de un cierre: 52 provincias, 71 territorios, 17+2 autonomías/ciudades.
CONTEOS_ESTRUCTURALES = {52: "provincias", 71: "territorios", 19: "comunidades y ciudades autónomas"}
PENDIENTES = TESTS / "foto_vivo_pendientes.json"  # casos preexistentes no triviales (T-728); solo puede bajar


def _cadenas(nodo: ast.AST) -> list[str]:
    return [n.value for n in ast.walk(nodo) if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def _quitar_docstring(f: ast.AST) -> list[ast.stmt]:
    cuerpo = list(f.body)
    if cuerpo and isinstance(cuerpo[0], ast.Expr) and isinstance(getattr(cuerpo[0], "value", None), ast.Constant) \
            and isinstance(cuerpo[0].value.value, str):
        cuerpo = cuerpo[1:]
    return cuerpo


def _constantes_modulo(arbol: ast.Module) -> dict[str, ast.AST]:
    res = {}
    for n in arbol.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            res[n.targets[0].id] = n.value
    return res


def _lee_vivo(f, constantes: dict[str, ast.AST]) -> bool:
    trozos = []
    for s in _quitar_docstring(f):
        trozos += _cadenas(s)
        for n in ast.walk(s):  # constante de módulo usada en la función (RUTA = ROOT / "territorios" / ...)
            if isinstance(n, ast.Name) and n.id in constantes:
                trozos += _cadenas(constantes[n.id])
    return bool(VIVO.search("/".join(trozos)) or any(VIVO.search(t) for t in trozos))


def _comparados(nodos) -> list[ast.AST]:
    """Subárboles que se comparan: operandos de `==`/`in`, argumentos de `assert*` y de `assert`."""
    res = []
    for n in nodos:
        if isinstance(n, ast.Compare):
            res += [n.left, *n.comparators]
        elif isinstance(n, ast.Call) and getattr(n.func, "attr", "").startswith("assert"):
            res += list(n.args)
    return res


def _literales_de_cierre(f, constantes: dict[str, ast.AST]) -> list[str]:
    """Literales de cierre (sha256, año, conteo) usados DENTRO de una comparación o aserción de la función."""
    nodos = [n for s in _quitar_docstring(f) for n in ast.walk(s)]
    encontrados = []
    for c in _comparados(nodos):
        sub = list(ast.walk(c))
        for n in list(sub):
            if isinstance(n, ast.Name) and n.id in constantes:  # literal declarado en el módulo
                sub += list(ast.walk(constantes[n.id]))
        for n in sub:
            if not isinstance(n, ast.Constant):
                continue
            v = n.value
            if isinstance(v, str) and SHA.search(v):
                encontrados.append(f"sha256 {SHA.search(v).group(0)[:12]}…")
            elif isinstance(v, str) and ANIO.match(v.strip()):
                encontrados.append(f"año {v.strip()}")
            elif isinstance(v, int) and not isinstance(v, bool) and 2000 <= v <= 2099:
                encontrados.append(f"año {v}")
        if any(isinstance(n, ast.Call) and getattr(n.func, "id", "") == "len" for n in sub):
            pass  # el conteo se mira abajo, junto a su pareja
    for n in nodos:  # conteo fijo: len(x) comparado con un entero (assertEqual(len(x), N) o len(x) == N)
        comparados = []
        if isinstance(n, ast.Compare):
            comparados = [n.left, *n.comparators]
        elif isinstance(n, ast.Call) and getattr(n.func, "attr", "").startswith("assert"):
            comparados = list(n.args)
        tiene_len = any(isinstance(c, ast.Call) and getattr(c.func, "id", "") == "len" for c in comparados)
        for c in comparados:
            if tiene_len and isinstance(c, ast.Constant) and isinstance(c.value, int) and not isinstance(c.value, bool) \
                    and c.value > 1 and c.value not in CONTEOS_ESTRUCTURALES and not 2000 <= c.value <= 2099:
                encontrados.append(f"conteo len(...) == {c.value}")
    return sorted(set(encontrados))


def _con_marca(texto: str, f, clase) -> bool:
    lineas = texto.splitlines()
    desde = min([f.lineno] + [d.lineno for d in f.decorator_list]) - 1  # línea previa (índice 0-based)
    tramos = [(max(desde - 1, 0), f.end_lineno)]
    if clase is not None:
        tramos.append((max(min([clase.lineno] + [d.lineno for d in clase.decorator_list]) - 2, 0), clase.lineno))
    return any(MARCA.search(lineas[i]) for a, b in tramos for i in range(a, min(b, len(lineas))))


def analizar(texto: str) -> list[str]:
    """Defectos (uno por función) de un módulo de test: «función: razón»."""
    arbol = ast.parse(texto)
    constantes = _constantes_modulo(arbol)
    malos = []

    def visitar(nodos, clase):
        for n in nodos:
            if isinstance(n, ast.ClassDef):
                visitar(n.body, n)
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if _lee_vivo(n, constantes):
                    lits = _literales_de_cierre(n, constantes)
                    if lits and not _con_marca(texto, n, clase):
                        malos.append(f"{n.name}: lee un fichero vivo y compara con {', '.join(lits[:4])}")

    visitar(arbol.body, None)
    return malos


def recorrer(carpeta: Path = TESTS) -> dict[str, list[str]]:
    """{fichero: [«función: razón»]} de todos los tests (el guardián no se analiza a sí mismo)."""
    res = {}
    for p in sorted(carpeta.glob("test_*.py")):
        if p.name == PROPIO:
            continue
        try:
            malos = analizar(p.read_text(encoding="utf-8"))
        except SyntaxError as e:
            malos = [f"no se puede analizar: {e}"]
        if malos:
            res[p.name] = malos
    return res


class GuardianTestsVivos(unittest.TestCase):
    def test_ningun_test_fija_cifras_de_cierre_sobre_ficheros_vivos(self):
        pend = json.loads(PENDIENTES.read_text(encoding="utf-8"))["pendientes"]
        nuevos, obsoletos = [], []
        hallados = recorrer()
        for f, malos in hallados.items():
            for m in malos:
                if m.split(":")[0] not in pend.get(f, []):
                    nuevos.append(f"{f}::{m}")
        for f, funcs in pend.items():
            vistos = {m.split(":")[0] for m in hallados.get(f, [])}
            obsoletos += [f"{f}::{fn}" for fn in funcs if fn not in vistos]
        self.assertEqual(nuevos, [], "un test lee un fichero vivo y fija una cifra de cierre: usa un fixture en "
                                     "tests/fixtures/ o la marca «# foto: AAAA-MM-DD motivo» (T-728)")
        self.assertEqual(obsoletos, [], "ya no se detecta: quítalo de tests/foto_vivo_pendientes.json")

    # --- Control negativo y positivos: el guardián distingue lo que debe ---
    def test_control_negativo_sha256_vivo_sin_marca_falla(self):
        sintetico = (
            "import yaml\n"
            "class T:\n"
            "    def test_x(self):\n"
            "        c = yaml.safe_load(open('territorios/nac35/config/contrato.yaml'))\n"
            "        self.assertEqual(c['package_sha256'], '" + "ab" * 32 + "')\n"
        )
        self.assertEqual(len(analizar(sintetico)), 1)

    def test_control_negativo_anio_y_conteo_sin_marca_fallan(self):
        sintetico = (
            "def test_a():\n"
            "    d = open('configuracion/catalogo_preparacion.yaml').read()\n"
            "    assert anio(d) == 2023\n"
            "def test_b():\n"
            "    d = open('configuracion/catalogo_preparacion.yaml').read()\n"
            "    assert len(d) == 14\n"
        )
        self.assertEqual(len(analizar(sintetico)), 2)

    def test_marca_de_foto_en_funcion_o_en_clase_lo_permite(self):
        base = "def test_x():\n    {m}\n    open('orchestracion/estado.json')\n    assert h == '" + "cd" * 32 + "'\n"
        self.assertEqual(len(analizar(base.format(m=""))), 1)
        self.assertEqual(analizar(base.format(m="# foto: 2026-12-04 cierre de nac35, valor de ficha")), [])
        en_clase = ("# foto: 2026-12-04 literales de ficha\nclass T:\n    def test_x(self):\n"
                    "        open('datos/composicion/x.csv')\n        assert n == 2023\n")
        self.assertEqual(analizar(en_clase), [])
        self.assertEqual(len(analizar(en_clase.replace("# foto: 2026-12-04", "# sin marca"))), 1)

    def test_invariantes_y_ficheros_no_vivos_no_fallan(self):
        self.assertEqual(analizar("def test_x():\n    open('territorios/nac35/config/c.yaml')\n"
                                  "    assert len(provs) == 52\n    assert len(t) == 71\n"), [])
        self.assertEqual(analizar("def test_x():\n    open('tests/fixtures/c.yaml')\n    assert a == 2023\n"), [])
        self.assertEqual(analizar("def test_x():\n    '''2023 en el docstring'''\n    open('docs/ESTUDIOS/a.md')\n"), [])

    def test_lista_blanca_corta(self):
        self.assertLessEqual(len(CONTEOS_ESTRUCTURALES), 4)


if __name__ == "__main__":
    unittest.main()

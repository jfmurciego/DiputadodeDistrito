"""T-728: un test que lee un fichero vivo solo comprueba invariantes; las cifras de un cierre van a un fixture o con marca.

Tres veces en 24 h (T-722 cuentas por edición, T-723 años, T-727 package_sha256) un test con valores vivos puso `main` en
rojo tras un cierre de campaña. Este guardián lo comprueba con análisis estático (ast + regex), sin ejecutar los tests:
falla si UNA función de `pruebas/tests/test_*.py`
  (a) lee un fichero vivo (motor/territorios/*/config/*.yaml, motor/configuracion/catalogo_*.yaml, motor/orchestracion/*.json,
      motor/datos/composicion/**, motor/territorios/*/evidencia/**, docs/ESTUDIOS/**), y
  (b) compara en ella contra un literal de cierre: sha256 (64 hex), año/edición (20xx) o conteo fijo `len(...) == N`,
  (c) sin la marca de foto congelada: un comentario `# foto: <fecha> <motivo>` dentro de la función, en la línea previa
      a su `def`/decorador, o en la cabecera de su clase (cubre la clase entera). Alternativa: leer de pruebas/tests/fixtures/.
Invariantes estructurales permitidos (lista blanca corta): ver `CONTEOS_ESTRUCTURALES`. Casos preexistentes no triviales:
`pruebas/tests/foto_vivo_pendientes.json` (solo puede bajar). Límite: análisis por función; una lectura viva hecha en un
helper de otro módulo no se ve.
"""
from __future__ import annotations

import ast
import json
import re
from datetime import date
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
PROPIO = Path(__file__).name

# Ficheros vivos (sobre el texto unido de las constantes de cadena de la función, con «/» entre ellas).
VIVO = re.compile(
    r"territorios/[^\s'\"]*(?:config|evidencia)"  # T-754: sin ancla, también casa con motor/territorios/… y con el valor de datos
    r"|configuracion/catalogo_[A-Za-z0-9_]*\.ya?ml|\bcatalogo_[A-Za-z0-9_]*\.ya?ml"
    r"|orchestracion/[^\s'\"]*\.json"
    r"|datos/composicion"
    r"|docs/ESTUDIOS"
)
SHA = re.compile(r"(?<![0-9a-fA-F])[0-9a-f]{64}(?![0-9a-fA-F])")
ANIO = re.compile(r"^20\d\d$")
MARCA = re.compile(r"#\s*foto:\s*\d{4}-\d{2}-\d{2}\s+\S")
# Conteos que son invariantes del dominio, no de un cierre: 52 provincias, 71 territorios, 17+2 autonomías/ciudades.
CONTEOS_ESTRUCTURALES = {52: "provincias", 19: "comunidades y ciudades autónomas",
                         49: "provincias de la regla de 350 (D-76)"}
MIN_CONTEO = 10  # por debajo, un len(...) == N es el tamaño de una muestra sintética, no una cifra de cierre
PENDIENTES = TESTS / "foto_vivo_pendientes.json"  # casos preexistentes no triviales (T-728); solo puede bajar
MAXIMO_PENDIENTES = 0  # tope fijo (T-730 / M-A8-05: lista vacía el 2026-12-18); subirlo exige decisión del planificador
TAREA = r"^T-\d+(-[a-z]+)?$"
# Ficheros que no pueden llevar la marca porque una huella fija su contenido byte a byte (T-754, D-295): entran en la huella N08,
# `repartir_tests.EXCLUIDOS_DESCUBRIMIENTO` los excluye de la suite y los ejecuta `test_t754_caceres_montado` sin tocarlos.
CONGELADOS_POR_HUELLA = {"test_preflight_caceres_n08.py": "huella N08 (T-754): idéntico a main; su 2025 es el de su expediente archivado"}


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


def _definiciones(arbol: ast.Module) -> dict[str, ast.AST]:
    """Funciones y métodos del módulo por nombre (para seguir las llamadas a helpers del propio módulo)."""
    res = {}
    for n in ast.walk(arbol):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            res.setdefault(n.name, n)
    return res


def _lee_vivo(f, constantes: dict[str, ast.AST], defs: dict[str, ast.AST] | None = None) -> bool:
    """¿Alcanza un fichero vivo? Mira sus cadenas, las constantes de módulo que usa y, transitivamente, las de los
    helpers del módulo a los que llama (`_contrato_rel(t)`, `self._repo(...)`)."""
    defs = defs or {}
    trozos, vistos, pila = [], set(), [f]
    while pila:
        g = pila.pop()
        if id(g) in vistos:
            continue
        vistos.add(id(g))
        for s in _quitar_docstring(g):
            trozos += _cadenas(s)
            for n in ast.walk(s):
                if isinstance(n, ast.Name) and n.id in constantes:
                    trozos += _cadenas(constantes[n.id])
                if isinstance(n, ast.Call):
                    nombre = getattr(n.func, "id", None) or getattr(n.func, "attr", None)
                    if nombre in defs and defs[nombre] is not f:
                        pila.append(defs[nombre])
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


def _asignaciones_locales(nodos) -> dict[str, list[ast.AST]]:
    """Valores asignados a variables locales (`esperado = '<sha>'`), para seguirlos hasta la aserción."""
    res: dict[str, list[ast.AST]] = {}
    for n in nodos:
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name):
                    res.setdefault(t.id, []).append(n.value)
        elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) and n.value is not None:
            res.setdefault(n.target.id, []).append(n.value)
    return res


def _es_literal(v: ast.AST) -> bool:
    if isinstance(v, ast.Constant):
        return True
    if isinstance(v, (ast.Tuple, ast.List, ast.Set)):
        return all(_es_literal(e) for e in v.elts)
    if isinstance(v, ast.Dict):
        return all(k is not None and _es_literal(k) and _es_literal(x) for k, x in zip(v.keys, v.values))
    return False


def _es_len(op: ast.AST, locales: dict[str, list[ast.AST]]) -> bool:
    if isinstance(op, ast.Call) and getattr(op.func, "id", "") == "len":
        return True
    return isinstance(op, ast.Name) and any(_es_len(v, {}) for v in locales.get(op.id, []))


def _literales_de_cierre(f, constantes: dict[str, ast.AST]) -> list[str]:
    """Literales de cierre de la función: sha256 en cualquier parte (también argumento de un helper o asignado a una
    variable); año y conteo solo comparados (`==`, `in`, `assert*`), directos, por variable local o de módulo."""
    nodos = [n for s in _quitar_docstring(f) for n in ast.walk(s)]
    locales = _asignaciones_locales(nodos)

    def expandir(c):  # el subárbol y, seguidos, los valores de las variables que usa
        sub, i, vistos = list(ast.walk(c)), 0, set()
        while i < len(sub):
            n = sub[i]
            i += 1
            if isinstance(n, ast.Name) and n.id not in vistos:
                vistos.add(n.id)
                for v in ([constantes[n.id]] if n.id in constantes else []):
                    sub += list(ast.walk(v))
                for v in locales.get(n.id, []):  # local: solo si el valor ES un literal (no un cálculo con él)
                    if _es_literal(v):
                        sub += list(ast.walk(v))
        return sub

    encontrados = []
    for n in nodos:
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and SHA.search(n.value):
            encontrados.append(f"sha256 {SHA.search(n.value).group(0)[:12]}…")
    for c in _comparados(nodos):
        for n in expandir(c):
            if not isinstance(n, ast.Constant):
                continue
            v = n.value
            if isinstance(v, str) and SHA.search(v):
                encontrados.append(f"sha256 {SHA.search(v).group(0)[:12]}…")
            elif isinstance(v, str) and ANIO.match(v.strip()):
                encontrados.append(f"año {v.strip()}")
            elif isinstance(v, int) and not isinstance(v, bool) and 2000 <= v <= 2099:
                encontrados.append(f"año {v}")
    for n in nodos:  # conteo fijo: len(x) frente a un entero o a una colección de enteros (`in (14, 15)`)
        if isinstance(n, ast.Compare):
            comparados = [n.left, *n.comparators]
        elif isinstance(n, ast.Call) and getattr(n.func, "attr", "").startswith("assert"):
            comparados = list(n.args)
        else:
            continue
        if not any(_es_len(c, locales) for c in comparados):
            continue
        for c in comparados:
            if _es_len(c, locales):
                continue
            for k in ast.walk(c):
                if isinstance(k, ast.Constant) and isinstance(k.value, int) and not isinstance(k.value, bool) \
                        and k.value >= MIN_CONTEO and k.value not in CONTEOS_ESTRUCTURALES \
                        and not 2000 <= k.value <= 2099:
                    encontrados.append(f"conteo len(...) == {k.value}")
    return sorted(set(encontrados))


def _con_marca(texto: str, f, clase) -> bool:
    lineas = texto.splitlines()
    desde = min([f.lineno] + [d.lineno for d in f.decorator_list]) - 1  # línea previa (índice 0-based)
    tramos = [(max(desde - 1, 0), f.end_lineno)]
    if clase is not None:
        tramos.append((max(min([clase.lineno] + [d.lineno for d in clase.decorator_list]) - 2, 0), clase.lineno))
    return any(MARCA.search(lineas[i]) for a, b in tramos for i in range(a, min(b, len(lineas))))


def clave(e: dict) -> tuple:
    return (e["fichero"], e["funcion"], tuple(sorted(e["literales"])))


def problemas_lista(ent: list[dict], maximo: int, hoy: str) -> list[str]:
    """Defectos de la lista de excepciones: tope, duplicados, tarea y caducidad de cada entrada."""
    malos = []
    if len(ent) > maximo:
        malos.append(f"{len(ent)} entradas, tope {maximo}: la lista solo puede encoger (baja el tope al quitar)")
    if len({clave(e) for e in ent}) != len(ent):
        malos.append("entradas duplicadas")
    for e in ent:
        nombre = f"{e.get('fichero')}::{e.get('funcion')}"
        if not re.match(TAREA, e.get("tarea", "")):
            malos.append(f"{nombre}: sin la tarea que la corrige")
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", e.get("caduca", "")):
            malos.append(f"{nombre}: sin fecha de caducidad")
        elif e["caduca"] < hoy:
            malos.append(f"{nombre}: caducada el {e['caduca']}")
    return malos


def cargar_pendientes() -> list[dict]:
    return json.loads(PENDIENTES.read_text(encoding="utf-8"))["pendientes"]


def analizar_literales(texto: str) -> list[tuple[str, tuple[str, ...]]]:
    """(función, literales de cierre exactos) de cada función de un módulo de test que lee un fichero vivo, los
    compara con un literal de cierre y no lleva marca de foto."""
    arbol = ast.parse(texto)
    constantes = _constantes_modulo(arbol)
    defs = _definiciones(arbol)
    malos = []

    def visitar(nodos, clase):
        for n in nodos:
            if isinstance(n, ast.ClassDef):
                visitar(n.body, n)
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and _lee_vivo(n, constantes, defs):
                lits = _literales_de_cierre(n, constantes)
                if lits and not _con_marca(texto, n, clase):
                    malos.append((n.name, tuple(lits)))

    visitar(arbol.body, None)
    return malos


def analizar(texto: str) -> list[str]:
    """Defectos (uno por función) de un módulo de test: «función: razón»."""
    return [f"{f}: lee un fichero vivo y compara con {', '.join(l)}" for f, l in analizar_literales(texto)]


def recorrer_literales(carpeta: Path = TESTS) -> dict[str, list[tuple[str, tuple[str, ...]]]]:
    res = {}
    for p in sorted(carpeta.glob("test_*.py")):
        if p.name != PROPIO and p.name not in CONGELADOS_POR_HUELLA:
            malos = analizar_literales(p.read_text(encoding="utf-8"))
            if malos:
                res[p.name] = malos
    return res


def recorrer(carpeta: Path = TESTS) -> dict[str, list[str]]:
    """{fichero: [«función: razón»]} de todos los tests (el guardián no se analiza a sí mismo)."""
    res = {}
    for p in sorted(carpeta.glob("test_*.py")):
        if p.name == PROPIO or p.name in CONGELADOS_POR_HUELLA:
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
        """La clave de una excepción es fichero + función + el conjunto EXACTO de literales: un literal vivo nuevo
        dentro de una función ya listada no queda oculto."""
        pend = {clave(e) for e in cargar_pendientes()}
        nuevos = [f"{f}::{fn} {list(l)}" for f, malos in recorrer_literales().items() for fn, l in malos
                  if (f, fn, tuple(sorted(l))) not in pend]
        self.assertEqual(nuevos, [], "un test lee un fichero vivo (también por un helper del módulo) y fija una cifra "
                                     "de cierre: usa un fixture en pruebas/tests/fixtures/ o la marca «# foto: AAAA-MM-DD "
                                     "motivo» (T-728)")

    def test_lista_de_pendientes_solo_encoge_y_caduca(self):
        ent = cargar_pendientes()
        self.assertEqual(problemas_lista(ent, MAXIMO_PENDIENTES, date.today().isoformat()), [])
        for e in ent:
            self.assertTrue((TESTS / e["fichero"]).exists(), f"{e['fichero']} ya no existe: quita la entrada")

    def test_los_congelados_por_huella_existen_y_siguen_fuera_del_descubrimiento(self):
        """La exención no es una puerta trasera: solo la tiene un fichero que `repartir_tests` excluye del descubrimiento
        (huella N08) y que sigue existiendo; si deja de estar excluido, vuelve a analizarse."""
        from herramientas.repartir_tests import EXCLUIDOS_DESCUBRIMIENTO
        for nombre in CONGELADOS_POR_HUELLA:
            self.assertTrue((TESTS / nombre).exists(), f"{nombre} ya no existe: quita la exención")
            self.assertIn(nombre, EXCLUIDOS_DESCUBRIMIENTO, f"{nombre} ya no está fuera del descubrimiento: quita la exención")

    def test_reproduccion_t726_v1_0_0_es_detectada_a_traves_de_helpers(self):
        """La versión de test_t726 anterior a T-727 lee el contrato vivo con `(ROOT / _contrato_rel(...)).read_text`
        y compara con el package_sha256 de un cierre: el guardián debe fallar sobre ella."""
        malos = analizar((TESTS / "fixtures" / "t726_identidad_v1_0_0_pre_t727.txt").read_text(encoding="utf-8"))
        self.assertEqual([m.split(":")[0] for m in malos],
                         ["test_nac35_dos_contratos_de_la_run_solo_difieren_en_la_identidad"])
        self.assertIn("sha256", malos[0])

    def test_helper_que_devuelve_la_ruta_viva_cuenta_como_lectura(self):
        sintetico = ("def _ruta(t):\n    return f'motor/territorios/{t}/config/{t}_2025.yaml'\n"
                     "def test_x():\n    c = open(_ruta('nac35')).read()\n    assert c == '" + "ef" * 32 + "'\n")
        self.assertEqual(len(analizar(sintetico)), 1)

    # --- Control negativo y positivos: el guardián distingue lo que debe ---
    def test_control_negativo_sha256_vivo_sin_marca_falla(self):
        sintetico = (
            "import yaml\n"
            "class T:\n"
            "    def test_x(self):\n"
            "        c = yaml.safe_load(open('motor/territorios/nac35/config/contrato.yaml'))\n"
            "        self.assertEqual(c['package_sha256'], '" + "ab" * 32 + "')\n"
        )
        self.assertEqual(len(analizar(sintetico)), 1)

    def test_control_negativo_anio_y_conteo_sin_marca_fallan(self):
        sintetico = (
            "def test_a():\n"
            "    d = open('motor/configuracion/catalogo_preparacion.yaml').read()\n"
            "    assert anio(d) == 2023\n"
            "def test_b():\n"
            "    d = open('motor/configuracion/catalogo_preparacion.yaml').read()\n"
            "    assert len(d) == 14\n"
        )
        self.assertEqual(len(analizar(sintetico)), 2)

    def test_marca_de_foto_en_funcion_o_en_clase_lo_permite(self):
        base = "def test_x():\n    {m}\n    open('motor/orchestracion/estado.json')\n    assert h == '" + "cd" * 32 + "'\n"
        self.assertEqual(len(analizar(base.format(m=""))), 1)
        self.assertEqual(analizar(base.format(m="# foto: 2026-12-04 cierre de nac35, valor de ficha")), [])
        en_clase = ("# foto: 2026-12-04 literales de ficha\nclass T:\n    def test_x(self):\n"
                    "        open('motor/datos/composicion/x.csv')\n        assert n == 2023\n")
        self.assertEqual(analizar(en_clase), [])
        self.assertEqual(len(analizar(en_clase.replace("# foto: 2026-12-04", "# sin marca"))), 1)

    def test_invariantes_y_ficheros_no_vivos_no_fallan(self):
        self.assertEqual(analizar("def test_x():\n    open('motor/territorios/nac35/config/c.yaml')\n"
                                  "    assert len(provs) == 52\n    assert len(t) == 19\n"), [])
        self.assertEqual(analizar("def test_x():\n    open('pruebas/tests/fixtures/c.yaml')\n    assert a == 2023\n"), [])
        self.assertEqual(analizar("def test_x():\n    '''2023 en el docstring'''\n    open('docs/ESTUDIOS/a.md')\n"), [])

    def test_control_negativo_literal_nuevo_en_funcion_ya_listada_falla(self):
        """Una función listada con el sha A sigue fallando si gana un literal B: la clave incluye los literales."""
        def fuente(*lits):
            cmp = "".join(f"    assert h == '{l * 32}'\n" for l in lits)
            return "def test_x():\n    open('motor/orchestracion/e.json')\n" + cmp
        antes = analizar_literales(fuente("ab"))[0]
        despues = analizar_literales(fuente("ab", "cd"))[0]
        listada = {("test_s.py", antes[0], tuple(sorted(antes[1])))}
        self.assertIn(("test_s.py", antes[0], tuple(sorted(antes[1]))), listada)
        self.assertNotIn(("test_s.py", despues[0], tuple(sorted(despues[1]))), listada)

    def test_control_negativo_entrada_nueva_en_la_lista_real_supera_el_tope(self):
        """Simula añadir entradas a la lista real hasta pasar el tope vigente, sea cual sea su tamaño actual
        (T-730 la irá vaciando): debe fallar. Sin añadir nada, pasa."""
        ent = cargar_pendientes()
        hoy = date.today().isoformat()
        self.assertEqual(problemas_lista(ent, MAXIMO_PENDIENTES, hoy), [])
        holgura = MAXIMO_PENDIENTES - len(ent)
        nuevas = [{"fichero": "test_x.py", "funcion": f"test_nueva_{i}", "literales": ["año 2025"],
                   "tarea": "T-730", "caduca": "2027-01-15"} for i in range(holgura + 1)]
        self.assertTrue(any("solo puede encoger" in m for m in problemas_lista(ent + nuevas, MAXIMO_PENDIENTES, hoy)))

    def test_control_negativo_entrada_sin_tarea_o_caducada_falla(self):
        e = {"fichero": "test_x.py", "funcion": "test_a", "literales": ["año 2025"], "tarea": "T-730",
             "caduca": "2027-01-15"}
        self.assertEqual(problemas_lista([e], 1, "2026-12-04"), [])
        self.assertEqual(len(problemas_lista([dict(e, tarea="")], 1, "2026-12-04")), 1)
        self.assertEqual(len(problemas_lista([dict(e, caduca="2026-12-03")], 1, "2026-12-04")), 1)

    def test_control_negativo_literal_en_variable_local(self):
        src = ("def test_x():\n    open('motor/orchestracion/e.json')\n    esperado = '" + "ab" * 32 + "'\n"
               "    self.assertEqual(x, esperado)\n")
        self.assertEqual(len(analizar(src)), 1)

    def test_control_negativo_sha256_como_argumento_de_helper(self):
        src = "def test_x():\n    open('motor/orchestracion/e.json')\n    _verifica(x, '" + "cd" * 32 + "')\n"
        self.assertEqual(len(analizar(src)), 1)

    def test_control_negativo_conteo_en_coleccion(self):
        src = "def test_x():\n    open('motor/datos/composicion/a.csv')\n    assert len(x) in (14, 15)\n"
        self.assertEqual(len(analizar(src)), 1)
        src2 = "def test_x():\n    open('motor/datos/composicion/a.csv')\n    n = len(x)\n    assert n == 14\n"
        self.assertEqual(len(analizar(src2)), 1)

    def test_71_no_es_invariante_estructural(self):
        self.assertNotIn(71, CONTEOS_ESTRUCTURALES)
        src = "def test_x():\n    open('motor/configuracion/catalogo_preparacion.yaml')\n    assert len(x) == 71\n"
        self.assertEqual(len(analizar(src)), 1)

    def test_muestras_pequenas_no_son_cifras_de_cierre(self):
        self.assertEqual(analizar("def test_x():\n    open('motor/territorios/a/config/c.yaml')\n    assert len(m) == 2\n"), [])

    def test_lista_blanca_corta(self):
        self.assertLessEqual(len(CONTEOS_ESTRUCTURALES), 4)


if __name__ == "__main__":
    unittest.main()

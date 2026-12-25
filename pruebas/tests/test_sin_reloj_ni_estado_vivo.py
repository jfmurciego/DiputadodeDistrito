"""PROYECTO: Diputado de Distrito
PRUEBA: ningún test de la suite bloqueante lee el reloj ni el estado vivo de los robots sin declararlo (auditoría M-A7-03, H-A7-01).
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: `main` estuvo en rojo el 16 % del tiempo (53,7 h de 336 h) y 18 de los 20 rojos de `suite` eran pruebas que leen datos vivos o el reloj, no
  regresiones del código. La mitad de código de cada módulo se alimenta de fixtures congeladas con sha256 y reloj inyectado; la mitad de estado vivo
  va en un módulo `*_vivo.py` que solo corre con DDD_ESTADO_VIVO=1 (hoy a mano: ningún job de CI lo exporta todavía; el cableado en el job
  `estado_vivo` y la nocturna está propuesto en `PROPUESTA_p90_estado_vivo.diff`, ruta protegida).
QUÉ COMPRUEBA (TRINQUETE: las listas de excepciones solo pueden encoger):
  (a) ningún `pruebas/tests/*.py` llama a `date.today()`, `datetime.now()`, `datetime.utcnow()` ni `datetime.today()` (con el nombre que sea:
      se resuelven los alias de `import datetime as dtm` y `from datetime import datetime as D`); los tests reciben la fecha por parámetro (como
      `test_tableros_vivos`). Excepciones: `EXCEPCIONES_RELOJ`;
  (b) ningún test lee `motor/orchestracion/<fichero>.json` (estado que reescriben los robots) del repositorio, ni como `ROOT / "motor/orchestracion/x.json"`
      ni como `Path("motor/orchestracion/x.json")`, `Path(ROOT, "motor", ...)` u `open("motor/orchestracion/x.json")`, salvo los de
      `lecturas_vivas_declaradas.json` (foto del 2026-12-18) y los módulos de estado vivo, protegidos con DDD_ESTADO_VIVO. Se lee el árbol
      sintáctico: un comentario o una docstring no cuentan, y una ruta de un árbol temporal (`tmp / "motor/orchestracion/x.json"`) tampoco.
      Límite conocido: una ruta construida con variables o con `Path(__file__).parents[...]` no se ve;
  (c) los módulos de estado vivo (los protegidos con la variable DDD_ESTADO_VIVO) se llaman `*_vivo.py`, y los tres creados por
      M-A7-03 siguen protegidos: no corren en las PR ni en `push`, solo con DDD_ESTADO_VIVO=1 (a mano hasta aplicar la propuesta de workflow).
"""
from __future__ import annotations

import ast
import json
import re
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
PROPIO = Path(__file__).name
DECLARADAS = TESTS / "lecturas_vivas_declaradas.json"
VARIABLE_VIVO = "DDD_ESTADO_VIVO"

# fichero -> motivo. Solo puede encoger.
EXCEPCIONES_RELOJ: dict[str, str] = {
    "test_t728_guardian_tests_vivos.py": "el guardián T-728 compara la caducidad de SUS excepciones con la fecha real (es su función)",
}
BASES_DE_FECHA = frozenset({"date", "datetime", "datetime.datetime", "datetime.date", "dt", "dt.datetime", "dt.date", "_dt"})  # nombres sin `import` visible
RELOJ_DE = frozenset({"datetime", "datetime.datetime", "datetime.date"})  # `datetime` solo por `from datetime import datetime`; `datetime.datetime`/`.date` por `import datetime`
PROTEGIDO = re.compile(r"skipUnless\(\s*os\.environ\.get\(\"" + VARIABLE_VIVO + r"\"\)\s*==\s*\"1\"")
VIVOS_DE_M_A7_03 = frozenset({"test_t427_p75_aut_vivo.py", "test_contrato_epoca_autonomica_vivo.py", "test_t527_espejo_registro_vivo.py"})
RAIZ_DEL_REPO = re.compile(r"(?:ROOT|RAIZ|REPO|raiz|root)$")  # `ROOT`, `REPO_ROOT`, `raiz`…: la raíz del repositorio VIVO (no un árbol temporal)
RUTA_VIVA = re.compile(r"(?:^|/)motor/orchestracion/([\w.\-]+\.json)$")
CONSTRUCTORES_DE_RUTA = frozenset({"Path", "PurePath", "PosixPath", "join"})


def _alias_de_datetime(nodos: list) -> dict[str, str]:
    """Nombre local -> `datetime` (módulo), `datetime.datetime` o `datetime.date`, según los `import` del módulo."""
    alias: dict[str, str] = {}
    for n in nodos:
        if isinstance(n, ast.Import):
            alias.update({a.asname or a.name: "datetime" for a in n.names if a.name == "datetime"})
        elif isinstance(n, ast.ImportFrom) and n.module == "datetime":
            alias.update({a.asname or a.name: f"datetime.{a.name}" for a in n.names if a.name in ("datetime", "date")})
    return alias


def _punteado(nodo, alias: dict[str, str]) -> str | None:
    """Nombre punteado de `nodo` con su primer componente resuelto por los `import` (`dtm.datetime` -> `datetime.datetime`)."""
    partes = []
    while isinstance(nodo, ast.Attribute):
        partes.append(nodo.attr)
        nodo = nodo.value
    if not isinstance(nodo, ast.Name):
        return None
    return ".".join([alias.get(nodo.id, nodo.id), *reversed(partes)])


def llamadas_al_reloj(fuente: str) -> list[str]:
    """`date.today()`, `datetime.now()`… de un módulo, con el nombre con que se importen (lista vacía si no hay)."""
    nodos = list(ast.walk(ast.parse(fuente)))
    alias = _alias_de_datetime(nodos)
    salida = []
    for n in nodos:
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("today", "now", "utcnow"):
            base = _punteado(n.func.value, alias)
            if base in RELOJ_DE or ast.unparse(n.func.value) in BASES_DE_FECHA:
                salida.append(ast.unparse(n.func))
    return salida


def _partes_de_ruta(nodo):
    """(base, partes) de una expresión de ruta: `ROOT / "a/b" / "c"`, `Path("a/b", "c")`, `Path(ROOT, "a")`, `os.path.join(ROOT, "a")`. `base` es la
    variable de la que cuelga (None si la ruta es relativa) y `partes` los literales; (None, None) si no es una ruta que se pueda leer."""
    if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str):
        return None, [nodo.value]
    if isinstance(nodo, (ast.Name, ast.Attribute)):  # `ROOT`, `self.raiz`: cuenta el último nombre, como antes (no se distingue un árbol temporal llamado raiz)
        return (nodo.id if isinstance(nodo, ast.Name) else nodo.attr), []
    if isinstance(nodo, ast.BinOp) and isinstance(nodo.op, ast.Div):
        (base, izq), (_, der) = _partes_de_ruta(nodo.left), _partes_de_ruta(nodo.right)
        return (base, izq + der) if izq is not None and der is not None else (None, None)
    if isinstance(nodo, ast.Call) and (nodo.func.attr if isinstance(nodo.func, ast.Attribute) else getattr(nodo.func, "id", None)) in CONSTRUCTORES_DE_RUTA:
        base, partes = None, []
        for k, argumento in enumerate(nodo.args):
            b, p = _partes_de_ruta(argumento)
            if p is None:
                return None, None
            base = b if k == 0 else base
            partes += p
        return base, partes
    return None, None


def lecturas_vivas(fuente: str) -> set[str]:
    """Ficheros `motor/orchestracion/<x>.json` del repositorio vivo que nombra el código del módulo (ni comentarios ni docstrings)."""
    hallados = set()
    for n in ast.walk(ast.parse(fuente)):
        if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "open" and n.args:
            candidato = n.args[0]  # open("motor/orchestracion/x.json")
        elif isinstance(n, ast.BinOp) or isinstance(n, ast.Call):
            candidato = n
        else:
            continue
        base, partes = _partes_de_ruta(candidato)
        if partes is None or (base is not None and not RAIZ_DEL_REPO.search(base)):
            continue
        m = RUTA_VIVA.search("/".join(p.strip("/") for p in partes if p.strip("/")))
        if m:
            hallados.add(m.group(1))
    return hallados


def declaradas() -> dict[str, list[str]]:
    return json.loads(DECLARADAS.read_text(encoding="utf-8"))["lecturas"]


def es_vivo(p: Path) -> bool:
    return bool(PROTEGIDO.search(p.read_text(encoding="utf-8")))


def modulos(vivos: bool | None = None):
    """Módulos de prueba (sin este): todos, solo los de estado vivo (protegidos) o solo los bloqueantes."""
    return sorted(p for p in TESTS.glob("*.py") if p.name != PROPIO and (vivos is None or es_vivo(p) == vivos))


def relojes_sin_declarar(rutas) -> dict[str, list[str]]:
    """{fichero: llamadas al reloj} de los módulos que leen el reloj y no son una excepción declarada."""
    usan = {p.name: llamadas_al_reloj(p.read_text(encoding="utf-8")) for p in rutas}
    return {f: v for f, v in usan.items() if v and f not in EXCEPCIONES_RELOJ}


def lecturas_sin_declarar(rutas, declaradas_: dict[str, list[str]]) -> list[str]:
    """`fichero lee motor/orchestracion/x.json` de las lecturas del estado vivo que no están en la foto declarada."""
    return [f"{p.name} lee motor/orchestracion/{j}" for p in rutas for j in sorted(lecturas_vivas(p.read_text(encoding="utf-8")))
            if j not in declaradas_.get(p.name, [])]


class DetectoresSinteticos(unittest.TestCase):
    def test_el_reloj_se_detecta_con_las_formas_habituales(self):
        self.assertEqual(llamadas_al_reloj("from datetime import date\nx = date.today()"), ["date.today"])
        self.assertEqual(llamadas_al_reloj("import datetime\nx = datetime.datetime.now()"), ["datetime.datetime.now"])
        self.assertEqual(llamadas_al_reloj("from datetime import datetime\nx = datetime.utcnow()"), ["datetime.utcnow"])
        self.assertEqual(llamadas_al_reloj("from datetime import date\nx = date(2026, 12, 18)\ny = date.fromisoformat('2026-12-18')"), [])
        self.assertEqual(llamadas_al_reloj("x = mock.today()"), [])

    def test_la_lectura_viva_se_detecta_con_las_dos_formas_de_ruta(self):
        self.assertEqual(lecturas_vivas('json.loads((ROOT / "motor/orchestracion/archivo_r2.json").read_text())'), {"archivo_r2.json"})
        self.assertEqual(lecturas_vivas('(ROOT / "motor/orchestracion" / "publicaciones_visor.json").read_text()'), {"publicaciones_visor.json"})
        self.assertEqual(lecturas_vivas('(tmp / "motor/orchestracion/archivo_r2.json").write_text("{}")'), set())  # árbol temporal, no el repositorio
        self.assertEqual(lecturas_vivas('(ROOT / "pruebas/tests/fixtures/x/archivo_r2.json").read_text()'), set())


    def test_el_reloj_se_detecta_con_los_alias_de_importacion(self):
        # Revisión R3: `import datetime as dtm` pasaba el trinquete porque `dtm` no estaba en la lista fija de nombres.
        self.assertEqual(llamadas_al_reloj("import datetime as dtm\nx = dtm.datetime.now()"), ["dtm.datetime.now"])
        self.assertEqual(llamadas_al_reloj("import datetime as dtm\nx = dtm.date.today()"), ["dtm.date.today"])
        self.assertEqual(llamadas_al_reloj("from datetime import datetime as ahora\nx = ahora.utcnow()"), ["ahora.utcnow"])
        self.assertEqual(llamadas_al_reloj("from datetime import date as fecha\nx = fecha.today()"), ["fecha.today"])
        self.assertEqual(llamadas_al_reloj("import datetime as dtm\nx = dtm.date(2026, 12, 18)\ny = dtm.timedelta(days=1)\nz = dtm.datetime(2026, 1, 1)"), [])
        self.assertEqual(llamadas_al_reloj("import time as t\nx = t.now()"), [])  # otro módulo con un `now`: no es datetime

    def test_la_lectura_viva_se_detecta_con_path_literal_y_open(self):
        # Revisión R3: `Path("motor/orchestracion/x.json")` pasaba el trinquete porque solo se buscaba `ROOT / "…"`.
        self.assertEqual(lecturas_vivas('Path("motor/orchestracion/x.json").read_text()'), {"x.json"})
        self.assertEqual(lecturas_vivas('Path("motor", "orchestracion", "x.json").read_text()'), {"x.json"})
        self.assertEqual(lecturas_vivas('Path(ROOT, "motor/orchestracion", "x.json").read_text()'), {"x.json"})
        self.assertEqual(lecturas_vivas('(Path(ROOT) / "motor" / "orchestracion" / "x.json").read_text()'), {"x.json"})
        self.assertEqual(lecturas_vivas('os.path.join(ROOT, "motor/orchestracion", "x.json")'), {"x.json"})
        self.assertEqual(lecturas_vivas('open("motor/orchestracion/x.json")'), {"x.json"})
        self.assertEqual(lecturas_vivas('Path(td, "motor/orchestracion/x.json").write_text("{}")'), set())  # árbol temporal, no el repositorio
        self.assertEqual(lecturas_vivas('(Path(td) / "motor/orchestracion/x.json").write_text("{}")'), set())
        self.assertEqual(lecturas_vivas('Path("motor/configuracion/x.json").read_text()'), set())  # otra carpeta
        self.assertEqual(lecturas_vivas('# ROOT / "motor/orchestracion/x.json"\n"""Path("motor/orchestracion/x.json")"""\nx = 1'), set())  # comentario y docstring

    def test_los_trucos_ya_no_pasan_el_trinquete(self):
        # Los dos trucos del revisor R3, en ficheros reales de una carpeta temporal, con las mismas funciones que usan los trinquetes.
        with tempfile.TemporaryDirectory() as td:
            carpeta = Path(td)
            (carpeta / "t_alias_reloj.py").write_text("import datetime as dtm\n\ndef hoy():\n    return dtm.datetime.now()\n", encoding="utf-8")
            (carpeta / "t_path_vivo.py").write_text('from pathlib import Path\nx = Path("motor/orchestracion/x.json").read_text()\n', encoding="utf-8")
            (carpeta / "t_limpio.py").write_text('import datetime as dtm\nfrom pathlib import Path\nd = dtm.date(2026, 12, 18)\nx = Path("pruebas/tests/fixtures/x.json")\n', encoding="utf-8")
            rutas = sorted(carpeta.glob("*.py"))
            self.assertEqual(relojes_sin_declarar(rutas), {"t_alias_reloj.py": ["dtm.datetime.now"]})
            self.assertEqual(lecturas_sin_declarar(rutas, {}), ["t_path_vivo.py lee motor/orchestracion/x.json"])
            self.assertEqual(lecturas_sin_declarar(rutas, {"t_path_vivo.py": ["x.json"]}), [])  # declarada en la foto: pasa


class TrinqueteDelReloj(unittest.TestCase):
    def test_ningun_test_llama_al_reloj_salvo_las_excepciones(self):
        nuevos = relojes_sin_declarar(modulos())
        self.assertEqual(nuevos, {}, "un test no lee el reloj: recibe la fecha por parámetro (referencia inyectada) como test_tableros_vivos")

    def test_las_excepciones_del_reloj_solo_encogen(self):
        for nombre in EXCEPCIONES_RELOJ:
            p = TESTS / nombre
            self.assertTrue(p.is_file(), f"{nombre} ya no existe: quítalo de EXCEPCIONES_RELOJ")
            self.assertTrue(llamadas_al_reloj(p.read_text(encoding="utf-8")), f"{nombre} ya no lee el reloj: quítalo de EXCEPCIONES_RELOJ")


class TrinqueteDelEstadoVivo(unittest.TestCase):
    def test_ningun_test_nuevo_lee_el_estado_de_los_robots(self):
        nuevos = lecturas_sin_declarar(modulos(False), declaradas())
        self.assertEqual(nuevos, [], "un test nuevo no lee el estado vivo: usa una fixture congelada con sha256 (pruebas/tests/fixtures/) o ponlo en un "
                                     f"módulo *_vivo.py protegido con {VARIABLE_VIVO}=1")

    def test_la_lista_declarada_solo_encoge(self):
        for nombre, jsons in declaradas().items():
            p = TESTS / nombre
            self.assertTrue(p.is_file(), f"{nombre} ya no existe: quita su entrada de lecturas_vivas_declaradas.json")
            self.assertFalse(es_vivo(p), f"{nombre} es un módulo de estado vivo (protegido): no necesita declararse")
            actuales = lecturas_vivas(p.read_text(encoding="utf-8"))
            self.assertEqual(sorted(set(jsons) - actuales), [], f"{nombre} ya no lee esos ficheros: quítalos de lecturas_vivas_declaradas.json")

    def test_los_modulos_de_estado_vivo_estan_protegidos_y_se_llaman_vivo(self):
        protegidos = {p.name for p in modulos(True)}
        self.assertEqual(sorted(VIVOS_DE_M_A7_03 - protegidos), [], "perdieron la protección con DDD_ESTADO_VIVO=1 (o ya no existen)")
        self.assertEqual(sorted(n for n in protegidos if not n.endswith("_vivo.py") ), [],
                         "un módulo protegido con DDD_ESTADO_VIVO se llama test_<tema>_vivo.py")

    def test_las_fixtures_congeladas_declaran_su_sha256(self):
        """Cada carpeta bajo fixtures/ creada por M-A7-03 lleva un MANIFEST.json con sha256 y los ficheros coinciden."""
        import hashlib
        for nombre in ("contrato_epoca_autonomica", "espejo_registro_congelado"):
            carpeta = TESTS / "fixtures" / nombre
            man = json.loads((carpeta / "MANIFEST.json").read_text(encoding="utf-8"))["ficheros"]
            self.assertTrue(man, nombre)
            for f, d in man.items():
                esperado = d["sha256"] if isinstance(d, dict) else d
                self.assertEqual(hashlib.sha256((carpeta / f).read_bytes()).hexdigest(), esperado, f"{nombre}/{f}")


if __name__ == "__main__":
    unittest.main()

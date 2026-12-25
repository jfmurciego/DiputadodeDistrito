#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mapa «vivo / solo-test / muerto» del código del motor (M-A3-14).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.1
NOMBRE DE VERSIÓN: Mapa de alcanzabilidad del motor y tabla de capas con versiones reales
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS: 1.0.1 (M-A8-11, auditoría 18-12): la capa `ddd_comun` (`motor/ddd_comun/`, biblioteca común) entra en el mapa y en la resolución de `import x`; la base del
  guardián de copias de sha256 (`motor/configuracion/copias_sha256_base.json`, que lista herramientas por su ruta) no cuenta como cita, como las demás bases; sin otro cambio.
  1.0.0: fichero nuevo.
MOTIVO: la auditoría A3 (H-A3-08, H-A3-14) encontró código sin importadores y capas de parche cuyas versiones de informe no coinciden
  con las de sus cabeceras. Sin un mapa repetible no se puede retirar código muerto con garantías ni
  mantener al día la tabla de capas de `motor/README.md`.
ANTERIOR: archivo/legacy/herramientas/mapa_vivo_muerto_v1.0.0_20261218.py
ANTERIOR (1.0.0): ninguna (fichero nuevo)
QUÉ HACE: solo biblioteca estándar. Desde los puntos de entrada reales calcula, por importación estática (`ast`: importaciones
  normales, perezosas dentro de funciones, relativas, `importlib.import_module`/`__import__` con cadena literal, cadenas literales que
  son un nombre de módulo o una ruta `*.py`), qué ficheros de `motor/ddd_comun`, `motor/ddd_core`, `motor/ddd_motor2`, `motor/ddd_ensemble`,
  `motor/paquetes/deslinde/src/deslinde` y `motor/herramientas` son
    · vivo: alcanzable desde producción (los ocho `motor/modulos/0N_*.py`, los ficheros que nombran `.github/` y `operacion/`, y
      cualquier otro guion fuera de las capas y de las pruebas);
    · solo-test: alcanzable solo desde `pruebas/`;
    · muerto: no alcanzable desde ninguna parte.
  Un `import x` sin paquete solo se resuelve a una capa plana (`herramientas`, `ddd_core`, `ddd_motor2`, `ddd_ensemble`) en los ficheros
  que ponen esa carpeta en `sys.path` (`sys.path.insert/append/extend` o una asignación a `sys.path`, con la ruta escrita en cadenas
  literales, `Path / "motor" / "herramientas"`, `os.path.join` o una variable del mismo fichero): es como las pruebas importan las
  herramientas y, sin ello, medio centenar de ficheros saldrían «muerto» siendo solo-test. Fuera de esos ficheros no se inventa la arista.
  Un fichero no vivo cuyo nombre aparece como palabra en otro fichero de código o configuración (`motor/`, `operacion/`, `.github/`), en
  las instrucciones (`.claude/`) o en las guías (`documentacion/`, sin el registro ni los tableros) sale como «no decidible»: lo podría
  cargar un nombre construido en ejecución o lo ejecuta quien sigue la guía. Las llamadas dinámicas sin cadena literal
  (`importlib.import_module(x)`, `spec_from_file_location(n, ruta_calculada)`, f-strings con prefijo) se listan aparte con fichero y línea.
  Candidato a retirada = no vivo, fuera de todas las huellas de checkpoint (capa M04, cierre de imports de M05, globs dinámicos,
  motor2/Deslinde, evidencia pre-M04, clave de preparación), sin cita por nombre y con importadores solo entre sus pruebas propias.
NO HACE: no mueve ni borra nada, no decide qué retirar (la retirada es una PR con copia en `archivo/legacy/`), no mira `archivo/`,
  `datos/` ni `motor/inputs/`, no usa git, red ni reloj. No sustituye a `herramientas/huella_checkpoint_m05.py`: la reproduce con una
  resolución más amplia (su cierre es siempre un subconjunto del de aquí; lo comprueba `pruebas/tests/test_mapa_vivo_muerto.py`).
  Las variantes de `Criterio` (`deslinde/reglas/criterios.py`) no se retiran sin aprobación del propietario aunque salgan solo-test.
Uso: python motor/herramientas/mapa_vivo_muerto.py [--json] [--readme | --comprobar-readme | --escribir-readme] [--raiz DIR]
"""
from __future__ import annotations

import argparse
import ast
import fnmatch
import json
import os
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]

# Capas analizadas: nombre -> carpeta relativa a la raíz del repositorio (el paquete Deslinde vive en motor/paquetes).
CAPAS = {
    "ddd_comun": "motor/ddd_comun",
    "ddd_core": "motor/ddd_core",
    "ddd_motor2": "motor/ddd_motor2",
    "ddd_ensemble": "motor/ddd_ensemble",
    "deslinde": "motor/paquetes/deslinde/src/deslinde",
    "herramientas": "motor/herramientas",
}
RAICES_IMPORT = ("motor", "motor/paquetes/deslinde/src", "pruebas", "pruebas/tests")  # lo que ponen en sys.path el motor y las pruebas
EXCLUIR = {".git", "__pycache__", "node_modules", "archivo", "datos", "ejecuciones", "inputs", ".venv", "venv"}
# Cita por nombre: código y configuración vivos (`motor/`, `operacion/`, `.github/`), instrucciones (`.claude/`: reglas y skills mandan ejecutar herramientas)
# y guías (`documentacion/`: quien sigue la guía ejecuta la herramienta). Ni las pruebas ni `archivo/`, ni la historia (registro) y los tableros.
CITADORES = ("motor/", "operacion/", ".github/", ".claude/", "documentacion/")
SUFIJOS_CITA = (".py", ".json", ".yaml", ".yml", ".sh", ".toml", ".cfg", ".txt", ".md")
# Instantáneas, bases, historia y tableros que listan ficheros por su ruta o por su nombre (no son un uso): no cuentan como cita. Este mismo fichero tampoco.
NO_CITAN = ("motor/herramientas/mudanza_base.json", "motor/herramientas/mudanza_mapa.json", "motor/herramientas/mudanza_ficheros_reescritos.txt",
            "motor/configuracion/lint_minimo_base.json", "motor/configuracion/copias_sha256_base.json", "motor/orchestracion/metricas_proceso.json", "motor/herramientas/mapa_vivo_muerto.py",
            "motor/configuracion/catalogo_preparacion.yaml",  # este último es estado vivo que regeneran las campañas: abrirlo entra en T-696
            "motor/README.md",  # su tabla de capas la escribe esta herramienta con todos los ficheros de M04, M05, GerryChain y Deslinde
            "documentacion/REGISTRO_DE_CAMBIOS.md", "documentacion/PLAN.md", "documentacion/ESTADO.md")
NO_CITAN_PREFIJOS = ("documentacion/registro/",)  # una entrada de registro nombra lo que tocó, no lo que sigue en uso
CAPAS_PLANAS = ("herramientas", "ddd_comun", "ddd_core", "ddd_motor2", "ddd_ensemble")  # un `import x` sin paquete puede resolverse a estas carpetas
TOPE_BYTES = 2_000_000
ENTRADAS_M0 = tuple(f"motor/modulos/0{n}_" for n in range(1, 9))

# Huellas de checkpoint que fijan ficheros de código (`.claude/rules/huellas.md`). Rutas relativas a motor/ (nombres lógicos).
HUELLA_M04_FIJOS = ("modulos/04_generar_semillas.py", "paquetes/deslinde/src/deslinde/__init__.py", "paquetes/deslinde/src/deslinde/formacion.py",
                    "paquetes/deslinde/src/deslinde/entradas.py", "paquetes/deslinde/src/deslinde/componentes.py",
                    "paquetes/deslinde/src/deslinde/exenciones.py", "ddd_core/population_cap_exemptions.py", "ddd_core/escalera_d268.py")
HUELLA_M04_GLOBS = ("ddd_core/m04_*.py", "paquetes/deslinde/src/deslinde/reglas/*.py")
HUELLA_M05_DINAMICOS = ("ddd_core/m05_gerrychain_*.py",)  # reanudacion.DINAMICOS
HUELLA_MOTOR2_GLOBS = ("ddd_motor2/*.py", "paquetes/deslinde/src/deslinde/*.py", "paquetes/deslinde/src/deslinde/reglas/*.py")
HUELLA_PRE_M04 = ("modulos/01_preparar_base_territorial.py", "modulos/02_construir_adyacencias.py", "modulos/03_construir_grafo.py",
                  "modulos/04_generar_semillas.py", "paquetes/deslinde/src/deslinde/entradas.py", "herramientas/preparar_unidades_internas.py",
                  "herramientas/construir_unidades_internas_m04.py", "herramientas/preparar_particiones_fisicas_m04.py")
HUELLA_FIJAS = ("herramientas/huella_checkpoint_motor.py", "herramientas/huella_checkpoint_m05.py", "herramientas/verificar_evidencia_n08_readonly.py")

_RX_VERSION = re.compile(r"(?im)^\s*#?\s*(?:\*\*)?VERSI[ÓO]N(?: DEL ADAPTADOR| PROPUESTA)?(?:\*\*)?\s*[:=]\s*v?(\d+(?:\.\d+)+)")
_RX_VERSION_VAR = re.compile(r"(?m)^__version__\s*=\s*[\"'](\d+(?:\.\d+)+)[\"']")
_RX_VERSION_DOC = re.compile(r"(?i)\bVersi[óo]n\s+v?(\d+(?:\.\d+)+)")
_RX_PY = re.compile(r"([\w./\\-]*[\w-]+\.py)\b")
_RX_PUNTOS = re.compile(r"^[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+$")
_RX_PUNTOS_TEXTO = re.compile(r"\b(?:herramientas|ddd_comun|ddd_core|ddd_motor2|ddd_ensemble|deslinde|modulos|orchestracion|tests)(?:\.[A-Za-z_]\w*)+")
_RX_MODULO_M = re.compile(r"(?:^|\s)-m\s+([A-Za-z_][\w.]*)")
_CON_DOCSTRING = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
_DINAMICAS = ("import_module", "__import__", "find_spec", "spec_from_file_location", "run_path", "run_module", "load_module")


# --------------------------------------------------------------------------- lectura del árbol
def _listar(raiz: Path) -> list[str]:
    """Rutas relativas (posix, ordenadas) de los ficheros del árbol de trabajo, sin carpetas excluidas."""
    salida = []
    for dirpath, dirnames, nombres in os.walk(raiz):
        dirnames[:] = sorted(d for d in dirnames if d not in EXCLUIR)
        for n in nombres:
            salida.append((Path(dirpath) / n).relative_to(raiz).as_posix())
    return sorted(salida)


def version_de_cabecera(texto: str) -> str | None:
    """Versión que declara la cabecera (primeras 120 líneas): `VERSIÓN:`, `VERSIÓN DEL ADAPTADOR:`, `__version__` o «Versión x.y.z»."""
    cabecera = "\n".join(texto.splitlines()[:120])
    for rx in (_RX_VERSION, _RX_VERSION_VAR):
        m = rx.search(cabecera)
        if m:
            return m.group(1)
    m = _RX_VERSION_DOC.search("\n".join(texto.splitlines()[:30]))
    return m.group(1) if m else None


def _es_prueba(rel: str) -> bool:
    return rel.startswith("pruebas/")


def _capa_de(rel: str) -> str | None:
    for nombre, carpeta in CAPAS.items():
        if rel.startswith(carpeta + "/"):
            return nombre
    return None


def _raiz_y_paquete(rel: str) -> tuple[str | None, tuple[str, ...]]:
    """(raíz de imports, partes del paquete) de un fichero; la raíz más larga que lo contiene."""
    for r in sorted(RAICES_IMPORT, key=len, reverse=True):
        if rel.startswith(r + "/"):
            return r, tuple(rel[len(r) + 1:].split("/")[:-1])
    return None, tuple(rel.split("/")[:-1])


class _Indice:
    """Ficheros Python del árbol y resolución de nombres de módulo y rutas a ficheros."""

    def __init__(self, ficheros_py: list[str]):
        self.rutas = set(ficheros_py)
        self.por_base: dict[str, list[str]] = {}
        for r in ficheros_py:
            self.por_base.setdefault(r.rsplit("/", 1)[-1], []).append(r)

    def modulo(self, dotted: str, carpeta_importador: str, extra: tuple[str, ...] = ()) -> set[str]:
        """Ficheros de `a.b.c` (módulo o paquete) y de sus paquetes padre, según las raíces de import, las que el importador pone en
        `sys.path` (`extra`) y la carpeta del importador."""
        partes = dotted.split(".")
        res: set[str] = set()
        for raiz in (*RAICES_IMPORT, carpeta_importador, *extra):
            base = f"{raiz}/{'/'.join(partes)}"
            if base + ".py" in self.rutas:
                res.add(base + ".py")
            elif base + "/__init__.py" in self.rutas:
                res.add(base + "/__init__.py")
            else:
                continue
            for n in range(1, len(partes)):
                padre = f"{raiz}/{'/'.join(partes[:n])}/__init__.py"
                if padre in self.rutas:
                    res.add(padre)
        return res

    def ruta(self, token: str) -> set[str]:
        """Ficheros que nombra un token `*.py`: por sufijo de ruta si trae carpetas, por nombre de fichero si no."""
        token = token.replace("\\", "/").lstrip("./")
        base = token.rsplit("/", 1)[-1]
        if base == "__init__.py":
            return set()
        candidatos = self.por_base.get(base, [])
        if "/" in token:
            candidatos = [c for c in candidatos if c == token or c.endswith("/" + token)]
        return set(candidatos)


def _tiene_py(nodo: ast.AST) -> bool:
    return any(isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.endswith(".py") for n in ast.walk(nodo))


def _es_sys_path(n: ast.AST) -> bool:
    """`sys.path` o `sys.path[...]`."""
    if isinstance(n, ast.Subscript):
        n = n.value
    return isinstance(n, ast.Attribute) and n.attr == "path" and isinstance(n.value, ast.Name) and n.value.id == "sys"


def _cadenas(nodo: ast.AST, asign: dict[str, list[ast.AST]], vistos: frozenset = frozenset()) -> list[str]:
    """Cadenas literales de una expresión y de las variables del fichero que la forman (`HERR = ROOT / "motor" / "herramientas"`)."""
    salida: list[str] = []
    for n in ast.walk(nodo):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            salida.append(n.value)
        elif isinstance(n, ast.Name) and n.id in asign and n.id not in vistos:
            for v in asign[n.id]:
                salida += _cadenas(v, asign, vistos | {n.id})
    return salida


def _raices_sys_path(arbol: ast.AST) -> tuple[str, ...]:
    """Carpetas de capas planas que el fichero pone en `sys.path` (`insert`/`append`/`extend` o asignación), por el nombre de la carpeta en
    las cadenas de la ruta. Con ellas un `import x` sin paquete llega a `motor/herramientas/x.py`, que es como las pruebas importan las herramientas."""
    asign: dict[str, list[ast.AST]] = {}  # nombre -> expresiones que se le asignan o recorre (`for p in (ROOT, ROOT / "motor/herramientas")`)
    for n in ast.walk(arbol):
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name):
                    asign.setdefault(t.id, []).append(n.value)
        elif isinstance(n, (ast.For, ast.comprehension)) and isinstance(n.target, ast.Name):
            asign.setdefault(n.target.id, []).append(n.iter)
    trozos: set[str] = set()
    for n in ast.walk(arbol):
        valor = None
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("insert", "append", "extend") and _es_sys_path(n.func.value):
            valor = ast.Tuple(elts=list(n.args), ctx=ast.Load())
        elif isinstance(n, (ast.Assign, ast.AugAssign)) and any(_es_sys_path(x) for x in (n.targets if isinstance(n, ast.Assign) else [n.target])):
            valor = n.value
        if valor is not None:
            for c in _cadenas(valor, asign):
                trozos.update(re.split(r"[\\/]", c))
    return tuple(CAPAS[c] for c in CAPAS_PLANAS if c in trozos)


def _aristas_py(rel: str, texto: str, idx: _Indice) -> tuple[set[str], list[dict]]:
    """(ficheros a los que apunta `rel`, llamadas dinámicas sin literal) de un fichero Python. SyntaxError → ValueError."""
    try:
        arbol = ast.parse(texto)
    except SyntaxError as exc:
        raise ValueError(f"{rel}: {exc.msg} (línea {exc.lineno})") from exc
    carpeta = rel.rsplit("/", 1)[0]
    raiz, paquete = _raiz_y_paquete(rel)
    extra = _raices_sys_path(arbol) if "sys.path" in texto else ()
    destinos: set[str] = set()
    dinamicas: list[dict] = []
    docs: set[int] = set()  # docstrings: ast.walk visita al padre antes que al hijo, así que ya constan al llegar a su Constant
    for n in ast.walk(arbol):
        c = n.__class__
        if c is ast.Constant:
            v = n.value
            if isinstance(v, str) and len(v) <= 400 and id(n) not in docs:
                v = v.strip()
                if _RX_PUNTOS.match(v):
                    destinos |= idx.modulo(v, carpeta, extra)
                for m in _RX_PY.finditer(v):
                    destinos |= idx.ruta(m.group(1))
        elif c is ast.Call:
            f = n.func
            nombre = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", None)
            if nombre in _DINAMICAS and n.args:
                arg = n.args[1] if nombre == "spec_from_file_location" and len(n.args) > 1 else n.args[0]
                literal = isinstance(arg, ast.Constant) and isinstance(arg.value, str)
                if not literal and not (nombre == "spec_from_file_location" and _tiene_py(arg)):
                    dinamicas.append({"fichero": rel, "linea": n.lineno, "llamada": nombre, "argumento": ast.unparse(arg)[:90]})
        elif c is ast.ImportFrom:
            if n.level:
                if raiz is None or n.level - 1 > len(paquete):
                    continue
                base = list(paquete[:len(paquete) - (n.level - 1)])
                nombre = ".".join([*base, *(n.module.split(".") if n.module else [])])
                destinos |= idx.modulo(nombre, raiz) if nombre else set()
                for a in n.names:
                    destinos |= idx.modulo(".".join(filter(None, [nombre, a.name])), raiz)
            elif n.module:
                destinos |= idx.modulo(n.module, carpeta, extra)
                for a in n.names:
                    if a.name != "*":
                        destinos |= idx.modulo(f"{n.module}.{a.name}", carpeta, extra)
        elif c is ast.Import:
            for a in n.names:
                destinos |= idx.modulo(a.name, carpeta, extra)
        elif c in _CON_DOCSTRING and n.body:
            p = n.body[0]
            if p.__class__ is ast.Expr and p.value.__class__ is ast.Constant and isinstance(p.value.value, str):
                docs.add(id(p.value))
    destinos.discard(rel)
    return destinos, dinamicas


def _aristas_texto(rel: str, texto: str, idx: _Indice) -> set[str]:
    """Ficheros Python que nombra un fichero de texto (workflow, guion de shell, receta de imagen, configuración)."""
    destinos: set[str] = set()
    for m in _RX_PY.finditer(texto):
        destinos |= idx.ruta(m.group(1))
    for m in _RX_MODULO_M.finditer(texto):
        destinos |= idx.modulo(m.group(1), "")
    for m in _RX_PUNTOS_TEXTO.finditer(texto):
        destinos |= idx.modulo(m.group(0), "")
    return destinos


def _cierre(raices: set[str], aristas: dict[str, set[str]], permitido=lambda r: True) -> set[str]:
    visto, pend = set(), [r for r in raices if permitido(r)]
    while pend:
        r = pend.pop()
        if r in visto:
            continue
        visto.add(r)
        pend += [d for d in aristas.get(r, ()) if d not in visto and permitido(d)]
    return visto


def _casan(rel: str, patrones) -> bool:
    return any(fnmatch.fnmatchcase(rel, "motor/" + p) for p in patrones)


# --------------------------------------------------------------------------- mapa
def construir(raiz: Path = RAIZ) -> dict:
    """Mapa del árbol bajo `raiz`: ficheros de las capas con su clase, importadores, citas y huellas; llamadas dinámicas; errores."""
    raiz = Path(raiz)
    todos = _listar(raiz)
    py = [r for r in todos if r.endswith(".py")]
    idx = _Indice(py)
    aristas: dict[str, set[str]] = {}
    dinamicas: list[dict] = []
    errores: list[str] = []
    texto_py: dict[str, str] = {}
    # Una prueba solo puede apuntar a una capa o a un módulo auxiliar de pruebas nombrando su paquete, su fichero o su módulo: las demás
    # (la mayoría) no se analizan con `ast`, que es lo que más cuesta.
    util = re.compile(r"\b(?:" + "|".join(sorted(CAPAS) + ["modulos", "orchestracion", "territorios"]) + r")\b|\b(?:"
                      + "|".join(re.escape(b[:-3]) for b in sorted(idx.por_base) if b != "__init__.py" and not b.startswith("test_")) + r")\b")
    for rel in py:
        texto = (raiz / rel).read_text(encoding="utf-8", errors="replace")
        texto_py[rel] = texto
        if _es_prueba(rel) and rel.rsplit("/", 1)[-1].startswith("test_") and not util.search(texto):
            aristas[rel] = set()
            continue
        try:
            aristas[rel], din = _aristas_py(rel, texto, idx)
            dinamicas += din
        except ValueError as exc:
            aristas[rel] = set()
            errores.append(str(exc))
    # Raíces de producción: los ocho módulos, lo que nombran los workflows y operacion/, y todo guion fuera de las capas y de las pruebas.
    raices_prod = {r for r in py if r.startswith(ENTRADAS_M0)}
    for rel in todos:
        if rel.startswith((".github/", "operacion/")) and not rel.endswith(".py") and not _es_prueba(rel):
            try:
                tam = (raiz / rel).stat().st_size
                if tam <= TOPE_BYTES:
                    raices_prod |= {d for d in _aristas_texto(rel, (raiz / rel).read_text(encoding="utf-8", errors="ignore"), idx)
                                    if not _es_prueba(d)}
            except OSError:
                continue
    raices_prod |= {r for r in py if _capa_de(r) is None and not _es_prueba(r) and not r.startswith("motor/modulos/")}
    raices_test = {r for r in py if _es_prueba(r)}
    vivos = _cierre(raices_prod, aristas, lambda r: not _es_prueba(r))
    con_test = _cierre(raices_test, aristas)
    # Citas por nombre en código y configuración vivos (no pruebas, no archivo/, no documentos).
    palabras: dict[str, set[str]] = {}
    for rel in todos:
        if rel.startswith(CITADORES) and rel.endswith(SUFIJOS_CITA) and rel not in NO_CITAN and not rel.startswith(NO_CITAN_PREFIJOS):
            try:
                if (raiz / rel).stat().st_size <= TOPE_BYTES:
                    texto = texto_py.get(rel) or (raiz / rel).read_text(encoding="utf-8", errors="ignore")
                    palabras[rel] = set(re.findall(r"\w+", texto))
            except OSError:
                continue
    importadores: dict[str, set[str]] = {}
    for origen, destinos in aristas.items():
        for d in destinos:
            importadores.setdefault(d, set()).add(origen)
    huellas = _huellas(py, aristas)
    ficheros = {}
    for rel in py:
        capa = _capa_de(rel)
        if capa is None:
            continue
        clase = "vivo" if rel in vivos else "solo-test" if rel in con_test else "muerto"
        stem = rel.rsplit("/", 1)[-1][:-3]
        citas = sorted(q for q, w in palabras.items() if q != rel and stem in w) if clase != "vivo" and stem != "__init__" else []
        ficheros[rel] = {
            "capa": capa,
            "version": version_de_cabecera(texto_py[rel]),
            "clase": clase,
            "importadores": sorted(importadores.get(rel, ())),
            "citas": citas,
            "no_decidible": clase != "vivo" and bool(citas),
            "huellas": sorted(h for h, conjunto in huellas.items() if rel in conjunto),
        }
    for rel, f in ficheros.items():
        f["candidato_retirada"] = _candidato_retirada(rel, f, aristas)
    dinamicas.sort(key=lambda d: (d["fichero"], d["linea"]))
    for d in dinamicas:
        d["en_vivo"] = d["fichero"] in vivos
    return {"ficheros": ficheros, "dinamicas": dinamicas, "errores": sorted(errores), "huellas": {k: sorted(v) for k, v in huellas.items()}}


def _huellas(py: list[str], aristas: dict[str, set[str]]) -> dict[str, set[str]]:
    """Ficheros que entran en cada huella de checkpoint (los de la capa que cada una fija), con el cierre más ancho que este mapa resuelve."""
    sobre_core = lambda r: r.startswith("motor/ddd_core/")  # noqa: E731  (la huella M05 solo sigue ddd_core)
    m05 = _cierre({"motor/modulos/05_optimizar_distritos.py"}, aristas, lambda r: sobre_core(r) or r == "motor/modulos/05_optimizar_distritos.py")
    prep = _cierre({r for r in py if r.startswith(("motor/modulos/01_", "motor/modulos/02_", "motor/modulos/03_"))}, aristas,
                   lambda r: _capa_de(r) is not None or r.startswith("motor/modulos/"))
    return {
        "m04": {r for r in py if r in {"motor/" + f for f in HUELLA_M04_FIJOS} or _casan(r, HUELLA_M04_GLOBS)},
        "m05": m05 | {r for r in py if _casan(r, HUELLA_M05_DINAMICOS)},
        "motor2": {r for r in py if _casan(r, HUELLA_MOTOR2_GLOBS)},
        "pre_m04": {r for r in py if r in {"motor/" + f for f in HUELLA_PRE_M04}},
        "clave_preparacion": prep,
        "herramientas_de_huella": {r for r in py if r in {"motor/" + f for f in HUELLA_FIJAS}},
    }


def _es_prueba_propia(prueba: str, rel: str, aristas: dict[str, set[str]]) -> bool:
    """Una prueba es «suya» si de las capas solo importa ese fichero (y sus paquetes padre)."""
    return all(d == rel or _capa_de(d) is None or d.endswith("/__init__.py") for d in aristas.get(prueba, ()))


def _candidato_retirada(rel: str, f: dict, aristas: dict[str, set[str]]) -> bool:
    """Condición técnica necesaria (no suficiente) para retirar: la decisión es de la PR que retira y de quien la aprueba."""
    if f["clase"] == "vivo" or f["huellas"] or f["no_decidible"] or rel.endswith("/__init__.py"):
        return False
    return all(_es_prueba(i) and _es_prueba_propia(i, rel, aristas) for i in f["importadores"])


# --------------------------------------------------------------------------- salidas
def tabla_por_capa(mapa: dict) -> list[dict]:
    """Una fila por capa: ficheros, vivos, solo-test, muertos, no decidibles y versiones de cabecera (mín.–máx. y sin cabecera)."""
    filas = []
    for capa in CAPAS:
        fs = {r: f for r, f in mapa["ficheros"].items() if f["capa"] == capa}
        versiones = sorted({f["version"] for f in fs.values() if f["version"]}, key=lambda v: tuple(int(x) for x in v.split(".")))
        filas.append({"capa": capa, "ficheros": len(fs),
                      "vivos": sum(f["clase"] == "vivo" for f in fs.values()),
                      "solo_test": sum(f["clase"] == "solo-test" for f in fs.values()),
                      "muertos": sum(f["clase"] == "muerto" for f in fs.values()),
                      "no_decidibles": sum(f["no_decidible"] for f in fs.values()),
                      "version_min": versiones[0] if versiones else None, "version_max": versiones[-1] if versiones else None,
                      "sin_cabecera": sum(f["version"] is None for f in fs.values())})
    return filas


def candidatos(mapa: dict) -> list[dict]:
    """Ficheros no vivos con su último importador (los que lo importan; vacío = nadie) y por qué se pueden o no retirar."""
    salida = []
    for rel, f in sorted(mapa["ficheros"].items()):
        if f["clase"] != "vivo" and not rel.endswith("/__init__.py"):
            salida.append({"fichero": rel, **{k: f[k] for k in ("clase", "version", "importadores", "citas", "no_decidible", "huellas", "candidato_retirada")}})
    return salida


def _fila_md(*celdas: str) -> str:
    return "| " + " | ".join(celdas) + " |"


# Capas del README de motor/: nombre -> (ficheros fijos, patrones). Las versiones salen de las cabeceras, nunca de esta tabla.
README_CAPAS = (
    ("M04", ("motor/modulos/04_generar_semillas.py",), ("motor/ddd_core/m04_*.py",)),
    ("M05", ("motor/modulos/05_optimizar_distritos.py",), ("motor/ddd_core/m05_*.py",)),
    ("GerryChain", (), ("motor/ddd_core/m05_gerrychain_*.py", "motor/ddd_ensemble/*.py")),
    ("Deslinde", ("motor/paquetes/deslinde/pyproject.toml",), ("motor/paquetes/deslinde/src/deslinde/*.py",
                                                               "motor/paquetes/deslinde/src/deslinde/reglas/*.py")),
)
README_INICIO = "<!-- mapa-capas:inicio (lo regenera motor/herramientas/mapa_vivo_muerto.py --escribir-readme; no editar a mano) -->"
README_FIN = "<!-- mapa-capas:fin -->"


def _version_pyproject(texto: str) -> str | None:
    m = re.search(r'(?m)^version\s*=\s*"(\d+(?:\.\d+)+)"', texto)
    return m.group(1) if m else None


def tabla_readme(raiz: Path = RAIZ) -> str:
    """Bloque Markdown (con marcas) de las capas M04, M05, GerryChain y Deslinde con la versión que declara la cabecera de cada fichero."""
    raiz = Path(raiz)
    filas = [_fila_md("Capa", "Fichero", "Versión (cabecera)"), _fila_md("---", "---", "---")]
    for capa, fijos, patrones in README_CAPAS:
        rels = list(fijos)
        for patron in patrones:
            for f in sorted(raiz.glob(patron)):
                rel = f.relative_to(raiz).as_posix()
                if rel not in rels and not (capa == "M05" and fnmatch.fnmatchcase(rel, "motor/ddd_core/m05_gerrychain_*.py")):
                    rels.append(rel)
        for rel in rels:
            texto = (raiz / rel).read_text(encoding="utf-8", errors="replace") if (raiz / rel).is_file() else ""
            version = _version_pyproject(texto) if rel.endswith(".toml") else version_de_cabecera(texto)
            filas.append(_fila_md(capa, f"`{rel}`", version or "sin cabecera de versión"))
    return "\n".join([README_INICIO, "", *filas, "", README_FIN])


def comprobar_readme(raiz: Path = RAIZ) -> list[str]:
    """Diferencias entre el bloque de capas de `motor/README.md` y el que regenera esta herramienta (vacío = al día)."""
    fichero = Path(raiz) / "motor/README.md"
    texto = fichero.read_text(encoding="utf-8")
    if README_INICIO not in texto or README_FIN not in texto:
        return ["motor/README.md no tiene el bloque de capas (marcas mapa-capas)"]
    actual = texto[texto.index(README_INICIO):texto.index(README_FIN) + len(README_FIN)]
    nuevo = tabla_readme(raiz)
    if actual == nuevo:
        return []
    a, n = actual.splitlines(), nuevo.splitlines()
    return [f"- {x}" for x in a if x not in n] + [f"+ {x}" for x in n if x not in a]


def escribir_readme(raiz: Path = RAIZ) -> bool:
    """Regenera el bloque de capas de `motor/README.md` (lo añade al final si no existe). True si cambió algo."""
    fichero = Path(raiz) / "motor/README.md"
    texto = fichero.read_text(encoding="utf-8")
    nuevo = tabla_readme(raiz)
    if README_INICIO in texto and README_FIN in texto:
        resultado = texto[:texto.index(README_INICIO)] + nuevo + texto[texto.index(README_FIN) + len(README_FIN):]
    else:
        resultado = texto.rstrip("\n") + "\n\n" + nuevo + "\n"
    if resultado == texto:
        return False
    fichero.write_text(resultado, encoding="utf-8")
    return True


def _texto(mapa: dict) -> str:
    sal = ["Capas (vivo = alcanzable desde producción; solo-test = solo desde pruebas; muerto = desde ninguna parte)", ""]
    sal.append(f"{'capa':<14}{'ficheros':>9}{'vivos':>7}{'solo-test':>10}{'muertos':>8}{'no decid.':>10}  versiones de cabecera (sin cabecera)")
    for f in tabla_por_capa(mapa):
        rango = f"{f['version_min']} .. {f['version_max']}" if f["version_min"] else "-"
        sal.append(f"{f['capa']:<14}{f['ficheros']:>9}{f['vivos']:>7}{f['solo_test']:>10}{f['muertos']:>8}{f['no_decidibles']:>10}  {rango} ({f['sin_cabecera']})")
    sal += ["", "Candidatos (no vivos), con su último importador:"]
    for c in candidatos(mapa):
        marca = "candidato" if c["candidato_retirada"] else ("no decidible" if c["no_decidible"] else "en huella" if c["huellas"] else "revisar")
        sal.append(f"  [{c['clase']:<9}] {c['fichero']}  v{c['version'] or '?'}  <- {', '.join(c['importadores']) or 'nadie'}  [{marca}]")
        if c["citas"]:
            sal.append(f"      citado por nombre en: {', '.join(c['citas'][:4])}{' ...' if len(c['citas']) > 4 else ''}")
    sal += ["", f"No decidible (importaciones dinámicas sin cadena literal): {len(mapa['dinamicas'])}"]
    sal += [f"  {d['fichero']}:{d['linea']} {d['llamada']}({d['argumento']})" + ("" if d["en_vivo"] else "  [fichero no vivo]") for d in mapa["dinamicas"]]
    if mapa["errores"]:
        sal += ["", "Ficheros que no se pudieron analizar:", *[f"  {e}" for e in mapa["errores"]]]
    return "\n".join(sal)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raiz", type=Path, default=RAIZ)
    ap.add_argument("--json", action="store_true", help="mapa completo en JSON")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--readme", action="store_true", help="imprime el bloque de capas de motor/README.md")
    g.add_argument("--comprobar-readme", action="store_true", help="sale con 1 si el bloque de motor/README.md no es el que se regenera")
    g.add_argument("--escribir-readme", action="store_true", help="regenera el bloque de motor/README.md")
    a = ap.parse_args(argv)
    if a.readme:
        print(tabla_readme(a.raiz))
        return 0
    if a.comprobar_readme:
        dif = comprobar_readme(a.raiz)
        print("\n".join(dif) if dif else "motor/README.md al día")
        return 1 if dif else 0
    if a.escribir_readme:
        print("motor/README.md regenerado" if escribir_readme(a.raiz) else "motor/README.md ya estaba al día")
        return 0
    mapa = construir(a.raiz)
    print(json.dumps({**mapa, "capas": tabla_por_capa(mapa), "candidatos": candidatos(mapa)}, ensure_ascii=False, indent=1, sort_keys=True)
          if a.json else _texto(mapa))
    return 0


if __name__ == "__main__":
    sys.exit(main())

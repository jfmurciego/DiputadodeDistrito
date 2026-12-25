#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Lint mínimo de Python orientado a fallos reales, con línea base que solo baja (M-A8-09).

PROYECTO: Diputado de Distrito
COMPONENTE: guardián de calidad de `motor/**/*.py` (solo `ast`, sin dependencias, sin red)
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: la auditoría (a8, M-A8-09) midió ≈130 hallazgos de ruff que sí son fallos o riesgos y no estilo, y no hay puerta que impida
  añadir más. Instalar ruff en la CI exige tocar workflows (ruta protegida), así que esta herramienta cuenta, por fichero y por regla,
  con `ast`: F401 import sin usar (respeta `__all__`, `__init__.py`, el alias redundante `import x as x` y `# noqa`), F841 variable
  local asignada y nunca usada (también `except … as e`), B006 argumento por defecto mutable, B904 `raise` dentro de `except` sin `from`,
  S602 `subprocess` con `shell=True`, S324 `hashlib.md5/sha1` sin `usedforsecurity=False` y S110 `except Exception/BaseException/bare: pass`.
  La línea base (`motor/configuracion/lint_minimo_base.json`) guarda las cuentas de hoy y es un TRINQUETE: la prueba
  `pruebas/tests/test_lint_minimo.py` falla si una cuenta por fichero sube, si aparece un fichero nuevo con cuenta mayor que 0 y también
  si una cuenta baja sin actualizar la base (la mejora queda fijada). `ruff.toml` (raíz) activa las mismas reglas, salvo S110, para quien tenga ruff.
ALCANCE: `motor/**/*.py`; no `archivo/` (copias legacy) ni `pruebas/`. NO corrige nada: corregir un fichero versionado exige VERSIÓN y copia legacy.
USO: `python motor/herramientas/lint_minimo.py [--detalle] [--regla F401]` informa; `--escribir-base` reescribe la base con lo medido (solo
  si ninguna cuenta sube: la base nunca se sube desde aquí).
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
BASE = "motor/configuracion/lint_minimo_base.json"
REGLAS = {
    "F401": "import sin usar",
    "F841": "variable local asignada y nunca usada",
    "B006": "argumento por defecto mutable",
    "B904": "raise dentro de except sin from",
    "S602": "subprocess con shell=True",
    "S324": "hashlib.md5/sha1 sin usedforsecurity=False",
    "S110": "except Exception/BaseException/bare: pass",
}
RE_NOQA = re.compile(r"#\s*noqa\b(?:\s*:\s*(?P<codigos>[A-Z]+[0-9]*(?:\s*[,\s]\s*[A-Z]+[0-9]*)*))?", re.I)
MUTABLES = (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)
CONSTRUCTORES_MUTABLES = {"list", "dict", "set", "bytearray", "Counter", "OrderedDict", "defaultdict", "deque"}
LLAMADAS_SUBPROCESS = {"run", "Popen", "call", "check_call", "check_output"}
HASH_DEBILES = {"md4", "md5", "sha", "sha1"}
NO_ES_USO = re.compile(r"^_")  # `_`, `_x`: nombre de variable que se descarta a propósito (como el dummy-variable-rgx de ruff)


def _con_noqa(lineas: list, ini: int, fin: int, regla: str) -> bool:
    """¿Alguna línea de ini..fin (1-based) lleva `# noqa` sin lista o con un código que prefije a `regla`?"""
    for n in range(ini, min(fin, len(lineas)) + 1):
        m = RE_NOQA.search(lineas[n - 1])
        if m:
            codigos = [c for c in re.split(r"[,\s]+", m.group("codigos") or "") if c]
            if not codigos or any(regla.startswith(c.upper()) for c in codigos):
                return True
    return False


_ES_AMBITO = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)


def _nombres_destino(t) -> list:
    """Nombres (nodos `Name`) que liga un destino de asignación, también dentro de tuplas y listas."""
    if isinstance(t, ast.Name):
        return [t]
    if isinstance(t, (ast.Tuple, ast.List)):
        return [n for e in t.elts for n in _nombres_destino(e)]
    if isinstance(t, ast.Starred):
        return _nombres_destino(t.value)
    return []


def _indexar(arbol) -> dict:
    """Un solo recorrido del árbol: por ámbito (módulo, función, clase) los nombres cargados, las ligaduras y las asignaciones;
    y las listas de funciones, manejadores, llamadas, importaciones y `raise` dentro de un `except`."""
    ix = {"cargas": {arbol: set()}, "padre": {}, "ambitos": [arbol], "ligaduras": {arbol: []}, "asign": {arbol: []}, "fuera": {arbol: set()},
          "con_locals": set(), "funciones": [], "manejadores": [], "llamadas": [], "imports": [], "raises": []}
    cargas, ligaduras, asign, fuera = ix["cargas"], ix["ligaduras"], ix["asign"], ix["fuera"]
    pila = [(arbol, arbol, None)]
    while pila:
        nodo, ambito, handler = pila.pop()
        for hijo in ast.iter_child_nodes(nodo):
            t = type(hijo)
            if t is ast.Name:
                if type(hijo.ctx) is not ast.Store:
                    cargas[ambito].add(hijo.id)
                continue
            if t in _ES_AMBITO:
                if t is not ast.Lambda:
                    ligaduras[ambito].append((hijo.name, (hijo.lineno, hijo.col_offset), None))
                    if t is not ast.ClassDef:
                        ix["funciones"].append(hijo)
                cargas[hijo], ligaduras[hijo], asign[hijo], fuera[hijo] = set(), [], [], set()
                ix["padre"][hijo] = ambito
                ix["ambitos"].append(hijo)
                pila.append((hijo, hijo, None))
                continue
            if t is ast.ExceptHandler:
                ix["manejadores"].append(hijo)
                if hijo.name:
                    ligaduras[ambito].append((hijo.name, (hijo.lineno, hijo.col_offset), None))
                pila.append((hijo, ambito, hijo))
                continue
            if t is ast.Raise:
                if handler is not None:
                    ix["raises"].append((hijo, handler))
            elif t is ast.Call:
                ix["llamadas"].append(hijo)
                if type(hijo.func) is ast.Name and hijo.func.id == "locals":
                    ix["con_locals"].add(ambito)
            elif t is ast.Import or t is ast.ImportFrom:
                ix["imports"].append(hijo)
                for a in hijo.names:
                    nombre = a.asname or a.name.split(".")[0]
                    if a.name != "*" and not (t is ast.ImportFrom and hijo.module == "__future__"):
                        ligaduras[ambito].append((nombre, (a.lineno, a.col_offset), None if a.asname == a.name else (hijo, a)))  # `x as x`: reexportación
            elif t is ast.Assign:
                literal = all(hasattr(x, "elts") for x in hijo.targets + [hijo.value])
                for d in hijo.targets:
                    for n in _nombres_destino(d):
                        ligaduras[ambito].append((n.id, (n.lineno, n.col_offset), None))
                        if n is d or literal:
                            asign[ambito].append((n.id, n.lineno, hijo.end_lineno))
            elif t is ast.AnnAssign or t is ast.AugAssign or t is ast.NamedExpr:
                if t is ast.AugAssign and type(hijo.target) is ast.Name:
                    cargas[ambito].add(hijo.target.id)  # `x += 1` lee x: cuenta como uso
                for n in _nombres_destino(hijo.target):
                    ligaduras[ambito].append((n.id, (n.lineno, n.col_offset), None))
                    if t is not ast.AugAssign and (t is ast.NamedExpr or hijo.value is not None):
                        asign[ambito].append((n.id, n.lineno, hijo.end_lineno))
            elif t is ast.For or t is ast.AsyncFor:
                ligaduras[ambito] += [(n.id, (n.lineno, n.col_offset), None) for n in _nombres_destino(hijo.target)]
            elif t is ast.With or t is ast.AsyncWith:
                for i in hijo.items:
                    for n in _nombres_destino(i.optional_vars) if i.optional_vars is not None else []:
                        ligaduras[ambito].append((n.id, (n.lineno, n.col_offset), None))
                        if n is i.optional_vars:
                            asign[ambito].append((n.id, n.lineno, i.context_expr.end_lineno))
            elif t is ast.Global or t is ast.Nonlocal:
                fuera[ambito].update(hijo.names)
            pila.append((hijo, ambito, handler))
    for a in reversed(ix["ambitos"][1:]):  # los hijos se crean después que el padre: al revés, cada ámbito acaba con lo de sus anidados
        cargas[ix["padre"][a]] |= cargas[a]
    return ix


def _exportados(arbol) -> set:
    """Cadenas de `__all__ = [...]`, `__all__ += [...]` del módulo."""
    res = set()
    for n in arbol.body:
        destinos = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, (ast.AugAssign, ast.AnnAssign)) else []
        if any(isinstance(d, ast.Name) and d.id == "__all__" for d in destinos) and getattr(n, "value", None) is not None:
            res.update(c.value for c in ast.walk(n.value) if isinstance(c, ast.Constant) and isinstance(c.value, str))
    return res


def _nombres_en_cadenas_de_anotacion(ix) -> set:
    """Nombres citados en anotaciones escritas como cadena (`def f(x: "Foo")`): también usan el import."""
    usados = set()
    for f in ix["funciones"]:
        anotaciones = [a.annotation for a in f.args.posonlyargs + f.args.args + f.args.kwonlyargs + [f.args.vararg, f.args.kwarg]
                       if a is not None and a.annotation is not None] + ([f.returns] if f.returns is not None else [])
        for anot in anotaciones:
            for c in ast.walk(anot):
                if isinstance(c, ast.Constant) and isinstance(c.value, str):
                    try:
                        usados.update(x.id for x in ast.walk(ast.parse(c.value.strip(), mode="eval")) if isinstance(x, ast.Name))
                    except SyntaxError:
                        pass
    return usados


def _f401(arbol, ix, lineas, es_init) -> list:
    """Import cuya última ligadura del nombre en su ámbito no se usa en ese ámbito ni en los anidados (como `scope.bindings()` de ruff)."""
    if es_init:
        return []
    extra = _exportados(arbol) | _nombres_en_cadenas_de_anotacion(ix)
    res = []
    for ambito, eventos in ix["ligaduras"].items():
        if not any(info for _, _, info in eventos):
            continue
        ultimo = {}
        for nombre, pos, info in eventos:
            if nombre not in ultimo or pos >= ultimo[nombre][0]:
                ultimo[nombre] = (pos, info)
        for nombre, (pos, info) in ultimo.items():
            if info is None or nombre in ix["cargas"][ambito] or nombre in extra:
                continue
            n, a = info
            if not _con_noqa(lineas, n.lineno, n.end_lineno, "F401"):
                res.append((a.lineno, f"`{a.name}` importado y sin usar"))
    return sorted(res)


def _f841(ix, lineas) -> list:
    res = []
    for f in ix["funciones"]:
        if f in ix["con_locals"]:
            continue
        ultimas = {}
        for nombre, ini, fin in ix["asign"][f]:
            if nombre not in ultimas or ini >= ultimas[nombre][0]:
                ultimas[nombre] = (ini, fin)
        for nombre, (ini, fin) in ultimas.items():
            if nombre not in ix["cargas"][f] and nombre not in ix["fuera"][f] and not NO_ES_USO.match(nombre) \
                    and not _con_noqa(lineas, ini, fin, "F841"):
                res.append((ini, f"variable local `{nombre}` asignada y nunca usada"))
    for h in ix["manejadores"]:
        if h.name and not any(isinstance(x, ast.Name) and x.id == h.name and type(x.ctx) is not ast.Store for b in h.body for x in ast.walk(b)) \
                and not _con_noqa(lineas, h.lineno, h.lineno, "F841"):
            res.append((h.lineno, f"`except … as {h.name}` sin usar `{h.name}`"))
    return sorted(res)


def _b006(ix, lineas) -> list:
    res = []
    for f in ix["funciones"]:
        for d in [x for x in f.args.defaults + f.args.kw_defaults if x is not None]:
            mutable = isinstance(d, MUTABLES) or (isinstance(d, ast.Call) and (
                (isinstance(d.func, ast.Name) and d.func.id in CONSTRUCTORES_MUTABLES)
                or (isinstance(d.func, ast.Attribute) and isinstance(d.func.value, ast.Name) and d.func.value.id == "collections"
                    and d.func.attr in CONSTRUCTORES_MUTABLES)))
            if mutable and not _con_noqa(lineas, d.lineno, d.end_lineno, "B006"):
                res.append((d.lineno, f"argumento por defecto mutable en `{f.name}`"))
    return sorted(res)


def _b904(ix, lineas) -> list:
    res = []
    for r, handler in ix["raises"]:
        if r.exc is not None and r.cause is None and not (isinstance(r.exc, ast.Name) and r.exc.id == handler.name) \
                and not _con_noqa(lineas, r.lineno, r.end_lineno, "B904"):
            res.append((r.lineno, "raise sin `from` dentro de un except"))
    return sorted(res)


def _importados(ix, modulo: str) -> tuple:
    """(alias del módulo, nombres importados desde él) en todo el fichero."""
    alias, nombres = set(), set()
    for n in ix["imports"]:
        if isinstance(n, ast.Import):
            alias.update(a.asname or a.name for a in n.names if a.name == modulo)
        elif n.module == modulo and n.level == 0:
            nombres.update(a.asname or a.name for a in n.names)
    return alias, nombres


def _llamada_de(n: ast.Call, alias: set, nombres: set):
    """Nombre de la función si `n` llama a `modulo.f(...)` (con su alias) o a `f(...)` importada desde el módulo; si no, None."""
    f = n.func
    if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in alias:
        return f.attr
    if isinstance(f, ast.Name) and f.id in nombres:
        return f.id
    return None


def _s602(ix, lineas) -> list:
    alias, nombres = _importados(ix, "subprocess")
    res = []
    if alias or nombres:
        for n in ix["llamadas"]:
            if _llamada_de(n, alias, nombres) in LLAMADAS_SUBPROCESS:
                for k in n.keywords:
                    if k.arg == "shell" and isinstance(k.value, ast.Constant) and k.value.value \
                            and not _con_noqa(lineas, n.lineno, n.end_lineno, "S602"):
                        res.append((n.lineno, "subprocess con shell=True"))
    return sorted(res)


def _s324(ix, lineas) -> list:
    alias, nombres = _importados(ix, "hashlib")
    res = []
    if alias or nombres:
        for n in ix["llamadas"]:
            f = _llamada_de(n, alias, nombres)
            if f == "new" and n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str):
                f = n.args[0].value.lower()
            if f in HASH_DEBILES:
                seguro = [k for k in n.keywords if k.arg == "usedforsecurity"]
                if not (seguro and isinstance(seguro[0].value, ast.Constant) and seguro[0].value.value is False) \
                        and not _con_noqa(lineas, n.lineno, n.end_lineno, "S324"):
                    res.append((n.lineno, f"hashlib.{f} sin usedforsecurity=False"))
    return sorted(res)


def _s110(ix, lineas) -> list:
    res = []
    for h in ix["manejadores"]:
        t = h.type
        tipos = list(t.elts) if isinstance(t, ast.Tuple) else [t]
        ancho = any(x is None or (isinstance(x, ast.Name) and x.id in ("Exception", "BaseException")) for x in tipos)
        if ancho and len(h.body) == 1 and isinstance(h.body[0], ast.Pass) and not _con_noqa(lineas, h.lineno, h.body[0].end_lineno, "S110"):
            res.append((h.lineno, "except Exception/bare: pass"))
    return sorted(res)


def medir_texto(texto: str, es_init: bool = False) -> dict:
    """{regla: [(línea, detalle), …]} de un fuente. Lanza SyntaxError si no se puede analizar."""
    arbol = ast.parse(texto)
    lineas = texto.splitlines()
    ix = _indexar(arbol)
    return {"F401": _f401(arbol, ix, lineas, es_init), "F841": _f841(ix, lineas), "B006": _b006(ix, lineas),
            "B904": _b904(ix, lineas), "S602": _s602(ix, lineas), "S324": _s324(ix, lineas), "S110": _s110(ix, lineas)}


def listar(raiz: Path = RAIZ) -> list:
    return sorted(p.relative_to(raiz).as_posix() for p in (raiz / "motor").rglob("*.py") if "__pycache__" not in p.parts)


def medir(raiz: Path = RAIZ) -> tuple:
    """(cuentas {ruta: {regla: n}} solo con n > 0, errores de análisis [ruta: motivo], detalle {ruta: {regla: [(línea, texto)]}})."""
    cuentas, errores, detalle = {}, [], {}
    for rel in listar(raiz):
        try:
            r = medir_texto((raiz / rel).read_text(encoding="utf-8"), es_init=rel.endswith("/__init__.py"))
        except (SyntaxError, UnicodeDecodeError, ValueError) as e:
            errores.append(f"{rel}: no se puede analizar ({type(e).__name__})")
            continue
        r = {k: v for k, v in r.items() if v}
        if r:
            cuentas[rel] = {k: len(v) for k, v in r.items()}
            detalle[rel] = r
    return cuentas, errores, detalle


def comparar(medido: dict, base: dict) -> list:
    """Problemas de `medido` ({ruta: {regla: n}}) frente a `base`; lista vacía si coinciden exactamente."""
    problemas = []
    for rel in sorted(set(medido) | set(base)):
        m, b = medido.get(rel, {}), base.get(rel, {})
        problemas += [f"{rel}: regla desconocida en la base: {k}" for k in sorted(set(b) - set(REGLAS))]
        for k in sorted(set(m) | set(b)):
            if m.get(k, 0) > b.get(k, 0):
                problemas.append(f"{rel}: {k} sube a {m[k]} (base {b.get(k, 0)})" + (" — fichero nuevo: debe empezar en 0" if rel not in base else ""))
            elif m.get(k, 0) < b.get(k, 0):
                problemas.append(f"{rel}: {k} baja a {m.get(k, 0)} (base {b[k]}): actualiza la base con --escribir-base para fijar la mejora")
    return problemas


def totales(cuentas: dict) -> dict:
    return {r: sum(c.get(r, 0) for c in cuentas.values()) for r in REGLAS}


def cargar_base(raiz: Path = RAIZ) -> dict:
    return json.loads((raiz / BASE).read_text(encoding="utf-8"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--raiz", type=Path, default=RAIZ)
    ap.add_argument("--detalle", action="store_true", help="lista cada hallazgo con fichero:línea")
    ap.add_argument("--regla", choices=sorted(REGLAS), help="limita el detalle a una regla")
    ap.add_argument("--escribir-base", action="store_true", help="reescribe la base con lo medido (solo si ninguna cuenta sube)")
    args = ap.parse_args(argv)
    cuentas, errores, detalle = medir(args.raiz)
    t = totales(cuentas)
    print("Totales: " + ", ".join(f"{r} {t[r]}" for r in REGLAS) + f" (suma {sum(t.values())}, {len(cuentas)} ficheros)")
    if args.detalle:
        for rel, reglas in detalle.items():
            for r, hs in reglas.items():
                if args.regla in (None, r):
                    print("\n".join(f"{rel}:{ln}: {r} {txt}" for ln, txt in hs))
    base = cargar_base(args.raiz)
    problemas = errores + comparar(cuentas, base["ficheros"])
    if args.escribir_base:
        subidas = [p for p in problemas if " sube a " in p or "no se puede analizar" in p]
        if subidas:
            print("\nNo se escribe la base (la base nunca sube): " + "; ".join(subidas), file=sys.stderr)
            return 1
        base["ficheros"] = {rel: dict(sorted(c.items())) for rel, c in sorted(cuentas.items())}
        (args.raiz / BASE).write_text(json.dumps(base, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"\nBase escrita en {BASE}")
        return 0
    if problemas:
        print("\n" + "\n".join(problemas), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

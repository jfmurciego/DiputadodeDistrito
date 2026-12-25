#!/usr/bin/env python3
"""Mutación nocturna con umbral (ratchet): los mutantes de `pruebas/mutacion/mutantes.json` contra la suite, sobre una copia temporal.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Mutación nocturna con suelo de tasa de detección
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS: 1.0.0 — fichero nuevo (auditoría 18-12, M-A8-02).
MOTIVO: la auditoría a8 fabricó a mano 30 mutantes de frontera (suelo, techo, tolerancia, cuadre de votos, sha256, Hamilton, parseo,
  validador) sobre código fusionado y la suite solo cazaba 10 (33 %): los tests probaban el camino feliz, no la igualdad, el empate
  ni la ausencia de dato. Sin una medida repetible, la tasa solo puede bajar sin que nadie lo vea.
QUÉ HACE: lee el manifiesto (`pruebas/mutacion/mutantes.json`: id, archivo, `antes` → `despues` y los módulos de `pruebas/tests` que
  deben notarlo) y el suelo (`pruebas/mutacion/umbral.json`); copia el árbol a un directorio temporal (una copia por trabajador, sin
  `.git` ni `archivo/docs/AUDITORIAS`); ejecuta antes cada módulo de prueba SIN mutar (un módulo en rojo de base no cuenta como detección); aplica
  cada mutante en la copia (una sola aparición del texto `antes`, que además debe compilar), ejecuta sus módulos hasta el primero que
  falla (fallo o tiempo agotado = detectado) y restaura. Informa de la tasa y de los mutantes vivos (JSON con `--informe`, Markdown en
  `$GITHUB_STEP_SUMMARY` si existe). Sale 0 si la tasa ≥ suelo y no hay vivos nuevos; 1 si baja de ese suelo o sobrevive un mutante
  que no estaba en `vivos_conocidos`; 2 si el manifiesto no aplica (el código cambió), un mutante se queda sin ningún módulo en
  verde de base o el entorno ejecuta menos mutantes de `minimo_ejecutados` (falla cerrado: nunca «verde» por no haber medido).
  Un mutante con `requiere` (p. ej. `ortools`, `gerrychain`) se omite, y se dice, si el intérprete no tiene ese módulo.
  Subir el suelo exige matar mutantes (añadir tests): `--medir` imprime el `umbral.json` que corresponde a lo medido.
NO HACE: tocar el árbol real (solo escribe en la copia temporal, que borra al terminar; se niega a usar una copia dentro del árbol);
  lanzar workflows, red ni publicar; cambiar criterios del motor (los mutantes son ensayos, nada del código real cambia).
ANTERIOR: ninguna (fichero nuevo)

Uso: python motor/herramientas/mutacion_nocturna.py [--python PY] [--trabajadores N] [--timeout S] [--informe salida.json]
     python motor/herramientas/mutacion_nocturna.py --comprobar            (solo estático: cada mutante aplica una vez y compila)
     python motor/herramientas/mutacion_nocturna.py --medir [--ids HAM-01 ...]   (sin suelo; imprime el umbral.json medido)
"""
from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import json
import math
import os
import queue
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFIESTO = "pruebas/mutacion/mutantes.json"
UMBRAL = "pruebas/mutacion/umbral.json"
CAMPOS = ("id", "familia", "descripcion", "archivo", "antes", "despues", "tests")
EXCLUIR_NOMBRES = {".git", "__pycache__", "node_modules", ".mypy_cache", ".pytest_cache"}
EXCLUIR_RUTAS = {"archivo/docs/AUDITORIAS"}  # 172 MB de zips que ningún módulo del manifiesto lee; si uno lo leyera, su base saldría en rojo
RESULTADO = re.compile(r"^(Ran \d+ tests? in |OK\b|FAILED\b)")


class ErrorMutacion(Exception):
    """Fallo de configuración o de entorno (exit 2), no una tasa baja."""


# ------------------------------------------------------------------ manifiesto y comprobación estática
def leer_json(ruta: Path) -> dict:
    return json.loads(Path(ruta).read_text(encoding="utf-8"))


def cargar(raiz: Path, manifiesto: str | Path = MANIFIESTO, umbral: str | Path = UMBRAL) -> tuple[list[dict], dict]:
    mutantes = leer_json(Path(raiz) / manifiesto)["mutantes"]
    return sorted(mutantes, key=lambda m: m["id"]), leer_json(Path(raiz) / umbral)


def comprobar(raiz: Path, mutantes: list[dict]) -> list[str]:
    """Errores estáticos: campos, ids únicos, `antes` una sola vez en `archivo`, mutante que compila, módulos de prueba existentes."""
    raiz, errores, vistos = Path(raiz), [], set()
    for m in mutantes:
        mid = m.get("id", "?")
        faltan = [c for c in CAMPOS if not m.get(c)]
        if faltan:
            errores.append(f"{mid}: faltan campos {faltan}")
            continue
        if mid in vistos:
            errores.append(f"{mid}: id repetido")
        vistos.add(mid)
        if m["antes"] == m["despues"]:
            errores.append(f"{mid}: `antes` y `despues` son iguales")
        if not isinstance(m["tests"], list) or not all(isinstance(t, str) for t in m["tests"]):
            errores.append(f"{mid}: `tests` debe ser una lista de nombres de módulo")
            continue
        ruta = raiz / m["archivo"]
        if not ruta.is_file():
            errores.append(f"{mid}: no existe {m['archivo']}")
        else:
            texto = ruta.read_text(encoding="utf-8")
            veces = texto.count(m["antes"])
            if veces != 1:
                errores.append(f"{mid}: `antes` aparece {veces} veces en {m['archivo']} (debe ser 1): el código cambió, actualiza el mutante")
            elif ruta.suffix == ".py":
                try:
                    compile(texto.replace(m["antes"], m["despues"], 1), m["archivo"], "exec")
                except SyntaxError as exc:
                    errores.append(f"{mid}: el mutante no compila ({exc.msg}, línea {exc.lineno})")
        for t in m["tests"]:
            if not (raiz / "pruebas/tests" / f"{t}.py").is_file():
                errores.append(f"{mid}: no existe pruebas/tests/{t}.py")
    return errores


def modulos_disponibles(python: str, nombres: set[str]) -> set[str]:
    """Módulos de `nombres` que `python` puede importar (sin importarlos: find_spec)."""
    if not nombres:
        return set()
    codigo = "import importlib.util as u, sys; print(' '.join(n for n in sys.argv[1:] if u.find_spec(n)))"
    r = subprocess.run([python, "-c", codigo, *sorted(nombres)], capture_output=True, text=True)
    return set(r.stdout.split())


# ------------------------------------------------------------------ copia temporal y ejecución
def _ignorar(raiz: Path):
    def ignorar(directorio: str, nombres: list[str]) -> set[str]:
        rel = Path(directorio).relative_to(raiz).as_posix()
        return {n for n in nombres if n in EXCLUIR_NOMBRES or n.endswith(".pyc") or (n if rel == "." else f"{rel}/{n}") in EXCLUIR_RUTAS}
    return ignorar


def copiar_arbol(raiz: Path, destino: Path) -> None:
    shutil.copytree(raiz, destino, ignore=_ignorar(Path(raiz)), ignore_dangling_symlinks=True)


@contextlib.contextmanager
def mutado(copia: Path, m: dict):
    """Aplica el mutante en la COPIA y restaura el original al salir. Se niega a escribir fuera de la copia."""
    ruta = Path(copia) / m["archivo"]
    if Path(copia).resolve() not in ruta.resolve().parents:
        raise ErrorMutacion(f"{m['id']}: {m['archivo']} queda fuera de la copia temporal")
    original = ruta.read_bytes()
    texto = original.decode("utf-8")
    if texto.count(m["antes"]) != 1:
        raise ErrorMutacion(f"{m['id']}: `antes` ya no aparece una sola vez en {m['archivo']}")
    os.chmod(ruta, stat.S_IMODE(ruta.stat().st_mode) | 0o200)
    ruta.write_bytes(texto.replace(m["antes"], m["despues"], 1).encode("utf-8"))
    try:
        yield
    finally:
        ruta.write_bytes(original)


def _matar(proceso: subprocess.Popen) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(proceso.pid, signal.SIGKILL)


def correr_modulo(copia: Path, python: str, modulo: str, timeout: float) -> dict:
    """`python -m unittest tests.<modulo>` en la copia (como la CI: PYTHONPATH motor:pruebas:pruebas/tests, sin escribir bytecode)."""
    copia = Path(copia)
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(str(copia / p) for p in ("motor", "pruebas", "pruebas/tests")),
           "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1"}
    env.setdefault("DDD_SKIP_LEGACY_CHECK", "1")  # la copia no lleva historia git
    env.setdefault("DDD_EN_PR", "1")  # sin comparar con el estado vivo: el resultado no depende del reloj ni de la fecha
    inicio, agotado = time.monotonic(), False
    p = subprocess.Popen([python, "-m", "unittest", f"tests.{modulo}"], cwd=copia, env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, errors="replace", start_new_session=True)
    try:
        salida, _ = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        agotado = True
        _matar(p)
        try:
            salida, _ = p.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            salida = ""
    cola = " | ".join(l for l in (salida or "").splitlines() if RESULTADO.match(l))[-300:]
    return {"modulo": modulo, "ok": p.returncode == 0 and not agotado, "rc": p.returncode, "agotado": agotado,
            "segundos": round(time.monotonic() - inicio, 1), "cola": cola}


def evaluar_mutante(copia: Path, python: str, m: dict, base_ok: set[str], timeout: float) -> dict:
    inicio = time.monotonic()
    modulos = [t for t in m["tests"] if t in base_ok]
    res = {"id": m["id"], "familia": m["familia"], "estado": "no_evaluable", "detectado_por": None, "causa": None, "tests_ejecutados": []}
    if modulos:
        res["estado"] = "vivo"
        with mutado(copia, m):
            for t in modulos:
                r = correr_modulo(copia, python, t, timeout)
                res["tests_ejecutados"].append(t)
                if not r["ok"]:
                    res.update(estado="detectado", detectado_por=t, causa="tiempo agotado" if r["agotado"] else "fallo", evidencia=r["cola"])
                    break
    res["segundos"] = round(time.monotonic() - inicio, 1)
    return res


def medir(raiz: Path, mutantes: list[dict], python: str, trabajadores: int, timeout: float, log=lambda _: None) -> dict:
    """Ejecuta los mutantes y devuelve el informe (sin decidir nada: eso es `veredicto`)."""
    raiz = Path(raiz).resolve()
    inicio = time.monotonic()
    requeridos = {r for m in mutantes for r in m.get("requiere", [])}
    hay = modulos_disponibles(python, requeridos)
    omitidos = {m["id"]: "requiere " + ", ".join(sorted(set(m.get("requiere", [])) - hay)) for m in mutantes if set(m.get("requiere", [])) - hay}
    activos = [m for m in mutantes if m["id"] not in omitidos]
    informe = {"python": python, "mutantes_totales": len(mutantes), "omitidos": omitidos, "base_roja": {}, "resultados": []}
    if not activos:
        return {**informe, "ejecutados": 0, "detectados": 0, "vivos": [], "no_evaluables": [], "tasa": None, "segundos": 0.0}
    base_tmp = Path(tempfile.mkdtemp(prefix="ddd-mutacion-")).resolve()
    try:
        if raiz == base_tmp or raiz in base_tmp.parents:
            raise ErrorMutacion(f"la copia temporal {base_tmp} está dentro del árbol {raiz}: se niega a mutar el árbol real")
        n = max(1, min(trabajadores, len(activos)))
        copias = [base_tmp / f"copia{i}" for i in range(n)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=n) as pool:
            list(pool.map(lambda d: copiar_arbol(raiz, d), copias))
            log(f"{n} copia(s) del árbol en {base_tmp}")
            libres: queue.Queue = queue.Queue()
            for c in copias:
                libres.put(c)

            def con_copia(fn, *args):
                c = libres.get()
                try:
                    return fn(c, *args)
                finally:
                    libres.put(c)

            modulos = sorted({t for m in activos for t in m["tests"]})
            base = {r["modulo"]: r for r in pool.map(lambda t: con_copia(correr_modulo, python, t, timeout), modulos)}
            base_ok = {t for t, r in base.items() if r["ok"]}
            informe["base_roja"] = {t: r["cola"] or f"rc={r['rc']}" + (" (tiempo agotado)" if r["agotado"] else "") for t, r in base.items() if not r["ok"]}
            log(f"base: {len(base_ok)} módulos en verde, {len(informe['base_roja'])} en rojo")
            hecho = [0]
            cerrojo = threading.Lock()

            def uno(m):
                r = con_copia(evaluar_mutante, python, m, base_ok, timeout)
                with cerrojo:
                    hecho[0] += 1
                    log(f"[{hecho[0]}/{len(activos)}] {r['id']} {r['estado']}" + (f" por {r['detectado_por']}" if r["detectado_por"] else "") + f" ({r['segundos']} s)")
                return r

            informe["resultados"] = sorted(pool.map(uno, activos), key=lambda r: r["id"])
    finally:
        shutil.rmtree(base_tmp, ignore_errors=True)
    r = informe["resultados"]
    evaluados = [x for x in r if x["estado"] != "no_evaluable"]
    detectados = [x["id"] for x in evaluados if x["estado"] == "detectado"]
    informe.update(ejecutados=len(evaluados), detectados=len(detectados), vivos=[x["id"] for x in evaluados if x["estado"] == "vivo"],
                   no_evaluables=[x["id"] for x in r if x["estado"] == "no_evaluable"],
                   tasa=(len(detectados) / len(evaluados)) if evaluados else None, segundos=round(time.monotonic() - inicio, 1))
    return informe


# ------------------------------------------------------------------ decisión
def pct(x: float | None) -> str:
    return "—" if x is None else f"{100 * x:.1f} %".replace(".", ",")


def avisos(informe: dict) -> list[str]:
    lineas = []
    if informe["base_roja"]:
        lineas.append("módulos en rojo SIN mutar (no valen como detección; la tasa solo puede salir más baja): " + ", ".join(sorted(informe["base_roja"])))
    if informe["no_evaluables"]:
        lineas.append("mutantes sin ningún módulo de prueba en verde de base: " + ", ".join(informe["no_evaluables"]))
    return lineas


def veredicto(informe: dict, umbral: dict) -> tuple[int, list[str]]:
    """(código de salida, líneas). 2 = no se pudo medir; 1 = la tasa bajó o hay un mutante vivo nuevo; 0 = dentro del suelo."""
    lineas = avisos(informe)
    minimo = int(umbral.get("minimo_ejecutados", 1))
    if informe["no_evaluables"]:
        return 2, lineas
    if informe["ejecutados"] < minimo:
        lineas.append(f"se ejecutaron {informe['ejecutados']} mutantes y el mínimo es {minimo} (omitidos: {len(informe['omitidos'])}): entorno incompleto")
        return 2, lineas
    suelo, conocidos = float(umbral["umbral_tasa"]), set(umbral.get("vivos_conocidos", {}))
    codigo = 0
    if informe["tasa"] + 1e-9 < suelo:
        lineas.append(f"la tasa de detección {pct(informe['tasa'])} está por debajo del suelo {pct(suelo)}")
        codigo = 1
    nuevos = [v for v in informe["vivos"] if v not in conocidos]
    if nuevos:
        lineas.append("sobreviven mutantes que antes se detectaban (regresión): " + ", ".join(nuevos))
        codigo = 1
    muertos = sorted(conocidos - set(informe["vivos"]) - set(informe["omitidos"]))
    if muertos:
        lineas.append("ya se detectan (quítalos de `vivos_conocidos` y sube el suelo con --medir): " + ", ".join(muertos))
    return codigo, lineas


def texto_informe(informe: dict, umbral: dict | None, codigo: int, notas: list[str]) -> str:
    suelo = pct(float(umbral["umbral_tasa"])) if umbral else "—"
    meta = pct(float(umbral["meta_tasa"])) if umbral and "meta_tasa" in umbral else "—"
    conocidos = set((umbral or {}).get("vivos_conocidos", {}))
    sal = [f"Mutación: {informe['detectados']} de {informe['ejecutados']} mutantes detectados ({pct(informe['tasa'])}); suelo {suelo}, meta {meta}; "
           f"{len(informe['omitidos'])} omitidos; {informe['segundos']} s"]
    sal += [f"  VIVO {x['id']} [{x['familia']}] módulos probados: {', '.join(x['tests_ejecutados'])}"
            + ("" if umbral is None or x["id"] in conocidos else "  <- NUEVO") for x in informe["resultados"] if x["estado"] == "vivo"]
    sal += [f"  omitido {i}: {why}" for i, why in sorted(informe["omitidos"].items())]
    sal += [f"  {n}" for n in notas]
    sal.append({0: "RESULTADO: dentro del suelo", 1: "RESULTADO: FALLA (por debajo del suelo o regresión)", 2: "RESULTADO: NO SE PUDO MEDIR"}[codigo])
    return "\n".join(sal)


def markdown(informe: dict, umbral: dict | None, codigo: int, notas: list[str]) -> str:
    conocidos = set((umbral or {}).get("vivos_conocidos", {}))
    f = ["## Mutación nocturna", "", f"- Tasa de detección: **{pct(informe['tasa'])}** ({informe['detectados']} de {informe['ejecutados']}); "
         f"suelo {pct(float(umbral['umbral_tasa'])) if umbral else '—'}; meta {pct(float(umbral['meta_tasa'])) if umbral and 'meta_tasa' in umbral else '—'}",
         f"- Omitidos: {len(informe['omitidos'])} · base en rojo: {len(informe['base_roja'])} · {informe['segundos']} s", ""]
    vivos = [x for x in informe["resultados"] if x["estado"] == "vivo"]
    if vivos:
        f += ["| Mutante vivo | Familia | Módulos probados | Estado |", "|---|---|---|---|"]
        f += [f"| {x['id']} | {x['familia']} | {', '.join(x['tests_ejecutados'])} | {'conocido' if x['id'] in conocidos else '**NUEVO**'} |" for x in vivos]
        f.append("")
    f += [f"- {n}" for n in notas]
    f.append(f"- Resultado: código {codigo}")
    return "\n".join(f) + "\n"


def umbral_medido(informe: dict, mutantes: list[dict], previo: dict | None) -> dict:
    """`umbral.json` que corresponde a lo medido (suelo redondeado hacia abajo a 3 decimales). La meta y las notas se conservan."""
    por_id = {m["id"]: m for m in mutantes}
    previo = previo or {}
    return {**{k: v for k, v in previo.items() if k not in ("umbral_tasa", "minimo_ejecutados", "vivos_conocidos", "medido")},
            "umbral_tasa": math.floor(informe["tasa"] * 1000) / 1000, "minimo_ejecutados": informe["ejecutados"],
            "vivos_conocidos": {v: (previo.get("vivos_conocidos", {}).get(v) or por_id[v]["descripcion"]) for v in informe["vivos"]},
            "medido": {"fecha": time.strftime("%Y-%m-%d"), "detectados": informe["detectados"], "ejecutados": informe["ejecutados"],
                       "omitidos": sorted(informe["omitidos"])}}


# ------------------------------------------------------------------ línea de órdenes
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raiz", type=Path, default=ROOT, help="árbol a mutar (solo se lee; se copia a un directorio temporal)")
    ap.add_argument("--manifiesto", default=MANIFIESTO)
    ap.add_argument("--umbral", default=UMBRAL)
    ap.add_argument("--python", default=sys.executable, help="intérprete con el que se ejecutan los módulos de prueba")
    ap.add_argument("--trabajadores", type=int, default=2, help="copias del árbol y mutantes en paralelo")
    ap.add_argument("--timeout", type=float, default=300.0, help="segundos por módulo de prueba (agotarlo con el mutante cuenta como detectado)")
    ap.add_argument("--informe", type=Path, help="escribe el informe completo en JSON")
    ap.add_argument("--ids", nargs="+", help="solo estos mutantes (sin comparar con el suelo)")
    ap.add_argument("--medir", action="store_true", help="no compara con el suelo; imprime el umbral.json medido")
    ap.add_argument("--comprobar", action="store_true", help="solo comprobación estática del manifiesto")
    a = ap.parse_args(argv)
    raiz = a.raiz.resolve()
    try:
        mutantes, umbral = cargar(raiz, a.manifiesto, a.umbral)
        errores = comprobar(raiz, mutantes)
        if errores:
            raise ErrorMutacion("manifiesto no aplicable:\n  " + "\n  ".join(errores))
        if a.comprobar:
            print(f"{len(mutantes)} mutantes: cada `antes` aparece una vez, el mutante compila y los módulos de prueba existen")
            return 0
        if a.ids:
            desconocidos = sorted(set(a.ids) - {m["id"] for m in mutantes})
            if desconocidos:
                raise ErrorMutacion(f"ids desconocidos: {desconocidos}")
            mutantes = [m for m in mutantes if m["id"] in set(a.ids)]
        informe = medir(raiz, mutantes, a.python, a.trabajadores, a.timeout, log=lambda s: print(s, file=sys.stderr, flush=True))
        sin_suelo = a.medir or bool(a.ids)
        if informe["tasa"] is None:
            codigo, notas = 2, avisos(informe)
        elif sin_suelo:
            codigo, notas = (2 if informe["no_evaluables"] else 0), avisos(informe)
        else:
            codigo, notas = veredicto(informe, umbral)
    except (ErrorMutacion, OSError, KeyError, ValueError) as exc:
        print(f"mutacion_nocturna: {exc}", file=sys.stderr)
        return 2
    informe["codigo"] = codigo
    if a.informe:
        a.informe.write_text(json.dumps(informe, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if informe["tasa"] is None:
        print("Mutación: ningún mutante ejecutado" + (" (todos omitidos por `requiere`)" if not informe["resultados"] else ""))
        print("\n".join(f"  {n}" for n in notas))
        return 2
    print(texto_informe(informe, None if sin_suelo else umbral, codigo, notas))
    destino = os.environ.get("GITHUB_STEP_SUMMARY")
    if destino:
        with open(destino, "a", encoding="utf-8") as fh:
            fh.write(markdown(informe, None if sin_suelo else umbral, codigo, notas))
    if a.medir and not a.ids and codigo == 0:
        print(json.dumps(umbral_medido(informe, mutantes, umbral), ensure_ascii=False, indent=1))
    return codigo


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Lint de workflows de GitHub Actions sin instalar nada en la CI, con línea base que solo baja (M-A7-05).

PROYECTO: Diputado de Distrito
COMPONENTE: guardián de calidad de `.github/workflows/*.yml` y `.github/actions/**/action.yml` (PyYAML, sin red)
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: la CI no puede instalar `actionlint` ni `shellcheck` sin tocar los workflows (ruta protegida), y la auditoría (a7, M-A7-05)
  midió 95 avisos de actionlint y 18 pasos `run:` con interpolaciones directas de `github.event.*`, `github.head_ref` o `inputs.*`
  (riesgo de inyección en el shell). Esta herramienta mide, por fichero y con solo la biblioteca estándar y PyYAML:
    (a) que el YAML es válido y trae `jobs` y desencadenador (`on`; PyYAML lo lee como `True`);
    (b) `inyeccion_run`: nº de pasos `run:` que interpolan en el script `${{ github.event.* }}`, `${{ github.head_ref }}` o
        `${{ inputs.* }}` (también `github.event.inputs.*`); `env:`, `with:` e `if:` no cuentan: ahí no llegan al shell;
    (c) `uses_sin_ref_fija`: nº de `uses:` externos sin `@ref` o con una rama (`main`, `master`…) en vez de etiqueta o sha, y
        `jobs_sin_permisos`: nº de jobs sin `permissions` ni en el job ni en el workflow;
    (d) si `actionlint` (y `shellcheck`) están en el PATH, el nº de avisos por fichero, comparado con la misma línea base.
  La línea base (`motor/configuracion/lint_workflows_base.json`) guarda las cuentas medidas y es un TRINQUETE: la prueba falla
  si una cuenta sube y también si baja sin actualizar la base (la mejora queda fijada); un workflow nuevo empieza en 0.
USO: `python motor/herramientas/lint_workflows.py [--detalle]` informa; `--escribir-base` reescribe la base con lo medido (solo
  se permite si ninguna cuenta sube: la base nunca se sube desde aquí). La prueba es `pruebas/tests/test_lint_workflows.py`.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[2]
BASE = "motor/configuracion/lint_workflows_base.json"
METRICAS = ("inyeccion_run", "uses_sin_ref_fija", "jobs_sin_permisos")

RE_EXPRESION = re.compile(r"\$\{\{(.*?)\}\}", re.S)
# Origen que el atacante controla: evento del webhook, nombre de la rama de la PR o entradas del workflow.
RE_ORIGEN = re.compile(r"(?<![\w.\-])(?:github\.event\.|github\.head_ref\b|inputs\.)")
RAMAS = frozenset({"main", "master", "HEAD", "develop", "dev", "trunk", "latest"})
RE_AVISO = re.compile(r"^(?P<f>[^\s:][^:]*):(?P<l>\d+):(?P<c>\d+): (?P<m>.*) \[(?P<k>[\w-]+)\]$")


def _pares(nodo) -> list:
    """(clave, valor) de un nodo mapa; las claves son los textos YAML tal cual (`on` no se convierte en True)."""
    if isinstance(nodo, yaml.MappingNode):
        return [(k, v) for k, v in nodo.value if isinstance(k, yaml.ScalarNode)]
    return []


def _por_clave(nodo) -> dict:
    return {k.value: (k, v) for k, v in _pares(nodo)}


def _ref_no_fija(uses: str) -> bool:
    """`uses:` externo sin `@ref` o con una rama; las rutas locales y las imágenes `docker://` no cuentan."""
    if uses.startswith(("./", "docker://")):
        return False
    return "@" not in uses or uses.rsplit("@", 1)[1].strip() in RAMAS


def _expresiones_de_origen(script: str) -> list:
    return [e.strip() for e in RE_EXPRESION.findall(script) if RE_ORIGEN.search(e)]


def analizar_texto(texto: str, rel: str = "", tipo: str = "workflow") -> dict:
    """Mide un fichero. `tipo` es «workflow» o «accion» (acción compuesta). Devuelve errores, tres cuentas y el detalle."""
    res = {"errores": [], "inyeccion_run": 0, "uses_sin_ref_fija": 0, "jobs_sin_permisos": 0, "hallazgos": []}

    def hallazgo(metrica, nodo, detalle, job=""):
        res[metrica] += 1
        res["hallazgos"].append({"metrica": metrica, "fichero": rel, "linea": nodo.start_mark.line + 1, "job": job, "detalle": detalle})

    try:
        raiz = yaml.compose(texto)
        yaml.safe_load(texto)
    except yaml.YAMLError as e:
        res["errores"].append("YAML inválido: " + (str(e).strip().splitlines() or ["?"])[0])
        return res
    top = _por_clave(raiz)
    if not isinstance(raiz, yaml.MappingNode):
        res["errores"].append("YAML inválido: la raíz no es un mapa")
        return res

    def revisar_pasos(pasos, job):
        if not isinstance(pasos, yaml.SequenceNode):
            return
        for paso in pasos.value:
            p = _por_clave(paso)
            if "run" in p and isinstance(p["run"][1], yaml.ScalarNode):
                exprs = _expresiones_de_origen(p["run"][1].value)
                if exprs:
                    hallazgo("inyeccion_run", p["run"][0], "run con " + ", ".join(sorted(set(exprs))), job)
            if "uses" in p and isinstance(p["uses"][1], yaml.ScalarNode) and _ref_no_fija(p["uses"][1].value):
                hallazgo("uses_sin_ref_fija", p["uses"][0], "uses " + p["uses"][1].value, job)

    if tipo == "accion":
        if "runs" not in top:
            res["errores"].append("acción sin `runs`")
            return res
        revisar_pasos((_por_clave(top["runs"][1]).get("steps") or (None, None))[1], "(acción)")
        return res

    if "on" not in top:
        res["errores"].append("sin desencadenador (`on`)")
    jobs = top["jobs"][1] if "jobs" in top else None
    if not isinstance(jobs, yaml.MappingNode) or not jobs.value:
        res["errores"].append("sin `jobs`")
        return res
    for clave, job in _pares(jobs):
        j = _por_clave(job)
        if "permissions" not in top and "permissions" not in j:
            hallazgo("jobs_sin_permisos", clave, "job sin permissions (ni en el job ni en el workflow)", clave.value)
        if "uses" in j and isinstance(j["uses"][1], yaml.ScalarNode) and _ref_no_fija(j["uses"][1].value):
            hallazgo("uses_sin_ref_fija", j["uses"][0], "uses " + j["uses"][1].value, clave.value)
        revisar_pasos((j.get("steps") or (None, None))[1], clave.value)
    return res


def listar(raiz: Path = RAIZ) -> list:
    """Workflows y acciones compuestas, como (ruta relativa, tipo), en orden estable."""
    fuera = []
    for patron in ("*.yml", "*.yaml"):
        fuera += [(p, "workflow") for p in (raiz / ".github/workflows").glob(patron)]
        fuera += [(p, "accion") for p in (raiz / ".github/actions").glob("**/action." + patron[2:])]
    return sorted(((p.relative_to(raiz).as_posix(), t) for p, t in fuera))


def medir(raiz: Path = RAIZ) -> dict:
    """{ruta: resultado de `analizar_texto`} de todos los workflows y acciones del árbol."""
    return {rel: analizar_texto((raiz / rel).read_text(encoding="utf-8"), rel, tipo) for rel, tipo in listar(raiz)}


def _comparar_cuenta(etiqueta: str, n: int, tope: int, nuevo: bool) -> list:
    if n > tope:
        return [f"{etiqueta}: sube a {n} (base {tope})" + (" — fichero nuevo: debe empezar en 0" if nuevo else "")]
    if n < tope:
        return [f"{etiqueta}: baja a {n} (base {tope}): actualiza la base con --escribir-base para fijar la mejora"]
    return []


def comparar(medido: dict, base: dict) -> list:
    """Problemas de `medido` frente a la línea base `base` ({ruta: {métrica: n}}); lista vacía si coincide."""
    problemas = []
    for rel, m in sorted(medido.items()):
        problemas += [f"{rel}: {e}" for e in m["errores"]]
        b = base.get(rel, {})
        problemas += [f"{rel}: métrica desconocida en la base: {k}" for k in sorted(set(b) - set(METRICAS))]
        for k in METRICAS:
            problemas += _comparar_cuenta(f"{rel}: {k}", m[k], b.get(k, 0), rel not in base)
    problemas += [f"{rel}: está en la base pero ya no existe (quítalo de la base)" for rel in sorted(set(base) - set(medido))]
    return problemas


def cuentas(medido: dict) -> dict:
    """Forma de la base: solo los ficheros con alguna cuenta distinta de 0."""
    return {rel: {k: m[k] for k in METRICAS if m[k]} for rel, m in sorted(medido.items()) if any(m[k] for k in METRICAS)}


def parsear_actionlint(salida: str) -> dict:
    """{'actionlint': {ruta: n}, 'shellcheck': {ruta: n}} a partir de la salida de texto de actionlint (`ruta:l:c: mensaje [tipo]`)."""
    res = {"actionlint": {}, "shellcheck": {}}
    for linea in salida.splitlines():
        m = RE_AVISO.match(linea)
        if m:
            grupo = "shellcheck" if m["k"] == "shellcheck" else "actionlint"
            res[grupo][m["f"]] = res[grupo].get(m["f"], 0) + 1
    return res


def _version(cmd: list, patron: str) -> str:
    try:
        salida = subprocess.run(cmd, capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return ""
    m = re.search(patron, salida)
    return m.group(1) if m else ""


def ejecutar_actionlint(raiz: Path = RAIZ):
    """None si no hay `actionlint` en el PATH; si lo hay, versiones y avisos por fichero (shellcheck solo si también está)."""
    exe = shutil.which("actionlint")
    if not exe:
        return None
    sc = shutil.which("shellcheck")
    ficheros = [rel for rel, _ in listar(raiz) if rel.startswith(".github/workflows/")]
    cmd = [exe, "-no-color", "-pyflakes="] + ([] if sc else ["-shellcheck="]) + ficheros
    p = subprocess.run(cmd, cwd=raiz, capture_output=True, text=True, timeout=300)
    if p.returncode not in (0, 1):  # 1 = hay avisos; 2 y 3 = uso o fallo interno
        raise RuntimeError(f"actionlint terminó con código {p.returncode}: {p.stderr.strip()[:300]}")
    res = parsear_actionlint(p.stdout)
    return {"version": _version([exe, "-version"], r"(\d+\.\d+\.\d+)"), "avisos": res["actionlint"],
            "shellcheck": {"version": _version([sc, "--version"], r"version:\s*(\S+)"), "avisos": res["shellcheck"]} if sc else None}


def comparar_actionlint(medido: dict, base: dict) -> list:
    """Compara los avisos de actionlint (y de shellcheck si se midió) con la base; las versiones deben coincidir para que cuente."""
    problemas = []
    pares = [("actionlint", medido["avisos"], base.get("avisos", {}))]
    if medido.get("shellcheck"):
        pares.append(("shellcheck", medido["shellcheck"]["avisos"], (base.get("shellcheck") or {}).get("avisos", {})))
    for nombre, hallado, previsto in pares:
        for rel in sorted(set(hallado) | set(previsto)):
            problemas += _comparar_cuenta(f"{rel}: avisos de {nombre}", hallado.get(rel, 0), previsto.get(rel, 0), rel not in previsto)
    return problemas


def cargar_base(raiz: Path = RAIZ) -> dict:
    return json.loads((raiz / BASE).read_text(encoding="utf-8"))


def informe(medido: dict, detalle: bool) -> str:
    lineas = [f"{'fichero':58s} {'inyeccion_run':>13s} {'uses_sin_ref':>12s} {'jobs_sin_perm':>13s}"]
    for rel, m in sorted(medido.items()):
        lineas.append(f"{rel:58s} {m['inyeccion_run']:13d} {m['uses_sin_ref_fija']:12d} {m['jobs_sin_permisos']:13d}")
        if detalle:
            lineas += [f"    {h['fichero']}:{h['linea']}  [{h['metrica']}] {h['job']}: {h['detalle']}" for h in m["hallazgos"]]
    return "\n".join(lineas)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--raiz", type=Path, default=RAIZ)
    ap.add_argument("--detalle", action="store_true", help="lista cada hallazgo con fichero:línea")
    ap.add_argument("--escribir-base", action="store_true", help="reescribe la base con lo medido (solo si ninguna cuenta sube)")
    args = ap.parse_args(argv)
    medido = medir(args.raiz)
    print(informe(medido, args.detalle))
    base = cargar_base(args.raiz)
    problemas = comparar(medido, base["workflows"])
    if args.escribir_base:
        previsto = base["workflows"]
        subidas = [f"{rel}: {k}" for rel, m in medido.items() for k in METRICAS if m[k] > previsto.get(rel, {}).get(k, 0)]
        errores = [f"{rel}: {e}" for rel, m in medido.items() for e in m["errores"]]
        if subidas or errores:
            print("\nNo se escribe la base (la base nunca sube): " + "; ".join(subidas + errores), file=sys.stderr)
            return 1
        base["workflows"] = cuentas(medido)
        (args.raiz / BASE).write_text(json.dumps(base, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"\nBase escrita en {BASE}")
        return 0
    if problemas:
        print("\n" + "\n".join(problemas), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

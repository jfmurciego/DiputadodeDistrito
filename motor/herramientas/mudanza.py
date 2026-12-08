#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Herramienta de mudanza del repositorio (T-750, D-293, fase 1).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.6.0
NOMBRE DE VERSIÓN: Mudanza por mapa origen→destino
FECHA: 2026-12-08
ESTADO: candidato
CAMBIOS: 1.6.0 (T-762 4/4: legacy/ → archivo/legacy/): las reglas de `legacy/workflows/` valen también para
  `archivo/legacy/workflows/` (la ruta nueva de esas copias).
  1.5.0 (T-762 2/4: visor/v2 → web/visor/v2): el filtro `productos` de P90 solo añade `visor/v2/` y las reglas de
  literales solo respetan `"visor", "v2"` mientras `visor/v2` siga en `no_mover_prefijos`; con visor/v2 movido se reescriben
  como cualquier otra ruta; los reemplazos del mapa valen también para los `.js` de pruebas/tests (las líneas
  `mudanza:sitio` que suponían visor/v2 en la raíz). `sin_profundidad` vale también para ficheros movidos fuera de `profundidad_raiz`.
  1.4.0 (T-762, fase 3 de D-293: tests/ → pruebas/tests): `profundidad_raiz` del mapa (en esos orígenes solo se
  ajustan las formas que llegan a la RAÍZ desde el propio fichero: `__file__…parents[k]`, `Path(__file__)….parent.parent`,
  `__dirname, "../`, `require("../`; no un `.parents[n]` de otra variable, como `WF.parents[1]`) y `sin_profundidad` (ficheros movidos que no
  cambian un byte: fixtures, la huella N08 de Cáceres); con `pruebas/tests` en el mapa, el PYTHONPATH de workflows, `docker
  run` y Dockerfile lleva también `pruebas/` (el paquete sigue llamándose `tests`); `reescribir --solo GLOB` (acotado: tras
  fusionar, no reescribe todo el árbol); la marca `mudanza:vieja` en una línea conserva una ruta vieja a propósito (p. ej.
  RUTAS_PROTEGIDAS con la ruta vieja y la nueva). `refijar` solo toca copias de workflows (`jobs:`), solo con la mudanza en curso (`refijar_origenes`), y los sha256 que refija cuentan como mecánicos (`shas_refijados`). `reescribir` no añade `motor/` en `relativas_al_motor` (como `rutas_viejas`).
  1.3.0 (T-754 + T-750b2): une las dos 1.2.0 que salieron de la 1.1.0. De T-750b2 (docs/ → documentacion/ y archivo/docs/):
  `ajuste_profundidad` (scripts que suben a la raíz con `parents[k]`/`dirname`/`..` suben una más al pasar a `archivo/docs/`), cadenas
  `ROOT / "docs" / …` reescritas trozo a trozo, `RAIZ` entre las raíces conocidas, `.py`/`.sh` de docs con rutas reescritas,
  `nombres_no_en` y `reemplazos_workflows` del mapa y las rutas con `.` también en forma de regex. De T-754 (motor/): todo lo de su 1.2.0.
  1.2.0 (T-750b2): ver ANTERIOR. 1.2.0 (T-754 paso 2): `huellas --ref` y `base` comparan por NOMBRE LÓGICO (cada fichero de huella de la rama destino
  se busca en su ruta movida según `mover`): la mudanza del motor a motor/ no cuenta como cambio de huella y cualquier cambio de
  contenido, sí. Con el motor en motor/, la reescritura añade motor/ al PYTHONPATH de cada workflow (y de sus `docker run`) y del
  Dockerfile (`_pythonpath_motor`, idempotente), y `RAIZ` pasa a parents[2] (la herramienta vive en motor/herramientas).
  `base` separa además los `adaptados` (D-295: el diff respecto a lo que reproduce la mudanza se reduce a `raiz_motor`/`motor/` y la
  cabecera, con VERSIÓN subida por guion y sin copia en legacy/; `normalizar_adaptacion`) y `verificar` los comprueba (`comprobar_adaptados`).
  `relativas_al_motor` (mapa): en datos, herramientas y tests una ruta del motor relativa a motor/ no es ruta vieja; `blobs` exige que
  todo fichero movido a motor/ conserve su blob salvo las herramientas de la lista.
  1.1.0 (T-750b): `solo_hijos` (carpetas homónimas de claves de R2: `fuentes/`, `publicado/` solo se reescriben si la ruta sigue con un hijo LOCAL), `lineas_sin_tocar`
  (`prefijos_r2`, `s3://`), regla de RUTAS_ROBOT de P90, `generados`/`no_mecanicos`/`huellas` del mapa y `mudanza.py huellas`. Corrige el texto de 1.0.1: la guarda de un fichero listado que
  cambia después SIN subir VERSIÓN no es de máquina (GovernanceHeaders solo mira unos ficheros fijos y t545 solo las citas a `legacy/`): la hace cumplir la revisión (`veredicto`).
  1.0.1: la excepción R015 deja de ser un candado: un fichero de la lista cuyo sha256 ya no es el registrado (o que ya no existe) sale de la excepción y pasa a la regla
  normal (VERSIÓN + legacy, que hace cumplir la revisión, no un test), sin fallar `comprobar_lista`; esta solo falla si un fichero sigue registrado con su sha y no es reproducible, o si la lista y la base son
  incoherentes. El control de huellas contra la base pasa a `mudanza.py huellas [--ref REF]` (compara el árbol con la rama destino; lo corren las PR de mudanza), porque el sha fijo
  bloquearía cualquier cambio legítimo posterior del motor (T-754, fase 2).
  1.0.0: fichero nuevo.
MOTIVO: reorganizar la raíz en carpetas temáticas sin dejar rutas viejas y sin tocar lo que entra en las huellas
  M05/N08/motor2 ni las claves de R2 (`.claude/rules/huellas.md`).
ANTERIOR: legacy/herramientas/mudanza_v1.5.0_20261208.py
ANTERIOR (1.5.0): legacy/herramientas/mudanza_v1.4.0_20261208.py
ANTERIOR (1.4.0): legacy/herramientas/mudanza_v1.3.0_20261208.py
ANTERIOR (1.2.0 T-750b2): legacy/herramientas/mudanza_v1.2.0_t750b2_20261207.py
ANTERIOR (1.2.0 T-754): legacy/herramientas/mudanza_v1.2.0_t754_20261207.py
ANTERIOR (1.1.0): legacy/herramientas/mudanza_v1.1.0_20261207.py
USO:
  python herramientas/mudanza.py seco [--informe FICHERO]   informe de lo que cambiaría; no escribe nada
  python herramientas/mudanza.py aplicar                     `git mv` + reescritura de referencias (un solo commit lo hace quien llama)
  python herramientas/mudanza.py reescribir [--solo GLOB]   reescribe referencias sin mover (acotado a GLOB, repetible)
  python herramientas/mudanza.py verificar                   sale con 1 si queda una ruta vieja (lo usa tests/test_mudanza.py)
  python herramientas/mudanza.py huellas [--ref REF]         sale con 1 si cambia un fichero de huella respecto a REF (por defecto origin/main)
  python herramientas/mudanza.py blobs [--ref REF] [--arbol HEAD|:]  sale con 1 si un fichero movido a motor/ cambia de blob (salvo herramientas de la lista)
MAPA: herramientas/mudanza_mapa.json. Una referencia a un origen se reescribe solo si va seguida de `/` (ruta), o es un
  fichero de raíz con nombre propio, o es un literal de código (`ROOT / "visor"`, `Path("visor")`, `join(.., "visor")`) o una
  clave de YAML de ruta. Una ruta precedida de otra carpeta (`docs/x/visor/`) o de una URL no se toca. No se reescriben
  `no_reescribir` (historial, huellas) ni el contenido servido por el sitio (`contenido_sitio`).
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]  # T-754: vive en motor/herramientas; trabaja sobre el repositorio
MAPA = Path(__file__).with_name("mudanza_mapa.json")
MAPA_ACTIVO = MAPA  # `--mapa` lo sustituye (ajustes sobre un árbol ya mudado)
BINARIAS = (".gz", ".zip", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".parquet", ".gpkg", ".shp", ".dbf", ".shx",
            ".woff", ".woff2", ".ttf", ".xlsx", ".pbf", ".mbtiles", ".7z", ".tar", ".bz2", ".xz", ".webp", ".cpg", ".prj")


def cargar_mapa(ruta: Path | None = None) -> dict:
    ruta = ruta or MAPA_ACTIVO
    return json.loads(ruta.read_text(encoding="utf-8"))


def _git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=RAIZ, text=True)


def ficheros_versionados() -> list[str]:
    """Ficheros versionados; sin `.git` (imagen de CI), todo el árbol salvo caches y `.git`."""
    if (RAIZ / ".git").exists():
        return [f for f in _git("ls-files").split("\n") if f]
    return sorted(p.relative_to(RAIZ).as_posix() for p in RAIZ.rglob("*")
                  if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts)


def _coincide(rel: str, patrones: list[str]) -> bool:
    return any(fnmatch.fnmatchcase(rel, p) or fnmatch.fnmatchcase(rel, p.replace("/**/", "/")) or
               (p.endswith("/**") and rel.startswith(p[:-2])) for p in patrones)


def movimientos(mapa: dict, ficheros: list[str]) -> list[tuple[str, str]]:
    """Pares (origen, destino) de ficheros versionados, expandiendo carpetas y globs de raíz (menos `no_mover`)."""
    ficheros = [f for f in ficheros if not _coincide(f, mapa.get("no_mover", []))]
    pares = []
    for e in mapa["mover"]:
        o, d = e["origen"], e["destino"]
        for f in ficheros:
            if "/" not in o and "*" in o:
                if "/" not in f and fnmatch.fnmatchcase(f, o):
                    pares.append((f, d + f if d.endswith("/") else d))
            elif f == o:
                pares.append((f, d))
            elif f.startswith(o + "/"):
                pares.append((f, d + f[len(o):]))
    return pares


def origenes(mapa: dict, ficheros: list[str]) -> dict[str, str]:
    """Nombre de origen (carpeta o fichero de raíz) → destino de nivel superior."""
    res = {}
    for e in mapa["mover"]:
        o, d = e["origen"], e["destino"]
        if "*" in o:
            for f in ficheros:
                if "/" not in f and fnmatch.fnmatchcase(f, o):
                    res[f] = d + f if d.endswith("/") else d
        else:
            res[o] = d
            if "." in o:  # la misma ruta dentro de una regex (`docs/REGISTRO_DE_CAMBIOS\.md`)
                res[o.replace(".", "\\.")] = d.replace(".", "\\.")
    return res


def _regex(orig: dict[str, str]) -> re.Pattern:
    nombres = sorted(orig, key=len, reverse=True)
    alt = "|".join(re.escape(n) for n in nombres)
    return re.compile(r"(?<![\w.-])(?P<n>" + alt + r")(?P<s>/|(?![\w/-]))")


def _es_fichero_raiz(n: str, orig: dict) -> bool:
    return "." in n or n[:1].isupper() or n.startswith("docs/")  # ddd-local.sh, requirements*.lock, Dockerfile…; una ruta completa de docs/ no es prosa


_RE_URL_SITIO = re.compile(r"""(?:href|src|action|poster|srcset|content|rel|data-[\w-]+)\s*=\s*["']?$|url\(\s*["']?$|fetch\(\s*["'`]$|\.(?:href|src)\s*=\s*["'`]$|https?://\S*$""")


def _predecesor_ok(texto: str, ini: int, raices: list[str]) -> bool:
    """Si el origen va tras `/`, solo vale cuando esa barra cuelga de la raíz del repositorio.
    Una URL del sitio publicado (`href="visor/"`, `fetch("dashboard/x.json")`) no es una ruta del repositorio."""
    if _RE_URL_SITIO.search(texto[max(0, ini - 80):ini]):
        return False
    if ini == 0 or texto[ini - 1] != "/":
        return True
    m = re.search(r"([\w.${}-]*)$", texto[max(0, ini - 40):ini - 1])
    previo = (m.group(1) if m else "").strip("${}")
    return previo in raices  # una barra inicial (`"/visor/..."`) es URL absoluta del sitio, no ruta del repositorio


_NO_V2 = r"""(?!\s*[/,]\s*["']v2["'])"""
_RE_LITERAL_BARRA = re.compile(r"""(?<![\"'])(?<![\"']\s)(/\s*)(["'])(?P<n>{alt})\2(?!\s*[/,]\s*["']v2["'])""")
_RE_LITERAL_PATH = re.compile(r"""\b(?P<f>Path|PurePath|joinpath|join|glob|rglob|exists|is_dir|is_file|mkdir|read_text)\(\s*(?:[^()\n]*?,\s*)?(["'])(?P<n>{alt})\2(?!\s*[/,]\s*["']v2["'])""")
_RE_YAML_RUTA = re.compile(r"""(?m)^(?P<p>\s*(?:-\s+)?(?:working-directory|directory|context|file|path|cwd)\s*:\s*["']?)(?P<n>{alt})(?P<s>["']?\s*(?:#.*)?)$""")


def _marcada(m: re.Match) -> bool:
    t = m.string
    ini = t.rfind("\n", 0, m.start()) + 1
    fin = t.find("\n", m.end())
    linea = t[ini: fin if fin >= 0 else len(t)]
    return "mudanza:sitio" in linea or "mudanza:vieja" in linea


def reescribir(texto: str, rel: str, mapa: dict, orig: dict[str, str]) -> tuple[str, Counter]:
    """Texto con las rutas viejas sustituidas por las nuevas y el recuento por origen."""
    cuenta: Counter = Counter()
    # p. ej. `resultados/` en un script de estudio es la carpeta del propio estudio, no la de la raíz
    orig = {k: v for k, v in orig.items() if not _coincide(rel, mapa.get("nombres_no_en", {}).get(k, []))}
    if _coincide(rel, mapa.get("relativas_al_motor", [])):  # T-762: como `rutas_viejas`, una ruta del motor relativa a motor/ se queda
        orig = {k: v for k, v in orig.items() if v != f"motor/{k}"}
    raices = mapa["raices_conocidas"]
    rx = _regex(orig)
    solo = mapa.get("solo_hijos", {})
    alt = "|".join(re.escape(n) for n in sorted((n for n in orig if "." not in n and n not in solo), key=len, reverse=True))
    alt_hijos = {n: "|".join(re.escape(h) for h in hs) for n, hs in solo.items() if n in orig}

    def sub(m: re.Match) -> str:
        n = m.group("n")
        con_barra = m.group("s") == "/"
        if not con_barra and not _es_fichero_raiz(n, orig):
            return m.group(0)  # nombre suelto de carpeta: prosa o identificador; solo los literales de código
        if not _predecesor_ok(texto, m.start("n"), raices):
            return m.group(0)
        hijos = mapa.get("solo_hijos", {}).get(n)
        if hijos is not None:  # carpeta homónima de una clave de R2 (`fuentes/`, `publicado/`): solo se reescribe si la ruta sigue con un hijo LOCAL
            resto = texto[m.end("n") + 1:].replace("\\.", ".")  # también dentro de una regex (`catalogo_oficial\.yaml`)
            if not con_barra or not any(resto.startswith(h) and not re.match(r"[\w-]", resto[len(h): len(h) + 1] or " ") for h in hijos):
                return m.group(0)
        if con_barra and any(texto.startswith(q, m.start("n")) and not re.match(r"\w", texto[m.start("n") + len(q): m.start("n") + len(q) + 1] or " ")
                             for q in mapa.get("no_mover_prefijos", [])):
            return m.group(0)  # p. ej. `visor/v2`: se queda en la raíz hasta la fase 2
        ini_l = texto.rfind("\n", 0, m.start("n")) + 1
        fin_l = texto.find("\n", m.end("n"))
        linea = texto[ini_l: fin_l if fin_l >= 0 else len(texto)]
        if any(x in linea for x in mapa.get("lineas_sin_tocar", [])):
            return m.group(0)  # prefijos y URLs de R2 (`prefijos_r2`, `s3://`): son claves, no rutas del repositorio
        if "mudanza:sitio" in linea or "mudanza:vieja" in linea:
            return m.group(0)  # línea marcada: ruta del sitio publicado, no del repositorio
        cuenta[n] += 1
        return orig[n] + m.group("s")

    res = rx.sub(sub, texto)
    # lista de rutas de `git add` de P40: `datos_abiertos` suelto entre dos rutas (nombre de carpeta sin barra)
    res, k = re.subn(r"(datos/resultados )datos_abiertos( datos/composicion)", r"\1datos/abiertos\2", res)
    if k:
        cuenta["datos_abiertos (lista de rutas)"] += k
    if rel.endswith((".py", ".js", ".mjs", ".cjs")) and alt:
        def lit_barra(m: re.Match) -> str:
            if _marcada(m):
                return m.group(0)
            cuenta[m.group("n")] += 1
            return m.group(1) + m.group(2) + orig[m.group("n")] + m.group(2)

        def lit_path(m: re.Match) -> str:
            if _marcada(m):
                return m.group(0)
            cuenta[m.group("n")] += 1
            ini = m.start("n") - m.start()
            return m.group(0)[:ini] + orig[m.group("n")] + m.group(0)[ini + len(m.group("n")):]

        sin_v2 = "" if "visor/v2" in mapa.get("no_mover_prefijos", []) else None  # 1.5.0: visor/v2 ya se mueve
        pb, pp = _RE_LITERAL_BARRA.pattern.replace("{alt}", alt), _RE_LITERAL_PATH.pattern.replace("{alt}", alt)
        if sin_v2 is None:
            pb, pp = pb.replace(_NO_V2, ""), pp.replace(_NO_V2, "")
        res = re.sub(pb, lit_barra, res)
        res = re.sub(pp, lit_path, res)
        for nombre, hs in alt_hijos.items():  # `ROOT / "fuentes" / "catalogo_oficial.yaml"`: solo con un hijo local detrás
            sig = r"""(?=\s*[/,]\s*["'](?:""" + hs + r""")["'/.])"""
            res = re.sub(_RE_LITERAL_BARRA.pattern.replace("{alt}", re.escape(nombre)).replace(_NO_V2, sig), lit_barra, res)
            res = re.sub(_RE_LITERAL_PATH.pattern.replace("{alt}", re.escape(nombre)).replace(_NO_V2, sig), lit_path, res)
    if rel.startswith((".github/workflows/", "tests/fixtures/", "pruebas/tests/fixtures/", "legacy/workflows/",
                        "archivo/legacy/workflows/")) or (
            rel.startswith("pruebas/tests/") and rel.endswith((".py", ".js"))):  # T-762: legacy/workflows (≡ main + reescritura) y los tests que citan el workflow
        for r in mapa.get("reemplazos_workflows", []):
            if rel.startswith(("legacy/workflows/", "archivo/legacy/workflows/", "pruebas/tests/")) and not rel.startswith("pruebas/tests/fixtures/") \
                    and not r.get("tambien_legacy"):
                continue  # solo los reemplazos marcados `tambien_legacy` (T-762); los anteriores nunca se aplicaron allí
            # filtros de rutas con regex que la reescritura por prefijos no alcanza (docs/ ya no es una sola carpeta)
            if r["buscar"] in res:
                res = res.replace(r["buscar"], r["por"])
                cuenta["reemplazo: " + r["buscar"][:30]] += 1
    if rel.startswith((".github/workflows/", "tests/fixtures/", "pruebas/tests/fixtures/")) and not mapa.get("_refijar"):
        # RUTAS_ROBOT de P90: la carpeta local `publicado/` (no la clave de R2) pasa a `datos/publicado/`
        res, k = re.subn(r"(\|)(?<!datos/)publicado/\.\+\\\.json", r"\1datos/publicado/.+\\.json", res)
        if k:
            cuenta["publicado (RUTAS_ROBOT)"] += k
        # `visor/v2/` se queda en la raíz y se publica: el filtro de productos públicos debe seguir viéndolo
        res, k = re.subn(r"(productos='\^\(web/visor/\|)(?!visor/v2/)", r"\1visor/v2/|", res) \
            if "visor/v2" in mapa.get("no_mover_prefijos", []) else (res, 0)
        if k:
            cuenta["filtro productos (+visor/v2/)"] += k
    if rel.startswith(".github/workflows/") and rel.endswith((".yml", ".yaml")) and "Dockerfile" in orig and not mapa.get("_refijar"):
        res, k = re.subn(r"(?m)^(\s*)context: \.\n(?!\s*file:)", lambda m: f"{m.group(1)}context: .\n{m.group(1)}file: {orig['Dockerfile']}\n", res)
        res, k2 = re.subn(r"docker build (?!-f)(--pull )?", lambda m: f"docker build -f {orig['Dockerfile']} " + (m.group(1) or ""), res)
        if k + k2:
            cuenta["Dockerfile (-f / file:)"] += k + k2
    if any(e["destino"].startswith("motor/") for e in mapa["mover"]):  # T-754: los paquetes del motor viven en motor/
        res = _pythonpath_motor(res, rel, cuenta)
    if any(e["destino"] == "pruebas/tests" for e in mapa["mover"]):  # T-762: el paquete `tests` vive en pruebas/
        res = _pythonpath_pruebas(res, rel, cuenta)
    if rel.endswith(".py") and any(k.startswith("docs/") for k in orig):
        docs_map = {k: v for k, v in orig.items() if k.startswith("docs/")}

        def cadena_docs(m: re.Match) -> str:
            """`ROOT / "docs" / "ESTUDIOS" / "T64_x" / "f.csv"` → `ROOT / "archivo" / "docs" / "ESTUDIOS" / "T64_x" / "f.csv"` (el prefijo más largo del mapa)."""
            if _marcada(m):
                return m.group(0)
            partes = ["docs"] + re.findall(r"""["']([^"'/\n]+)["']""", m.group("cadena"))
            for n in range(len(partes), 1, -1):
                clave = "/".join(partes[:n])
                if clave in docs_map:
                    cuenta["docs (cadena de literales)"] += 1
                    resto = "".join(f' / "{x}"' for x in partes[n:])
                    destino = " / ".join(f'"{x}"' for x in docs_map[clave].split("/"))  # trozo a trozo: sigue siendo una ruta compuesta
                    return f'{m.group(1)}{destino}{resto}'
            return m.group(0)

        res = re.sub(r"""(?<![\"'])(?<![\"']\s)(/\s*)["']docs["'](?P<cadena>(?:\s*/\s*["'][^"'/\n]+["'])+)""", cadena_docs, res)
    if rel.endswith(".py"):
        for viejo, nuevo in mapa.get("modulos_python", {}).items():
            res, k = re.subn(r"(?m)^(\s*(?:from|import)\s+)" + re.escape(viejo) + r"(?=[\s.])", lambda m: m.group(1) + nuevo, res)
            if k:
                cuenta[viejo + " (import)"] += k
            res, k = re.subn(r"""(["'])""" + re.escape(viejo) + r"""\.(?=\w)""", lambda m: m.group(1) + nuevo + ".", res)
            if k:
                cuenta[viejo + " (cadena punteada)"] += k
    if rel.endswith((".yml", ".yaml")) and alt:
        def yaml_ruta(m: re.Match) -> str:
            cuenta[m.group("n")] += 1
            return m.group("p") + orig[m.group("n")] + m.group("s")

        res = re.sub(_RE_YAML_RUTA.pattern.replace("{alt}", alt), yaml_ruta, res)
    return res, cuenta


_PP_WS = "PYTHONPATH: ${{ github.workspace }}"


def _pythonpath_motor(res: str, rel: str, cuenta: Counter) -> str:
    """T-754: con ddd_core, ddd_motor2 y herramientas dentro de motor/, todo proceso de Python necesita motor/ en sys.path.
    Workflows: PYTHONPATH de workflow (`env:` de primer nivel) = <workspace>/motor; los PYTHONPATH de job o paso que eran
    el workspace lo anteponen; `docker run -e PYTHONPATH=/app/x` antepone /app/motor. Dockerfile: ENV PYTHONPATH=/app/motor.
    Idempotente."""
    if rel.startswith((".github/workflows/", "tests/fixtures/", "pruebas/tests/fixtures/")) and rel.endswith((".yml", ".yaml")) \
            and re.search(r"(?m)^jobs:", res):
        if not re.search(r"(?m)^  PYTHONPATH: \$\{\{ github\.workspace \}\}/motor(?::.*)?$", res):
            if re.search(r"(?m)^env:\n", res):
                res = re.sub(r"(?m)^env:\n", "env:\n  " + _PP_WS + "/motor\n", res, count=1)
            else:
                res = re.sub(r"(?m)^jobs:", "env:\n  " + _PP_WS + "/motor\n\njobs:", res, count=1)
            cuenta["PYTHONPATH (workflow)"] += 1
        res, k = re.subn(r"(?m)^(\s+)PYTHONPATH: \$\{\{ github\.workspace \}\}$",
                         lambda m: m.group(1) + _PP_WS + "/motor:${{ github.workspace }}", res)
        res, k2 = re.subn(r"-e PYTHONPATH=/app/(?!motor)", "-e PYTHONPATH=/app/motor:/app/", res)
        if k + k2:
            cuenta["PYTHONPATH (job/docker)"] += k + k2
    if rel == "operacion/Dockerfile" and "PYTHONPATH=/app/motor" not in res:
        res, k = re.subn(r"(?m)^(ENV PYTHONDONTWRITEBYTECODE=1[^\n]*)$", r"\1 PYTHONPATH=/app/motor", res, count=1)
        if k:
            cuenta["PYTHONPATH (Dockerfile)"] += k
    return res


def _pythonpath_pruebas(res: str, rel: str, cuenta: Counter) -> str:
    """T-762: con tests/ en pruebas/tests, `python -m unittest tests.x` y `from tests import` necesitan pruebas/ en sys.path:
    se añade tras motor/ en el PYTHONPATH del workflow, en `docker run -e PYTHONPATH=/app/motor…` y en el Dockerfile. Idempotente."""
    if rel.startswith((".github/workflows/", "tests/fixtures/", "pruebas/tests/fixtures/")) and rel.endswith((".yml", ".yaml")):
        res, k = re.subn(r"(?m)^(  PYTHONPATH: \$\{\{ github\.workspace \}\}/motor)$", r"\1:${{ github.workspace }}/pruebas", res)
        res, k2 = re.subn(r"-e PYTHONPATH=/app/motor(?!:/app/pruebas[:\s])", "-e PYTHONPATH=/app/motor:/app/pruebas", res)
        if k + k2:
            cuenta["PYTHONPATH (pruebas)"] += k + k2
    if rel == "operacion/Dockerfile" and "PYTHONPATH=/app/motor:/app/pruebas" not in res:
        res, k = re.subn(r"PYTHONPATH=/app/motor\b", "PYTHONPATH=/app/motor:/app/pruebas", res, count=1)
        if k:
            cuenta["PYTHONPATH (Dockerfile pruebas)"] += k
    return res


def ajuste_raiz(texto: str, extra: int) -> str:
    """T-762 (`profundidad_raiz`): sube `extra` carpetas más solo donde el fichero llega a la raíz desde sí mismo."""
    if extra <= 0:
        return texto

    def fuera_de_cadena(m: re.Match) -> bool:  # `'R = Path(__file__)…parents[3]'` dentro de una cadena es un dato, no código
        previo = m.string[m.string.rfind("\n", 0, m.start()) + 1: m.start()]
        return previo.count('"') % 2 == 0 and previo.count("'") % 2 == 0

    def sub(patron: str, f, t: str) -> str:
        return re.sub(patron, lambda m: f(m) if fuera_de_cadena(m) else m.group(0), t)

    res = sub(r"((?<![\w.])__file__[^\n]*?\.parents\[)(\d+)\]", lambda m: f"{m.group(1)}{int(m.group(2)) + extra}]", texto)
    res = sub(r"(Path\(__file__\)(?:\.resolve\(\))?(?:\.absolute\(\))?)((?:\.parent)+)",
                 lambda m: m.group(1) + m.group(2) + ".parent" * extra if m.group(2).count(".parent") >= 2 else m.group(0), res)
    res = sub(r"""(__dirname,\s*["'])((?:\.\./)*\.\.)(?=["'/])""", lambda m: m.group(1) + m.group(2) + "/.." * extra, res)
    res = sub(r"""(\brequire\(\s*["'])((?:\.\./)+)""", lambda m: m.group(1) + m.group(2) + "../" * extra, res)
    return res


def profundidad_extra(origen: str, destino: str) -> int:
    return destino.count("/") - origen.count("/")


def ajuste_profundidad(texto: str, origen: str, destino: str) -> str:
    """Un script que sube N carpetas desde su sitio hasta la raíz sube una más si el destino es una carpeta más profunda
    (`docs/X/s.py` → `archivo/docs/X/s.py`): solo se tocan las formas que llegan a la RAÍZ (`__file__...parents[k-1]`,
    `OUT.parents[k-2]` con OUT = carpeta del script, `dirname "$0"/../..`, `join(dirname(__file__), "..", ...)`)."""
    extra = profundidad_extra(origen, destino)
    if extra <= 0 or not origen.endswith((".py", ".sh")):
        return texto
    k = origen.count("/") + 1
    res = re.sub(r"(__file__[^\n]*?\.parents\[)" + str(k - 1) + r"\]", lambda m: f"{m.group(1)}{k - 1 + extra}]", texto)
    res = re.sub(r"\b((?:OUT|HERE|AQUI)\.parents\[)" + str(k - 2) + r"\]", lambda m: f"{m.group(1)}{k - 2 + extra}]", res)
    res = re.sub(r'(dirname "\$0"\)/)((?:\.\./){' + str(k - 2) + r'}\.\.)', lambda m: m.group(1) + m.group(2) + "/.." * extra, res)
    res = re.sub(r'(os\.path\.dirname\(__file__\)(?:\))?, )((?:"\.\.", ){' + str(k - 2) + r'}"\.\.")', lambda m: m.group(1) + m.group(2) + ', ".."' * extra, res)
    return res


def _profundidad(texto: str, origen: str, destino: str, mapa: dict) -> str:
    if _coincide(origen, mapa.get("profundidad_raiz", [])):
        return ajuste_raiz(texto, profundidad_extra(origen, destino)) if origen.endswith((".py", ".js", ".sh")) else texto
    return ajuste_profundidad(texto, origen, destino)


def _exento(rel: str, mapa: dict) -> bool:
    return _coincide(rel, mapa["no_reescribir"]) and not _coincide(rel, mapa.get("no_reescribir_excepto", []))


def _sitio(rel_nuevo: str, mapa: dict) -> bool:
    return _coincide(rel_nuevo, mapa["contenido_sitio"])


def _leer(ruta: Path) -> str | None:
    if ruta.suffix.lower() in BINARIAS or not ruta.is_file():
        return None
    try:
        return ruta.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return None


def planificar(mapa: dict, trabajo: Path = RAIZ) -> dict:
    ficheros = ficheros_versionados()
    pares = movimientos(mapa, ficheros)
    nuevo_de = dict(pares)
    existentes = set(ficheros)
    choques = [nf for _f, nf in pares if nf in existentes]
    if choques:
        raise SystemExit("el destino ya existe: " + ", ".join(choques[:5]))
    orig = origenes(mapa, ficheros)
    cambios: dict[str, tuple[str, Counter]] = {}
    for f in ficheros:
        rel_nuevo = nuevo_de.get(f, f)
        if _exento(f, mapa) or _sitio(rel_nuevo, mapa):
            t = _leer(trabajo / f) if f in nuevo_de and not _coincide(f, mapa.get("sin_profundidad", [])) else None
            if t is not None and (nt := _profundidad(t, f, rel_nuevo, mapa)) != t:
                cambios[f] = (nt, Counter({"profundidad": 1}))
            continue
        t = _leer(trabajo / f)
        if t is None:
            continue
        nt, c = reescribir(t, rel_nuevo, mapa, orig)
        if f in nuevo_de and _coincide(f, mapa.get("profundidad_raiz", [])):
            if not _coincide(f, mapa.get("sin_profundidad", [])) and (nt2 := ajuste_raiz(nt, profundidad_extra(f, rel_nuevo))) != nt:
                nt = nt2
                c["profundidad (raíz)"] += 1
        elif f in nuevo_de and rel_nuevo.endswith(".py"):
            extra = profundidad_extra(f, rel_nuevo)
            if extra:
                nt, k = re.subn(r"\.parents\[(\d+)\]", lambda m: f".parents[{int(m.group(1)) + extra}]", nt)
                if k:
                    c["parents[]"] += k
        if nt != t:
            cambios[f] = (nt, c)
    return {"pares": pares, "orig": orig, "cambios": cambios}


def _avisos(plan: dict, mapa: dict) -> list[str]:
    av = []
    nuevo_de = dict(plan["pares"])
    for f, nf in nuevo_de.items():
        if not nf.endswith((".py", ".sh")):
            continue
        t = _leer(RAIZ / f) or ""
        if re.search(r"\.parent\.parent|dirname\(.*dirname|cd \"?\$\(dirname|\.\./", t):
            av.append(f"{nf}: cadena `.parent`/`dirname`/`../` que depende de la profundidad; revisar a mano")
    return av


def cmd_seco(args) -> int:
    mapa = cargar_mapa()
    plan = planificar(mapa)
    por_destino = Counter(d.split("/")[0] + "/" if "/" in d else "(raíz)" for _, d in plan["pares"])
    sal = ["# Prueba en seco de la mudanza", "", f"- ficheros que se mueven: {len(plan['pares'])}",
           f"- ficheros cuyo contenido cambia: {len(plan['cambios'])}", f"- referencias reescritas: {sum(sum(c.values()) for _, c in plan['cambios'].values())}",
           "", "## Movimientos por carpeta de destino"]
    sal += [f"- {k}: {v}" for k, v in sorted(por_destino.items())]
    sal += ["", "## Referencias por origen"]
    tot: Counter = Counter()
    for _, c in plan["cambios"].values():
        tot.update(c)
    sal += [f"- {k} → {plan['orig'].get(k, '(profundidad)')}: {v}" for k, v in sorted(tot.items())]
    sal += ["", "## Se quedan en la raíz (huellas / R2)"] + [f"- {k}: {v}" for k, v in mapa["se_quedan"].items()]
    sal += ["", "## Avisos a revisar a mano"] + [f"- {a}" for a in _avisos(plan, mapa)]
    sal += ["", "## Ficheros que cambian"] + [f"- {f}: {dict(c)}" for f, (_, c) in sorted(plan["cambios"].items())]
    texto = "\n".join(sal) + "\n"
    if args.informe:
        Path(args.informe).write_text(texto, encoding="utf-8")
    else:
        sys.stdout.write(texto)
    return 0


def mapa_refijar(mapa: dict, orig: dict[str, str]) -> tuple[dict, dict[str, str]]:
    """T-762: las copias congeladas de workflows solo reciben la mudanza EN CURSO (`refijar_origenes`): las reglas de fases
    anteriores (motor/, PYTHONPATH, filtros de P90) no se les aplicaron en main y no se les aplican ahora."""
    solo = mapa.get("refijar_origenes")
    if solo is None:
        return mapa, orig
    m = dict(mapa)
    m["mover"] = [e for e in mapa["mover"] if e["origen"] in solo]
    m["reemplazos_workflows"] = [r for r in mapa.get("reemplazos_workflows", []) if r.get("tambien_legacy")]
    m["_refijar"] = True
    return m, {k: v for k, v in orig.items() if k in solo}


def refijar_fixtures(mapa: dict) -> int:
    """Copias congeladas de workflows de `tests/fixtures`: se reescriben y se actualiza el sha256 que las fija en los tests."""
    import hashlib
    mapa, orig = mapa_refijar(mapa, origenes(mapa, ficheros_versionados()))
    cambios: dict[str, str] = {}
    for f in ficheros_versionados():
        if not (f.startswith(("tests/fixtures/", "pruebas/tests/fixtures/")) and f.endswith((".yml", ".yaml"))) or "/raiz_congelada" in f:
            continue
        t = _leer(RAIZ / f)
        if t is None or not re.search(r"(?m)^jobs:", t):
            continue  # T-762: solo copias de workflows; contratos y catálogos congelados no se tocan (sha256 fijado)
        nt, _ = reescribir(t, ".github/workflows/" + Path(f).name, mapa, orig)
        if nt != t:
            cambios[hashlib.sha256(t.encode("utf-8")).hexdigest()] = hashlib.sha256(nt.encode("utf-8")).hexdigest()
            (RAIZ / f).write_text(nt, encoding="utf-8", newline="")
    for f in ficheros_versionados():
        if f.startswith(("tests/", "pruebas/tests/")) and f.endswith((".py", ".json", ".tsv", ".txt")) and "/fixtures/raiz_congelada" not in f:
            t = _leer(RAIZ / f)
            if t and any(v in t for v in cambios):
                for viejo, nuevo in cambios.items():
                    t = t.replace(viejo, nuevo)
                (RAIZ / f).write_text(t, encoding="utf-8", newline="")
    return len(cambios)


def overlay_raiz_congelada(base: str = "origin/main") -> int:
    """Ficheros de las zonas de estado que la mudanza reescribe y que la raíz congelada de aee8215e espera con su sha256 viejo:
    se guarda su versión anterior en el overlay del fixture (solo si casa con el manifiesto)."""
    import hashlib
    fix = RAIZ / ("pruebas/tests" if (RAIZ / "pruebas/tests").is_dir() else "tests") / "fixtures/raiz_congelada_aee8215e"
    manifiesto = json.loads((fix / "MANIFEST.json").read_text(encoding="utf-8"))
    files = manifiesto.get("files", manifiesto)
    n = 0
    for rel, sha in files.items():
        if not isinstance(sha, str) or not (RAIZ / rel).is_file():
            continue
        if hashlib.sha256((RAIZ / rel).read_bytes()).hexdigest() == sha or (fix / "overlay" / rel).is_file():
            continue
        try:
            viejo = subprocess.check_output(["git", "show", f"{base}:{rel}"], cwd=RAIZ)
        except subprocess.CalledProcessError:
            continue
        if hashlib.sha256(viejo).hexdigest() == sha:
            (fix / "overlay" / rel).parent.mkdir(parents=True, exist_ok=True)
            (fix / "overlay" / rel).write_bytes(viejo)
            n += 1
    return n


LISTA = Path(__file__).with_name("mudanza_ficheros_reescritos.txt")
BASE = Path(__file__).with_name("mudanza_base.json")


def shas_refijados(commit: str, mapa: dict, orig: dict[str, str], raiz: Path = RAIZ) -> dict[str, str]:
    """T-762: sha256 viejo → nuevo de las copias de workflows de las fixtures que `refijar` reescribe a partir de `commit`
    (los tests que las fijan cambian solo en esos sha256: reescritura mecánica)."""
    import hashlib
    mapa, orig = mapa_refijar(mapa, orig)
    res = {}
    for ruta in subprocess.check_output(["git", "ls-tree", "-r", "--name-only", commit], cwd=raiz, text=True).split("\n"):
        if not (ruta.startswith(("tests/fixtures/", "pruebas/tests/fixtures/")) and ruta.endswith((".yml", ".yaml"))) or "/raiz_congelada" in ruta:
            continue
        try:
            t = subprocess.check_output(["git", "show", f"{commit}:{ruta}"], cwd=raiz).decode("utf-8")
        except (subprocess.CalledProcessError, UnicodeDecodeError):
            continue
        if not re.search(r"(?m)^jobs:", t):
            continue
        nt = reescribir(t, ".github/workflows/" + Path(ruta).name, mapa, orig)[0]
        if nt != t:
            res[hashlib.sha256(t.encode("utf-8")).hexdigest()] = hashlib.sha256(nt.encode("utf-8")).hexdigest()
    return res


def reproduce(viejo: str, ruta_vieja: str, ruta_nueva: str, mapa: dict, orig: dict[str, str],
              refijados: dict[str, str] | None = None) -> str:
    """Lo que la mudanza escribe en `ruta_nueva` a partir del contenido de `ruta_vieja` (reescritura de rutas y nada más)."""
    texto = _reproduce(viejo, ruta_vieja, ruta_nueva, mapa, orig)
    if refijados and ruta_nueva.startswith(("tests/", "pruebas/tests/")) and "/fixtures/" not in ruta_nueva \
            and ruta_nueva.endswith((".py", ".json", ".tsv", ".txt")):
        for a, b in refijados.items():
            texto = texto.replace(a, b)
    return texto


def _reproduce(viejo: str, ruta_vieja: str, ruta_nueva: str, mapa: dict, orig: dict[str, str]) -> str:
    if "/raiz_congelada" not in ruta_nueva and ruta_nueva.startswith(("tests/fixtures/", "pruebas/tests/fixtures/")) and ruta_nueva.endswith((".yml", ".yaml")) \
            and re.search(r"(?m)^jobs:", viejo):
        return reescribir(viejo, ".github/workflows/" + Path(ruta_nueva).name, *mapa_refijar(mapa, orig))[0]  # `refijar`
    texto = viejo if _exento(ruta_vieja, mapa) else reescribir(viejo, ruta_nueva, mapa, orig)[0]
    if _exento(ruta_vieja, mapa):
        if ruta_vieja == ruta_nueva or _coincide(ruta_vieja, mapa.get("sin_profundidad", [])):
            return texto
        return _profundidad(texto, ruta_vieja, ruta_nueva, mapa)
    if ruta_vieja != ruta_nueva and _coincide(ruta_vieja, mapa.get("profundidad_raiz", [])):
        return texto if _coincide(ruta_vieja, mapa.get("sin_profundidad", [])) else ajuste_raiz(texto, profundidad_extra(ruta_vieja, ruta_nueva))
    if ruta_vieja != ruta_nueva and ruta_nueva.endswith(".py"):
        extra = profundidad_extra(ruta_vieja, ruta_nueva)
        texto = re.sub(r"\.parents\[(\d+)\]", lambda m: f".parents[{int(m.group(1)) + extra}]", texto)
    return texto


def comprobar_lista(raiz: Path = RAIZ, lista: Path = LISTA, base: Path = BASE, mapa: dict | None = None) -> list[str]:
    """Fallos de la excepción de gobernanza R015: un fichero eximido debe ser EXACTAMENTE lo que la mudanza reproduce desde su versión base.
    La excepción NO es un candado (T-750): un fichero cambiado (o borrado) después de la mudanza deja de estar exento y pasa a la regla normal de
    gobernanza (VERSIÓN + legacy; la hace cumplir la revisión, ningún test lo comprueba fichero a fichero); solo falla un fichero que sigue registrado con su sha256 y no es reproducible desde su versión base (con `.git` y el commit base), o
    una lista incoherente con la base."""
    import hashlib
    mapa = mapa or cargar_mapa()
    datos = json.loads(base.read_text(encoding="utf-8"))
    nombres = lista.read_text(encoding="utf-8").split()
    fallos = []
    if sorted(nombres) != sorted(datos["ficheros"]):
        fallos.append("la lista y mudanza_base.json no coinciden")
    orig = origenes(mapa, list(datos["ficheros"]) + [e["origen"] for e in datos["ficheros"].values()])
    con_git = (raiz / ".git").exists() and subprocess.call(["git", "cat-file", "-e", datos["commit_base"] + "^{commit}"], cwd=raiz,
                                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0
    refijados = shas_refijados(datos["commit_base"], mapa, orig, raiz) if con_git else {}
    for ruta, info in sorted(datos["ficheros"].items()):
        f = raiz / ruta
        if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest() != info["sha256"]:
            continue  # borrado o cambiado después de la mudanza: ya no está exento, lo juzga la regla normal (VERSIÓN + legacy)
        if con_git:
            viejo = subprocess.check_output(["git", "show", f"{datos['commit_base']}:{info['origen']}"], cwd=raiz).decode("utf-8")
            if reproduce(viejo, info["origen"], ruta, mapa, orig, refijados) != f.read_text(encoding="utf-8"):
                fallos.append(f"{ruta}: no es solo reescritura de rutas respecto a {datos['commit_base'][:8]}")
    return fallos


MOTIVO_ADAPTADO = "D-295: rutas de datos resueltas contra motor/ (raiz_motor)"
_NORMALIZAR = [
    (re.compile(r"[ \t]*#[^\n]*T-754[^\n]*"), ""),  # comentario de la adaptación
    (re.compile(r"raiz_motor\(([^()]*)\)"), r"\1"),
    (re.compile(r"\s*/\s*[\"']motor[\"']"), ""),
    (re.compile(r"(?<![\w.-])motor/"), ""),
    (re.compile(r"\.parents\[\d+\]"), ".parents[]"),
    (re.compile(r"\bparents=True,\s*"), ""),
    (re.compile(r"\(parents=True\)"), "()"),
]
_LINEA_FUERA = re.compile(r"^\s*(from (herramientas\.)?rutas_logicas import raiz_motor\b.*|.*_t754\b.*|\W*(VERSIÓN|Versión|VERSION|FECHA|Fecha)\b.*|.*D-295.*|)$")


def normalizar_adaptacion(texto: str) -> list[str]:
    """Texto sin lo que una adaptación D-295 puede cambiar: `raiz_motor(x)`, `motor/`, `/ "motor"`, la profundidad de
    `parents[n]`, `mkdir(parents=True)`, la cabecera (VERSIÓN, FECHA, la línea D-295) y los comentarios T-754. Las líneas
    consecutivas iguales cuentan una vez (una ruta añadida a sys.path junto a la que había)."""
    for patron, sust in _NORMALIZAR:
        texto = patron.sub(sust, texto)
    salida: list[str] = []
    for linea in texto.split("\n"):
        linea = linea.rstrip()
        if _LINEA_FUERA.match(linea) or (salida and salida[-1] == linea):
            continue
        salida.append(linea)
    return salida


def es_adaptacion(reproducido: str, actual: str) -> bool:
    """¿El fichero actual difiere de lo que reproduce la mudanza solo en una adaptación D-295 (ver `normalizar_adaptacion`)?"""
    return normalizar_adaptacion(reproducido) == normalizar_adaptacion(actual)


def comprobar_adaptados(raiz: Path = RAIZ, base: Path = BASE, mapa: dict | None = None) -> list[str]:
    """Fallos de la lista `adaptados` de la base (T-754, gobernanza del Planificador 07-12): cada fichero listado difiere de lo que
    reproduce la mudanza desde su versión base solo en `raiz_motor`/`motor/` y la cabecera, y lleva el CAMBIOS D-295. Sin `.git`
    o sin el commit base (imagen de CI) solo comprueba la cabecera."""
    mapa = mapa or cargar_mapa()
    datos = json.loads(base.read_text(encoding="utf-8"))
    adaptados = datos.get("adaptados", {})
    orig = origenes(mapa, list(adaptados) + [e["origen"] for e in adaptados.values()])
    con_git = (raiz / ".git").exists() and subprocess.call(["git", "cat-file", "-e", datos["commit_base"] + "^{commit}"], cwd=raiz,
                                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0
    fallos = []
    for ruta, info in sorted(adaptados.items()):
        f = raiz / ruta
        if not f.is_file():
            fallos.append(f"{ruta}: adaptado y no existe")
            continue
        actual = f.read_text(encoding="utf-8")
        if info.get("motivo") != MOTIVO_ADAPTADO or MOTIVO_ADAPTADO not in actual:
            fallos.append(f"{ruta}: sin el CAMBIOS «{MOTIVO_ADAPTADO}»")
        if con_git:
            viejo = subprocess.check_output(["git", "show", f"{datos['commit_base']}:{info['origen']}"], cwd=raiz).decode("utf-8")
            if not es_adaptacion(reproduce(viejo, info["origen"], ruta, mapa, orig), actual):
                fallos.append(f"{ruta}: el diff no se reduce a raiz_motor/motor/ y la cabecera")
    return fallos


def comprobar_huellas(raiz: Path = RAIZ, base: Path = BASE) -> list[str]:
    """Fase 1 de D-293: NADA de lo que entra en las huellas M04/M05/motor2/N08 cambia (contenido y ruta) respecto a la base."""
    import hashlib
    datos = json.loads(base.read_text(encoding="utf-8"))
    fallos = []
    for ruta, sha in sorted(datos.get("huellas", {}).items()):
        f = raiz / ruta
        if not f.is_file():
            fallos.append(f"huella: {ruta} ya no existe en su ruta")
        elif hashlib.sha256(f.read_bytes()).hexdigest() != sha:
            fallos.append(f"huella: {ruta} cambia respecto a la base")
    if not datos.get("huellas"):
        fallos.append("huella: mudanza_base.json no trae ficheros de huella")
    return fallos


def _ficheros_de_huella(commit: str, patrones: list[str]) -> dict[str, str]:
    import hashlib
    res = {}
    for ruta in _git("ls-tree", "-r", "--name-only", commit).split("\n"):
        if ruta and "__pycache__" not in ruta and any(fnmatch.fnmatchcase(ruta, p) for p in patrones):
            res[ruta] = hashlib.sha256(subprocess.check_output(["git", "show", f"{commit}:{ruta}"], cwd=RAIZ)).hexdigest()
    return res


def cmd_base(args) -> int:
    """Fija la lista R015: los ficheros cuyo contenido es exactamente lo que la mudanza reproduce desde `--ref` (por defecto origin/main)."""
    import hashlib
    ref = args.ref
    commit = subprocess.check_output(["git", "rev-parse", ref], cwd=RAIZ, text=True).strip()
    mapa = cargar_mapa()
    orig = origenes(mapa, ficheros_versionados())
    ficheros: dict[str, dict] = {}
    no_mec = set()
    adaptados: dict[str, dict] = {}
    # T-754: pares por el mapa de la mudanza (nombre lógico), no por la detección de renombrados de git: un fichero idéntico
    # copiado a legacy/ se llevaba el emparejamiento y la herramienta movida y adaptada salía como «añadida».
    viejo_arbol, nuevo_arbol = _arbol(commit), _arbol("HEAD")
    movido = dict(movimientos(mapa, list(viejo_arbol)))
    refijados = shas_refijados(commit, mapa, orig)
    pares_cambiados = [(o, movido.get(o, o)) for o, b in sorted(viejo_arbol.items())
                       if movido.get(o, o) in nuevo_arbol and nuevo_arbol[movido.get(o, o)] != b]
    for viejo, nuevo in pares_cambiados:
        if nuevo.startswith(("herramientas/mudanza", "motor/herramientas/mudanza", "tests/test_mudanza", "pruebas/tests/test_mudanza", "docs/registro/", "documentacion/registro/")):
            continue
        if _coincide(nuevo, mapa.get("generados", [])):
            continue  # salida regenerada por jobs/robots: no se fija por sha256 ni entra en la lista
        try:
            texto = subprocess.check_output(["git", "show", f"{commit}:{viejo}"], cwd=RAIZ).decode("utf-8")
            actual = (RAIZ / nuevo).read_text(encoding="utf-8")
        except (subprocess.CalledProcessError, UnicodeDecodeError, OSError):
            no_mec.add(nuevo)
            continue
        reproducido = reproduce(texto, viejo, nuevo, mapa, orig, refijados)
        if reproducido == actual:
            ficheros[nuevo] = {"origen": viejo, "sha256": hashlib.sha256((RAIZ / nuevo).read_bytes()).hexdigest()}
        elif es_adaptacion(reproducido, actual) and MOTIVO_ADAPTADO in actual:
            adaptados[nuevo] = {"origen": viejo, "motivo": MOTIVO_ADAPTADO}  # T-754: VERSIÓN por guion, sin legacy
        else:
            no_mec.add(nuevo)
    huellas = _ficheros_de_huella(commit, mapa["huellas"])
    movido = dict(movimientos(mapa, list(huellas)))  # T-754: por nombre lógico (ruta en `ref`), leído en su ruta movida
    cambian = [r for r, sha in huellas.items() if not (RAIZ / movido.get(r, r)).is_file()
               or __import__("hashlib").sha256((RAIZ / movido.get(r, r)).read_bytes()).hexdigest() != sha]
    if cambian:
        print("ERROR: la mudanza cambia ficheros de huella:", *cambian[:20], sep="\n  ")
        return 1
    BASE.write_text(json.dumps({"commit_base": commit, "huellas": dict(sorted(huellas.items())), "ficheros": dict(sorted(ficheros.items())),
                                "adaptados": dict(sorted(adaptados.items()))},
                               indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    LISTA.write_text("\n".join(sorted(ficheros)) + "\n", encoding="utf-8")
    mapa["no_mecanicos"] = sorted(no_mec)
    MAPA.write_text(json.dumps(mapa, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"lista R015: {len(ficheros)} mecánicos, {len(adaptados)} adaptados (D-295), {len(no_mec)} no mecánicos (base {commit[:8]})")
    return 0


def cmd_refijar(_args) -> int:
    print(f"fixtures de workflows refijados: {refijar_fixtures(cargar_mapa())}")
    if (RAIZ / ".git").exists():
        print(f"overlay de la raíz congelada ampliado: {overlay_raiz_congelada()}")
    return 0


def cmd_reescribir(args) -> int:
    """Reescribe referencias sin mover nada (segunda pasada tras un ajuste). Con `--solo GLOB` (repetible) solo esos ficheros:
    tras fusionar una mudanza, reescribir todo el árbol tocaría ficheros que ya no son de esta PR."""
    mapa = cargar_mapa()
    plan = planificar(mapa)
    solo = getattr(args, "solo", None) or []
    for f, (nt, _c) in list(plan["cambios"].items()):
        if solo and not _coincide(f, solo):
            del plan["cambios"][f]
            continue
        (RAIZ / f).write_text(nt, encoding="utf-8", newline="")
    print(f"reescritos {len(plan['cambios'])}")
    return 0


def cmd_aplicar(_args) -> int:
    mapa = cargar_mapa()
    plan = planificar(mapa)
    for f, nf in plan["pares"]:
        (RAIZ / nf).parent.mkdir(parents=True, exist_ok=True)
        subprocess.check_call(["git", "mv", f, nf], cwd=RAIZ)
    nuevo_de = dict(plan["pares"])
    for f, (nt, _c) in plan["cambios"].items():
        (RAIZ / nuevo_de.get(f, f)).write_text(nt, encoding="utf-8", newline="")
    print(f"movidos {len(plan['pares'])} ficheros; reescritos {len(plan['cambios'])}")
    return cmd_refijar(_args)


def rutas_viejas(mapa: dict | None = None) -> list[str]:
    """Referencias a rutas viejas que quedan fuera de las exenciones (vacío = mudanza completa)."""
    mapa = mapa or cargar_mapa()
    ficheros = ficheros_versionados()
    orig = origenes(mapa, ficheros)
    quedan = [f for f in ficheros if not _coincide(f, mapa.get("no_mover", []))]
    pendientes = [o for o in orig if any(f == o or f.startswith(o + "/") for f in quedan)]
    res = [f"existe todavía {o}" for o in pendientes]
    # T-754 (D-295): en los ficheros de `relativas_al_motor` (datos, herramientas y tests) una ruta del motor relativa a motor/
    # (nombre lógico, como en main) no es una ruta vieja; las demás mudanzas se comprueban igual.
    orig_motor = {o: d for o, d in orig.items() if d != f"motor/{o}"}
    for f in ficheros:
        if _exento(f, mapa) or _sitio(f, mapa):
            continue
        t = _leer(RAIZ / f)
        if t is None:
            continue
        _nt, c = reescribir(t, f, mapa, orig_motor if _coincide(f, mapa.get("relativas_al_motor", [])) else orig)
        if c:
            res.append(f"{f}: {dict(c)}")
    return res


def huellas_distintas(ref: str = "origin/main") -> list[str]:
    """Ficheros de huella (patrones `huellas` del mapa) cuyo contenido o ruta difiere entre el árbol de trabajo y `ref` (la rama destino)."""
    import hashlib
    mapa = cargar_mapa()
    en_ref = _ficheros_de_huella(ref, mapa["huellas"])
    movido = dict(movimientos(mapa, list(en_ref)))  # T-754: nombre lógico (ruta en `ref`) → ruta física en el árbol
    malas = []
    for ruta, sha in sorted(en_ref.items()):
        f = RAIZ / movido.get(ruta, ruta)
        if not f.is_file():
            malas.append(f"huella: {ruta} ya no está en {movido.get(ruta, ruta)}")
        elif hashlib.sha256(f.read_bytes()).hexdigest() != sha:
            malas.append(f"huella: {ruta} cambia respecto a {ref}")
    return malas


NUEVOS_EN_MOTOR = {"motor/herramientas/comparar_huellas_motor.py"}  # T-754: ficheros nuevos del paso 2 (los demás, movidos)


def _arbol(ref: str) -> dict[str, str]:
    """ruta → blob de los ficheros de `ref` (un commit) o del índice (`ref` = ":")."""
    if ref == ":":
        return {l.split("\t", 1)[1]: l.split()[1] for l in _git("ls-files", "-s").splitlines() if "\t" in l}
    return {l.split("\t", 1)[1]: l.split()[2] for l in _git("ls-tree", "-r", ref).splitlines() if "\t" in l}


def blobs_distintos(ref: str = "origin/main", arbol: str = "HEAD", base: Path = BASE) -> list[str]:
    """T-754 (Planificador, 07-12): todo fichero de `ref` que la mudanza lleva a motor/ conserva su blob en `arbol`, salvo las
    herramientas de la lista (motor/herramientas/ en `ficheros`, `adaptados` o `no_mecanicos`); nada se añade ni se pierde
    bajo motor/ fuera de NUEVOS_EN_MOTOR. Así no se cuela en la mudanza ningún dato ni código del motor cambiado."""
    mapa = cargar_mapa()
    datos = json.loads(base.read_text(encoding="utf-8"))
    permitidos = set(datos.get("ficheros", {})) | set(datos.get("adaptados", {})) | set(mapa.get("no_mecanicos", [])) | {
        f"motor/herramientas/{n}" for n in ("mudanza.py", "mudanza_mapa.json", "mudanza_base.json", "mudanza_ficheros_reescritos.txt",
                                           "rutas_logicas.py")}  # la propia mudanza (fuera de su base a propósito)
    viejo, actual = _arbol(ref), _arbol(arbol)
    movido = dict(movimientos(mapa, list(viejo)))
    malas, esperados = [], set()
    for o, blob in sorted(viejo.items()):
        d = movido.get(o, o)
        if not d.startswith("motor/"):
            continue
        esperados.add(d)
        if d not in actual:
            malas.append(f"blob: {o} no está en {d}")
        elif actual[d] != blob and not (d.startswith("motor/herramientas/") and d in permitidos):
            malas.append(f"blob: {d} difiere de {ref}:{o} y no es una herramienta de la lista")
    for d in sorted(set(actual) - esperados):
        if d.startswith("motor/") and d not in NUEVOS_EN_MOTOR:
            malas.append(f"blob: {d} es nuevo bajo motor/ y no está en NUEVOS_EN_MOTOR")
    return malas


def cmd_blobs(args) -> int:
    malas = blobs_distintos(args.ref, args.arbol)
    for m in malas[:200]:
        print(m)
    print(f"BLOBS_MOTOR distintos={len(malas)}")
    return 1 if malas else 0


def cmd_huellas(args) -> int:
    malas = huellas_distintas(args.ref)
    for m in malas:
        print(m)
    return 1 if malas else 0


def cmd_verificar(_args) -> int:
    malas = rutas_viejas() + comprobar_lista() + comprobar_adaptados()
    for m in malas:
        print(m)
    return 1 if malas else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("seco")
    s.add_argument("--informe")
    s.set_defaults(f=cmd_seco)
    sp.add_parser("aplicar").set_defaults(f=cmd_aplicar)
    r = sp.add_parser("reescribir")
    r.add_argument("--solo", action="append", help="glob de ficheros a reescribir (repetible); sin él, todo el árbol")
    r.set_defaults(f=cmd_reescribir)
    b = sp.add_parser("base")
    b.add_argument("--ref", default="origin/main")
    b.set_defaults(f=cmd_base)
    sp.add_parser("refijar").set_defaults(f=cmd_refijar)
    h = sp.add_parser("huellas")
    h.add_argument("--ref", default="origin/main")
    h.set_defaults(f=cmd_huellas)
    sp.add_parser("verificar").set_defaults(f=cmd_verificar)
    bl = sp.add_parser("blobs")
    bl.add_argument("--ref", default="origin/main")
    bl.add_argument("--arbol", default="HEAD", help="commit a comprobar, o «:» para el índice")
    bl.set_defaults(f=cmd_blobs)
    ap.add_argument("--mapa", type=Path, help="mapa alternativo (ajuste sobre un árbol ya mudado)")
    a = ap.parse_args()
    if a.mapa:
        globals()["MAPA_ACTIVO"] = a.mapa
    return a.f(a)


if __name__ == "__main__":
    raise SystemExit(main())

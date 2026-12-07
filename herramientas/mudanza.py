#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Herramienta de mudanza del repositorio (T-750, D-293, fase 1).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.2.0
NOMBRE DE VERSIÓN: Mudanza por mapa origen→destino
FECHA: 2026-12-07
ESTADO: candidato
CAMBIOS: 1.2.0 (T-750b2): `ajuste_profundidad` (scripts que suben a la raíz con `parents[k]`/`dirname`/`..` suben una más al pasar a `archivo/docs/`), cadenas `ROOT / "docs" / …` reescritas trozo a trozo, `RAIZ` entre las raíces conocidas, `.py`/`.sh` de docs con rutas reescritas. 1.1.0 (T-750b): `solo_hijos` (carpetas homónimas de claves de R2: `fuentes/`, `publicado/` solo se reescriben si la ruta sigue con un hijo LOCAL), `lineas_sin_tocar`
  (`prefijos_r2`, `s3://`), regla de RUTAS_ROBOT de P90, `generados`/`no_mecanicos`/`huellas` del mapa y `mudanza.py huellas`. Corrige el texto de 1.0.1: la guarda de un fichero listado que
  cambia después SIN subir VERSIÓN no es de máquina (GovernanceHeaders solo mira unos ficheros fijos y t545 solo las citas a `legacy/`): la hace cumplir la revisión (`veredicto`).
  1.0.1: la excepción R015 deja de ser un candado: un fichero de la lista cuyo sha256 ya no es el registrado (o que ya no existe) sale de la excepción y pasa a la regla
  normal (VERSIÓN + legacy, que hace cumplir la revisión, no un test), sin fallar `comprobar_lista`; esta solo falla si un fichero sigue registrado con su sha y no es reproducible, o si la lista y la base son
  incoherentes. El control de huellas contra la base pasa a `mudanza.py huellas [--ref REF]` (compara el árbol con la rama destino; lo corren las PR de mudanza), porque el sha fijo
  bloquearía cualquier cambio legítimo posterior del motor (T-754, fase 2).
  1.0.0: fichero nuevo.
MOTIVO: reorganizar la raíz en carpetas temáticas sin dejar rutas viejas y sin tocar lo que entra en las huellas
  M05/N08/motor2 ni las claves de R2 (`.claude/rules/huellas.md`).
ANTERIOR: legacy/herramientas/mudanza_v1.1.0_20261207.py
ANTERIOR (1.1.0): legacy/herramientas/mudanza_v1.0.1_20261207.py
USO:
  python herramientas/mudanza.py seco [--informe FICHERO]   informe de lo que cambiaría; no escribe nada
  python herramientas/mudanza.py aplicar                     `git mv` + reescritura de referencias (un solo commit lo hace quien llama)
  python herramientas/mudanza.py verificar                   sale con 1 si queda una ruta vieja (lo usa tests/test_mudanza.py)
  python herramientas/mudanza.py huellas [--ref REF]         sale con 1 si cambia un fichero de huella respecto a REF (por defecto origin/main)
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

RAIZ = Path(__file__).resolve().parents[1]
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
    return "mudanza:sitio" in t[ini: fin if fin >= 0 else len(t)]


def reescribir(texto: str, rel: str, mapa: dict, orig: dict[str, str]) -> tuple[str, Counter]:
    """Texto con las rutas viejas sustituidas por las nuevas y el recuento por origen."""
    cuenta: Counter = Counter()
    # p. ej. `resultados/` en un script de estudio es la carpeta del propio estudio, no la de la raíz
    orig = {k: v for k, v in orig.items() if not _coincide(rel, mapa.get("nombres_no_en", {}).get(k, []))}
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
        if "mudanza:sitio" in texto[ini_l: fin_l if fin_l >= 0 else len(texto)]:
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

        res = re.sub(_RE_LITERAL_BARRA.pattern.replace("{alt}", alt), lit_barra, res)
        res = re.sub(_RE_LITERAL_PATH.pattern.replace("{alt}", alt), lit_path, res)
        for nombre, hs in alt_hijos.items():  # `ROOT / "fuentes" / "catalogo_oficial.yaml"`: solo con un hijo local detrás
            sig = r"""(?=\s*[/,]\s*["'](?:""" + hs + r""")["'/.])"""
            res = re.sub(_RE_LITERAL_BARRA.pattern.replace("{alt}", re.escape(nombre)).replace(_NO_V2, sig), lit_barra, res)
            res = re.sub(_RE_LITERAL_PATH.pattern.replace("{alt}", re.escape(nombre)).replace(_NO_V2, sig), lit_path, res)
    if rel.startswith(".github/workflows/") or rel.startswith("tests/fixtures/"):
        for r in mapa.get("reemplazos_workflows", []):  # filtros de rutas con regex que la reescritura por prefijos no alcanza (docs/ ya no es una sola carpeta)
            if r["buscar"] in res:
                res = res.replace(r["buscar"], r["por"])
                cuenta["reemplazo: " + r["buscar"][:30]] += 1
        # RUTAS_ROBOT de P90: la carpeta local `publicado/` (no la clave de R2) pasa a `datos/publicado/`
        res, k = re.subn(r"(\|)(?<!datos/)publicado/\.\+\\\.json", r"\1datos/publicado/.+\\.json", res)
        if k:
            cuenta["publicado (RUTAS_ROBOT)"] += k
        # `visor/v2/` se queda en la raíz y se publica: el filtro de productos públicos debe seguir viéndolo
        res, k = re.subn(r"(productos='\^\(web/visor/\|)(?!visor/v2/)", r"\1visor/v2/|", res)
        if k:
            cuenta["filtro productos (+visor/v2/)"] += k
    if rel.startswith(".github/workflows/") and rel.endswith((".yml", ".yaml")) and "Dockerfile" in orig:
        res, k = re.subn(r"(?m)^(\s*)context: \.\n(?!\s*file:)", lambda m: f"{m.group(1)}context: .\n{m.group(1)}file: {orig['Dockerfile']}\n", res)
        res, k2 = re.subn(r"docker build (?!-f)(--pull )?", lambda m: f"docker build -f {orig['Dockerfile']} " + (m.group(1) or ""), res)
        if k + k2:
            cuenta["Dockerfile (-f / file:)"] += k + k2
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
            t = _leer(trabajo / f) if f in nuevo_de else None
            if t is not None and (nt := ajuste_profundidad(t, f, rel_nuevo)) != t:
                cambios[f] = (nt, Counter({"profundidad": 1}))
            continue
        t = _leer(trabajo / f)
        if t is None:
            continue
        nt, c = reescribir(t, rel_nuevo, mapa, orig)
        if f in nuevo_de and rel_nuevo.endswith(".py"):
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


def refijar_fixtures(mapa: dict) -> int:
    """Copias congeladas de workflows de `tests/fixtures`: se reescriben y se actualiza el sha256 que las fija en los tests."""
    import hashlib
    orig = origenes(mapa, ficheros_versionados())
    cambios: dict[str, str] = {}
    for f in ficheros_versionados():
        if not (f.startswith("tests/fixtures/") and f.endswith((".yml", ".yaml"))) or "/raiz_congelada" in f:
            continue
        t = _leer(RAIZ / f)
        if t is None:
            continue
        nt, _ = reescribir(t, ".github/workflows/" + Path(f).name, mapa, orig)
        if nt != t:
            cambios[hashlib.sha256(t.encode("utf-8")).hexdigest()] = hashlib.sha256(nt.encode("utf-8")).hexdigest()
            (RAIZ / f).write_text(nt, encoding="utf-8", newline="")
    for f in ficheros_versionados():
        if f.startswith("tests/") and f.endswith((".py", ".json", ".tsv", ".txt")) and not f.startswith("tests/fixtures/raiz_congelada"):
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
    fix = RAIZ / "tests/fixtures/raiz_congelada_aee8215e"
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


def reproduce(viejo: str, ruta_vieja: str, ruta_nueva: str, mapa: dict, orig: dict[str, str]) -> str:
    """Lo que la mudanza escribe en `ruta_nueva` a partir del contenido de `ruta_vieja` (reescritura de rutas y nada más)."""
    if "/raiz_congelada" not in ruta_nueva and ruta_nueva.startswith("tests/fixtures/") and ruta_nueva.endswith((".yml", ".yaml")):
        return reescribir(viejo, ".github/workflows/" + Path(ruta_nueva).name, mapa, orig)[0]  # `refijar`
    texto = viejo if _exento(ruta_vieja, mapa) else reescribir(viejo, ruta_nueva, mapa, orig)[0]
    if _exento(ruta_vieja, mapa):
        return ajuste_profundidad(texto, ruta_vieja, ruta_nueva)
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
    for ruta, info in sorted(datos["ficheros"].items()):
        f = raiz / ruta
        if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest() != info["sha256"]:
            continue  # borrado o cambiado después de la mudanza: ya no está exento, lo juzga la regla normal (VERSIÓN + legacy)
        if con_git:
            viejo = subprocess.check_output(["git", "show", f"{datos['commit_base']}:{info['origen']}"], cwd=raiz).decode("utf-8")
            if reproduce(viejo, info["origen"], ruta, mapa, orig) != f.read_text(encoding="utf-8"):
                fallos.append(f"{ruta}: no es solo reescritura de rutas respecto a {datos['commit_base'][:8]}")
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
    for linea in _git("diff", "--name-status", "-M", commit, "HEAD").split("\n"):
        c = linea.split("\t")
        if len(c) < 2 or c[0] in ("A", "D") or c[0] == "R100":
            continue
        viejo, nuevo = (c[1], c[1]) if c[0] == "M" else (c[1], c[2])
        if nuevo.startswith(("herramientas/mudanza", "tests/test_mudanza", "docs/registro/")):
            continue
        if _coincide(nuevo, mapa.get("generados", [])):
            continue  # salida regenerada por jobs/robots: no se fija por sha256 ni entra en la lista
        try:
            texto = subprocess.check_output(["git", "show", f"{commit}:{viejo}"], cwd=RAIZ).decode("utf-8")
            actual = (RAIZ / nuevo).read_text(encoding="utf-8")
        except (subprocess.CalledProcessError, UnicodeDecodeError, OSError):
            no_mec.add(nuevo)
            continue
        if reproduce(texto, viejo, nuevo, mapa, orig) == actual:
            ficheros[nuevo] = {"origen": viejo, "sha256": hashlib.sha256((RAIZ / nuevo).read_bytes()).hexdigest()}
        else:
            no_mec.add(nuevo)
    huellas = _ficheros_de_huella(commit, mapa["huellas"])
    cambian = [r for r, sha in huellas.items() if not (RAIZ / r).is_file() or __import__("hashlib").sha256((RAIZ / r).read_bytes()).hexdigest() != sha]
    if cambian:
        print("ERROR: la mudanza cambia ficheros de huella:", *cambian[:20], sep="\n  ")
        return 1
    BASE.write_text(json.dumps({"commit_base": commit, "huellas": dict(sorted(huellas.items())), "ficheros": dict(sorted(ficheros.items()))},
                               indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    LISTA.write_text("\n".join(sorted(ficheros)) + "\n", encoding="utf-8")
    mapa["no_mecanicos"] = sorted(no_mec)
    MAPA.write_text(json.dumps(mapa, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"lista R015: {len(ficheros)} mecánicos, {len(no_mec)} no mecánicos (base {commit[:8]})")
    return 0


def cmd_refijar(_args) -> int:
    print(f"fixtures de workflows refijados: {refijar_fixtures(cargar_mapa())}")
    if (RAIZ / ".git").exists():
        print(f"overlay de la raíz congelada ampliado: {overlay_raiz_congelada()}")
    return 0


def cmd_reescribir(_args) -> int:
    """Reescribe referencias sin mover nada (segunda pasada tras un ajuste)."""
    mapa = cargar_mapa()
    plan = planificar(mapa)
    for f, (nt, _c) in plan["cambios"].items():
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
    for f in ficheros:
        if _exento(f, mapa) or _sitio(f, mapa):
            continue
        t = _leer(RAIZ / f)
        if t is None:
            continue
        _nt, c = reescribir(t, f, mapa, orig)
        if c:
            res.append(f"{f}: {dict(c)}")
    return res


def huellas_distintas(ref: str = "origin/main") -> list[str]:
    """Ficheros de huella (patrones `huellas` del mapa) cuyo contenido o ruta difiere entre el árbol de trabajo y `ref` (la rama destino)."""
    import hashlib
    mapa = cargar_mapa()
    en_ref = _ficheros_de_huella(ref, mapa["huellas"])
    malas = []
    for ruta, sha in sorted(en_ref.items()):
        f = RAIZ / ruta
        if not f.is_file():
            malas.append(f"huella: {ruta} ya no está en su ruta")
        elif hashlib.sha256(f.read_bytes()).hexdigest() != sha:
            malas.append(f"huella: {ruta} cambia respecto a {ref}")
    return malas


def cmd_huellas(args) -> int:
    malas = huellas_distintas(args.ref)
    for m in malas:
        print(m)
    return 1 if malas else 0


def cmd_verificar(_args) -> int:
    malas = rutas_viejas() + comprobar_lista()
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
    sp.add_parser("reescribir").set_defaults(f=cmd_reescribir)
    b = sp.add_parser("base")
    b.add_argument("--ref", default="origin/main")
    b.set_defaults(f=cmd_base)
    sp.add_parser("refijar").set_defaults(f=cmd_refijar)
    h = sp.add_parser("huellas")
    h.add_argument("--ref", default="origin/main")
    h.set_defaults(f=cmd_huellas)
    sp.add_parser("verificar").set_defaults(f=cmd_verificar)
    ap.add_argument("--mapa", type=Path, help="mapa alternativo (ajuste sobre un árbol ya mudado)")
    a = ap.parse_args()
    if a.mapa:
        globals()["MAPA_ACTIVO"] = a.mapa
    return a.f(a)


if __name__ == "__main__":
    raise SystemExit(main())

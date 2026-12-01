#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Guion de lanzar (T-516, D-217): compone el `dispatch` REST de la 00 o del Gestor a partir de una ficha D-52.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.2.0
NOMBRE DE VERSIÓN: Guion de lanzar
FECHA: 2026-12-01
ESTADO: candidato
ANTERIOR: legacy/herramientas/guion_lanzar_v1.1.0_20261201.py
CAMBIOS: 1.2.0: T-591a-3a: modo `--workflow p00` para «P00 Campaña» (`p00-campana.yml`). Lee de «Qué se lanza» la frase
  «P00 Campaña» (`p00-campana.yml`) con `eleccion=`, `inicio=`, `modo=` y `publicar=no`, admite los valores internos que
  usa la P00 (`vigente`, «Generar desde fuente territorial acreditada», «comprobar y lanzar»…) y los traduce a las opciones
  del botón. Los territorios salen de `--territorio`, dentro del alcance de la ficha. `--plan-seco` (solo p00) fuerza
  «Solo comprobar», que no exige la frase; «Comprobar y lanzar» la exige. Nunca publica. La 00 (`--workflow 00`), idéntica.
CAMBIOS: 1.1.0: T-591a-2: el Gestor (gestor-campanas.yml) se retira; `--workflow gestor` sale 64 (uso) con el motivo, y
  `--plan-seco` y la lectura de los inputs del Gestor en la ficha desaparecen. El modo de la P00 nueva llega con T-591a-3;
  hasta entonces la P00 se lanza con el `gh api` de la skill lanzar-campana. La 00 (`--workflow 00`), idéntica.
CAMBIOS: 1.0.0: fichero nuevo (la revisión de la #1097 se corrige antes de fusionar: `--ahora` vetado con `--enviar`; la frase de una ficha con fases debe nombrar la fase y acota el alcance; lista blanca de estados vigentes; booleanos y `required` validados, `cadena_electoral` y `lanzado_por_eleccion` en false salvo petición explícita).
MOTIVO: las comprobaciones previas de `lanzar-00` y `lanzar-campana` (ficha vigente, territorio dentro de la ficha, frase del
  propietario) las hace una máquina y no la prosa (informe T-509, apartado 4, fila T-516).
QUÉ HACE: lee `docs/autorizaciones/AAAA-MM-DD_<campaña>.md`, comprueba y compone el `gh api -X POST …/dispatches`.
  Por defecto SOLO LO IMPRIME. Con `--enviar` lo ejecuta (lo usa el Operador, nadie más).
  Salidas: 0 imprime (o envía) · 2 ficha caducada, cerrada o petición fuera de su alcance · 3 falta la frase del propietario
  · 64 uso incorrecto. Orden de comprobación: caducidad y estado → alcance → frase.
  `--workflow gestor` sale 64: el Gestor se retiró en T-591a-2; la P00 nueva va con `--workflow p00`.
  `--plan-seco` (solo p00) compone «Solo comprobar»: sin lanzamiento y sin frase.
NO HACE: lanzar workflows salvo con `--enviar`; publicar nunca (una ficha con «Publica: sí» sale 2: la P40 va con `publicar-visor`);
  no cuenta topes de ejecuciones ni reintentos (los lleva el Operador en la tabla «Ejecutado» de la ficha).
LÍMITE: lee la prosa de la ficha con reglas estrictas; si algo no se entiende, sale 2 (fallo cerrado), nunca lanza a ciegas.
USO:
  python herramientas/guion_lanzar.py FICHA --workflow 00 --territorio nac42
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import shlex
import subprocess
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

RAIZ = Path(__file__).resolve().parents[1]
REPO = "jfmurciego/DiputadodeDistrito"
TZ = ZoneInfo("Europe/Madrid")
WORKFLOWS = {"00": "ejecucion-completa-proyecto.yml", "p00": "p00-campana.yml"}
RETIRADOS = {"gestor": "el Gestor (gestor-campanas.yml) se retiró en T-591a-2: use `--workflow p00` (P00 Campaña)"}
# Valores internos que la P00 usa por dentro (y que citan las fichas) → opción visible del botón (p00-campana.yml 1.1.0+).
SINONIMOS_P00 = {
    "eleccion": {"vigente": "legislatura vigente"},
    "inicio": {"Generar desde fuente territorial acreditada": "Regenerar desde la fuente acreditada",
               "Reutilizar progreso existente": "Reutilizar lo ya hecho",
               "Ejecutar desde el principio": "Desde el principio"},
    "modo": {"solo comprobar": "Solo comprobar", "comprobar y lanzar": "Comprobar y lanzar"},
}
SOLO_COMPROBAR = "Solo comprobar"
CATALOGO = "configuracion/catalogo_territorios_espana_2025.yaml"
ESTADOS_VIGENTES = ("BORRADOR", "EN_CURSO")
OPCIONES_MODO_00 = ("Reutilizar progreso existente", "Generar desde fuente territorial acreditada", "Ejecutar desde el principio")

CADUCADA_O_FUERA = 2
SIN_FRASE = 3
USO = 64


class Salida(Exception):
    def __init__(self, codigo: int, mensaje: str):
        super().__init__(mensaje)
        self.codigo = codigo


# ---------------------------------------------------------------- lectura de la ficha

def _bloque(texto: str, inicio: str) -> str:
    """Línea que empieza por `- **<inicio>` y las siguientes hasta el próximo `- **` o `## `."""
    lineas, salida, dentro = texto.splitlines(), [], False
    for ln in lineas:
        if ln.startswith("- **"):
            dentro = ln.startswith(f"- **{inicio}")
        elif ln.startswith("## "):
            dentro = False
        if dentro:
            salida.append(ln)
    return "\n".join(salida)


def _ids(texto: str) -> set[str]:
    """Ids `nacNN`/`autNN`, con rangos `nac01…nac52`."""
    res: set[str] = set()
    for a, b, c, d in re.findall(r"\b(nac|aut)(\d{2})\s*(?:…|\.\.\.)\s*(nac|aut)(\d{2})\b", texto):
        if a == c:
            res.update(f"{a}{n:02d}" for n in range(int(b), int(d) + 1))
    res.update(re.findall(r"\b((?:nac|aut)\d{2})\b", texto))
    return res


def _fases(limites: str) -> dict[str, set[str]]:
    """Ítems numerados `1. **Etiqueta:** …` de la sección de límites, con sus ids."""
    fases: dict[str, set[str]] = {}
    for ln in limites.splitlines():
        m = re.match(r"\s+\d+\.\s+\*\*([^*]+?):\*\*(.*)", ln)
        if m:
            fases[m.group(1).strip().lower()] = _ids(m.group(2))
    return fases


def _fecha_madrid(texto: str) -> dt.datetime | None:
    m = re.search(r"(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2})", texto)
    if not m:
        return None
    return dt.datetime.strptime(f"{m.group(1)} {m.group(2)}", "%Y-%m-%d %H:%M").replace(tzinfo=TZ)


def _campo(texto: str, etiqueta: str) -> str | None:
    m = re.search(rf"^- {re.escape(etiqueta)}[^:\n]*:\s*(.*)$", texto, re.M)
    return m.group(1).strip() if m else None


def comprobar_vigencia(texto: str, ahora: dt.datetime) -> None:
    estados = re.findall(r"^Estado:\s*`([A-Z_]+)`", texto, re.M)
    if not estados:
        raise Salida(CADUCADA_O_FUERA, "la ficha no declara «Estado: `…`» (no se sabe si está vigente)")
    if estados[-1] not in ESTADOS_VIGENTES:
        raise Salida(CADUCADA_O_FUERA, f"ficha no vigente: Estado `{estados[-1]}` (vigentes: {', '.join(ESTADOS_VIGENTES)})")
    cad = _campo(texto, "Caducidad")
    if cad is None:
        raise Salida(CADUCADA_O_FUERA, "la ficha no tiene línea «Caducidad»")
    limite = _fecha_madrid(cad)
    if limite is None:
        rel = re.search(r"(\d+)\s*días\s+desde\s+la\s+frase", cad)
        if not rel:
            raise Salida(CADUCADA_O_FUERA, f"caducidad ilegible: «{cad}»")
        frase_t = _fecha_madrid(_campo(texto, "Fecha y hora de la frase") or "")
        if frase_t is None:
            return  # sin frase aún: la caducidad relativa no ha empezado; la frase la exige después
        limite = frase_t + dt.timedelta(days=int(rel.group(1)))
    if ahora > limite:
        raise Salida(CADUCADA_O_FUERA, f"ficha caducada el {limite:%Y-%m-%d %H:%M} (Europe/Madrid)")


def analizar(texto: str) -> tuple[set[str], dict[str, set[str]]]:
    """(territorios que la ficha permite lanzar, territorios de cada fase con la clave normalizada «prueba», «ola 1»…)."""
    lim_ini = texto.find("## Límites")
    if lim_ini < 0:
        raise Salida(CADUCADA_O_FUERA, "la ficha no tiene sección «Límites»")
    resto = texto[lim_ini:]
    fin = resto.find("\n## ", 4)
    limites = resto if fin < 0 else resto[:fin]
    eleccion = _bloque(limites, "Elección y territorios")
    if not eleccion:
        raise Salida(CADUCADA_O_FUERA, "la ficha no tiene «Elección y territorios»")
    fases = _fases(limites)
    universo = _ids(eleccion) | _ids(_bloque(limites, "Qué se lanza"))
    if any("el resto" in ln.lower() for ln in eleccion.splitlines() if re.match(r"\s+\d+\.", ln)):
        universo |= {f"nac{n:02d}" for n in range(1, 53)}
    fuera: set[str] = set()
    for frase in re.split(r"(?<=\.)\s+", eleccion):
        if "FUERA" in frase:
            fuera |= _ids(frase)
    for clausula in _bloque(limites, "FUERA").split(";"):
        ids = _ids(clausula)
        m = re.search(r"en la ola (\d+)", clausula)
        if m:
            ids &= fases.get(next((k for k in fases if k.startswith(f"ola {m.group(1)}")), ""), set())
        fuera |= ids
    resto = {f"nac{n:02d}" for n in range(1, 53)}
    resueltas: dict[str, set[str]] = {}
    for k, ids in fases.items():
        clave = re.sub(r"\s*\(.*?\)", "", k).strip()
        if not ids and "ola" in clave:  # «el resto de los publicados»
            ids = resto - set().union(*(v for kk, v in fases.items() if kk != k))
        resueltas[clave] = ids - fuera
    return universo - fuera, resueltas


def alcance(texto: str) -> set[str]:
    """Territorios que la ficha permite lanzar."""
    return analizar(texto)[0]


def alcance_de_la_frase(texto: str, territorios: list[str]) -> None:
    """Si la ficha exige que la frase nombre la fase, la frase acota el alcance a esa fase; si no se deduce, falla cerrado."""
    _, fases = analizar(texto)
    if not any(k == "prueba" or k.startswith("ola ") for k in fases):
        return  # la ficha no divide la campaña en fases que la frase deba nombrar
    frase = (_campo(texto, "Frase literal del propietario") or "").lower()
    def _patron(clave: str) -> str:
        return r"(?<!\w)" + re.escape(clave).replace("\\ ", r"\s*") + r"(?!\d|\w)"

    nombradas = [k for k in fases if re.search(_patron(k), frase)]
    if not nombradas:
        raise Salida(SIN_FRASE, "la frase del propietario no nombra la fase (prueba, ola 1, ola 2, ola 3)")
    permitidos = set().union(*(fases[k] for k in nombradas))
    fuera = sorted(t for t in territorios if t not in permitidos)
    if fuera:
        raise Salida(CADUCADA_O_FUERA, f"fuera de la fase que nombra la frase ({', '.join(nombradas)}): {', '.join(fuera)}")


def comprobar_frase(texto: str, campana: str) -> None:
    frase = _campo(texto, "Frase literal del propietario")
    hora = _campo(texto, "Fecha y hora de la frase")
    if not frase or "PENDIENTE" in frase.upper() or frase.strip("«»… ") == "" or campana not in frase:
        raise Salida(SIN_FRASE, f"falta la frase literal del propietario que nombre «{campana}»")
    if not hora or "PENDIENTE" in hora.upper() or _fecha_madrid(hora) is None:
        raise Salida(SIN_FRASE, "falta la fecha y hora de la frase del propietario")


# ---------------------------------------------------------------- composición

def _esquema(workflow: str) -> dict[str, dict]:
    d = yaml.safe_load((RAIZ / ".github" / "workflows" / workflow).read_text(encoding="utf-8"))
    return (d.get(True) or d.get("on"))["workflow_dispatch"]["inputs"]


def _catalogo() -> dict[str, dict]:
    datos = yaml.safe_load((RAIZ / CATALOGO).read_text(encoding="utf-8"))
    filas: dict[str, dict] = {}

    def recorre(x):
        if isinstance(x, dict):
            if "territory_id" in x and "name" in x:
                filas[x["territory_id"]] = x
            for v in x.values():
                recorre(v)
        elif isinstance(x, list):
            for v in x:
                recorre(v)
    recorre(datos)
    return filas


def _pares(texto: str) -> dict[str, str]:
    return {k: v.strip() for k, v in re.findall(r"`(\w+)=([^`]*)`", texto)}


def _publica_no(texto: str) -> None:
    m = re.search(r"^- \*\*Publica:\*\*\s*(\S+)", texto, re.M)
    if not m or not m.group(1).upper().startswith("NO"):
        raise Salida(CADUCADA_O_FUERA, "la ficha no dice «Publica: NO»; el guion no compone publicaciones (P40 va con `publicar-visor`)")


def _limites(texto: str) -> str:
    ini = texto.find("## Límites")
    resto = texto[ini:]
    fin = resto.find("\n## ", 4)
    return resto if fin < 0 else resto[:fin]


def inputs_00(texto: str, territorio: str, filas: dict[str, dict]) -> dict[str, str]:
    _publica_no(texto)
    lanza = _bloque(_limites(texto), "Qué se lanza")
    previo = lanza.split("El Gestor (")[0]
    kv = _pares(previo)
    if "execution_mode" not in kv:
        m = re.search(r"modo\s+\*\*«([^»]+)»\*\*", previo)
        if m:
            kv["execution_mode"] = m.group(1)
    if "execution_mode" not in kv:
        raise Salida(CADUCADA_O_FUERA, "la ficha no fija el modo de la 00 (`execution_mode`)")
    if kv.get("publish_result", "false") != "false":
        raise Salida(CADUCADA_O_FUERA, "la ficha pide publish_result distinto de false")
    kv["publish_result"] = "false"
    for k in ("cadena_electoral", "lanzado_por_eleccion"):
        kv.setdefault(k, "false")
    kv["territory_id"] = filas[territorio]["name"]
    return kv


def inputs_p00(texto: str, territorios: list[str], plan_seco: bool) -> dict[str, str]:
    """Entradas de «P00 Campaña» desde la frase de «Qué se lanza» que la nombra con su fichero (fallo cerrado)."""
    _publica_no(texto)
    lanza = _bloque(_limites(texto), "Qué se lanza")
    m = re.search(r"«P00 Campaña» \(`p00-campana\.yml`\)(.*?)(?:\.\s|\.$|$)", lanza, re.S)
    if not m:
        raise Salida(CADUCADA_O_FUERA, "la ficha no lanza «P00 Campaña» (`p00-campana.yml`)")
    pares = _pares(m.group(1))
    if pares.get("publicar", "no") != "no":
        raise Salida(CADUCADA_O_FUERA, "la ficha no fija `publicar=no` para la P00")
    kv = {}
    for k in ("eleccion", "inicio", "modo"):
        if k not in pares:
            raise Salida(CADUCADA_O_FUERA, f"la ficha no fija `{k}` de la P00")
        kv[k] = SINONIMOS_P00[k].get(pares[k], pares[k])
    kv["territorios"] = ", ".join(territorios)
    kv["publicar"] = "no"
    if plan_seco:
        kv["modo"] = SOLO_COMPROBAR
    return kv


def validar_inputs(workflow: str, kv: dict[str, str], explicitos: frozenset[str] = frozenset()) -> None:
    """Inputs que existen, opciones y booleanos válidos, `required` sin valor por defecto presentes, y las cadenas en false
    salvo que la ficha pida otra cosa de forma explícita (`explicitos`)."""
    esq = _esquema(workflow)
    for k, v in kv.items():
        if k not in esq:
            raise Salida(CADUCADA_O_FUERA, f"`{k}` no es un input de {workflow}")
        spec = esq[k]
        if spec.get("options") and v not in spec["options"]:
            raise Salida(CADUCADA_O_FUERA, f"`{k}={v}` no es una opción de {workflow}")
        if spec.get("type") == "boolean" and v not in ("true", "false"):
            raise Salida(CADUCADA_O_FUERA, f"`{k}={v}` no es un booleano (true/false)")
    for k, spec in esq.items():
        if spec.get("required") and spec.get("default") is None and k not in kv:
            raise Salida(CADUCADA_O_FUERA, f"falta el input obligatorio `{k}` de {workflow}")
    for k in ("cadena_electoral", "lanzado_por_eleccion"):
        if k in esq and kv.get(k) != "false" and k not in explicitos:
            raise Salida(CADUCADA_O_FUERA, f"`{k}` debe ir en false salvo que la ficha lo pida de forma explícita")


def comando(workflow: str, kv: dict[str, str]) -> list[str]:
    args = ["gh", "api", "-X", "POST", f"repos/{REPO}/actions/workflows/{workflow}/dispatches", "-f", "ref=main"]
    for k, v in kv.items():
        args += ["-f", f"inputs[{k}]={v}"]
    return args


def imprimir(args: list[str]) -> str:
    cabeza = " ".join(shlex.quote(a) for a in args[:5])
    resto = [shlex.quote(a) for a in args[5:]]
    pares = [f"{resto[i]} {resto[i + 1]}" for i in range(0, len(resto), 2)]
    return " \\\n  ".join([cabeza, *pares])


# ---------------------------------------------------------------- CLI

class _Parser(argparse.ArgumentParser):
    def error(self, message):  # 2 está reservado a «fuera de la ficha»
        self.print_usage(sys.stderr)
        sys.stderr.write(f"guion_lanzar: {message}\n")
        raise SystemExit(USO)


def componer(ficha: Path, wf: str, territorios: list[str], ahora: dt.datetime, plan_seco: bool = False) -> list[str]:
    texto = ficha.read_text(encoding="utf-8")
    campana = ficha.stem
    comprobar_vigencia(texto, ahora)
    permitidos = alcance(texto)
    fuera = sorted(t for t in territorios if t not in permitidos)
    if fuera:
        raise Salida(CADUCADA_O_FUERA, f"fuera del alcance de la ficha: {', '.join(fuera)}")
    filas = _catalogo()
    desconocidos = sorted(t for t in territorios if t not in filas)
    if desconocidos:
        raise Salida(CADUCADA_O_FUERA, f"sin fila en el catálogo: {', '.join(desconocidos)}")
    if wf == "p00":
        kv = inputs_p00(texto, territorios, plan_seco)
    else:
        if len(territorios) != 1:
            raise Salida(USO, "la 00 se lanza por territorio: un solo `--territorio`")
        kv = inputs_00(texto, territorios[0], filas)
    explicitos = frozenset(k for k, v in kv.items() if k in ("cadena_electoral", "lanzado_por_eleccion") and v == "true"
                           and re.search(rf"`{k}=true`", texto))
    validar_inputs(WORKFLOWS[wf], kv, explicitos)
    if not (wf == "p00" and kv["modo"] == SOLO_COMPROBAR):
        comprobar_frase(texto, campana)
        alcance_de_la_frase(texto, territorios)
    return comando(WORKFLOWS[wf], kv)


def main(argv: list[str] | None = None, enviar_fn=None, ahora: dt.datetime | None = None) -> int:
    p = _Parser(description=__doc__.split("\n")[0])
    p.add_argument("ficha", type=Path)
    p.add_argument("--workflow", choices=sorted({*WORKFLOWS, *RETIRADOS}), required=True)
    p.add_argument("--territorio", nargs="+", required=True, help="ids nacNN")
    p.add_argument("--plan-seco", action="store_true", help="solo p00: «Solo comprobar», sin frase")
    p.add_argument("--enviar", action="store_true", help="ejecuta el dispatch (solo el Operador)")
    p.add_argument("--ahora", help="AAAA-MM-DDTHH:MM en Europe/Madrid (pruebas)")
    a = p.parse_args(argv)
    if a.workflow in RETIRADOS:
        p.error(RETIRADOS[a.workflow])
    if a.plan_seco and a.workflow != "p00":
        p.error("--plan-seco solo vale con --workflow p00")
    if a.enviar and a.ahora:
        p.error("--ahora solo vale para pruebas: no se combina con --enviar")
    if ahora is None:
        ahora = dt.datetime.fromisoformat(a.ahora).replace(tzinfo=TZ) if a.ahora else dt.datetime.now(TZ)
    try:
        args = componer(a.ficha, a.workflow, a.territorio, ahora, a.plan_seco)
    except Salida as e:
        sys.stderr.write(f"guion_lanzar: {e}\n")
        return e.codigo
    print(imprimir(args))
    if a.enviar:
        fn = enviar_fn or (lambda c: subprocess.run(c, check=False).returncode)
        return fn(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())

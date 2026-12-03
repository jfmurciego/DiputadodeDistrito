"""T-715 (P20 1.0.13): deshace en memoria la fusión de los cuatro trabajos de cabecera de P20, para las equivalencias.

La 1.0.13 junta `interfaz`, `resolver_interfaz`, `entrada` y `resolve` en un solo trabajo `resolve`. Aquí se vuelve a
partir en los cuatro de la 1.0.12: los pasos se reparten por su `id`, se quitan los `id` y `if` que añadió T-715, se
deshacen los cambios de referencia (`steps.*` ↔ `needs.*`), el `env` de job de `resolve` vuelve al job, y el resto de
jobs vuelve a leer `needs.entrada.outputs.*` y a depender de `entrada`. Lo único escrito a mano son los metadatos de job
de la 1.0.12 (nombre, `if`, `needs`, permisos, salidas) y las dos descargas de código que se quitaron; los comandos de
cada paso salen del fichero nuevo, de modo que la igualdad con la 1.0.12 prueba que no cambiaron.
Solo actúa si el fichero tiene el trabajo combinado (paso `motivo`); si no, devuelve el documento tal cual.
"""
from __future__ import annotations

import copy
import json
import re

G = "format('{0}', inputs.territory_id) != '' || format('{0}', inputs.territorio) != ''"
OK = "steps.interfaz.outcome == 'success'"
INTERFAZ = ("interfaz",)
RI = ("entorno_fuentes", "verificar_entorno_fuentes", "catalogo", "checkpoint", "publicar_m04_derivado",
      "evidencia_pre_m04", "puerta_generacion", "source_package", "publicar_reanudacion")
ENTRADA = ("entrada",)
RESOLVE = ("lanzador", "resolve", "range", "publicar_decision")
NUEVOS = ("checkout", "pyyaml", "motivo")
# Pasos que no tenían `id` en la 1.0.12 (se lo puso T-715 para «Motivo del fallo»).
SIN_ID = ("entorno_fuentes", "verificar_entorno_fuentes", "publicar_m04_derivado", "evidencia_pre_m04",
          "puerta_generacion", "publicar_reanudacion", "lanzador", "publicar_decision")
# Bloque (trabajo de la 1.0.12) de cada paso del trabajo combinado.
BLOQUES = {"checkout": "P20 Preparar contrato y tramo", "pyyaml": "P20 Territorio y modo", "interfaz": "P20 Territorio y modo",
           **{i: "P20 Preparar contrato y reanudación" for i in RI}, "entrada": "P20 Entrada del motor",
           **{i: "P20 Resolver contrato y tramo" for i in RESOLVE}}
ENTRADA_REFS = (
    (OK, "needs.resolver_interfaz.result == 'success'"),
    ("steps.catalogo.outputs.params", "needs.resolver_interfaz.outputs.params"),
    ("steps.checkpoint.outputs.from_stage", "needs.resolver_interfaz.outputs.from_stage"),
    ("steps.catalogo.outputs.to_stage", "needs.resolver_interfaz.outputs.to_stage"),
    ("steps.checkpoint.outputs.checkpoint_run_id", "needs.resolver_interfaz.outputs.checkpoint_run_id"),
    ("steps.source_package.outputs.run_id", "needs.resolver_interfaz.outputs.source_package_run_id"),
    ("steps.source_package.outputs.artifact_name", "needs.resolver_interfaz.outputs.source_package_artifact_name"),
    ("steps.source_package.outputs.artifact_sha256", "needs.resolver_interfaz.outputs.source_package_artifact_sha256"),
)
RESOLVE_ENV = ("PARAMS", "MODE", "AUTHORIZATION", "CHECKPOINT_RUN_ID", "SOURCE_PACKAGE_RUN_ID", "SOURCE_PACKAGE_ARTIFACT_NAME",
               "SOURCE_EVIDENCE_RUN_ID", "SOURCE_EVIDENCE_ARTIFACT_NAME", "SOURCE_EVIDENCE_ARTIFACT_SHA256", "DDD_RUN_ID",
               "SOURCE_REF")
RI_SALIDAS = {
    "territory_id": "${{ steps.resolve.outputs.territory_id }}",
    "params": "${{ steps.resolve.outputs.params }}",
    "from_stage": "${{ steps.checkpoint.outputs.from_stage }}",
    "to_stage": "${{ steps.resolve.outputs.to_stage }}",
    "product": "${{ steps.resolve.outputs.product }}",
    "checkpoint_policy": "${{ steps.resolve.outputs.checkpoint_policy }}",
    "prepared_source_run_id": "${{ steps.resolve.outputs.prepared_source_run_id }}",
    "prepared_source_artifact_name": "${{ steps.resolve.outputs.prepared_source_artifact_name }}",
    "checkpoint_run_id": "${{ steps.checkpoint.outputs.checkpoint_run_id }}",
    "source_package_run_id": "${{ steps.source_package.outputs.run_id }}",
    "source_package_artifact_name": "${{ steps.source_package.outputs.artifact_name }}",
    "source_package_artifact_sha256": "${{ steps.source_package.outputs.artifact_sha256 }}",
}


def _sub(obj, pares):
    t = json.dumps(obj, ensure_ascii=False)
    for a, b in pares:
        t = t.replace(json.dumps(a, ensure_ascii=False)[1:-1], json.dumps(b, ensure_ascii=False)[1:-1])
    return json.loads(t)


def _if_ri(s):
    v = s.pop("if")
    if v == "${{ " + OK + " }}":
        return
    if v == "${{ always() && " + OK + " }}":
        s["if"] = "always()"
        return
    m = re.fullmatch(r"\$\{\{ " + re.escape(OK) + r" && \((.*)\) \}\}", v)
    assert m, f"T-715: if inesperado en {s.get('id')}: {v}"
    s["if"] = "${{ " + m.group(1) + " }}"


def _orden(pasos, ids):
    por_id = {s.get("id"): s for s in pasos}
    return [copy.deepcopy(por_id[i]) for i in ids]


def _sin_id(s):
    if s.get("id") in SIN_ID:
        del s["id"]
    return s


def deshacer(nombre, doc):
    if not str(nombre).startswith("p20-distritos"):
        return doc
    jobs = (doc or {}).get("jobs") or {}
    job = jobs.get("resolve") or {}
    if not any(s.get("id") == "motivo" for s in job.get("steps") or []):
        return doc
    d = copy.deepcopy(doc)
    job = d["jobs"].pop("resolve")
    pasos = job["steps"]
    ids = [s.get("id") for s in pasos]
    assert ids == list(NUEVOS[:2] + INTERFAZ + RI + ENTRADA + RESOLVE + NUEVOS[2:]), f"T-715: pasos inesperados {ids}"
    uses_checkout = pasos[0]["uses"]

    # interfaz
    (p_interfaz,) = _orden(pasos, INTERFAZ)
    assert p_interfaz.pop("if") == "${{ " + G + " }}"
    sin_territorio = "${{ format('{0}', inputs.territory_id) == '' }}"
    interfaz = {
        "name": "P20 Territorio y modo",
        "if": "${{ " + G + " }}",
        "runs-on": "ubuntu-24.04",
        "permissions": {"contents": "read"},
        "outputs": {k: "${{ steps.interfaz.outputs.%s }}" % k for k in ("territory_id", "data_edition", "execution_mode")},
        "steps": [
            {"uses": uses_checkout, "if": sin_territorio, "with": {"persist-credentials": False}},
            {"if": sin_territorio, "run": pasos[1]["run"]},
            p_interfaz,
        ],
    }

    # resolver_interfaz
    ri = []
    for s in _orden(pasos, RI):
        _if_ri(s)
        s = _sub(s, (("steps.catalogo.outputs.", "steps.resolve.outputs."), ("steps.interfaz.outputs.", "needs.interfaz.outputs.")))
        if s.get("id") == "catalogo":
            s["id"] = "resolve"
        ri.append(_sin_id(s))
    resolver_interfaz = {
        "name": "P20 Preparar contrato y reanudación",
        "needs": "interfaz",
        "if": "${{ needs.interfaz.result == 'success' }}",
        "permissions": {"contents": "read", "actions": "read"},
        "runs-on": "ubuntu-24.04",
        "outputs": dict(RI_SALIDAS),
        "steps": [{"uses": uses_checkout, "with": {"ref": "${{ inputs.source_ref || github.sha }}"}}] + ri,
    }

    # entrada
    (p_entrada,) = _orden(pasos, ENTRADA)
    assert "if" not in p_entrada
    p_entrada = _sub(p_entrada, ENTRADA_REFS)
    salidas = job["outputs"]
    entrada = {
        "name": "P20 Entrada del motor",
        "needs": "resolver_interfaz",
        "if": "${{ !cancelled() && (needs.resolver_interfaz.result == 'success' || (needs.resolver_interfaz.result == 'skipped' && "
              "format('{0}', inputs.territory_id) == '' && format('{0}', inputs.params) != '')) }}",
        "runs-on": "ubuntu-24.04",
        "permissions": {},
        "outputs": {k[len("entrada_"):]: v for k, v in salidas.items() if k.startswith("entrada_")},
        "steps": [p_entrada],
    }

    # resolve
    res, env_job = [], None
    for s in _orden(pasos, RESOLVE):
        s = _sub(s, (("steps.entrada.outputs.", "needs.entrada.outputs."),))
        if s.get("id") == "publicar_decision":
            assert s.pop("if") == "${{ always() && steps.entrada.outcome == 'success' }}"
            s["if"] = "always()"
        else:
            env = s["env"]
            propio = {k: env.pop(k) for k in RESOLVE_ENV}
            assert env_job in (None, propio), "T-715: env de job distinto entre pasos de `resolve`"
            env_job = propio
            if not env:
                del s["env"]
        res.append(_sin_id(s))
    resolve = {
        "name": "P20 Resolver contrato y tramo",
        "needs": "entrada",
        "if": "${{ !cancelled() && needs.entrada.result == 'success' }}",
        "runs-on": "ubuntu-24.04",
        "outputs": {k: v for k, v in salidas.items() if not k.startswith("entrada_")},
        "env": env_job,
        "steps": [{"uses": uses_checkout, "with": {"ref": "${{ needs.entrada.outputs.source_ref || github.sha }}"}}] + res,
    }

    resto = _sub(d["jobs"], (("needs.resolve.outputs.entrada_", "needs.entrada.outputs."),))
    for j in resto.values():
        n = j.get("needs")
        if n == "resolve":
            j["needs"] = ["entrada", "resolve"]
        elif isinstance(n, list) and n[:1] == ["resolve"]:
            j["needs"] = ["entrada"] + n
    d["jobs"] = {"interfaz": interfaz, "resolver_interfaz": resolver_interfaz, "entrada": entrada, "resolve": resolve, **resto}
    return d


def paso(doc, id_):
    """Un paso del trabajo combinado `resolve` por su `id` (p. ej. `entrada`, antes el único paso del job `entrada`)."""
    return next(s for s in doc["jobs"]["resolve"]["steps"] if s.get("id") == id_)


# ── Ejecutor de un trabajo de GitHub Actions para los ensayos (T-715, condición del Planificador) ─────────────────────
# Corre los pasos de un job en orden, como el runner: `if` con `success()` implícito, `${{ … }}` sustituidas en `run`,
# `env` y `with`, salidas por $GITHUB_OUTPUT y `steps.<id>.outcome`. Solo las formas de expresión que usa P20; cualquier
# otra es un error (no se inventa un valor).
_TOKEN = re.compile(r"\s*(?:(?P<str>'(?:[^']|'')*')|(?P<num>\d+)|(?P<op>==|!=|&&|\|\||!|\(|\)|,)|(?P<id>[A-Za-z_][\w-]*(?:\.[\w-]+)*))")


def _tokens(expr):
    pos, out = 0, []
    expr = expr.strip()
    while pos < len(expr):
        m = _TOKEN.match(expr, pos)
        if not m or m.end() == pos:
            raise ValueError(f"expresión no admitida: {expr!r} en {pos}")
        pos = m.end()
        out.append((m.lastgroup, m.group(m.lastgroup)))
    return out


def _verdad(v):
    return v not in ("", None, False, 0)


class _Expr:
    def __init__(self, expr, ctx):
        self.t, self.i, self.ctx = _tokens(expr), 0, ctx

    def _ver(self):
        return self.t[self.i] if self.i < len(self.t) else (None, None)

    def _tomar(self, valor=None):
        k, v = self._ver()
        if valor is not None and v != valor:
            raise ValueError(f"se esperaba {valor!r} y llega {v!r}")
        self.i += 1
        return k, v

    def valor(self):
        v = self._o()
        if self.i != len(self.t):
            raise ValueError(f"sobra {self.t[self.i:]}")
        return v

    def _o(self):
        v = self._y()
        while self._ver()[1] == "||":
            self._tomar()
            d = self._y()
            v = v if _verdad(v) else d
        return v

    def _y(self):
        v = self._cmp()
        while self._ver()[1] == "&&":
            self._tomar()
            d = self._cmp()
            v = d if _verdad(v) else v
        return v

    def _cmp(self):
        v = self._un()
        while self._ver()[1] in ("==", "!="):
            op = self._tomar()[1]
            d = self._un()
            a, b = (str(x).lower() if isinstance(x, (str, bool)) else x for x in (v, d))
            v = (a == b) if op == "==" else (a != b)
        return v

    def _un(self):
        if self._ver()[1] == "!":
            self._tomar()
            return not _verdad(self._un())
        if self._ver()[1] == "(":
            self._tomar()
            v = self._o()
            self._tomar(")")
            return v
        k, v = self._tomar()
        if k == "str":
            return v[1:-1].replace("''", "'")
        if k == "num":
            return int(v)
        if self._ver()[1] == "(":
            self._tomar()
            args = []
            while self._ver()[1] != ")":
                args.append(self._o())
                if self._ver()[1] == ",":
                    self._tomar()
            self._tomar(")")
            return self.ctx.funcion(v, args)
        return self.ctx.leer(v)


class Contexto:
    """inputs, github, secrets/vars (vacíos), steps (salidas y outcome) y el estado del job para las funciones de estado."""

    def __init__(self, inputs, github, otros=None):
        self.inputs, self.github, self.steps, self.fallo = dict(inputs), dict(github), {}, False
        self.otros = dict(otros or {})  # p. ej. `needs.plan.outputs.ns` al evaluar el `with:` de la cadena

    def leer(self, ruta):
        partes = ruta.split(".")
        if ruta in self.otros:
            return self.otros[ruta]
        if len(partes) == 4 and partes[0] == "needs" and partes[2] == "outputs" and f"needs.{partes[1]}.result" in self.otros:
            return ""  # salida no escrita (o job saltado): GitHub da cadena vacía
        if ruta == "steps":
            return self.steps
        if partes[0] == "inputs" and len(partes) == 2:
            return self.inputs.get(partes[1], "")
        if partes[0] == "github" and len(partes) == 2:
            if partes[1] not in self.github:
                raise ValueError(f"github.{partes[1]} sin valor en el ensayo")
            return self.github[partes[1]]
        if partes[0] in ("secrets", "vars") and len(partes) == 2:
            return ""
        if partes[0] == "steps" and len(partes) >= 3:
            s = self.steps.get(partes[1]) or {}
            if partes[2] == "outcome":
                return s.get("outcome", "")
            if partes[2] == "outputs" and len(partes) == 4:
                return (s.get("outputs") or {}).get(partes[3], "")
        raise ValueError(f"referencia no admitida: {ruta}")

    def funcion(self, nombre, args):
        if nombre == "format":
            plantilla = args[0]
            for n, a in enumerate(args[1:]):
                plantilla = plantilla.replace("{%d}" % n, "" if a is None else str(a))
            return plantilla
        if nombre == "always":
            return True
        if nombre == "success":
            return not self.fallo
        if nombre == "failure":
            return self.fallo
        if nombre == "cancelled":
            return False
        if nombre == "toJSON" and len(args) == 1:
            return json.dumps(args[0])
        raise ValueError(f"función no admitida: {nombre}")

    def evaluar(self, expr):
        return _Expr(expr, self).valor()

    def sustituir(self, texto):
        def uno(m):
            v = self.evaluar(m.group(1))
            return json.dumps(v) if isinstance(v, (dict, list)) else ("true" if v is True else "false" if v is False else str(v))
        return re.sub(r"\$\{\{\s*(.*?)\s*\}\}", uno, str(texto))

    def condicion(self, si):
        if si is None:
            return not self.fallo
        e = re.fullmatch(r"\s*\$\{\{\s*(.*?)\s*\}\}\s*", str(si))
        e = e.group(1) if e else str(si)
        v = _verdad(self.evaluar(e))
        return v if re.search(r"\b(always|failure|success|cancelled)\(\)", e) else (v and not self.fallo)


def clave_de_paso(paso_):
    """Nombre estable de un paso en las dos versiones: su `name`, o la acción y su `with.name`, o la primera línea del `run`."""
    if paso_.get("name"):
        return paso_["name"]
    if "uses" in paso_:  # la plantilla del nombre, con las salidas de `entrada` iguales en las dos versiones
        nombre = str((paso_.get("with") or {}).get("name", ""))
        nombre = nombre.replace("needs.entrada.outputs.", "entrada.").replace("steps.entrada.outputs.", "entrada.")
        return paso_["uses"].split("@", 1)[0] + ":" + nombre
    return str(paso_.get("run", "")).strip().splitlines()[0]


def ejecutar_trabajo(job, ctx, co, entorno, acciones, sustitutos=None, salida_dir=None):
    """Corre los pasos de `job` en `co` como el runner: `env` de job y de paso, `if` con `success()` implícito, `${{ … }}`
    sustituidas en `run`, `env` y `with`, salidas por $GITHUB_OUTPUT y `steps.<id>.outcome`. `acciones[uses-sin-versión]
    (paso, with_sustituido)` hace los `uses:`; `sustitutos[clave_de_paso]` sustituye un paso que necesita la red o un
    servicio externo y devuelve sus salidas. Devuelve [(id, clave, outcome, stdout+stderr)]."""
    import subprocess
    from pathlib import Path
    salida_dir = Path(salida_dir or co)
    sustitutos = sustitutos or {}
    env_job = {k: ctx.sustituir(v) for k, v in (job.get("env") or {}).items()}
    registro = []
    for n, paso_ in enumerate(job["steps"]):
        id_, clave = paso_.get("id") or f"__{n}", clave_de_paso(paso_)
        if not ctx.condicion(paso_.get("if")):
            ctx.steps[id_] = {"outcome": "skipped", "conclusion": "skipped", "outputs": {}}
            registro.append((id_, clave, "skipped", ""))
            continue
        texto, ok, salidas = "", True, {}
        try:
            if clave in sustitutos:
                salidas = sustitutos[clave](ctx) or {}
            elif "uses" in paso_:
                accion = paso_["uses"].split("@", 1)[0]
                con = {k: ctx.sustituir(v) for k, v in (paso_.get("with") or {}).items()}
                acciones[accion](paso_, con)
            else:
                out = salida_dir / f".gh-output-{id_}"
                out.write_text("", encoding="utf-8")
                env = dict(entorno, **env_job, GITHUB_OUTPUT=str(out))
                env.update({k: ctx.sustituir(v) for k, v in (paso_.get("env") or {}).items()})
                shell = ["bash", "-eo", "pipefail", "-c"] if paso_.get("shell") == "bash" else ["bash", "-e", "-c"]
                r = subprocess.run(shell + [ctx.sustituir(paso_["run"])], cwd=co, env=env, capture_output=True, text=True)
                texto, ok = r.stdout + r.stderr, r.returncode == 0
                salidas = dict(l.split("=", 1) for l in out.read_text(encoding="utf-8").splitlines() if "=" in l)
        except Exception as exc:  # noqa: BLE001 (un `uses` que falla es un paso fallido, como en el runner)
            texto, ok = f"{type(exc).__name__}: {exc}", False
        estado = "success" if ok else "failure"
        ctx.steps[id_] = {"outcome": estado, "conclusion": estado, "outputs": salidas}
        ctx.fallo = ctx.fallo or not ok
        registro.append((id_, clave, estado, texto))
    return registro


def salidas_de_trabajo(job, ctx):
    """Las `outputs:` del job, evaluadas tras correrlo (lo que verían los `needs.<job>.outputs.*`)."""
    return {k: ctx.sustituir(v) for k, v in (job.get("outputs") or {}).items()}

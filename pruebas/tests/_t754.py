"""T-754 (paso 2): se deshacen SOLO las adaptaciones de los workflows posteriores a la mudanza del motor a motor/.

La mudanza reescribió los literales de ruta (`python motor/herramientas/x.py`, `motor/territorios/...`) y las copias congeladas se
refijaron con ella. Quedaban las rutas que salen de los DATOS del motor (catálogo, contratos, recibos, evidencias), relativas a
motor/: usadas como ruta de fichero desde la raíz del repositorio llevan `motor/` delante (lo escrito en los datos no cambia).
También el PYTHONPATH de los pasos que corren el código de otro árbol (`persistidor/`, `_main/`), los `datos/composicion` del
motor y el `sys.path` de dos pasos. Cada par es (texto de T-754, texto de la mudanza); se aplica a toda cadena del documento.
Idempotente: sin efecto en un documento sin estas adaptaciones. Es la primera capa de `pruebas/tests/_t598a.deshacer_auto` y de
`pruebas/tests/_t379_3b.deshacer`.

Después, `sin_motor` normaliza explícitamente la mudanza (quita `motor/` de las rutas movidas y el PYTHONPATH que añadió), para
que las capas anteriores que casan pasos por su texto o su sha256 de antes de la mudanza sigan casando. Se aplica igual a la
copia congelada (refijada con motor/) cuando se carga con el mismo cargador, así que la comparación no se debilita: solo
deja de distinguir el prefijo `motor/`, que comprueba la propia mudanza (`pruebas/tests/test_mudanza.py`).
"""
import copy
import re

PARES = (
    # Contrato (`contract_path` del catálogo, relativo a motor/) como ruta desde la raíz: P20 y P30.
    ('params="$(jq -r \'.contract_path // empty\' <<<"$row")"\n[[ -z "$params" ]] || params="motor/$params"\n',
     'params="$(jq -r \'.contract_path // empty\' <<<"$row")"\n'),
    ('ruta_en_vista(root, vista, "motor/" + evidence_path)', 'ruta_en_vista(root, vista, evidence_path)'),
    ('ruta_en_vista(root, vista, "motor/" + contract_path)', 'ruta_en_vista(root, vista, contract_path)'),
    ('SOURCE_DECLARATION="motor/${SOURCE_DECLARATION:-', 'SOURCE_DECLARATION="${SOURCE_DECLARATION:-'),
    ('declaration="motor/${declaration:-', 'declaration="${declaration:-'),
    ('--contract-path "${PARAMS#motor/}"', '--contract-path "$PARAMS"'),
    ('src=Path("motor", str(raw).format(**vals))', 'src=Path(str(raw).format(**vals))'),
    ('sections="${sections:+motor/$sections}"\n', ''),
    ("--producer-manifest-path '${manifest#motor/}'", "--producer-manifest-path '$manifest'"),
    # P20 entrada y checkpoints: contrato desde la raíz y comparación de la decisión por nombre lógico.
    ('[[ "$params" == motor/* ]] || params="motor/$params"  # T-754: el catálogo guarda el contrato relativo a motor/; aquí, desde la raíz\n', ''),
    ('decision_params="$(jq -r \'.params // empty\' "$decision")"\n  ', ''),
    ('if [[ "${decision_params#motor/}" != "${PARAMS#motor/}" ]]; then  # T-754: por nombre lógico (checkpoints anteriores a la mudanza)',
     'if [[ "$(jq -r \'.params // empty\' "$decision")" != "$PARAMS" ]]; then'),
    ('--contract-path "${PARAMS#motor/}" --workflow-run-id', '--contract-path "$PARAMS" --workflow-run-id'),
    ('-w /app/motor --entrypoint python ddd-production:${GITHUB_SHA}', '-w /app --entrypoint python ddd-production:${GITHUB_SHA}'),
    ('cp -a .ddd-sources/materialized/. motor/;', 'cp -a .ddd-sources/materialized/. .;'),
    # P00 cadena: el contrato que pasa a P20, los recibos de P11 y el recibo del par.
    ('jq -r \'.contract_path // empty | "motor/" + .\' "$plan"', 'jq -r \'.contract_path // empty\' "$plan"'),
    ('pathlib.Path("motor", "territorios", tid,', 'pathlib.Path("territorios", tid,'),
    ('test -s "motor/$receipt"', 'test -s "$receipt"'),
    # P30: directorios del contrato (relativos a su project_root) y el informe M07.
    ('import os,sys,yaml\nfrom pathlib import Path\ncfg=yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8")) or {}\nio=cfg.get("io") or {}\n',
     'import sys,yaml\nfrom pathlib import Path\ncfg=yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8")) or {}\nio=cfg.get("io") or {}\n'),
    ('pr=(io.get("project_root") or {}).get("path"); base=Path(sys.argv[1]).parent/str(pr) if pr else Path(".")\n'
     'print(os.path.normpath(base/str(((io.get("cache") or {}).get("dir") or ".cache/ddd/preparacion/{run_name}")).format(**vals)))\n'
     'print(os.path.normpath(base/str(((io.get("runs") or {}).get("dir") or "ejecuciones/{run_id}")).format(**vals)))\n',
     'print(str(((io.get("cache") or {}).get("dir") or ".cache/ddd/preparacion/{run_name}")).format(**vals))\n'
     'print(str(((io.get("runs") or {}).get("dir") or "ejecuciones/{run_id}")).format(**vals))\n'),
    ('Path("motor", reconciliation_path)', 'Path(reconciliation_path)'),
    # Puerta reutilizable y P10 (P12): contrato y declaración electoral del catálogo.
    ('--params "motor/$params" --root-dir .', '--params "$params" --root-dir .'),
    ('args+=(--params "motor/$PARAMS"); [[ -n "$DECLARATION" ]] && args+=(--declaration "motor/$DECLARATION")',
     'args+=(--params "$PARAMS"); [[ -n "$DECLARATION" ]] && args+=(--declaration "$DECLARATION")'),
    ('--params "motor/$PARAMS" \\\n', '--params "$PARAMS" \\\n'),
    # P70 y P90: árbol del motor y código del motor.
    ('find motor/territorios -path', 'find territorios -path'),
    ('sys.path.insert(0,"motor/herramientas")\nfrom p75_doble_vuelta_r2', 'sys.path.insert(0,"herramientas")\nfrom p75_doble_vuelta_r2'),
    ('sys.path.insert(0, "motor/herramientas")\nfrom repartir_tests', 'sys.path.insert(0, "herramientas")\nfrom repartir_tests'),
    ("(root / 'motor' / 'territorios').glob(", "(root / 'territorios').glob("),
    ('_main/motor/herramientas/pruebas_web_r2.py', '_main/herramientas/pruebas_web_r2.py'),
    # P90 `revisor_comprobar`: la herramienta de main, en motor/ o (main anterior a la mudanza) en la raíz.
    ('E=motor/herramientas/exigir_revision.py; [[ -f "$E" ]] || E="${E#motor/}"  # T-754: main anterior a la mudanza\ndecision="$(python3 "$E" --ficheros',
     'decision="$(python3 motor/herramientas/exigir_revision.py --ficheros'),
    # datos/composicion es del motor (motor/datos/composicion).
    ('git add -A motor/datos/composicion\n', 'git add -A datos/composicion\n'),
    ('datos/abiertos motor/datos/composicion', 'datos/abiertos datos/composicion'),
    ('|motor/datos/.+\\.(json|csv|md))$', ')$'),
    ('(motor/datos/composicion|datos/resultados)/MANIFEST\\.json', 'datos/(composicion|resultados)/MANIFEST\\.json'),
)
# PYTHONPATH de los pasos que ejecutan el código de otro checkout (añadido por T-754).
PYTHONPATH_OTRO_ARBOL = ("${{ github.workspace }}/persistidor/motor", "${{ github.workspace }}/_main/motor")


def texto(s: str) -> str:
    for nuevo, viejo in PARES:
        s = s.replace(nuevo, viejo)
    return s


def _cadenas(o):
    if isinstance(o, dict):
        return {k: _cadenas(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_cadenas(v) for v in o]
    return texto(o) if isinstance(o, str) else o


_MOVIDAS = ("modulos", "ddd_core", "ddd_motor2", "ddd_ensemble", "paquetes", "configuracion", "territorios", "orchestracion",
            "inputs", "herramientas", "datos/composicion", "datos/movilidad", "datos/naturalidad", "docs/ESTUDIOS/T64_comarcas_partidos",
            "docs/ESTUDIOS/N08_TOPOLOGIA_NACIONAL_20251012", "docs/ESTUDIOS/N08_CACERES_20261012", "docs/ESTUDIOS/N08_CIERRE_NACIONAL_20261013")
_RX_MOTOR = re.compile(r"(?<![\w.-])motor/(?=(?:" + "|".join(re.escape(m) for m in _MOVIDAS) + r")(?![\w-]))")
_PP = "${{ github.workspace }}"


def _sin_motor_texto(s: str) -> str:
    s = _RX_MOTOR.sub("", s)
    s = s.replace(_PP + "/motor:" + _PP, _PP).replace("-e PYTHONPATH=/app/motor:/app/", "-e PYTHONPATH=/app/")
    return s


def _sin_motor(o):
    if isinstance(o, dict):
        return {k: _sin_motor(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_sin_motor(v) for v in o]
    return _sin_motor_texto(o) if isinstance(o, str) else o


def sin_motor(doc):
    """La mudanza deshecha: rutas sin `motor/`, sin el PYTHONPATH de workflow `<workspace>/motor` y sin `motor/` en los demás."""
    if not isinstance(doc, dict):
        return doc
    d = _sin_motor(doc)
    env = d.get("env")
    if isinstance(env, dict) and env.get("PYTHONPATH") == _PP + "/motor":
        del env["PYTHONPATH"]
        if not env:
            del d["env"]
    return d


P80_OPCION = "huellas del motor"
P80_DESC_SUFIJO = "; huellas del motor = huellas M05/motor/motor2 de la rama frente a main y a los checkpoints de R2 (solo lectura)"
P90_PASO = "Guardián de la mudanza del motor — huellas y blobs por nombre lógico (T-754)"
P90_PASO_T756 = "Topes de tamaño del árbol versionado (T-756; este job trae git, la imagen de la suite no)"


def _sin_condiciones_c_d(d):
    """Condición (c): el alcance «huellas del motor» (pasos del job `comparar_p30`) de P80. Condición (d): el paso del guardián de P90. T-756: también el paso del guardián que ejecuta test_t546 (P90 1.11.0)."""
    jobs = d.get("jobs") or {}
    cp = jobs.get("comparar_p30") if d.get("name") == "P80 Verificación del motor" else None
    if isinstance(cp, dict) and "huellas del motor" in str(cp.get("if")):
        cp["if"] = "${{ inputs.alcance == 'comparar con el publicado' }}"
        solo = "${{ inputs.alcance == 'huellas del motor' }}"
        cp["steps"] = [s for s in cp["steps"] if s.get("if") != solo]
        for s in cp["steps"]:
            if s.get("if") == "${{ inputs.alcance == 'comparar con el publicado' }}":
                del s["if"]
            if str(s.get("uses", "")).startswith("actions/checkout") and s.get("with") == {"fetch-depth": 0}:
                del s["with"]
        ent = d.get("on", d.get(True))["workflow_dispatch"]["inputs"]["alcance"]
        ent["options"] = [o for o in ent["options"] if o != P80_OPCION]
        ent["description"] = ent["description"].replace(P80_DESC_SUFIJO, "")
    g = jobs.get("guardian") if isinstance(jobs.get("guardian"), dict) else None
    if g and isinstance(g.get("steps"), list):
        g["steps"] = [s for s in g["steps"] if not (isinstance(s, dict) and s.get("name") in (P90_PASO, P90_PASO_T756))]
    return d


def deshacer(doc):
    if not isinstance(doc, dict):
        return doc
    d = _sin_condiciones_c_d(_cadenas(copy.deepcopy(doc)))
    for job in (d.get("jobs") or {}).values():
        for paso in (job.get("steps") or []) if isinstance(job, dict) else []:
            env = paso.get("env") if isinstance(paso, dict) else None
            if isinstance(env, dict) and env.get("PYTHONPATH") in PYTHONPATH_OTRO_ARBOL:
                del env["PYTHONPATH"]
    return d


def sin_motor_valor(valor):
    """`sin_motor` de un valor suelto (paso, job o cadena): para casar el sha256 de antes de la mudanza."""
    return _sin_motor(valor)


_MUDANZA = None


def a_motor(valor):
    """Lo que la mudanza (motor/herramientas/mudanza.py, solo los destinos bajo motor/) escribe en un valor de antes: para
    restaurar el paso de una capa anterior con las rutas movidas, como en las copias congeladas refijadas."""
    global _MUDANZA
    if _MUDANZA is None:
        from herramientas import mudanza
        mapa = mudanza.cargar_mapa()
        orig = {o: d for o, d in mudanza.origenes(mapa, []).items() if d.startswith("motor/")}
        _MUDANZA = (mudanza, mapa, orig)
    mudanza, mapa, orig = _MUDANZA

    def rec(o):
        if isinstance(o, dict):
            return {k: rec(v) for k, v in o.items()}
        if isinstance(o, list):
            return [rec(v) for v in o]
        if isinstance(o, str):
            s = mudanza.reescribir(o, ".github/workflows/_t754.yml", mapa, orig)[0]
            s = re.sub(r"(?m)^(\s*)PYTHONPATH: \$\{\{ github\.workspace \}\}$", r"\1PYTHONPATH: ${{ github.workspace }}/motor:${{ github.workspace }}", s)
            return re.sub(r"-e PYTHONPATH=/app/(?!motor)", "-e PYTHONPATH=/app/motor:/app/", s)
        return o
    return rec(copy.deepcopy(valor))


def a_motor_texto(texto: str, rel: str) -> str:
    """La mudanza aplicada a un workflow entero (`rel`, p. ej. `.github/workflows/auto-merge.yml`): como `refijar`, con el
    PYTHONPATH de workflow. Para una copia de archivo/legacy/ que la mudanza no reescribió y se compara con una congelada refijada."""
    a_motor("")  # carga la mudanza
    mudanza, mapa, orig = _MUDANZA
    return mudanza.reescribir(texto, rel, mapa, orig)[0]


def aplicar_texto(s: str) -> str:
    """Las adaptaciones de T-754 aplicadas a un texto de la mudanza (el inverso de `texto`): para ejecutar un paso de una
    versión anterior congelada en archivo/legacy/ en el árbol con motor/."""
    for nuevo, viejo in PARES:
        if viejo and nuevo not in s:
            s = s.replace(viejo, nuevo)
    return s

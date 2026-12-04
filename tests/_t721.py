"""T-721 (P00 1.7.2, P10 1.0.14, P20 1.0.14, P30 1.0.9, P00 Campaña 1.4.3): deshace en memoria SOLO lo que añadió T-721, para las
equivalencias con copias congeladas (`test_t379_3b_workflows`, `test_t379_3c_manifiesto`, …).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-04 · ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
Deshace: (a) los pasos `python3 -m herramientas.descargar_artefacto` con `ART_NAME` vuelven a `actions/download-artifact`;
(b) cada `python3 -m herramientas.descargar_artefacto --repo R --run-id X --name|--pattern N --dir D` de un bloque `run` vuelve a
`gh run download X --repo R --name|--pattern N --dir D`; (c) las dos descargas por zip de P10 vuelven a `gh api …/zip`;
(d) el entorno de R2 de los dos pasos de P20 que verifican el paquete. Idempotente; si no hay nada que deshacer, no toca nada.
"""
from __future__ import annotations

import copy
import re

UBICACION = "actions/download-artifact"
SHA = "9000827ccba6bdab643e8b6fd33ac0654aef8333"
# Los pasos que no llevaban token/repositorio/run-id: bajaban del run en curso con los valores por omisión de la acción.
CORTO = re.compile(r"\$\{\{ inputs\.generation_preflight_artifact_name \}\}$|ddd-official-inputs-|ddd-source-package-\$\{\{ github\.run_id \}\}|"
                   r"ddd-source-package-\$\{\{ needs\.\w+\.outputs\.territory_id \}\}")
ENV_R2 = ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_DEFAULT_REGION", "R2_ACCOUNT_ID", "R2_BUCKET")
RX_BASH = re.compile(r"python3 -m herramientas\.descargar_artefacto --repo (?P<repo>\"[^\"]+\"|\S+) --run-id (?P<run>\"[^\"]+\"|\S+) "
                     r"(?P<k>--name|--pattern) (?P<n>\"[^\"]+\"|'[^']+'|\S+) --dir (?P<d>\"[^\"]+\"|\S+)")
def _sin_sangria(t):  # el `run` cargado de un bloque YAML ya no lleva los 10 espacios del fichero
    return "".join(l[10:] if l.startswith(" " * 10) else l for l in t.splitlines(True))


ZIP_SNAPSHOT = (_sin_sangria('''          aid="$(jq -r .id <<<"$art")"
          python3 -m herramientas.descargar_artefacto --repo "$GITHUB_REPOSITORY" --zip-id "$aid" --out snapshot.zip  # T-721
'''), _sin_sangria('''          aid="$(jq -r .id <<<"$art")"; gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/$aid/zip" > snapshot.zip
'''))
IMAGENES_NUEVO = _sin_sangria("""            # T-721: por el envoltorio único; si la cuota y R2 no lo dan, se empieza de cero (como con un digest distinto)
            real=ausente
            if python3 -m herramientas.descargar_artefacto --repo "${{ github.repository }}" --zip-id "$id" --out "$RUNNER_TEMP/previo.zip"; then
              real="sha256:$(sha256sum "$RUNNER_TEMP/previo.zip" | cut -d' ' -f1)"
            fi
""")
IMAGENES_VIEJO = _sin_sangria("""            gh api "repos/${{ github.repository }}/actions/artifacts/$id/zip" > "$RUNNER_TEMP/previo.zip"
            real="sha256:$(sha256sum "$RUNNER_TEMP/previo.zip" | cut -d' ' -f1)"
""")


def _bash(m):
    repo = "" if (m["k"] == "--pattern" and m["repo"] == '"$GITHUB_REPOSITORY"') else f" --repo {m['repo']}"
    return f"gh run download {m['run']}{repo} {m['k']} {m['n']} --dir {m['d']}"


def _paso_accion(s, con_version):
    e = s["env"]
    w = {"name": e["ART_NAME"], "path": e["ART_DIR"]}
    if not CORTO.match(e["ART_NAME"]):
        w.update({"github-token": "${{ github.token }}", "repository": "${{ github.repository }}", "run-id": e["ART_RUN_ID"]})
    n = {k: v for k, v in s.items() if k not in ("shell", "env", "run")}
    if str(n.get("name", "")).endswith("(T-721)"):  # el paso de P10 no tenía nombre
        del n["name"]
    n["uses"] = f"{UBICACION}@{SHA}" if con_version else UBICACION  # `leer` normaliza `uses:` sin versión (tests/_uses_sin_version.py)
    n["with"] = w
    return n


def deshacer(nombre, doc):
    d = copy.deepcopy(doc)
    # Un documento cargado sin normalizar (fixtures antiguas) conserva `accion@sha` en los demás `uses`.
    con_version = any("@" in str(s.get("uses", "")) for j in (d.get("jobs") or {}).values() for s in j.get("steps") or [])
    for job in (d.get("jobs") or {}).values():
        nuevos = []
        for s in job.get("steps") or []:
            if "ART_NAME" in (s.get("env") or {}) and "herramientas.descargar_artefacto" in str(s.get("run", "")):
                nuevos.append(_paso_accion(s, con_version))
                continue
            if isinstance(s.get("run"), str):
                r = RX_BASH.sub(_bash, s["run"])
                r = r.replace(ZIP_SNAPSHOT[0], ZIP_SNAPSHOT[1])
                r = r.replace(IMAGENES_NUEVO, IMAGENES_VIEJO)
                s["run"] = r
                if "verificar_bytes_paquete" in r and str(nombre).startswith("p20-distritos"):
                    for k in ENV_R2:
                        (s.get("env") or {}).pop(k, None)
            nuevos.append(s)
        if "steps" in job:
            job["steps"] = nuevos
    return d


deshacer_cadena = deshacer_campana = lambda doc: deshacer("", doc)

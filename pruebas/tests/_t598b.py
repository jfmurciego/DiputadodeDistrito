"""T-598b (P10 1.1.0, P20 1.1.0, P30 1.1.0, cadena de P00 1.8.0, puerta 1.6.0, P40 1.14.0, P70 1.4.0): deshace los pasos de R2
para comparar con las copias congeladas.

Cada paso que toca T-598b (lleva `producto_r2.py` o lee una salida `identidad`) vuelve a ser el paso de la versión anterior en la
misma posición del job (la copia de `archivo/legacy/workflows/` de la raíz, que está en la imagen de CI): T-598b sustituye pasos uno a
uno, sin añadir ni quitar ninguno. Las salidas de job que leen `outputs.identidad` vuelven a `outputs.artifact-digest`. Idempotente y
sin efecto en un documento sin pasos de T-598b. `pruebas/tests/test_t598b_producto_r2.py` lee los workflows reales, sin deshacer nada.
P70: la anterior (1.3.1) se lee sin T-695 (`pruebas/tests/_t695.texto`): T-598b reescribe ese listado por nombre y quienes comparan P70 ya
deshacen T-695 en el texto; y `validar_m08` vuelve a llamar a la puerta sin `secrets:`.
"""
import copy
import json
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
ANTERIOR = {
    "p00-cadena": "p00-cadena_v1.7.2_20261204.yml",
    "p10-fuentes": "p10-fuentes_v1.0.14_20261204.yml",
    "p20-distritos": "p20-distritos_v1.0.17_20261204.yml",
    "p30-resultados-electorales": "p30-resultados-electorales_v1.0.9_20261204.yml",
    "p40-publicacion": "p40-publicacion_v1.13.0_20261204.yml",
    "_reutilizable-puerta-validacion": "_reutilizable-puerta-validacion_v1.5.1_20261204.yml",
    "p70-archivo": "p70-archivo_v1.3.1_20261204.yml",
}


def _clave(nombre: str) -> str | None:
    n = (nombre or "").removesuffix(".yml")
    if n == "vista":  # vista de P10 (pruebas/tests/test_t375_p10_equivalencia.py)
        return "p10-fuentes"
    return next((k for k in ANTERIOR if n == k or n.startswith(k)), None)


@lru_cache(maxsize=None)
def _anterior(clave: str) -> dict:
    texto = (ROOT / "archivo/legacy" / "workflows" / ANTERIOR[clave]).read_text(encoding="utf-8")
    if clave == "p70-archivo":
        from tests import _t695
        texto = _t695.texto(texto)
    return yaml.safe_load(texto)


def tocado(x) -> bool:
    s = json.dumps(x, ensure_ascii=False)
    return "producto_r2.py" in s or "outputs.identidad" in s or "--estado-dir" in s


def _job_anterior(viejo: dict, jn: str, job: dict) -> dict | None:
    if jn in viejo["jobs"]:
        return viejo["jobs"][jn]
    nombres = [s.get("name") or s.get("id") for s in job.get("steps") or []]
    return next((j for j in viejo["jobs"].values() if [s.get("name") or s.get("id") for s in j.get("steps") or []] == nombres), None)


@lru_cache(maxsize=None)
def _vistas_anteriores(tipo: str) -> dict:
    """La vista de P10 (pruebas/tests/generar_vistas_p10.py) hecha con la P10 anterior: sus jobs ya llevan los nombres y `needs` de la vista."""
    import sys
    sys.path.insert(0, str(ROOT / "pruebas/tests"))
    import generar_vistas_p10 as vistas
    return yaml.safe_load(vistas.vista(tipo, (ROOT / "archivo/legacy" / "workflows" / ANTERIOR["p10-fuentes"]).read_text(encoding="utf-8")))


def deshacer(nombre, doc):
    clave = _clave(nombre)
    if clave is None or not tocado(doc):
        return doc
    d = copy.deepcopy(doc)
    viejo = _anterior(clave)
    if nombre == "vista":
        tipo = "p12" if "electorales" in (d.get("jobs") or {}) else "p11"
        viejo = _vistas_anteriores(tipo)
    for jn, job in (d.get("jobs") or {}).items():
        if clave == "p70-archivo" and "uses" in job and "secrets" not in (viejo["jobs"].get(jn) or {}):
            job.pop("secrets", None)  # validar_m08: `secrets: inherit` para que la puerta lea R2
        if not tocado(job):
            continue
        antes = _job_anterior(viejo, jn, job)
        if antes is None:
            continue
        # Único paso añadido por T-598b (no sustituye a ninguno): la caché de imágenes de P10 para reanudar.
        pasos = [x for x in job.get("steps") or [] if not str(x.get("name", "")).startswith("Caché para reanudar")]
        job["steps"] = pasos
        pasos_antes = antes.get("steps") or []
        if len(pasos) == len(pasos_antes):
            job["steps"] = [copy.deepcopy(pa) if tocado(p) else p for p, pa in zip(pasos, pasos_antes)]
        for k, v in list((job.get("outputs") or {}).items()):
            if tocado(v):
                job["outputs"][k] = copy.deepcopy(antes["outputs"][k])
    return d


# ---- R2 simulado para los tests que ejecutan pasos reales (una CLI `aws` falsa; un directorio hace de bucket) ----
HERR = ROOT / "motor/herramientas" / "producto_r2.py"


def con_ruta_absoluta(run: str) -> str:
    """El bloque `run` con la herramienta por ruta absoluta (los tests lo ejecutan fuera del repositorio)."""
    return run.replace("motor/herramientas/producto_r2.py", str(HERR))


def r2_simulado(d: Path) -> dict:
    """Crea `aws` falsa y bucket en `d`; devuelve las variables de entorno que hay que añadir."""
    from tests.test_t598b_producto_r2 import FAKE_AWS
    b = d / "bin-r2"
    b.mkdir(exist_ok=True)
    (b / "aws").write_text(FAKE_AWS, encoding="utf-8")
    (b / "aws").chmod(0o755)
    (d / "bucket").mkdir(exist_ok=True)
    return {"PATH_R2": str(b), "FAKE_BUCKET": str(d / "bucket"), "AWS_ACCESS_KEY_ID": "k", "AWS_SECRET_ACCESS_KEY": "s",
            "R2_ACCOUNT_ID": "a", "R2_BUCKET": "b"}


def subir_producto(env: dict, run: str, nombre: str, directorio: Path) -> str:
    """Sube `directorio` como producto con producto_r2.py y devuelve su identidad."""
    import os
    import subprocess
    import sys
    e = {**os.environ, **env, "PATH": f"{env['PATH_R2']}:{os.environ['PATH']}", "GITHUB_RUN_ID": str(run), "GITHUB_OUTPUT": os.devnull}
    p = subprocess.run([sys.executable, str(HERR), "subir", "--nombre", nombre, "--dir", str(directorio)], env=e, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr)
    return next(t.split("=", 1)[1] for t in p.stdout.split() if t.startswith("identidad="))


# ---- P40 1.14.0: el único cambio es la descarga de una campaña (`descargar_run.sh`). Literal, sin depender de archivo/legacy/ (lo usa
# `pruebas/tests/_t709.texto`, que devuelve el paso a la 1.11.1 sin leer copias). Con la sangría del `run:` ya quitada, como llega del YAML.
P40_NUEVO = r'''  # T-598b: la cadena de P00 escribe estos productos en R2 (identidad del índice canónico verificada al bajarlos);
  # una campaña anterior a T-598b, de Actions como antes.
  # Identidad acreditada (artifact_digest de la fase en el manifiesto de la campaña) para el M06 y el M08; el resto, la de R2.
  # Solo 44 es «no está»: con el M06 en R2 todo lo obligatorio debe estar y no hay respaldo; sin el M06 en R2 (campaña
  # anterior a T-598b, sin identidad) nada puede estar en R2 y se baja de Actions. 45, R2 caído o una mezcla: falla.
  desde_r2() {  # $1 nombre → código de producto_r2.py bajar
    local ident r=0
    ident="$(jq -r --arg a "$1" '[.phases[]? | select(.artifact == $a) | .artifact_digest // empty][0] // empty' "$man")"
    GITHUB_OUTPUT=/dev/null python3 motor/herramientas/producto_r2.py bajar --run "$run" --nombre "$1" --identidad "$ident" \
      --destino "$root/$1" >/dev/null || r=$?
    return "$r"
  }
  modo_campana=r2
  m06="ddd-state-$run-M06-$ns"; rc_m06=0
  desde_r2 "$m06" || rc_m06=$?
  if [[ "$rc_m06" == 0 ]]; then
    for n in "ddd-audit-$run-$ns" "ddd-decision-$run-$ns" "ddd-audit-electoral-$run-$ns" "ddd-state-$run-M08-$ns"; do
      rc=0; desde_r2 "$n" || rc=$?
      case "$n:$rc" in
        *:0) ;;
        ddd-audit-electoral-*:44|ddd-state-*-M08-*:44) ;;  # sin parte electoral (solo el mapa)
        *:44) echo "$n no está en R2 para $ns; producto de más de 14 días: rehacer con P00" > ".ddd-publication/descargas/$k.fallo"; exit 1 ;;
        *) echo "$n en R2 no utilizable (rc $rc) para $ns" > ".ddd-publication/descargas/$k.fallo"; exit 1 ;;
      esac
    done
  elif [[ "$rc_m06" == 44 ]]; then
    for n in "ddd-audit-$run-$ns" "ddd-decision-$run-$ns" "ddd-audit-electoral-$run-$ns" "ddd-state-$run-M08-$ns"; do
      erc=0; GITHUB_OUTPUT=/dev/null python3 motor/herramientas/producto_r2.py existe --run "$run" --nombre "$n" >/dev/null || erc=$?
      case "$erc" in
        44) ;;  # no está: lo esperado en una campaña anterior a T-598b
        0) echo "$n está en R2 pero el M06 no: campaña incoherente ($ns)" > ".ddd-publication/descargas/$k.fallo"; exit 1 ;;
        *) echo "R2 no responde al comprobar $n (rc $erc) para $ns" > ".ddd-publication/descargas/$k.fallo"; exit 1 ;;
      esac
    done
    rm -rf "$root"; mkdir -p "$root"
    modo_campana=campana
    if ! gh run download "$run" "${pats[@]}" --dir "$root"; then
      # T-733: el M06 de la campaña caducó en Actions: el mínimo de R2 (ddd-minimo-<run>-M06-<ns>: sha256 del índice, MANIFEST_MINIMO y
      # digest del manifiesto en git) con la misma lista_completa; solo el mapa. Si no cuadra, PARADA P40_PRODUCTO_CADUCADO.
      rm -rf "$root"; mkdir -p "$root"; respaldo_rc=0
      python motor/herramientas/p40_respaldo_r2.py "$run" "$root" --campana "$ns" > ".ddd-publication/descargas/$k.r2" 2>&1 || respaldo_rc=$?
      cat ".ddd-publication/descargas/$k.r2"
      if (( respaldo_rc == 44 )); then
        # Ni en R2 (producto ni mínimo) ni en Actions: se rehace con la P00 (Planificador, 04-12).
        { sed -n 's/^.*::error::\(P40_PRODUCTO_CADUCADO\)/\1/p' ".ddd-publication/descargas/$k.r2" | sed -n 1p | tr -d '\n'
          echo "; producto de más de 14 días: rehacer con P00"; } > ".ddd-publication/descargas/$k.fallo"; exit 1
      elif (( respaldo_rc != 0 )); then
        echo "el run $run no se pudo descargar para $ns" > ".ddd-publication/descargas/$k.fallo"; exit 1
      fi
      modo_campana=campana+r2
    fi
  else
    echo "$m06 en R2 no utilizable (rc $rc_m06) para $ns" > ".ddd-publication/descargas/$k.fallo"; exit 1'''
P40_VIEJO = r'''  modo_campana=campana
  if ! gh run download "$run" "${pats[@]}" --dir "$root"; then
    # T-733: el M06 de la campaña caducó en Actions: el mínimo de R2 (ddd-minimo-<run>-M06-<ns>: sha256 del índice, MANIFEST_MINIMO y
    # digest del manifiesto en git) con la misma lista_completa; solo el mapa. Si no cuadra, PARADA P40_PRODUCTO_CADUCADO.
    rm -rf "$root"; mkdir -p "$root"; respaldo_rc=0
    python motor/herramientas/p40_respaldo_r2.py "$run" "$root" --campana "$ns" > ".ddd-publication/descargas/$k.r2" 2>&1 || respaldo_rc=$?
    cat ".ddd-publication/descargas/$k.r2"
    if (( respaldo_rc == 44 )); then
      sed -n 's/^.*::error::\(P40_PRODUCTO_CADUCADO\)/\1/p' ".ddd-publication/descargas/$k.r2" | sed -n 1p > ".ddd-publication/descargas/$k.fallo"; exit 1
    elif (( respaldo_rc != 0 )); then
      echo "el run $run no se pudo descargar para $ns" > ".ddd-publication/descargas/$k.fallo"; exit 1
    fi
    modo_campana=campana+r2'''


# P40 1.14.0, rama «completa» (un run que no es de campaña): las dos descargas de Actions por el envoltorio de T-721.
P40_COMPLETA_NUEVO = r'''# T-305: orden Actions (selectiva → completa, como siempre) → R2 solo si ninguna da producto → error claro.
# T-598b: las dos descargas de Actions por el envoltorio de T-721 (cuota reintentada con tope), un patrón por llamada: vale si
# algún patrón trae algo (como `gh run download` con varios) y falla si uno da otro error que «no está» (44).
bajar_patrones() {
  local hay=0 rc
  while (( $# )); do
    rc=0; python3 -m herramientas.descargar_artefacto --repo "$GITHUB_REPOSITORY" --run-id "$run" --pattern "$2" --dir "$root" || rc=$?
    case "$rc" in 0) hay=1 ;; 44) ;; *) return "$rc" ;; esac
    shift 2
  done
  (( hay ))
}
if ! bajar_patrones "${pats[@]}" || ! lista_completa; then
  echo "::warning::$run: la descarga selectiva falló o no trae estado, decisión, manifiesto, auditoría y producto; descarga completa ddd-*"
  modo=completa; estado_usado=completo
  rm -rf "$root"; mkdir -p "$root"
  if ! bajar_patrones --pattern 'ddd-*'; then'''
P40_COMPLETA_VIEJO = r'''# T-305: orden Actions (selectiva → completa, como siempre) → R2 solo si ninguna da producto → error claro.
if ! gh run download "$run" "${pats[@]}" --dir "$root" || ! lista_completa; then
  echo "::warning::$run: la descarga selectiva falló o no trae estado, decisión, manifiesto, auditoría y producto; descarga completa ddd-*"
  modo=completa; estado_usado=completo
  rm -rf "$root"; mkdir -p "$root"
  if ! gh run download "$run" --pattern 'ddd-*' --dir "$root"; then'''


def texto_p40(t: str) -> str:
    """Deshace T-598b en el texto del paso de descarga de P40 (las dos ramas; idempotente)."""
    return t.replace(P40_NUEVO, P40_VIEJO).replace(P40_COMPLETA_NUEVO, P40_COMPLETA_VIEJO)

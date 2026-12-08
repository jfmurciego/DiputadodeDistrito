# PROYECTO: Diputado de Distrito
# VERSIÓN: 1.0.0 · FECHA: 2026-12-04 · ESTADO: candidato
# ANTERIOR: ninguna (fichero nuevo)
# T-721 (revisión de #1335): descarga de un CANDIDATO dentro de un bucle de selección (`source motor/herramientas/descargar_candidato.sh`).
# Códigos de `motor/herramientas/descargar_artefacto.py`: 0 descargado; 44 ausente o caducado y 42 otro fallo = candidato no válido (return 1: el
# bucle pasa al siguiente); 75 (cuota de Actions sin respaldo de R2) y 45 (sha256 de R2 distinto) NO son «candidato no válido»: paran el
# paso con su causa (`exit`, también dentro de `if !` o `||`) y no se elige un run más viejo. DDD_DESCARGA_CMD sustituye al envoltorio (tests).
baja_candidato() {
  local rc=0 err
  err="$(mktemp)"
  ${DDD_DESCARGA_CMD:-python3 -m herramientas.descargar_artefacto} "$@" >/dev/null 2>"$err" || rc=$?
  if (( rc == 75 || rc == 45 )); then
    cat "$err" >&2
    rm -f "$err"
    echo "::error::DESCARGA_DETENIDA: la descarga terminó con $rc (75 = cuota de Actions sin copia en R2; 45 = sha256 de R2 distinto); no se prueba otro candidato." >&2
    exit "$rc"
  fi
  rm -f "$err"
  (( rc == 0 )) || return 1
}

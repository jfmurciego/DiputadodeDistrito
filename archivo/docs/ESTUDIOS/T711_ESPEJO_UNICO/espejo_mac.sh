#!/bin/sh
# PROYECTO: Diputado de Distrito
# VERSIÓN: 1.0.6
# CAMBIOS: 1.0.6 (T-762 5/5): solo el sha256 de motor/herramientas/espejo_unico.py (1.0.6, por el de espejo_ine_ogc.py 1.3.2: su tabla de cobertura pasa a archivo/docs/ESTUDIOS/).
# CAMBIOS: 1.0.5 (T-754, D-295): trae motor/herramientas/espejo_unico.py y fija su sha256 nuevo (por el de espejo_ine_ogc.py y la mudanza del motor a motor/). D-295: rutas de datos resueltas contra motor/ (raiz_motor). El resto, idéntico.
# ANTERIOR: archivo/legacy/espejo_unico_mac_t711_v1.0.5_20261208.sh
# ANTERIOR (1.0.5): archivo/legacy/espejo_unico_mac_t711_v1.0.4_20261207.sh
# FECHA: 2026-12-08
# ESTADO: candidato
# ANTERIOR (1.0.4): legacy/espejo_unico_mac_t711_v1.0.3_20261207.sh
# CAMBIOS: 1.0.4 (T-750b): solo el sha256 de herramientas/espejo_unico.py (1.0.4, por el de espejo_ine_ogc.py: su ruta al catálogo pasa a datos/fuentes/). 1.0.3 (T-599): solo el sha256 de herramientas/espejo_unico.py (1.0.3, por el de subir_fuentes_r2.py 1.3.1). 1.0.2 (T-747c): solo el sha256 de herramientas/espejo_unico.py (1.0.2, por el de subir_fuentes_r2.py 1.3.0). 1.0.1 (T-599): solo el sha256 de herramientas/espejo_unico.py (1.0.1, por el de subir_fuentes_r2.py 1.2.0). 1.0.0: fichero nuevo (T-711). Un único guion para el Mac del propietario (zsh o sh) que sustituye a docs/ESTUDIOS/T683_ESPEJO_INE/espejo_mac.sh y a docs/ESTUDIOS/T691_ESPEJO_CENSO2011/espejo_mac.sh:
#   baja SOLO lo que falte, de cualquier edición o fuente que declaren orchestracion/espejo_ine_ogc_secciones.json y orchestracion/fuentes_r2.json (sin listas escritas a mano). Todo el trabajo lo hace
#   herramientas/espejo_unico.py (que reutiliza espejo_ine_ogc.py y subir_fuentes_r2.py); este guion solo lo trae de main, comprueba su sha256 (el de abajo) y lo ejecuta.
# MOTIVO: Interior, el INE y otros portales rechazan la nube; dos guiones con dos listas se quedaban viejos con cada edición nueva.
# NECESITA: gh (en ~/.local/bin, con sesión y, para subir, permiso de escritura), curl, shasum y python3 (3.8 o más; en un Mac sin él: xcode-select --install). No instala nada.
# USO (zsh del Mac; el guion va a un fichero, no pegado en la terminal; con la frase del propietario que autoriza crear los releases y subir):
#   pbpaste > f.sh                (tras copiar el contenido de este fichero; comprueba antes: shasum -a 256 f.sh)
#   zsh f.sh --en-seco            (lista lo que falta y nada más; no baja ni sube)
#   zsh f.sh --solo-bajar         (baja, compara y valida; escribe los MANIFIESTO en ~/ddd-espejo y NO toca ningún release)
#   zsh f.sh                      (baja lo que falta, lo valida y lo sube sin sobrescribir)
#   zsh f.sh --solo fuente-ine-ogc-secciones-2023     (solo ese release; se puede repetir)
# Pega en el chat el bloque entre «RESUMEN PARA PEGAR EN EL CHAT» y «FIN» (uno solo, con todas las piezas). Si para (NO_DETERMINISTA, HUELLA_DISTINTA_DEL_INDICE...), pega también el DIAGNOSTICO y NO borres ~/ddd-espejo.
# Se puede repetir sin estropear nada: lo que el release ya tiene se comprueba y se salta; nunca sobrescribe. Trabajo en ${DDD_TRABAJO:-~/ddd-espejo} (se puede borrar al terminar).

PATH="$HOME/.local/bin:$PATH"
export PATH
LC_ALL=C
export LC_ALL
REPO="jfmurciego/DiputadodeDistrito"
UNICO_SHA256="cab64e811bb2aa04b25f53292a6655df62e12ae57ba13fad70a6ed4cb48bc666"
TRABAJO="${DDD_TRABAJO:-$HOME/ddd-espejo}"

fallo() { echo "ERROR: $1" >&2; exit 1; }

command -v gh > /dev/null 2>&1 || fallo "no encuentro gh (esperado en ~/.local/bin)"
command -v curl > /dev/null 2>&1 || fallo "no encuentro curl"
command -v shasum > /dev/null 2>&1 || fallo "no encuentro shasum"
PY="$(command -v python3)"
[ -n "$PY" ] || fallo "PYTHON_NO_ENCONTRADO: este guion necesita python3 (3.8 o más); en un Mac: xcode-select --install"
"$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' || fallo "PYTHON_ANTIGUO: hace falta python3 3.8 o más"
gh auth status > /dev/null 2>&1 || fallo "gh no tiene sesión: ejecuta 'gh auth login'"
mkdir -p "$TRABAJO/codigo/herramientas" || fallo "no puedo crear $TRABAJO"

gh api -H "Accept: application/vnd.github.raw" "repos/$REPO/contents/motor/herramientas/espejo_unico.py?ref=main" > "$TRABAJO/codigo/herramientas/espejo_unico.py" || fallo "no pude traer motor/herramientas/espejo_unico.py de main"
[ "$(shasum -a 256 "$TRABAJO/codigo/herramientas/espejo_unico.py" | cut -d' ' -f1)" = "$UNICO_SHA256" ] \
  || fallo "UNICO_CAMBIADO: motor/herramientas/espejo_unico.py de main no tiene el sha256 que fija este guion ($UNICO_SHA256); pide al Coordinador un guion nuevo"

exec "$PY" -I "$TRABAJO/codigo/herramientas/espejo_unico.py" --fuera-del-repositorio --trabajo "$TRABAJO" "$@"

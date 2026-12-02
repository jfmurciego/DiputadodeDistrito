#!/bin/sh
# PROYECTO: Diputado de Distrito
# VERSIÓN: 1.0.0
# FECHA: 2026-12-02
# ESTADO: candidato
# CAMBIOS: fichero nuevo (T-683): baja del INE las 52 respuestas OGC de secciones censales y el padrón 65034 vivo, calcula sus sha256 y los sube al release `fuente-ine-ogc-secciones-2025`.
# MOTIVO: el INE corta la conexión a los runners y a la nube; se ejecuta en el Mac del propietario (zsh), donde el INE contesta.
# ANTERIOR: ninguna (fichero nuevo)
# USO (Mac, con la frase del propietario que autoriza crear el release y subir):
#   pbpaste > espejo_ine_mac.sh      # tras copiar el contenido de este fichero
#   zsh espejo_ine_mac.sh            # variable opcional: REF=<rama o commit> (por defecto main)
# Necesita: gh (en ~/.local/bin) con sesión iniciada y permiso de escritura en el repositorio, python3 y curl. No instala nada. No sobrescribe nada del release.
# Duración: unos 52 x 2 peticiones OGC más el padrón (~1,6 GB en streaming; 20-40 min según la conexión).

PATH="$HOME/.local/bin:$PATH"
export PATH
REPO="jfmurciego/DiputadodeDistrito"
REF="${REF:-main}"
BASE="https://raw.githubusercontent.com/$REPO/$REF"
TRABAJO="$HOME/ddd-espejo-ine"

fallo() { echo "ERROR: $1" >&2; exit 1; }

command -v gh >/dev/null 2>&1 || fallo "no encuentro gh (esperado en ~/.local/bin)"
command -v python3 >/dev/null 2>&1 || fallo "no encuentro python3"
command -v curl >/dev/null 2>&1 || fallo "no encuentro curl"
gh auth status >/dev/null 2>&1 || fallo "gh no tiene sesión: ejecuta 'gh auth login'"
PUSH="$(gh api "repos/$REPO" --jq '.permissions.push' 2>/dev/null)"
[ "$PUSH" = "true" ] || fallo "gh no tiene permiso de escritura en $REPO (permissions.push=$PUSH)"

mkdir -p "$TRABAJO/salida" || fallo "no puedo crear $TRABAJO"
curl -fsSL "$BASE/herramientas/espejo_ine_ogc.py" -o "$TRABAJO/espejo_ine_ogc.py" || fallo "no puedo bajar la herramienta de $REF"
curl -fsSL "$BASE/orchestracion/espejo_ine_ogc_secciones.json" -o "$TRABAJO/indice.json" || fallo "no puedo bajar el índice de $REF"
python3 -c "import json,sys; d=json.load(open(sys.argv[1])); assert len(d['piezas'])==53, len(d['piezas'])" "$TRABAJO/indice.json" || fallo "el índice de $REF no tiene las 53 piezas"

echo "== 1/2 Bajando del INE (52 provincias x2 y el padrón) a $TRABAJO/salida =="
python3 "$TRABAJO/espejo_ine_ogc.py" bajar --indice "$TRABAJO/indice.json" --salida "$TRABAJO/salida" || fallo "la descarga falló (NO_DETERMINISTA, HTML o red); no se ha subido nada"

echo "== 2/2 Subiendo al release (sin sobrescribir) =="
python3 "$TRABAJO/espejo_ine_ogc.py" subir --indice "$TRABAJO/indice.json" --salida "$TRABAJO/salida" || fallo "la subida falló; se puede repetir: lo ya subido se respeta"

echo
echo "== RESUMEN PARA PEGAR EN EL CHAT (asset sha256 bytes) =="
python3 - "$TRABAJO/salida/MANIFIESTO.json" <<'PY'
import json, sys
m = json.load(open(sys.argv[1]))
print("descargado_en", m["descargado_en"])
for p in m["piezas"]:
    extra = " contenido_sha256=" + p["contenido_sha256"] if p.get("contenido_sha256") else ""
    print(p["asset"], p["sha256"], p["bytes"], extra)
PY
echo "== FIN =="

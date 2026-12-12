#!/usr/bin/env bash
# PROYECTO: Diputado de Distrito
# FICHERO: motor/herramientas/p80_en_imagen.sh
# VERSIÓN: 1.0.1
# CAMBIOS 1.0.1 (T-522): aws se monta con su carpeta y va en el PATH del contenedor (antes solo el ejecutable en /usr/local/bin, separado de sus bibliotecas: P80_AWS_EN_IMAGEN, run 48894205009); `aws --version` ya no oculta su salida.
# MOTIVO: el P80 «motor vigente» del estudio T-522 falló al arrancar.
# ANTERIOR: archivo/legacy/herramientas/p80_en_imagen_v1.0.0_20261203.sh
# FECHA: 2026-12-12
# ESTADO: candidato
# QUÉ HACE: P80 ejecuta el motor DENTRO de la imagen ddd-production:${GITHUB_SHA}, la misma que construye P20 (D-284). Un contenedor por job
#   (`ddd-p80`), con el árbol montado en /app, para que lo instalado en un paso (cadenas) siga en los siguientes.
#   arrancar          levanta el contenedor y falla cerrada si el entorno no es el de producción (`entorno_imagen.py comprobar`).
#   ejecutar CMD...   ejecuta CMD en el contenedor con el usuario del runner; ejecutar-root CMD... lo hace como root (solo pip). Reenvía las variables de la lista, solo las definidas.
#   parar             devuelve la propiedad de lo escrito y borra el contenedor.
set -euo pipefail
NOMBRE=ddd-p80
IMAGEN="ddd-production:${GITHUB_SHA:?falta GITHUB_SHA}"
REENVIAR=(PYTHONHASHSEED T TERRITORIOS FUNCION CADENAS VERSIONES GITHUB_SHA DDD_IMAGEN
          AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_DEFAULT_REGION R2_ACCOUNT_ID R2_BUCKET)
export DDD_IMAGEN="$IMAGEN"

envs() { for n in "${REENVIAR[@]}"; do [[ -n "${!n+x}" ]] && printf -- '-e\n%s\n' "$n"; done; }

case "${1:-}" in
  arrancar)
    mapfile -t E < <(envs)
    # La imagen es la de ESTE árbol: lo que COPY . /app metió dentro (sin montar nada) tiene el mismo sha256 que el operacion/Dockerfile y el lock del checkout.
    for f in operacion/Dockerfile operacion/requirements.lock; do
      dentro="$(docker run --rm --entrypoint sha256sum "$IMAGEN" "/app/$f" | cut -d' ' -f1)"
      fuera="$(sha256sum "$f" | cut -d' ' -f1)"
      [[ -n "$dentro" && "$dentro" == "$fuera" ]] || { echo "::error::P80_IMAGEN_DISTINTA: $f de la imagen $IMAGEN (${dentro:-ilegible}) no es el del árbol (${fuera})"; exit 4; }
    done
    # aws (CLI v2 del runner, con su propio intérprete) solo lee/baja el paquete de R2; no interviene en el cálculo.
    aws_dir="$(dirname "$(readlink -f "$(command -v aws)")")"
    docker run -d --name "$NOMBRE" -v "$PWD:/app" -w /app -v "$aws_dir:$aws_dir:ro" \
      -e "PATH=$aws_dir:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
      --entrypoint sleep "$IMAGEN" infinity >/dev/null
    docker exec "${E[@]}" "$NOMBRE" python motor/herramientas/entorno_imagen.py comprobar
    docker exec "$NOMBRE" aws --version || { echo "::error::P80_AWS_EN_IMAGEN: el CLI aws del runner no corre dentro de la imagen"; exit 4; }
    ;;
  ejecutar)
    # Como el usuario del runner: lo que se escribe en /app (bateria/…) queda legible y modificable por los pasos del runner.
    shift
    mapfile -t E < <(envs)
    exec docker exec -i --user "$(id -u):$(id -g)" -e HOME=/tmp "${E[@]}" "$NOMBRE" "$@"
    ;;
  ejecutar-root)
    # Solo para instalar (pip) dentro del contenedor; nada se escribe en /app.
    shift
    mapfile -t E < <(envs)
    exec docker exec -i "${E[@]}" "$NOMBRE" "$@"
    ;;
  parar)
    docker exec "$NOMBRE" chown -R "$(id -u):$(id -g)" /app/bateria 2>/dev/null || true
    docker rm -f "$NOMBRE" >/dev/null 2>&1 || true
    ;;
  *) echo "uso: p80_en_imagen.sh arrancar | ejecutar CMD... | ejecutar-root CMD... | parar" >&2; exit 2 ;;
esac

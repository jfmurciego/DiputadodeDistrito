# PROYECTO: Diputado de Distrito
# VERSIÓN: 1.4.0
# NOMBRE DE VERSIÓN: Procedimiento modular con entorno GerryChain aislado y OR-Tools
# FECHA: 2026-12-18
# ESTADO: candidato
# CAMBIOS: 1.4.0 (auditoría M-A8-03, M-A9GOB-15, M-A7-07): el entorno principal y el venv de GerryChain se instalan con `--no-deps --require-hashes` desde
#   operacion/requirements-hashes.lock y operacion/requirements-gerrychain-m05-hashes.lock (los mismos pines directos que operacion/requirements.lock y
#   operacion/requirements-gerrychain-m05.lock, más sus transitivas con versión exacta y el sha256 de cada rueda; los pares sin hashes siguen siendo la lectura
#   de los workflows y de la clave de reanudación, y test_locks_con_hashes.py exige que coincidan). pytest 8.4.2 entra en el lock con hashes (antes suelto).
#   Misma imagen base y mismo Python: la etiqueta NO se fija por digest (ver MOTIVO). Con los mismos pines, `pip freeze` de la imagen no cambia salvo las transitivas que antes flotaban.
#   1.3.1 (T-750, D-293): este fichero y los `requirements*.lock` pasan a `operacion/`: los COPY toman `operacion/requirements*.lock`, los RUN, el ENTRYPOINT y el chmod usan `/app/operacion/…` (el contexto de build sigue siendo la raíz: `file: operacion/Dockerfile`).
#   1.3.0 (T-297, Deslinde 1.1) — instala ortools y sus dependencias (operacion/requirements-exacto.lock, con hashes)
#   SIN dependencias en el entorno principal, para el candidato exacto de la competición: la CI juzga lo mismo que la
#   batería y el P30 (sin ortools, el exacto daría SIN_ORTOOLS y otra huella). El resto del entorno no cambia.
# MOTIVO: reproducibilidad por terceros: un lock sin hashes depende de que PyPI sirva hoy lo mismo que ayer. PENDIENTE (no inventado): fijar `FROM python:3.11.13-slim-bookworm@sha256:<digest>`;
#   el digest verificable exige consultar el registro de Docker (auth.docker.io, fuera de los hosts permitidos al preparar este cambio). Obtenerlo con
#   `docker buildx imagetools inspect python:3.11.13-slim-bookworm` (línea «Digest:» del índice multiarquitectura) y verificar con `docker pull python:3.11.13-slim-bookworm@sha256:<digest>`.
#   Tampoco se fijan `apt-get install git jq` ni `pip==25.2` (se instala por versión, sin hash).
# ANTERIOR: archivo/legacy/Dockerfile_v1.3.1
FROM python:3.11.13-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONPATH=/app/motor:/app/pruebas
WORKDIR /app
RUN apt-get update \
 && apt-get install --yes --no-install-recommends git jq \
 && rm -rf /var/lib/apt/lists/*
COPY operacion/requirements.lock /app/operacion/requirements.lock
COPY operacion/requirements-hashes.lock /app/operacion/requirements-hashes.lock
COPY operacion/requirements-gerrychain-m05.lock /app/operacion/requirements-gerrychain-m05.lock
COPY operacion/requirements-gerrychain-m05-hashes.lock /app/operacion/requirements-gerrychain-m05-hashes.lock
COPY operacion/requirements-exacto.lock /app/operacion/requirements-exacto.lock
RUN python -m pip install --no-cache-dir --upgrade pip==25.2 \
 && python -m pip install --no-cache-dir --no-deps --require-hashes -r /app/operacion/requirements-hashes.lock \
 && python -m pip install --no-cache-dir --no-deps --require-hashes -r /app/operacion/requirements-exacto.lock \
 && python -m venv /opt/ddd-gerrychain \
 && /opt/ddd-gerrychain/bin/python -m pip install --no-cache-dir --upgrade pip==25.2 \
 && /opt/ddd-gerrychain/bin/python -m pip install --no-cache-dir --no-deps --require-hashes -r /app/operacion/requirements-gerrychain-m05-hashes.lock
COPY . /app
RUN chmod +x /app/operacion/procedimiento.sh
ENTRYPOINT ["/app/operacion/procedimiento.sh"]

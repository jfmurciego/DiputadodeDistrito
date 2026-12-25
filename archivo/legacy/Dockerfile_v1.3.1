# PROYECTO: Diputado de Distrito
# VERSIÓN: 1.3.1
# NOMBRE DE VERSIÓN: Procedimiento modular con entorno GerryChain aislado y OR-Tools
# FECHA: 2026-12-07
# ESTADO: candidato
# CAMBIOS: 1.3.1 (T-750, D-293): este fichero y los `requirements*.lock` pasan a `operacion/`: los COPY toman `operacion/requirements*.lock`, los RUN, el ENTRYPOINT y el chmod usan `/app/operacion/…` (el contexto de build sigue siendo la raíz: `file: operacion/Dockerfile`).
#   1.3.0 (T-297, Deslinde 1.1) — instala ortools y sus dependencias (operacion/requirements-exacto.lock, con hashes)
#   SIN dependencias en el entorno principal, para el candidato exacto de la competición: la CI juzga lo mismo que la
#   batería y el P30 (sin ortools, el exacto daría SIN_ORTOOLS y otra huella). El resto del entorno no cambia.
# ANTERIOR: archivo/legacy/Dockerfile_v1.3.0
FROM python:3.11.13-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONPATH=/app/motor:/app/pruebas
WORKDIR /app
RUN apt-get update \
 && apt-get install --yes --no-install-recommends git jq \
 && rm -rf /var/lib/apt/lists/*
COPY operacion/requirements.lock /app/operacion/requirements.lock
COPY operacion/requirements-gerrychain-m05.lock /app/operacion/requirements-gerrychain-m05.lock
COPY operacion/requirements-exacto.lock /app/operacion/requirements-exacto.lock
RUN python -m pip install --no-cache-dir --upgrade pip==25.2 \
 && python -m pip install --no-cache-dir -r /app/operacion/requirements.lock \
 && python -m pip install --no-cache-dir pytest==8.4.2 \
 && python -m pip install --no-cache-dir --no-deps --require-hashes -r /app/operacion/requirements-exacto.lock \
 && python -m venv /opt/ddd-gerrychain \
 && /opt/ddd-gerrychain/bin/python -m pip install --no-cache-dir --upgrade pip==25.2 \
 && /opt/ddd-gerrychain/bin/python -m pip install --no-cache-dir -r /app/operacion/requirements-gerrychain-m05.lock
COPY . /app
RUN chmod +x /app/operacion/procedimiento.sh
ENTRYPOINT ["/app/operacion/procedimiento.sh"]

# Instalación y operación local

**Versión:** 1.1.0  
**Fecha:** 2026-12-18  
**Estado:** candidato  
**Anterior:** archivo/legacy/docs/INSTALACION_LOCAL_v1.0.0_20261218.md  
**Cambios 1.1.0:** los ejemplos usan ids de territorio que existen (`aut02`, `nac51`; `aragon` ya no tiene contrato desde la renumeración de ids); `operacion/Dockerfile` con su ruta; dónde van las entradas (`motor/inputs`); enlace a la guía de reproducción. Las rutas de esta guía las vigila `pruebas/tests/test_reproduccion_rutas_vivas.py`.  
**Motivo:** auditoría del 18-12-2026 (H-A9GOB-02): `admitir aragon` y `ejecutar aragon` fallaban porque el lanzador no encontraba el contrato de un id que ya no existe.

## Objetivo

Ejecutar la plataforma desde un Mac con el mismo entorno fijado que CI, sin instalar Python, Conda, Miniforge ni dependencias geoespaciales en el sistema del usuario.

## Requisito único

Docker Desktop debe estar instalado y abierto. El lanzador no instala software, no descarga datos y no modifica el perfil del terminal.

## Preparación

Desde la raíz del repositorio:

```bash
chmod +x operacion/ddd-local.sh
./operacion/ddd-local.sh comprobar
./operacion/ddd-local.sh construir
```

La construcción descarga la imagen base y las dependencias fijadas en `operacion/requirements.lock`. Solo es necesaria de nuevo cuando cambien `operacion/Dockerfile` o las dependencias.

## Operaciones sin cálculo territorial

Comprobar la admisión de un contrato (el id del territorio es el de `motor/territorios/`; el lanzador lee `motor/territorios/<id>/config/<id>_2025.yaml`):

```bash
./operacion/ddd-local.sh admitir aut02
```

Ejecutar la suite automática:

```bash
./operacion/ddd-local.sh probar
```

## Ejecución explícita

```bash
./operacion/ddd-local.sh ejecutar aut02 M01 M08 --autorizar
```

También se puede pasar una ruta YAML relativa al repositorio. Los resultados se escriben en la ruta `io.runs.dir` declarada por el contrato.

El argumento `--autorizar` evita una ejecución accidental. El lanzador no reconstruye ni descarga fuentes automáticamente: las entradas declaradas por el contrato deben existir antes de ejecutar, y están en `motor/inputs` (los contratos las resuelven contra `motor/`, no contra la carpeta del territorio). Hoy solo Huesca (`nac22`) y Ceuta (`nac51`) tienen un paquete de fuentes público: cómo bajarlo, verificarlo y colocarlo está en `documentacion/REPRODUCCION_POR_TERCEROS.md`, con un ejemplo completo de principio a fin para `nac51`.

## Método de trabajo

1. Desarrollar y probar localmente.
2. Conservar resultados pesados fuera de Git cuando no sean productos canónicos.
3. Agrupar cambios relacionados en un solo paquete.
4. Hacer un único push cuando la suite local pase.
5. Usar GitHub Actions como certificación final, no como entorno de ensayo iterativo.

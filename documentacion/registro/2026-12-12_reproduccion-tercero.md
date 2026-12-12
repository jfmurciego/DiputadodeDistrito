## 2026-12-12 — reproducción-tercero — Guía, comprobador de huellas y arreglo del lanzador local

- **Cambio.** `documentacion/REPRODUCCION_POR_TERCEROS.md` 1.0.0 (guía de seis pasos con nac22 de ejemplo); `motor/herramientas/reproduccion_tercero.py` 1.0.0 (`esperado` lee de git commit, fuentes y huellas esperadas; `comprobar` compara huella del P30, huella del motor y sha256 del GeoJSON M06 y sale 2 si no pudo medir); `operacion/ddd-local.sh` 1.0.3.
- **Defecto hallado.** Tras T-750, `ddd-local.sh construir` ejecutaba `docker build .` sin `-f operacion/Dockerfile` (no hay Dockerfile en la raíz) y `probar` buscaba `tests/`, que ya no existe. Un tercero no podía ni construir la imagen. `test_local_launcher` fijaba la orden vieja y se actualiza.
- **Pruebas.** `test_reproduccion_tercero` (4) y `test_local_launcher` (3), en verde en local. Sin ejecución real de M01-M06: la sesión no llega a INE ni tiene Docker en marcha.
- **Pendiente.** Paquete público de fuentes por territorio de referencia y ensayo en máquina limpia.

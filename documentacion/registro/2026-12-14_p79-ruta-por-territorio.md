## 2026-12-14 — reproducción-tercero — P79 lee el paquete de la ruta por territorio

- **Causa.** Simulación de P79 49253115700: `FALTA_ORIGEN` en nac22. La herramienta buscaba el zip solo en `arc-e/paquetes-p10/<package_sha256>.zip`, pero P71 ya dejó las 52 provincias de 2025 en `fuentes/por-territorio/nacionales/<provincia>/2025/paquete.zip` y `arc-e/` ya no lo tiene.
- **Cambio.** `motor/herramientas/publicar_paquete_referencia.py` 1.1.0 (copia 1.0.0 en legacy): lee primero la ruta por territorio (nac22 Huesca, nac51 Ceuta) y, si falta, `arc-e/`. La comprobación del bundle por `package_sha256` no cambia. El informe lleva `origen_r2`. `FALTA_ORIGEN` nombra las dos rutas probadas.
- **Pruebas.** `test_publicar_paquete_referencia` 1.1.0 (4): ruta por territorio sin tocar `arc-e/`, respaldo en `arc-e/`, `PAQUETE_DISTINTO` y `FALTA_ORIGEN` con las dos rutas.
- **P78 no cambia.** Copia de `arc-e/` a la ruta por territorio; con P71 ya hecho esa copia no hace falta para estos paquetes. Si hubiera que leer de la ruta por territorio en P78, es otra decisión (su lista fija el sha256 del origen en `arc-e/`).

## 2026-12-11 — T-778 — Informe de normalidad del motor

- Causa: el propietario definió el informe de normalidad (11-12) y no había herramienta ni pruebas.
- Cambio: `motor/herramientas/informe_normalidad.py` 1.0.0 (solo lectura): población entre suelo y techo, determinismo por sha256, escaños por partido y votos perdidos frente a la base publicada; escribe `INFORME_NORMALIDAD.json` y `.md` y sale con 1 si hay alguna falla. Prueba `test_informe_normalidad` (14 casos con valores a mano); tiempos y catálogo vivo actualizados.
- Umbrales (parámetros del informe, no criterios del motor): `--tol-escanos` 2 y `--tol-perdidos` 0,001, pendientes de confirmar por el propietario.
- Efectos: no toca motor, huellas ni workflows; sin 00; no se ha ejecutado contra un run real.

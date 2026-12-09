## 2026-12-09 — T-787 — Huella del calendario en la reagregación oficial de aut12

- Causa: el P77 de las autonómicas (run 48423683789, job 148731472348) dejó aut12 sin votos. `reagregacion_autonomicas_oficial.py:178` hasheaba `<raíz>/configuracion/calendario_autonomicas.csv`, que no existe (está en `motor/configuracion/`): resto de T-754/D-295. La herramienta caía con `FileNotFoundError`, salía con código 1 y el paso lo informaba como `CUADRE_NO_OK`; el cuadre en sí no llegó a evaluarse.
- Cambio: `huella_calendario()` resuelve la ruta con `raiz_motor` (v1.0.2; copia de la 1.0.1 en `archivo/legacy/herramientas/`). Sin tocar M04, M05, huellas ni criterio de validez.
- Pruebas: `pruebas/tests/test_t787_calendario_oficial.py` (sin red; esperado por hashlib sobre la ruta literal; dos controles negativos).
- Riesgos: ninguno en datos; el cuadre de aut12 queda por verificar en el relanzamiento (solo aut12).

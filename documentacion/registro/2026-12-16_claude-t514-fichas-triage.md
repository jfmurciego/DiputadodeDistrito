## 2026-12-16 — T-514 — fichas de 14 tareas del triage P2/P3 del 16-12

- **Causa.** `SIN_FICHA.txt` congelaba 96 tareas abiertas del plan sin ficha; el triage del 16-12 (`archivo/docs/PLAN_TRIAGE_P2P3_2026-12-16.md`) verificó 14 contra `main`.
- **Cambio.** Fichas en `archivo/docs/tareas/` para T-203, 205, 208, 226, 235, 248, 251, 258, 259 (HECHA), T-227, 242, 260, 269 (CERRADA) y T-309 (RETENIDA, con criterio). Se quitan de `SIN_FICHA.txt` (96 a 82) y se regenera `TABLERO.md`. Falta: ~82 fichas más (muchas desfasadas, requieren verificación) y el recorte del plan a < 20.000 bytes, que solo hace el Planificador.
- **Pruebas.** `tests.test_t514_fichas` y `generar_tablero --comprobar` en verde.
- **Riesgos.** Solo documentación. Las filas del plan siguen desfasadas hasta que el Planificador las actualice.

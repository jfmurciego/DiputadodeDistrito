## 2026-12-05 — T-548 — D1: motivo de `catalogo_historico_epoca.py` en la lista de código sin cita

- **Causa.** `test_t548_codigo_sin_cita` (#1359) falla en `main` desde #1372 (T-599 PR 1): `herramientas/catalogo_historico_epoca.py` es código nuevo que solo cita su test y no tenía fila de motivo. #1372 se fusionó antes que el guardián.
- **Cambio.** Una fila en `docs/ESTUDIOS/T-548_inventario/codigo_sin_cita_motivos.csv` (`manual`, creado tras el inventario).
- **Pruebas.** `test_t548_codigo_sin_cita` en verde con el árbol actual; guardián en local.
- **Riesgos.** Ninguno: solo datos de un test. Al enganchar la herramienta a un workflow o a otro código, la fila sobra y el test no la pide quitar (solo comprueba que el fichero exista).

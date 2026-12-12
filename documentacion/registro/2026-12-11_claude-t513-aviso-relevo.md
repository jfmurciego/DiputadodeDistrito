## 2026-12-11 — T-513 — el tope de tokens y de linaje del libro de costes avisa, no falla

- **Causa.** El propietario eligió la opción (a) del relevo de chats: aplicar ya el tope de 200.000 tokens o linaje 6 como aviso, no como error (cambia D-160 en la práctica, T-513).
- **Cambio.** `herramientas/libro_costes.py` 1.2.0 (copia de la 1.1.0 en `legacy/herramientas/`): una fila nueva con `tokens` > 200.000 o `linaje` > 6 da `::warning::` en stderr y salida 0 en `--comprobar`, `--resumen` y `--anotar` (que escribe la fila); lo que no es un entero ≥ 0 sigue siendo error. La skill del Coordinador anota `--tokens` y `--linaje` desde `get_session`.
- **Pruebas.** `tests/test_t513_limites_chat.py` 1.1.0 (copia de la 1.0.0 en `legacy/tests/`): topes como literales; fallan con la 1.1.0 del guion y pasan con la 1.2.0.
- **Riesgos.** Ninguno de motor, workflows ni huellas; `herramientas/` es compartida. Un aviso no frena nada: depende de que el Coordinador haga el relevo.

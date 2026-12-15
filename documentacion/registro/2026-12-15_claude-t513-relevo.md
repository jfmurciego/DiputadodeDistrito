## 2026-12-15 — T-513 — T-513 ya hecha; T-517 con 15 escenarios por rol (resultados pendientes)

- **Causa.** T-513 (relevo solo avisa, D-307 a) ya está en `main` desde el 11-12 (`libro_costes.py` 1.2.0, aviso `::warning::` con salida 0; skill del Coordinador; `tests/test_t513_limites_chat.py`): no se toca. T-517 pedía ≥ 15 escenarios (3 por rol) y un resultado por agente y modelo.
- **Cambio.** `pruebas/evals/roles/` con 15 casos JSON (planificador, coordinador, operador, implementador, ingeniero-motor; 3 cada uno), cada uno anclado a una regla de su skill, y README. Esquema propio: el validador de `evaluar_oro.py` (compartido, `motor/herramientas/`) no admite estos ids y no se toca.
- **Pruebas.** `pruebas/tests/test_t517_evals_roles.py` (3 pruebas): 3 casos por rol, esquema y skill existente, claves presentes en la skill o en la regla.
- **Riesgos.** Ninguno de motor ni workflows. Falta el resultado por agente y modelo: ejecutar agentes cuesta y exige permiso de gasto del propietario; T-517 sigue abierta solo por eso.

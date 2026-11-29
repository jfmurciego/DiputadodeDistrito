## 2026-11-29 — T-565 — Plan 1.0.83 y triage de las tareas abiertas

- Causa: decisión del propietario de regenerar una sola vez con el exacto a un hilo (D-223) y su petición de avance claro el día de las elecciones.
- Cambio: `docs/PLAN.md` 1.0.83 (D-223 a D-226; T-564 a T-568; estados de T-527, T-528, T-536, T-561, T-562 y T-563) y anexo `docs/PLAN_TRIAGE_2026-11-29.md` con las 178 tareas abiertas clasificadas. Copia en `legacy/docs/PLAN_v1.0.82_20261129.md`.
- Pruebas: `tests/test_r015_invariantes.py` en local (el fallo de `M05Determinism` es del entorno, también en `main`).
- Riesgos: el triage se apoya en el tablero y el registro, no en cada diff; lo no acreditado queda como DUDOSA.
- PR: esta.

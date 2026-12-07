## 2026-12-03 — T-707 — Un test que no comprueba nada no sale en verde

**Causa (T-705, #1289).** `test_r038_operacion_limpia` y `test_workflow_safety` se saltaban la comprobación de `legacy/` con `DDD_SKIP_LEGACY_CHECK=1` sin marcar skip (verde sin haber comprobado nada); `test_t585_poda_legacy_workflows` y `test_t545_legacy` solo corrían en local porque la imagen de pruebas no trae `legacy/` completo (`.dockerignore`).

**Cambio.**
- Las comprobaciones de legacy de esos dos ficheros pasan a tests propios que se marcan skip con su motivo (`test_workflow_safety` 1.4.0, copia en `legacy/tests/`); fuera de la imagen siguen fallando si legacy falta.
- Nuevo `tests/test_t707_skips_declarados.py` + `tests/skips_declarados.json`: todo `skip`/`skipTest`/`expectedFailure` de la suite debe estar declarado por fichero, con su motivo; uno nuevo hace fallar el test.
- `test_controles_obligatorios::test_reproducibilidad`: aserciones dentro de `if` sobre claves del registro → aserciones directas.
- Workflow (commit aparte): `p90-automatico.yml` 1.7.5, el job `guardian` (árbol completo) corre `test_t585`, `test_t545` y los tests de legacy de `test_workflow_safety` y `test_r038`.

**Pruebas.** Módulos tocados en local; control negativo del registro de skips. Tabla de la búsqueda por patrón en la PR.

**Riesgos.** El cambio de workflow puede fusionarse más tarde que el de tests si el propietario no lo aprueba antes. No toca la cadena ni invalida huellas.

**Hallazgo.** En el árbol completo `test_t585` ya falla en `main`: `legacy/workflows/` tenía 238 ficheros (límite 225; 221 tras #1289, que lo resolvió). En la imagen solo ve 201 y pasaba. Resuelto al fusionar #1289; el guardián con t585 queda en verde.

**Regla para todo PR.** Todo test nuevo con skip, skipTest o expectedFailure debe declararlo en `tests/skips_declarados.json` (fichero, número y motivo legible) en la misma PR; si no, `test_t707_skips_declarados` falla.

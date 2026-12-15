## 2026-12-15 — T-229 — Verificación del plan frente a main

**Causa.** El plan (1.0.123) marca como abiertas muchas tareas que ya están en `main`, y varias PR llevan días paradas sin causa conocida.

**Cambio.** Solo documentación: `archivo/docs/PLAN_VERIFICACION_2026-12-15.md` con el estado real de cada tarea abierta (evidencia por PR, commit o registro), la siguiente acción y si hace falta frase del propietario, más el estado de las PR abiertas. No se edita `PLAN.md` ni `ESTADO.md`. Hallazgo principal: `main` está en rojo por los sha de R2 de Galicia (`FUENTE_R2_SHA256`) y por `COPIA_SHA_R2_DISTINTO`, lo que frena todas las PR.

**Pruebas.** Lectura de `origin/main`, `git log` completo, registro y REST de PR y Actions; ninguna ejecución.

**PR/run.** Esta PR.

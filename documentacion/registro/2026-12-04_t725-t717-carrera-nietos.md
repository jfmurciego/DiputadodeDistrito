## 2026-12-04 — T-725 — Carrera en el test de nietos de T-717 (main en rojo)

Causa: `PresupuestoGrupoYCondicional.test_mata_tambien_a_los_nietos` leía `/proc/<pid>/stat` justo después del `killpg(SIGKILL)` de `aws_r2.run_grupo`; la muerte es asíncrona y, con la CI cargada (dentro de `test_t706_estado_final_3`), el nieto aún salía en «R». Rojo en `main` desde #1319.
Cambio: solo el test (VERSIÓN 1.0.1, copia 1.0.0 en `legacy/tests`): sondeo de `/proc` cada 0,05 s hasta 5 s a que el nieto sea zombi o desaparezca; sigue fallando si a los 5 s vive. Control negativo nuevo: un `sleep` vivo (lo que deja un ejecutor sin `killpg`) agota la espera y da rojo. Los demás tests de t717 usan reloj falso y no leen `/proc`: sin la misma carrera. Catálogo vivo regenerado.
Pruebas: t717 ×10, t706_estado_final_3, t696, t706_pesos_ci, t707, GovernanceHeaders, t220 y guardián en local. Riesgos: ninguno (código de producción intacto).

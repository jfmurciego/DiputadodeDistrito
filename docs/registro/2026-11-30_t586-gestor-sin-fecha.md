## 2026-11-30 — T-586 — El Gestor no da por completo un producto sin fecha de elección para otra elección

**Causa.** El filtro por elección de T-572 y T-576 dejaba pasar los manifiestos antiguos de la ejecución completa sin `election_date`. Con una vigente en 2026, el Gestor habría mostrado Huesca (ES-NAC-22-20261129) como COMPLETO_SIN_PUBLICAR con el run de 2023 (43783149315) y la acción «publicar», es decir, mapas de 2023 bajo la clave de 2026. Hoy no pasa en `main`, porque la vigente sigue en 2023.

**Cambio.** `herramientas/legislatura_vigente.py` 1.5.3 (copia anterior en `legacy/`): un manifiesto sin `election_date` cuenta como de la elección por defecto (2023-07-23) y nunca como completo ni publicable para otra. Las filas autonómicas y los gemelos mantienen su comportamiento (parámetro `sin_fecha` = su fecha de fila): sus manifiestos antiguos tampoco llevan fecha y el registro actual ya tiene autonómicas con otras fechas, así que aplicarles la 2023-07-23 cambiaría el plan de hoy.

**Pruebas.** `tests.test_t586_manifiesto_sin_fecha` (caso exacto de Huesca: clave de 2026 y producto de 2023 → ni «completo» ni «publicar»; falla en `main` y pasa aquí). `test_t576_manifiesto_eleccion` 1.0.1 ajusta el caso «sin elección». Plan sin cambios con el registro en 2023: `tests.test_t572_plan_vigente.PlanConRegistro2023`.

**Riesgos.** Una autonómica con vigente posterior a su fecha y un manifiesto sin fecha seguiría pasando (no se sabe a qué elección pertenece); queda fuera de esta tarea. No toca motor, huellas ni publicación. PR con `no-automerge`.

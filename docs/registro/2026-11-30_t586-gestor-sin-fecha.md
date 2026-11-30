## 2026-11-30 — T-586 — El Gestor no da por completo un producto sin fecha de elección para otra elección

**Causa.** El filtro por elección de T-572 y T-576 dejaba pasar los manifiestos antiguos de la ejecución completa sin `election_date`. Con una vigente en 2026, el Gestor habría mostrado Huesca (ES-NAC-22-20261129) como COMPLETO_SIN_PUBLICAR con el run de 2023 (43783149315) y la acción «publicar», es decir, mapas de 2023 bajo la clave de 2026. Hoy no pasa en `main`, porque la vigente sigue en 2023.

**Cambio.** `herramientas/legislatura_vigente.py` 1.5.3 (copia anterior en `legacy/`): un manifiesto sin `election_date` cuenta como de la elección por defecto (2023-07-23) y nunca como completo ni publicable para otra. Vale también para las autonómicas y los gemelos: con una fecha de fila distinta de 2023-07-23, un manifiesto sin fecha no cuenta como completo ni publicable.

**Corrección tras revisión.** El primer commit sobrescribió por error el manifiesto real de Huesca (`territorios/nac22/evidencia/ejecuciones_completas/43783149315.json`) porque el test escribía a través del enlace de `raiz_temporal`; se restaura el fichero exacto de `main` y el test usa un directorio propio.

**Pruebas.** `tests.test_t586_manifiesto_sin_fecha` (caso exacto de Huesca: clave de 2026 y producto de 2023 → ni «completo» ni «publicar»; falla en `main` y pasa aquí). `test_t576_manifiesto_eleccion` 1.0.1 ajusta el caso «sin elección». Plan sin cambios con el registro en 2023 (52 nacionales y 19 autonómicas, todas PUBLICADO, sin acciones): `tests.test_t572_plan_vigente.PlanConRegistro2023` 1.0.1; el test de Huesca es hermético y comprueba que el manifiesto real no cambia.

**Riesgos.** Una autonómica con fecha de fila 2023-05-28 y un manifiesto sin fecha deja de contar como completa (hoy las 19 autonómicas están PUBLICADO, el plan no cambia). No toca motor, huellas ni publicación. PR con `no-automerge`.

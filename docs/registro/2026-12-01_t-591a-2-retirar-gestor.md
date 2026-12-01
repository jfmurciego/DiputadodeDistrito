## 2026-12-01 — T-591a-2 — Retirada del Gestor de campañas

- **Causa:** D-239 y D-241: un solo «P00 Campaña» en Actions. Después de T-591a-1 (paridad histórica, #1143), el Gestor
  (`gestor-campanas.yml`, «P00 Campaña — Gestor») ya no hace nada que no haga la P00 nueva (`p00-campana.yml`).
- **Uso en los últimos 30 días** (API de ejecuciones, 01-11 a 01-12): 14 por botón (08-09/11), 211 de prueba en PR y 3
  push. Las 14 fueron `modo=gestor` (el job «Legislatura vigente» corrió en todas; «Preparar», «territorios» y
  «Resumen» no corrieron en ninguna) y todas las lanzó el propietario (ningún relevo `continuar` del bot).
  - Vigente, solo plan (`solo_plan`): 4 (una con el plan en rojo). Va a «Solo comprobar» de la P00, que da el semáforo
    por territorio (color y causas), los lanzables, la elección y el gasto semanal. No da la columna «acción»
    (`reutilizar`/`desde_el_principio`/`esperar`) del plan del Gestor, porque en la P00 la acción la fija «Cómo
    empezar». **Cobertura parcial**, declarada así.
  - Vigente, lanzar: 4 (dos en rojo). Va a «Comprobar y lanzar».
  - Histórico (generales): 6. Va a la Elección «generales …» de la P00 (T-591a-1); el tope de 3 a la vez del Gestor
    (`max_paralelo` por defecto) pasa a las tandas «Histórico» (`p00-campana.yml` 1.2.1).
  - Modo matriz (manifiesto de campaña, opciones «Autonómica 2025 / Nacional 2023», motor y `publication_mode` por
    fila, resumen agregado), relevo `continuar`, campaña completa con histórico autonómico y entorno `produccion`
    (sin efecto, D-127): **0 usos**. Se retiran con sus aserciones.
- **Cambio:** se borra `gestor-campanas.yml` (última versión 1.11.3 en `legacy/workflows/`; se podan las copias
  1.11.0-1.11.2 y `p00-campana_v1.1.0`, que nadie cita como ANTERIOR de un vigente). `p00-campana.yml` 1.2.1:
  `max-parallel: 3` en las tandas del histórico. `herramientas/guion_lanzar.py` 1.1.0: `--workflow gestor` sale 64 con
  el motivo y desaparecen `--plan-seco` y la lectura de inputs del Gestor (el modo P00 llega en T-591a-3). La skill
  `lanzar-campana` y el README apuntan a la P00 nueva; la skill dice cómo lanzarla con `gh api` hasta T-591a-3.
  `herramientas/legislatura_vigente.py` 1.7.0: sin Gestor no hay relevo `continuar`; al límite del job, `_relay` ya no
  lanza nada y marca los no terminados como `FALLO_SIN_RELEVO` (salida 1); se retira `WF_GESTOR`. La ficha
  `2026-11-29_regeneracion-exacto-un-hilo` pasa a 2.0.1 (condición 4 y plan en seco sin el Gestor como camino).
  Las copias de `legacy/` del Gestor 1.11.3 y de `p00-campana` 1.2.0 citan como ANTERIOR copias podadas aquí; la
  regla de T-585 lo permite (solo se exige el ANTERIOR de los vigentes).
- **Aserciones reescritas contra la P00 nueva** (siguen existiendo): listas de workflows (`test_design_a_matriz_sintetica`,
  `test_codauto_preparation_contract`, `test_t397`, `test_t553`, `test_t585_lista`, `test_artefactos_ci_cuota`). En
  el histórico: matriz con clave y tope de 250 (`test_gestor_campanas_2`), orden de jobs, tope 3 y «solo plan» = «Solo
  comprobar» (`test_t113`), llamadas sin `--mapa` (`test_t334`). Claves YAML duplicadas, ahora en todos los workflows
  (`test_gestor_campanas_2`). Plan en seco por defecto y prueba en PR (`test_legislatura_vigente`).
  `legislatura_vigente.py generar --comprobar`, que solo ejecutaba el Gestor, pasa a ejecutarse en la suite. Los
  casos del Gestor en `test_t516` exigen ahora la salida 64. `tests/_test_gestor_campana_core.py` (lo carga
  `test_gestor_campana`) compara ahora con `p00-campana.yml`. Lo comprueba en cuatro tests: la PR nunca publica
  (P40 exige un evento que no sea PR), la prueba es sintética, el formulario no lleva entradas de portafolio, no hay
  jobs de galerías y la P00 llama a P40 solo con el sha del cierre. Además, sin `repository_dispatch`,
  `gh workflow run`, `rerun` ni `sleep`, y el YAML se carga. `test_relevo_al_limite` exige el fin sin relevo y que
  nadie lance el Gestor.
- **Aserciones retiradas** (motivo de todas: «función retirada, sin uso en 30 días»):
  - `test_gestor_campana_nacional`, tests completos: `test_actual_workflow_child_manifest_transmission`,
    `test_workflow_persists_only_source_preparation`, `test_minimal_campaign_form_aggregates_without_publication`,
    `test_workflow_aggregate_uses_import_safe_package_invocation`,
    `test_campaign_summary_upload_precedes_terminal_failure_gate`, `test_caller_grants_what_the_called_00_requests` y
    `test_workflow_is_single_manager_and_safe`.
  - `test_gestor_campana_nacional`, solo la parte del Gestor: `test_dispatch_contract_path_and_electoral_persistence`
    (2), `test_workflow_freezes_every_strategy_and_handles_all_blocked_without_children` (3),
    `test_child_consumes_exact_manifest_references_and_recovery_bypasses_generation_gate` (8: tokens y nodos del
    Gestor) y `test_failed_campaign_cannot_replace_previous_certified_publication` (5). Se conservan sus aserciones
    de herramienta (`build_manifest`, `build_matrix`, `aggregate`, `validate_campaign_summary_for_promotion`) y las de
    la 00.
  - Tests completos: `test_gestor_campana_provincias.test_workflow_ofrece_la_campana_nacional` y
    `test_relevo_motor2.test_el_modo_matriz_del_gestor_pasa_el_motor_de_forma_expresa`.
  - Aserciones sueltas: `historico_autonomico.py ejecutar` en `test_gestor_campanas_2` (campaña completa), la matriz
    del Gestor en `test_prepared_source_pair_execution` y, en `test_legislatura_vigente`, el orden del formulario,
    `modo=gestor`, `produccion` y el `preparar` del modo matriz.
  - En `_test_gestor_campana_core`: `gerrychain_entrypoint` en la fila del Gestor; el nombre «P00 Campaña — Gestor»,
    las entradas `campana`, `estrategia` y `publication_mode` y `execution_mode` por fila; el job `resumen`,
    `publish_result: false` y `persist_state` por fila; y «no llama a P40», que cambia porque la P00 publica con P40
    solo si se pide (D-177) y se comprueba con el sha del cierre.
- **Pruebas:** suite completa en local comparada por nombre de test con `origin/main`. Al fusionar `main`,
  `p00-campana.yml` y la poda se rehacen si #1141 ha entrado antes.
- **Riesgos:** la columna «acción» del plan del Gestor no tiene equivalente en la P00. Las fichas D-52 la citaban
  para comprobar que el plan no reutiliza; en la P00 la acción la fija «Cómo empezar» y no se elige sola, pero el
  «Solo comprobar» no la muestra. No es un cambio pequeño: mezcla vigente nacional y autonómica, y el plan del Gestor
  solo admite una a la vez. Queda anotado para T-591a-3. `no-automerge`: se fusiona
  después de la prueba real de Tarragona en la P00 nueva.

## 2026-12-04 — T-728 — Guardián: un test que lee un fichero vivo no fija cifras de un cierre

Causa: tres veces en 24 h un test con valores vivos puso `main` en rojo tras un cierre de campaña (T-722 cuentas por edición en test_t683, T-723 años en test_bateria_motor, T-727 `package_sha256` de nac35 en test_t726). La regla «un test lee el catálogo vivo solo para invariantes» no se comprobaba.
Cambio (solo tests y CI; sin tocar herramientas/, modulos/, ddd_core/, workflows ni contratos): `tests/test_t728_guardian_tests_vivos.py`, análisis estático (ast + regex, sin ejecutar tests). Falla si UNA función (el análisis sigue las llamadas a helpers del propio módulo, p. ej. `(ROOT / _contrato_rel(...)).read_text`) de `tests/test_*.py` lee un fichero vivo (territorios/*/config, configuracion/catalogo_*.yaml, orchestracion/*.json, datos/composicion, territorios/*/evidencia, docs/ESTUDIOS) y, en una comparación o aserción suya, usa un sha256 (64 hex), un año 20xx o un `len(...) == N` fijo, sin la marca `# foto: AAAA-MM-DD motivo` (en la función, la línea previa o la cabecera de su clase). Alternativa: leer de `tests/fixtures/`. Lista blanca de conteos estructurales: 52, 71, 19. Control negativo con fuentes sintéticas (sha256, año y conteo sin marca fallan; con marca, invariantes, fixtures y docstrings no). Casos preexistentes no triviales en `tests/foto_vivo_pendientes.json`: cada entrada con su clave (fichero, función y conjunto exacto de literales: un literal nuevo en una función listada falla), tarea y caducidad (2027-01-15), y un tope fijo `MAXIMO_PENDIENTES = 93` en el test (la lista solo puede encoger). Reproducción: `tests/fixtures/t726_identidad_v1_0_0_pre_t727.txt` (test_t726 anterior a T-727) debe fallar el guardián. Línea 11 en `revisar-pr`. Peso en `tiempos_ci.json` y catálogo vivo (`--nuevos`) al día. Sin skips.
Pruebas: el guardián (6 casos) en verde sobre el repo; ver las demás en la PR.
Límite: una lectura viva hecha en un helper de OTRO módulo no se ve. `test_t726_identidad_particion_campana` (en T-727, no se toca) ya no está en la lista tras T-727. T-730 (paraguas, asignada por el Planificador) corrige la lista por lotes y debe dejarla vacía antes del 2027-01-15. `test_t726` salió de la lista al fusionarse T-727 (#1337).
Hallazgo: 93 casos tras el triaje y tras fusionar T-727 (ver el cambio del tope más abajo). Ninguno es trivial: unos son fotos legítimas de evidencia congelada que solo necesitan la marca con su motivo; otros fijan el 2025 vigente y fallarán si cambia la edición. Quién arregla cada uno exige leer su test; se deja a una tarea de seguimiento por ola (marca si es foto, invariante o fixture si no).
Riesgos: ninguno de motor ni huellas. Un test nuevo con cifra viva sin marca hace fallar este guardián (es la intención).

Triaje: falsos positivos fuera sin listar: `len(...) == N` con N < 10 (muestras sintéticas, p. ej. `test_t353` con `len(malos) == 2`) y el 49 (provincias de la regla de 350, D-76) como invariante (`test_resolver_territorio::test_catalogo`, con 71). Quedan 93 funciones, a corregir (marca si es foto, invariante o fixture) por su tarea.

Revisión de #1338@5bf497b (falsos negativos): el guardián ve ahora un sha256 en cualquier parte de la función (variable local que va al assert, argumento de un helper); un año o conteo comparado a través de una variable local de valor literal (`n = len(x)`; `assert n == 14`); y `len(x) in (14, 15)`. El 71 sale de la lista blanca de conteos estructurales (crece con las campañas); quedan 52, 19 y 49. Por qué sube el tope de 81 a 93: 16 casos nuevos que ya existían y no se veían (4 funciones ya listadas ganan literales y cambian de clave, así que el neto es +12): sha256 en helpers o variables locales, `len(...) in (...)`, y el 71 de `test_resolver_territorio::test_catalogo` y `test_t683_espejo_ogc::test_resumen_por_edicion`. Todos con T-730 y la misma caducidad; el tope es fijo en 93 y ahora solo baja. El control del tope ya no depende de que la lista tenga tantas entradas como el tope: simula añadir entradas a la lista real hasta pasarlo.

| Fichero | Tarea | Funciones pendientes |
|---|---|---|
| `test_adaptador_eleccionesdb.py` | T-730 | `test_paquete_comun_es_consumible_por_incorporacion` |
| `test_adaptador_siel_andalucia_2026.py` | T-730 | `test_builds_verified_package_and_excludes_cera_from_geography` |
| `test_asturias_electoral_reconciliation.py` | T-730 | `test_special_rows_are_governed_oviedo_rows_not_cera` |
| `test_bateria_motor.py` | T-730 | `test_declaracion_temporal_completa_anos_desde_contrato` |
| `test_castilla_y_leon_electoral_reuse.py` | T-730 | `test_prepares_from_materialized_contract_without_external_acquisition` |
| `test_catalogo_pilotos_m08_versiones.py` | T-730 | `test_old_product_registers_after_two_pilot_additions_and_push_race`, `test_declared_current_receipt_wins_over_stale_legacy_receipt` |
| `test_congreso_pilot_adapter.py` | T-730 | `test_recovered_original_artifact_matches_candidate_bytes_and_receipt_hashes`, `test_caceres_reuses_generic_province_and_existing_witness` |
| `test_crosswalk_nacional.py` | T-730 | `test_real_artifact` |
| `test_cyl_electoral_2026.py` | T-730 | `test_contract_declares_verifiable_frozen_source`, `test_reconciliation_inventory_is_explicit` |
| `test_dashboard_pages.py` | T-730 | `test_dashboard_se_genera_desde_catalogo` |
| `test_eleccionesdb_provisional_guard.py` | T-730 | `test_extremadura_provisional_is_governed_but_not_selectable` |
| `test_eleccionesdb_retrieved_at.py` | T-730 | `test_real_castilla_la_mancha_legacy_chain_uses_upstream_created_at` |
| `test_ensemble_integration.py` | T-730 | `test_aragon_config_and_comarca_source_are_pinned` |
| `test_ensemble_multiterritorio.py` | T-730 | `test_fifty_candidate_plan_is_deterministic_for_each_territory` |
| `test_evaluacion_alternativas_nacionales.py` | T-730 | `test_sensitivity_count_determinism_and_integer_allocation` |
| `test_f10_asturias_galicia_receipt_candidates.py` | T-730 | `test_manifest_pins_publisher_and_declared_source_class`, `test_canonical_receipts_pin_real_ci_run_artifact_and_election_identity` |
| `test_f10_derived_doors.py` | T-730 | `test_valencia_2023_geometry_evidence_records_full_m02_contract` |
| `test_f10_preparacion_aislada.py` | T-730 | `test_fourteen_historical_receipts_remain_and_extremadura_f10_is_unpromoted` |
| `test_f10_receipt_contract.py` | T-730 | `test_extremadura_f10_receipt_is_authentic_evidence_without_replacing_product_lineage` |
| `test_f10_valencia_2023_durable_receipt.py` | T-730 | `test_full_original_input_hashes_and_geometry_results_are_pinned` |
| `test_fuentes_oficiales_preparacion.py` | T-730 | `test_extremadura_simulation_ready_and_inputs_are_consumable_by_m01` |
| `test_galicia_electoral_vigente.py` | T-730 | `test_galicia_2025_resolves_2024_without_user_year` |
| `test_galicia_incorporacion_electoral.py` | T-730 | `test_contract_and_config_close_m07_m08` |
| `test_generar_provincias_congreso_350.py` | T-730 | `test_contract_changes_only_identity_paths_and_k` |
| `test_gestor_campana_nacional.py` | T-730 | `test_2025_canonical_14_routes_rebuild_stale_lineage_without_reusing_obsolete_products`, `test_manifest_fixes_validated_generation_references_and_blocked_rows_do_not_launch` |
| `test_huerfano_recibo_declarado.py` | T-730 | `test_electoral_source_follows_catalog_evidence_path`, `test_catalog_directory_receipt_keeps_precedence` |
| `test_incorporacion_electoral_gate.py` | T-730 | `fixture` |
| `test_legislatura_vigente.py` | T-730 | `test_estado_desde_manifiestos` |
| `test_materializacion_contratos_nacionales.py` | T-730 | `test_dynamic_source_manifest_admits_2023_2024_and_2026_inputs` |
| `test_murcia_m02_native_crs.py` | T-730 | `test_source_frontier_survives_metric_projection_without_relaxation` |
| `test_national_campaign_registry.py` | T-730 | `test_completion_matrix_is_derived_from_task_registry`, `test_national_live_authorization_and_pr_reconciliation_is_explicit` |
| `test_physical_components_source_identity.py` | T-730 | `test_current_contracts_select_2023_not_product_edition_2025` |
| `test_pre_m04_evidence_pipeline.py` | T-730 | `test_generation_ready_contract_delegates_to_definitive_pre_m04_validation` |
| `test_preflight_caceres_n08.py` | T-730 | `test_recorded_source_hashes_match_contract` |
| `test_preflight_preparacion_comun.py` | T-730 | `test_unprepared_source_has_no_fabricated_registered_artifact` |
| `test_preparacion_electoral_industrial.py` | T-730 | `test_aragon_resolves_from_materialized_contract_without_source_declaration` |
| `test_preparacion_legislatura_vigente.py` | T-730 | `test_andalucia_uses_reconciled_siel_with_2025_territorial_reference`, `test_castilla_y_leon_source_receipt_is_repaired_without_erasing_historical_product`, `test_historical_product_source_lineage_preserves_direct_producer_observation`, `test_synthetic_pair_contains_effective_receipts_and_separate_geometry_key` |
| `test_prepared_source_pair_execution.py` | T-730 | `test_adopted_m06_does_not_inherit_historical_source_lineage`, `test_historical_castilla_y_leon_reuses_only_matching_identity` |
| `test_publicacion_multiterritorio.py` | T-730 | `test_registry_pins_aragon_and_castilla_y_leon_by_blob_and_sha256` |
| `test_r039_electoral_contract.py` | T-730 | `test_contrato_aragon_verifica_hash_y_todas_las_siglas` |
| `test_reanudacion_m08_huerfano.py` | T-730 | `test_castilla_la_mancha_m08_is_reused_only_with_its_exact_m06` |
| `test_reparto_art162.py` | T-730 | `test_k_de_distritos_decision_propietario_opcion_a` |
| `test_resolver_territorio.py` | T-730 | `test_catalogo` |
| `test_resume_source_gate.py` | T-730 | `test_valid_checkpoint_is_reuse_and_writes_evidence` |
| `test_source_preparation_generation_decoupling.py` | T-730 | `test_current_prepared_sources_keep_generation_enablement_independent` |
| `test_source_test_package.py` | T-730 | `test_current_ine_sectioning_uses_accredited_identity_not_runner_clock` |
| `test_t225_congreso_2025.py` | T-730 | `test_52_contratos_2026_con_par_2025`, `test_contratos_2025_coherentes_con_su_preparacion` |
| `test_t244_andalucia_receipt_vigente.py` | T-730 | `test_resolver_elige_receipt_253f` |
| `test_t298_espejo_ine.py` | T-730 | `test_ficha_de_las_cuatro_fuentes` |
| `test_t323_p10_desde_r2.py` | T-730 | `test_indice_real_cubre_las_fuentes_ine` |
| `test_t334_seguimiento_paso_a.py` | T-730 | `test_manifiesto_clave_neutra_y_lectura_retrocompatible` |
| `test_t349_electoral_id_canonico.py` | T-730 | `test_recibo_m06_con_id_viejo_no_es_compatible_aunque_el_linaje_case` |
| `test_t353_config_id_canonico.py` | T-730 | `test_hay_ficheros` |
| `test_t354_espejo_galicia.py` | T-730 | `test_huellas_del_propietario_casan_con_los_4_ids_de_la_declaracion` |
| `test_t356_espejo_ine_observatorio.py` | T-730 | `test_17_seccionados_2010_2026`, `test_625_piezas_del_observatorio_con_las_huellas_del_manifiesto`, `test_d126_tabla_30832_y_censo_2011`, `test_fuentes_previas_intactas`, `test_filtro_del_script_ignora_interior_galicia_y_65034` |
| `test_t361_catalogo_procedencia_publico.py` | T-730 | `test_visor_v3_con_catalogo_filtrado` |
| `test_t365_historico_epoca.py` | T-730 | `test_cambia_fuentes_anios_y_k_y_nada_mas` |
| `test_t448_espejo_1mun00.py` | T-730 | `test_entrada_real_coincide_con_d185_y_el_indice` |
| `test_t568_vigente_2026.py` | T-730 | `test_el_catalogo_de_2023_valida_con_su_evidencia_congelada` |
| `test_t586_decisiones_territoriales.py` | T-730 | `test_fuentes_de_las_52_en_2025`, `test_cada_provincia_usa_el_contrato_de_la_edicion_del_proyecto`, `test_soria_cadiz_y_madrid_desde_el_principio_no_se_bloquean` |
| `test_t594_datos_oficiales_pendientes.py` | T-730 | `test_soria_cadiz_y_madrid` |
| `test_t600_paquete_fuentes_otra_referencia.py` | T-730 | `test_un_paquete_de_2025_verificado_se_reutiliza`, `test_nac43_limpio` |
| `test_t612_catalogo_maestro.py` | T-730 | `test_registrar_evaluacion_no_toca_el_maestro` |
| `test_t629_contrato_m01_paquete.py` | T-730 | `test_contrato_actual_reproduce_el_fallo_y_el_arreglo_lo_resuelve` |
| `test_t632_p27_puerta_2025.py` | T-730 | `test_el_contrato_de_main_es_de_2023_y_p27_lo_alinea_a_2025`, `test_evidencia_2023_con_producto_2025_se_detecta` |
| `test_t683_espejo_ogc.py` | T-730 | `test_resumen_por_edicion`, `test_reproduce_dafcd190_con_nac28_y_nac29_en_2025_sin_leer_el_estado_vivo` |
| `test_t698_habilitacion_campana.py` | T-730 | `test_la_puerta_habilita_con_la_evidencia_de_este_run`, `test_quince_territorios_con_estados_mezclados` |
| `test_temporal_source_preflight_contract.py` | T-730 | `_check_matrix` |
| `test_territorial_only_selector.py` | T-730 | `test_extremadura_real_block_remains_explicitly_electoral` |
| `test_visor_v2_botones.py` | T-730 | `test_alava_distrito_3_publico` |
| `test_visor_v4_busca_encendido.py` | T-730 | `test_el_espejo_esta_en_el_indice_con_la_huella_oficial` |

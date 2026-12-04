## 2026-12-04 — T-728 — Guardián: un test que lee un fichero vivo no fija cifras de un cierre

Causa: tres veces en 24 h un test con valores vivos puso `main` en rojo tras un cierre de campaña (T-722 cuentas por edición en test_t683, T-723 años en test_bateria_motor, T-727 `package_sha256` de nac35 en test_t726). La regla «un test lee el catálogo vivo solo para invariantes» no se comprobaba.
Cambio (solo tests y CI; sin tocar herramientas/, modulos/, ddd_core/, workflows ni contratos): `tests/test_t728_guardian_tests_vivos.py`, análisis estático (ast + regex, sin ejecutar tests). Falla si UNA función (el análisis sigue las llamadas a helpers del propio módulo, p. ej. `(ROOT / _contrato_rel(...)).read_text`) de `tests/test_*.py` lee un fichero vivo (territorios/*/config, configuracion/catalogo_*.yaml, orchestracion/*.json, datos/composicion, territorios/*/evidencia, docs/ESTUDIOS) y, en una comparación o aserción suya, usa un sha256 (64 hex), un año 20xx o un `len(...) == N` fijo, sin la marca `# foto: AAAA-MM-DD motivo` (en la función, la línea previa o la cabecera de su clase). Alternativa: leer de `tests/fixtures/`. Lista blanca de conteos estructurales: 52, 71, 19. Control negativo con fuentes sintéticas (sha256, año y conteo sin marca fallan; con marca, invariantes, fixtures y docstrings no). Casos preexistentes no triviales en `tests/foto_vivo_pendientes.json`: cada entrada con su tarea y caducidad (2027-01-15), y un tope fijo `MAXIMO_PENDIENTES` en el test (la lista solo puede encoger). Reproducción: `tests/fixtures/t726_identidad_v1_0_0_pre_t727.txt` (test_t726 anterior a T-727) debe fallar el guardián. Línea 11 en `revisar-pr`. Peso en `tiempos_ci.json` y catálogo vivo (`--nuevos`) al día. Sin skips.
Pruebas: el guardián (6 casos) en verde sobre el repo; ver las demás en la PR.
Límite: una lectura viva hecha en un helper de OTRO módulo no se ve. `test_t726_identidad_particion_campana` (en T-727, no se toca) queda listado con la tarea T-727. La tarea «T-728-seguimiento» es provisional: el planificador debe sustituirla por los ids reales.
Hallazgo: 91 casos. Ninguno es trivial: unos son fotos legítimas de evidencia congelada que solo necesitan la marca con su motivo; otros fijan el 2025 vigente y fallarán si cambia la edición. Quién arregla cada uno exige leer su test; se deja a una tarea de seguimiento por ola (marca si es foto, invariante o fixture si no).
Riesgos: ninguno de motor ni huellas. Un test nuevo con cifra viva sin marca hace fallar este guardián (es la intención).

| Fichero | Tarea | Funciones pendientes |
|---|---|---|
| `test_adaptador_eleccionesdb.py` | T-728-seguimiento | `test_paquete_comun_es_consumible_por_incorporacion` |
| `test_adaptador_siel_andalucia_2026.py` | T-728-seguimiento | `test_builds_verified_package_and_excludes_cera_from_geography` |
| `test_asturias_electoral_reconciliation.py` | T-728-seguimiento | `test_special_rows_are_governed_oviedo_rows_not_cera`, `test_2023_to_2025_reconciliation_has_no_declared_map_only_escape` |
| `test_bateria_motor.py` | T-728-seguimiento | `test_declaracion_temporal_completa_anos_desde_contrato` |
| `test_castilla_y_leon_electoral_reuse.py` | T-728-seguimiento | `test_prepares_from_materialized_contract_without_external_acquisition` |
| `test_catalogo_pilotos_m08_versiones.py` | T-728-seguimiento | `test_old_product_registers_after_two_pilot_additions_and_push_race`, `test_declared_current_receipt_wins_over_stale_legacy_receipt` |
| `test_congreso_pilot_adapter.py` | T-728-seguimiento | `test_recovered_original_artifact_matches_candidate_bytes_and_receipt_hashes`, `test_caceres_reuses_generic_province_and_existing_witness` |
| `test_crosswalk_nacional.py` | T-728-seguimiento | `test_real_artifact` |
| `test_cyl_electoral_2026.py` | T-728-seguimiento | `test_contract_declares_verifiable_frozen_source`, `test_reconciliation_inventory_is_explicit` |
| `test_dashboard_pages.py` | T-728-seguimiento | `test_dashboard_se_genera_desde_catalogo` |
| `test_eleccionesdb_provisional_guard.py` | T-728-seguimiento | `test_extremadura_provisional_is_governed_but_not_selectable` |
| `test_eleccionesdb_retrieved_at.py` | T-728-seguimiento | `test_real_castilla_la_mancha_legacy_chain_uses_upstream_created_at` |
| `test_ensemble_integration.py` | T-728-seguimiento | `test_aragon_config_and_comarca_source_are_pinned` |
| `test_ensemble_multiterritorio.py` | T-728-seguimiento | `test_fifty_candidate_plan_is_deterministic_for_each_territory` |
| `test_evaluacion_alternativas_nacionales.py` | T-728-seguimiento | `test_sensitivity_count_determinism_and_integer_allocation` |
| `test_f10_asturias_galicia_receipt_candidates.py` | T-728-seguimiento | `test_manifest_pins_publisher_and_declared_source_class`, `test_canonical_receipts_pin_real_ci_run_artifact_and_election_identity` |
| `test_f10_preparacion_aislada.py` | T-728-seguimiento | `test_fourteen_historical_receipts_remain_and_extremadura_f10_is_unpromoted` |
| `test_f10_receipt_contract.py` | T-728-seguimiento | `test_extremadura_f10_receipt_is_authentic_evidence_without_replacing_product_lineage` |
| `test_fuentes_oficiales_preparacion.py` | T-728-seguimiento | `test_extremadura_simulation_ready_and_inputs_are_consumable_by_m01` |
| `test_galicia_electoral_vigente.py` | T-728-seguimiento | `test_galicia_2025_resolves_2024_without_user_year` |
| `test_galicia_incorporacion_electoral.py` | T-728-seguimiento | `test_contract_and_config_close_m07_m08` |
| `test_generar_provincias_congreso_350.py` | T-728-seguimiento | `test_contract_changes_only_identity_paths_and_k` |
| `test_gestor_campana_nacional.py` | T-728-seguimiento | `test_2025_canonical_14_routes_rebuild_stale_lineage_without_reusing_obsolete_products`, `test_manifest_fixes_validated_generation_references_and_blocked_rows_do_not_launch` |
| `test_huerfano_recibo_declarado.py` | T-728-seguimiento | `test_electoral_source_follows_catalog_evidence_path`, `test_catalog_directory_receipt_keeps_precedence` |
| `test_inventario_cartografico_historico.py` | T-728-seguimiento | `test_archived_originals_match_inventory_hashes_and_edition_unknown` |
| `test_legislatura_vigente.py` | T-728-seguimiento | `test_estado_desde_manifiestos` |
| `test_m02_wfs_contact_regression.py` | T-728-seguimiento | `test_current_source_has_3506_nodes_zero_disconnected_admin_units_and_seven_bridges` |
| `test_materializacion_contratos_nacionales.py` | T-728-seguimiento | `test_dynamic_source_manifest_admits_2023_2024_and_2026_inputs` |
| `test_murcia_m02_native_crs.py` | T-728-seguimiento | `test_source_frontier_survives_metric_projection_without_relaxation` |
| `test_national_campaign_registry.py` | T-728-seguimiento | `test_completion_matrix_is_derived_from_task_registry`, `test_national_live_authorization_and_pr_reconciliation_is_explicit` |
| `test_physical_components_source_identity.py` | T-728-seguimiento | `test_current_contracts_select_2023_not_product_edition_2025` |
| `test_pre_m04_evidence_pipeline.py` | T-728-seguimiento | `test_generation_ready_contract_delegates_to_definitive_pre_m04_validation` |
| `test_preflight_caceres_n08.py` | T-728-seguimiento | `test_recorded_source_hashes_match_contract` |
| `test_preflight_preparacion_comun.py` | T-728-seguimiento | `test_unprepared_source_has_no_fabricated_registered_artifact` |
| `test_preparacion_electoral_industrial.py` | T-728-seguimiento | `test_aragon_resolves_from_materialized_contract_without_source_declaration` |
| `test_preparacion_legislatura_vigente.py` | T-728-seguimiento | `test_andalucia_uses_reconciled_siel_with_2025_territorial_reference`, `test_castilla_y_leon_source_receipt_is_repaired_without_erasing_historical_product`, `test_synthetic_pair_contains_effective_receipts_and_separate_geometry_key` |
| `test_r039_electoral_contract.py` | T-728-seguimiento | `test_contrato_aragon_verifica_hash_y_todas_las_siglas` |
| `test_reanudacion_m08_huerfano.py` | T-728-seguimiento | `test_castilla_la_mancha_m08_is_reused_only_with_its_exact_m06` |
| `test_registrar_anomalias_n08.py` | T-728-seguimiento | `test_registry_extracts_all_archived_anomalies_without_creating_edges` |
| `test_reparto_art162.py` | T-728-seguimiento | `test_k_de_distritos_decision_propietario_opcion_a` |
| `test_resolver_territorio.py` | T-728-seguimiento | `test_catalogo` |
| `test_resume_source_gate.py` | T-728-seguimiento | `test_valid_checkpoint_is_reuse_and_writes_evidence` |
| `test_source_preparation_generation_decoupling.py` | T-728-seguimiento | `test_current_prepared_sources_keep_generation_enablement_independent` |
| `test_source_test_package.py` | T-728-seguimiento | `test_current_ine_sectioning_uses_accredited_identity_not_runner_clock` |
| `test_t220_renombrado.py` | T-728-seguimiento | `test_carpetas_igual_a_tabla_mas_350_y_congreso` |
| `test_t225_congreso_2025.py` | T-728-seguimiento | `test_52_contratos_2026_con_par_2025`, `test_contratos_2025_coherentes_con_su_preparacion` |
| `test_t244_andalucia_receipt_vigente.py` | T-728-seguimiento | `test_resolver_elige_receipt_253f` |
| `test_t298_espejo_ine.py` | T-728-seguimiento | `test_ficha_de_las_cuatro_fuentes` |
| `test_t323_p10_desde_r2.py` | T-728-seguimiento | `test_indice_real_cubre_las_fuentes_ine` |
| `test_t334_seguimiento_paso_a.py` | T-728-seguimiento | `test_manifiesto_clave_neutra_y_lectura_retrocompatible` |
| `test_t353_config_id_canonico.py` | T-728-seguimiento | `test_hay_ficheros`, `test_control_positivo_detecta_id_viejo_y_ruta_vieja` |
| `test_t354_espejo_galicia.py` | T-728-seguimiento | `test_la_03_lee_del_espejo_sin_red_y_con_la_misma_huella`, `test_sin_entrada_en_el_indice_la_03_es_identica_a_la_1_3_0` |
| `test_t356_espejo_ine_observatorio.py` | T-728-seguimiento | `test_17_seccionados_2010_2026`, `test_625_piezas_del_observatorio_con_las_huellas_del_manifiesto`, `test_fuentes_previas_intactas`, `test_filtro_del_script_ignora_interior_galicia_y_65034` |
| `test_t361_catalogo_procedencia_publico.py` | T-728-seguimiento | `test_visor_v3_con_catalogo_filtrado` |
| `test_t365_historico_epoca.py` | T-728-seguimiento | `test_cambia_fuentes_anios_y_k_y_nada_mas` |
| `test_t448_espejo_1mun00.py` | T-728-seguimiento | `test_entrada_real_coincide_con_d185_y_el_indice` |
| `test_t568_vigente_2026.py` | T-728-seguimiento | `test_el_catalogo_de_2023_valida_con_su_evidencia_congelada` |
| `test_t586_decisiones_territoriales.py` | T-728-seguimiento | `test_fuentes_de_las_52_en_2025`, `test_cada_provincia_usa_el_contrato_de_la_edicion_del_proyecto`, `test_soria_cadiz_y_madrid_desde_el_principio_no_se_bloquean` |
| `test_t594_datos_oficiales_pendientes.py` | T-728-seguimiento | `test_soria_cadiz_y_madrid` |
| `test_t600_paquete_fuentes_otra_referencia.py` | T-728-seguimiento | `test_un_paquete_de_2025_verificado_se_reutiliza`, `test_nac43_limpio` |
| `test_t612_catalogo_maestro.py` | T-728-seguimiento | `test_registrar_evaluacion_no_toca_el_maestro` |
| `test_t629_contrato_m01_paquete.py` | T-728-seguimiento | `test_contrato_actual_reproduce_el_fallo_y_el_arreglo_lo_resuelve` |
| `test_t632_p27_puerta_2025.py` | T-728-seguimiento | `test_el_contrato_de_main_es_de_2023_y_p27_lo_alinea_a_2025`, `test_evidencia_2023_con_producto_2025_se_detecta` |
| `test_t683_espejo_ogc.py` | T-728-seguimiento | `test_resumen_por_edicion`, `test_reproduce_dafcd190_con_nac28_y_nac29_en_2025_sin_leer_el_estado_vivo` |
| `test_t698_habilitacion_campana.py` | T-728-seguimiento | `test_la_puerta_habilita_con_la_evidencia_de_este_run`, `test_quince_territorios_con_estados_mezclados` |
| `test_t726_identidad_particion_campana.py` | T-727 | `test_nac35_dos_contratos_de_la_run_solo_difieren_en_la_identidad` |
| `test_temporal_source_preflight_contract.py` | T-728-seguimiento | `_check_matrix` |
| `test_visor_v2_botones.py` | T-728-seguimiento | `test_alava_distrito_3_publico` |
| `test_visor_v4_busca_encendido.py` | T-728-seguimiento | `test_el_espejo_esta_en_el_indice_con_la_huella_oficial` |

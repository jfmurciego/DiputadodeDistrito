## 2026-11-30 — T-253/T-322 — Tests de estado vivo a fixture congelado (primer grupo del inventario de #1089)

**Causa.** El inventario T-548 (#1089) lista 102 tests en 72 ficheros que leen contratos, evidencias o documentos que las ejecuciones o la planificación reescriben, sin fixture. T-322 (#793 y continuación) cubrió solo aut08, aut01, aut11 y aut12; T-253 seguía pendiente. Primer grupo: los ficheros con más tests de estado vivo que se pueden congelar sin cambiar lo que prueban.

**Cambio (solo tests; sin motor, contratos ni workflows).** Ayudante `tests/_estado_congelado.py` 1.0.0 y fixture `tests/fixtures/estado_congelado_t253/` (9 ficheros de aut03, aut07 y aut12, sha256 en `MANIFEST.json`, verificado al primer uso); fixture `tests/fixtures/preflight_caceres_n08/` (contrato Congreso, sha256 fijado en el test). Las aserciones no cambian: solo de dónde leen.
- `test_preflight_caceres_n08` 1.1.0 (copia en `legacy/tests/test_preflight_caceres_n08_v1.0.0.py`): `test_recorded_source_hashes_match_contract`, `test_m05_uses_exact_floor_not_target_for_non_divisible_province_mean`, `test_m06_fixture_is_parameterized_and_rejects_wrong_quota`, `test_m05_fixture_uses_actual_final_invariant_checker`, `test_m05_policy_is_derived_from_approved_contract_and_pending_fails_closed` y, por usar el mismo contrato vivo, `test_historical_product_transition_is_diagnostic_and_hash_bound`.
- `test_cyl_electoral_2026`: `test_m07_m08_are_declared_without_changing_m01_m06_inputs`, `test_contract_declares_verifiable_frozen_source`, `test_reconciliation_inventory_is_explicit`.
- `test_asturias_electoral_reconciliation`: `test_special_rows_are_governed_oviedo_rows_not_cera`, `test_declared_official_totals_are_exact_and_cera_is_separate`, `test_2023_to_2025_reconciliation_has_no_declared_map_only_escape`.
- `test_galicia_incorporacion_electoral`: `test_contract_and_config_close_m07_m08`, `test_structural_provenance_is_hash_bound_to_galicia_contract`, `test_contract_reconciliation_has_no_map_only_shortcut`.

**Pruebas.** Esos cuatro ficheros más `GovernanceHeaders` y `test_t220_renombrado`: verdes. Comprobación de que dejan de ser frágiles: con los contratos vivos de aut07, aut03, aut12 y Congreso alterados a propósito, los tests siguen pasando (los vivos se restauraron con `git checkout`).

**Pendiente (no hecho, por tope de la tarea).** Quedan los demás del inventario. `test_territory_contract_admission` no se ha convertido: valida los contratos vivos con el código vivo (puerta de CI de los contratos), no un estado regenerado. `test_m05_gerrychain_strategy`, `test_materializacion_contratos_nacionales` y `test_reagregacion_autonomicas` (3 cada uno) son los siguientes.

**Riesgos.** El fixture fija el estado del 2026-11-30: si un contrato cambia a propósito, el test sigue verde sobre la copia y deja de vigilar el vivo (la vigilancia del vivo la hacen los tests de contratos y política). Sin efecto en huellas ni en 00.

# Contrato estándar de territorio DDD

**Versión:** 1.3.0
**Fecha:** 2026-12-18
**Estado:** vigente — R036
**Anterior:** `archivo/legacy/docs/CONTRATO_TERRITORIO_v1.2.0_20261218.md`
**Cambios:** 1.3.0 (M-A2-16) añade la sección 11, el esquema formal del contrato; el resto, idéntico.
**Motivo:** terceros y otros países necesitan saber, por máquina, qué es un contrato válido.

Todo territorio debe satisfacer este contrato antes de considerarse una implantación DDD.

La especificación ya no es sólo documental. Antes de cualquier M01–M06, CI/G10 debe ejecutar `motor/herramientas/validar_contrato_territorial.py --params <yaml> --territory <id>`. Sólo `status=ADMITTED` abre la cadena; `REJECTED` consume cero cálculo territorial.

## 1. Identidad

- `territory_id`: identificador estable, minúsculas y guiones bajos.
- nombre oficial/operativo.
- año de referencia.
- ámbito: regional, nacional u otro.
- `run_name` único.
- `schema_family: ddd-territory`;
- `contract_level`: `bootstrap_m01_m03` o `production_m01_m06`;
- `contract_schema_version: 1.0.0` para producción.

Un bootstrap prueba adquisición y preparación; no declara K ni habilita M04–M06. Un contrato de producción cumple este documento completo y debe coincidir con el catálogo nacional.

## 2. Unidad territorial mínima

Debe declararse la unidad indivisible de entrada y su clave estable: sección censal, precinct, mesa, census tract u otra. La clave debe ser única/no nula y sobrevivir a todo M01–M08.

Campos mínimos:
- identificador;
- geometría;
- población;
- provincia/estado/departamento cuando aplique;
- municipio u otra unidad administrativa relevante;
- nombre administrativo cuando exista.

## 3. Fuentes

Cada fuente debe registrar organismo, fecha/año, fichero, checksum, método de adquisición y transformación necesaria. Prioridad a fuentes oficiales reproducibles.

Fuentes mínimas para M01–M06:
- geometría de unidades;
- población compatible con esas unidades.

Opcionales para M07–M08:
- resultados electorales por unidad suficientemente granular.

## 4. Número de distritos y reparto

Declarar:
- `k_districts` total;
- si existe barrera provincial/estatal;
- método de reparto territorial (Hamilton u otro);
- número explícito de distritos por unidad superior cuando esté fijado;
- target de población resultante.

K queda gobernado en dos capas: el catálogo registra `k_districts`, `k_source` y `k_rationale`; el YAML de producción los repite como contrato ejecutable. La puerta rechaza cualquier divergencia. Fuentes admitidas: norma, fórmula publicada, decisión propia explícita u origen histórico no registrado. Esta última conserva evidencia, pero no constituye criterio reutilizable para un territorio nuevo.

## 5. Restricciones duras

El contrato debe declarar explícitamente:
- contigüidad requerida;
- suelo y techo poblacional;
- tolerancia objetivo fina;
- barreras administrativas infranqueables;
- reglas de municipio indivisible/partible;
- reglas para ciudades sobredimensionadas;
- atomicidad de las unidades movibles;
- excepciones legales o geográficas documentadas.

El perfil general para nuevas admisiones es suelo `0.80`, techo `1.75` y tolerancia `0.12`. Los valores siguen declarándose expresamente en cada YAML: no existe herencia silenciosa. Una desviación exige `limits_profile: exception`, motivo previo, evidencia y fecha de decisión. Está prohibido modificar límites después de observar el resultado para convertir un fallo en aprobación.

La atomicidad municipal también es decisión de fondo. Su valor y motivo deben estar declarados antes de ejecutar; no puede utilizarse como mando de convergencia a posteriori.

## 6. Objetivos blandos

Pueden incluir, en orden explícito:
- desviación poblacional;
- compactación;
- respeto a límites municipales/comarcales;
- estabilidad respecto a un baseline;
- otras métricas no electorales.

La afiliación política o resultados electorales no pueden ser objetivo geométrico del motor DDD.

## 7. Contrato de módulos

- M01 debe producir universo completo y población auditada.
- M02 debe producir adyacencias reproducibles.
- M03 debe producir grafo territorial íntegro.
- M04 debe construir K distritos y respetar restricciones duras de construcción.
- M05 optimiza sin violar restricciones duras.
- M06 consolida y calcula métricas territoriales.
- M07 agrega elecciones al mapa ya fijado.
- M08 produce el producto final combinado.

## 8. Tests obligatorios

Cada territorio debe probar como mínimo:
- cardinalidad exacta de unidades;
- población total conservada;
- claves únicas/no nulas;
- K esperado;
- reparto por unidad superior si existe;
- contigüidad;
- barreras administrativas;
- suelo/techo;
- reglas de atomicidad administrativa;
- determinismo para misma configuración/semilla.

Una vez exista baseline promovido, añadir regresión explícita de ese baseline.

## 9. Criterio de promoción

Un territorio pasa de `preparación` a `candidato` cuando M01–M06 cumplen el contrato local. Pasa a `validado` únicamente tras GitHub Actions reproducible, validación sin fallos, outputs completos y documentación del run.

La admisión previa verifica como mínimo identidad, fuentes con checksum, presencia M01–M06, continuidad exacta entre outputs e inputs, coherencia de K/códigos/roles/restricciones, outputs únicos y confinados al repositorio. La admisión no equivale a promoción: únicamente autoriza que la ejecución pueda comenzar.

## 10. Internacionalización

El contrato no presupone provincias españolas ni CUSEC. Los conceptos deben mapearse a roles genéricos: `unit_id`, `admin_level_1`, `admin_level_2`, `population`, `district_id`, etc. Los nombres españoles pueden mantenerse como adaptadores de las primeras implantaciones, pero no deben convertirse en dependencia conceptual del motor final.

## 11. Esquema formal del contrato

El contrato de producción (`contract_level: production_m01_m06`) tiene un esquema legible por máquina: `motor/configuracion/esquemas/contrato_territorio.schema.json` (JSON Schema 2020-12, versión 1.0.0, M-A2-16). Describe lo que llevan los contratos vivos: no cambia el significado de ninguna clave ni exige una que alguno no tenga.

- **Qué fija**: tipos, claves obligatorias y rangos admisibles. Es cerrado (`additionalProperties: false`) en la raíz, `meta`, `io`, `territory_contract`, `validation`, `modulos.*`, `partitioning`, `generation_state` y `resolved_source_contract`: una clave con errata o desconocida se rechaza. Lo que el materializador genera dentro de ellos (fuentes resueltas, decisiones de exención, acreditación de topología) va abierto. Los valores de suelo, techo, tolerancia, atomicidad y K son del propietario y no están en el esquema; solo su tipo y su rango (p. ej. techo > 1).
- **Qué no fija** (coherencia entre campos; la sigue comprobando la puerta de admisión, `motor/ddd_core/territory_contract.py`): K frente al catálogo, el mismo año de población en `meta.source_population_year`, `resolved_source_contract.temporal.population_year` y `io.input.population_cip.filters.year_value`, la cadena de rutas M01→M06, los límites frente a la política y el digest de las fuentes.
- **Cómo se valida**: `python motor/herramientas/validar_esquema_json.py --todos` (todos los contratos con `modulos`) o con ficheros sueltos; código de salida 0 válido, 2 rechazado, 3 esquema inválido o fichero ilegible. Sin dependencias nuevas: el validador implementa solo el subconjunto de JSON Schema que usa el esquema (`type`, `enum`, `const`, `properties`, `required`, `additionalProperties`, `items`, `minItems`, `maxItems`, `uniqueItems`, `minLength`, `maxLength`, `pattern`, `minimum`, `maximum`, `exclusiveMinimum`, `exclusiveMaximum`, `$ref` con `$defs`, `allOf`, `if`/`then`/`else`) y falla cerrado ante cualquier otra palabra clave. En la CI lo ejecuta `pruebas/tests/test_esquema_contrato_territorio.py` sobre todos los contratos vivos y sobre mutaciones de nac42.
- **Clave nueva u otro país**: la clave se añade al esquema (y a la puerta, si la lee un módulo) en el mismo cambio; un test compara ambas listas. Nada del esquema es propio de España salvo la lista de CRS métricos de `working_crs` y `metric_crs` (`$defs/epsg_metrico`, la misma que `METRIC_CRS` de la puerta): el CRS proyectado de otro país se añade a las dos.
- **Heredados**: los contratos aut02 y aut07 no declaran `working_crs` (M02 usa EPSG:25830 por defecto); el esquema los exime con la misma lista que la puerta hasta que lo declaren.
- **Claves por bloque** (generado del esquema; un test comprueba que coincide):

- `raíz` (cerrado) — obligatorias: `meta`, `io`, `territory_contract`, `modulos`, `validation`; opcionales: `resolved_source_contract`, `generation_state`, `partitioning`.
- `meta` (cerrado) — obligatorias: `procedure_name`, `territory_id`, `territory`, `run_name`, `year`, `scope`, `schema_version`, `status`, `schema_family`, `contract_level`, `contract_schema_version`, `production_authorization`, `source_population_year`, `source_section_year`; opcionales: `full_process_readiness`, `electoral_sources_declaration`, `product_variant`, `parent_territory_id`.
- `io` (cerrado) — obligatorias: `project_root`, `input`, `cache`, `runs`; opcionales: ninguna.
- `io.input` (cerrado) — obligatorias: `seccionado`, `population_cip`; opcionales: `comarcas`.
- `territory_contract` (cerrado) — obligatorias: `unit_id_role`, `admin_level_1_role`, `admin_level_2_role`, `province_codes`, `k_districts`, `k_source`, `k_rationale`, `district_apportionment`, `population_floor_ratio`, `population_cap_ratio`, `target_tolerance_ratio`, `require_graph_contiguity`, `require_single_admin_level_1_per_district`, `require_municipality_discipline`, `oversized_municipality_rule`, `municipality_atomicity_limit_ratio`, `require_auditable_district_catalogue`, `limits_profile`; opcionales: `k_reference_scope`, `k_reference_source`, `k_institutional_reference`, `population_hamilton_reference`, `apportionment_source`, `legal_apportionment_reused`, `legal_apportionment_context`, `status`, `limits_exception_rationale`, `limits_exception_evidence`, `limits_exception_decided_at`, `notes`, `population_floor_exempt_partitions`, `small_component_exception_policy`, `topology_mode`, `internal_partition_chunk_ratio`, `promotion_status`.
- `validation` (cerrado) — obligatorias: `population_floor_ratio`, `population_cap_ratio`, `target_tolerance_ratio`, `require_graph_contiguity`, `require_single_province_per_district`, `require_municipality_discipline`, `require_m06_population_conservation`, `require_m06_assignment_identity_with_m05`; opcionales: `expected_province_codes`, `expected_sections_geometry`, `expected_population_total_2025`, `require_unique_section_id`, `require_non_null_population`, `province_field`, `municipality_field`, `municipality_name_field`, `audit_graph_components`, `audit_admin_level_1_components`, `audit_admin_level_2_components`, `require_one_graph_component_per_province`, `require_connected_municipalities`, `expected_districts`, `province_apportionment`, `province_districts`, `municipality_atomicity_limit_ratio`, `max_mixed_districts_per_split_municipality`, `population_floor_exempt_municipalities`, `population_floor_exempt_partitions`, `population_floor_exempt_decisions`, `population_floor_exempt_partition_decisions`, `source_baseline`, `expected_topology_bridges`, `partition_populations`, `partition_apportionment_audit`, `hard_partition_mode`, `hard_partition_lookup`, `topology_accreditation`.
- `modulos.modulo_01_preparar_base_territorial` (cerrado) — obligatorias: `province_codes`, `out_geojson`, `out_report`; opcionales: `drop_missing_population`, `tabla_equivalencias_secciones`.
- `modulos.modulo_02_construir_adyacencias` (cerrado) — obligatorias: `in_geojson`, `id_field`, `out_edges_jsonl`, `predicate`, `min_shared_border_m`, `max_precision_overlap_area_m2`; opcionales: `working_crs`, `buffer_m`, `simplify_m`, `max_candidates`, `log_every`, `topology_bridges`, `bridge_admin_level_1_field`, `bridge_admin_level_2_field`.
- `modulos.modulo_03_construir_grafo` (cerrado) — obligatorias: `in_geojson`, `in_edges_jsonl`, `id_field`, `pop_field`, `out_graph_json`, `out_report`; opcionales: ninguna.
- `modulos.modulo_04_generar_semillas` (cerrado) — obligatorias: `in_graph_json`, `in_geojson`, `id_field`, `pop_field`, `province_field`, `municipality_field`, `district_apportionment`, `k_districts`, `seed`, `out_geojson`, `out_report`; opcionales: `municipality_name_field`, `municipality_atomicity_limit_ratio`, `preserve_province_residual_feasibility`, `source_geojson`, `hard_partition_lookup`, `hard_partition_territory_id`.
- `modulos.modulo_05_optimizar_distritos` (cerrado) — obligatorias: `in_graph_json`, `in_geojson`, `id_field`, `pop_field`, `district_field`, `province_field`, `municipality_field`, `seed`, `out_geojson`, `out_report`; opcionales: `population_repair`, `greedy_moves_limit`, `anneal_iters`, `anneal_seed_offset`, `anneal_outside_penalty`, `anneal_maxdev_weight`, `anneal_churn_weight`, `anneal_temp_start`, `anneal_temp_end`, `swap_polish_max`, `gerrychain`, `unit_id_field`.
- `modulos.modulo_06_consolidar_distritos` (cerrado) — obligatorias: `in_geojson`, `id_field`, `district_field`, `pop_field`, `province_field`, `municipality_field`, `expected_districts`, `strict_expected_k`, `out_summary_csv`, `out_catalog_csv`, `out_composition_csv`, `out_geojson`, `out_district_geojson`; opcionales: `province_name_field`, `municipality_name_field`, `cudis_field`, `metric_crs`.
- `modulos.modulo_07_agregar_resultados_electorales` (cerrado) — obligatorias: `in_geojson`, `section_id_field`, `district_field`, `election_contract`, `out_district_party_csv`, `out_district_summary_csv`, `out_reconciliation_report`, `out_sections_enriched_geojson`; opcionales: ninguna.
- `modulos.modulo_08_integrar_resultados` (cerrado) — obligatorias: `in_district_geojson`, `in_district_summary_csv`, `out_districts_with_results_geojson`; opcionales: ninguna.
- `modulos.modulo_05_optimizar_distritos.population_repair` (cerrado) — obligatorias: `enabled`; opcionales: `strategy`, `seed`, `max_candidates`, `max_seconds`, `max_depth`, `max_transfer_set`.
- `partitioning` (cerrado) — obligatorias: ninguna; opcionales: `enabled`, `strategy`, `input_geojson`, `graph`, `output_geojson`, `output_report`, `partition_unit_field`, `municipality_field`, `population_field`, `atomicity_ratio`, `chunk_ratio`, `id_field`, `source`.
- `generation_state` (cerrado) — obligatorias: ninguna; opcionales: `source_prepared`, `generation_enabled`, `package_sha256`, `compatibility_identity_sha256`, `source_inputs`, `pre_m04_run_id`, `pre_m04_source_commit`, `pre_m04_artifact_sha256`.
- `resolved_source_contract` (cerrado) — obligatorias: ninguna; opcionales: `schema`, `territory`, `temporal`, `sources`, `runtime`, `transformations`, `contract_sha256`, `package_contract_sha256`.

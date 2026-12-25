# M07 — Agregar resultados electorales

**Versión:** 1.4.1 (código M07 7.4.1, T-291; reconciliación 2.2.0, M-A5-04)
**Estado:** vigente — R039
**Anterior:** `archivo/legacy/docs/M07_AGREGACION_ELECTORAL_v1.4.0.md`

## Propósito
M07 proyecta una elección sobre distritos ya calculados. La elección no participa en la creación de fronteras.

Antes de agregar, M07 conserva todas las filas electorales mediante un cruce izquierdo y reconcilia ambos universos (`motor/ddd_core/electoral_reconciliation.py` 2.2.0). La puerta mide los votos de la fuente aceptada que no llegan a ningún distrito (`ddd_unassigned_votes`) frente a un margen del 1,5 % de esos votos (hasta el 2 % con una excepción gobernada completa de la elección: ratio, motivo, evidencia y fecha); superar el margen produce `FAIL` después de escribir el informe, igual que una sección declarada con `expected_votes` distinto de sus votos. Una declaración de sección obsoleta es solo un aviso. El margen del 1,5 % es una constante provisional (`MAX_PROVISIONAL_DDD_LOSS_RATIO`); alinearlo con el 0,5 % de D-17 es decisión del propietario y no se ha tocado.

Estado del informe (`reconciliacion.json`, `status`):
- `PASS`: sin secciones solo-mapa o solo-resultados y sin votos sin asignar.
- `PASS_WITH_DECLARED_EXCEPTIONS`: hay secciones solo-mapa o solo-resultados, y los votos sin asignar, si los hay, están declarados (`allowed_result_only_sections`) o cubiertos por una excepción gobernada completa.
- `PASS_WITH_UNDECLARED_LOSS`: hay votos sin asignar que ninguna declaración cubre. Pasa igual dentro del margen, pero no se llama «declarada»: las secciones se listan en `undeclared_loss_sections` (`section_id`, `votes`, `cause`: `RESULT_ONLY` o `UNASSIGNED_IN_MAP`), con su total en `undeclared_loss_votes` y un aviso.
- `FAIL`.

M08, la certificación técnica y las puertas del histórico aceptan `PASS_WITH_UNDECLARED_LOSS` exactamente donde aceptan `PASS_WITH_DECLARED_EXCEPTIONS`.

## Entradas

Secciones M06 con `district_id` y un `election_contract` de familia
`ddd-election` 1.0.0. El contrato identifica convocatoria y territorio, fija la
independencia de las fronteras, declara cada fichero con SHA-256 y procedencia,
selecciona un adaptador `nested_json` o `long_csv`, enlaza un diccionario de
partidos y contiene la política de reconciliación.

La carga es cerrada: checksum incorrecto, territorio distinto, adaptador no
declarado, alias ambiguo o partido desconocido bloquean M07 antes de publicar.

## Equivalencia de seccionados (7.4.0, D-65)
Si el contrato declara `section_reconciliation.equivalence_table` (`path`, `sha256`, `source_column`,
`target_column`), M07 verifica la huella y lleva los votos de cada sección de la tabla al mapa vigente antes de
reconciliar, todas a la vez y sin repartir votos: `1:1` y `contenida` pasan a su sección; una `partida` va entera al
distrito con la mayor parte de su población (`peso_poblacion` de la tabla, padrón 2023 como el M06, D-13) y, dentro de
él, a su sección de mayor peso; `sin_vigente` no se toca y acaba en `ddd_unassigned_votes`. El informe
(`section_equivalence`) da secciones y votos por clase, destinos ausentes del mapa y cada asignación por mayoría
entre distritos (sección, distrito, votos, cuota de población del ganador y del segundo; máximo del segundo en
`max_runner_up_population_share`). La parte de una partida cuyo destino falta del mapa cuenta como un bloque propio:
si es la mayor, la sección no se mueve y sus votos van a `ddd_unassigned_votes`. Tabla de la noche del 29-11-2026: `motor/configuracion/equivalencia_seccionado_ine_2026_a_2023.csv`
(`motor/herramientas/equivalencia_seccionado_2026_2023.py`). Los `splits` del contrato siguen sin aplicarse.

## Productos
`M07/resultados_por_partido.csv`: votos asignados por distrito y partido. `M07/resumen_electoral.csv`: total, ganador, votos, cuota y bloque. `M07/reconciliacion.json`: votos de entrada, asignados y no asignables, más las secciones no emparejadas y la lista de secciones con pérdida sin declarar. El GeoJSON enriquecido conserva todas las secciones del mapa, incluidas las que carecen de resultados.

## Auditoría
Debe poder rastrearse el resultado distrital hasta las secciones que lo componen y hasta los registros electorales de entrada. El CSV por partido es el detalle; el resumen es una vista derivada y no lo sustituye.

M08 exige después igualdad exacta entre el conjunto de distritos geométricos y
el resumen electoral, y rechaza duplicados. Una ausencia ya no produce columnas
nulas silenciosas.

## Por qué separado
Permite aplicar otra elección, una actualización de escrutinio o una simulación distinta sin ejecutar M01-M06 de nuevo.

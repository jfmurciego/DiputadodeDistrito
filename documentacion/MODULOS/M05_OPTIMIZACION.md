# M05 — Optimizar distritos

**Versión documental:** 1.5.0
**Nombre de versión:** Estrategia privada experimental v7.8.4
**Fecha:** 2026-12-04
**Código activo:** M05 v7.8.9
**Lógica optimizadora validada:** M05 v7.4.0 — GitHub Run #9 `34599224954`
**Baseline anterior:** M05 v7.3.0 — GitHub Run #8 `34592470470`
**Anterior:** `archivo/legacy/docs/MODULOS/M05_OPTIMIZACION_v1.4.9.md`
**Cambio:** 1.5.0 (T-710): motor base 7.4.7; los distritos de una partición exenta de suelo con más de un distrito (`validation.population_floor_exempt_partitions`) se equilibran entre sí: máximo desvío y error cuadrático frente a la media de su partición, y el primer nivel del objetivo (fuera de ±12 %) cuenta solo los distritos no exentos; el informe declara `floor_exempt_partition_balance`. Sin particiones exentas de suelo nada cambia (Las Palmas, 35-G01: 0,953/0,471 → 0,768/0,656). 1.4.9 (T-687, D-268): wrapper v7.8.9 y motor base 7.4.6; relajaciones de la escalera de Deslinde solo con el certificado que M04 deja junto a su salida (`motor/ddd_core/escalera_d268.py`, la regla común de M05, M06 y el validador) y solo en sus municipios: ② el distrito del municipio sin techo y fuera de la reparación; ④ dos distritos mixtos en la disciplina municipal (③, partir el municipio, no lo restringe M05). Sin certificado nada cambia. 1.4.8 (T-234, D-82/D-84): relevo formal; M04+M05 dejan de ser la ruta autónoma que genera mapas y quedan solo como el candidato «canónico» de Deslinde 1.0 (sin cambio de código). 1.4.7 (T-235, D-83): wrapper v7.8.8 y motor base 7.4.5; techo por distrito con `motor/ddd_core/population_cap_exemptions.py` (la regla común de M04, M05, M06, validador y motor2): el distrito de una partición de `validation.population_cap_exempt_partitions` (solo K=1, decisión del propietario) no cuenta como violación de techo y queda fuera de la reparación; sin la clave nada cambia. 1.4.6 (T-24): wrapper v7.8.7; la exención municipal de la reparación se lee del campo de municipio de las secciones, no del formato del id de unidad (Cádiz). 1.4.5 (T-15): wrapper v7.8.6; la reparación no mueve unidades de municipios exentos de suelo (el suelo 0 va por distrito y debe seguir al municipio; Las Palmas, M08). 1.4.4: wrapper v7.8.5 con exención de suelo por municipio. 1.4.3: documenta el wrapper v7.8.4 y `private_annealing` como estrategia experimental privada, opt-in y desactivada por defecto. El camino de reparación previo y sus parámetros predeterminados se conservan; los resultados privados solo se promueven tras validación oficial atómica.
**Motivo:** reflejar la implementación experimental aprobada sin modificar el motor base, los contratos territoriales, las tolerancias ni las cuotas.

## Papel en Deslinde 1.0 (T-234)
Desde el relevo formal (D-82, D-84) los mapas de distritos se generan con **Deslinde 1.0** — «delimitación reproducible de distritos uninominales» —, que en el código sigue llamándose `motor2` (P30, `motor/ddd_motor2/produccion.py`): compiten el **canónico** (M04 + M05, este módulo), **10 cadenas ReCom** y el **mapa vigente** como candidato, y gana el plan elegido por la clave **D8**. M05 se ejecuta igual que antes, pero su salida ya no se publica por sí sola: es un candidato de la competición.

**Ruta autónoma retirada.** La 00 con `motor=m05` (M04 + M05 como decisor, sin competición) queda retirada: no es el defecto de la 00, la 02, el reutilizable de generación ni el Gestor, y solo se usa por decisión expresa del propietario (la 00 lo avisa en «Planificar»). El código no se mueve a `archivo/legacy/` ni se renombra: `motor/modulos/05_*` y `motor/ddd_core/m05_*` están en las huellas M05/N08 y en los tests R015/R016, y el canónico sigue corriendo dentro de Deslinde 1.0. Ningún mapa del motor antiguo queda vigente tras la regeneración (D-82); sus productos se archivan, no se borran.

## Propósito
M05 modifica fronteras de la solución M04 para mejorar equilibrio poblacional sin violar ninguna regla estructural en los productos aceptados. El camino predeterminado conserva el reparador existente. La opción experimental `private_annealing` explora exclusivamente copias privadas, incluso con infracciones poblacionales transitorias, y solo sustituye los productos tras superar la validación final completa.

## Separación wrapper / motor
- `motor/modulos/05_optimizar_distritos.py` v7.8.4 es la interfaz activa.
- `motor/ddd_core/m05_opt_engine_v741.py` es el motor activo de cálculo; conserva las guardas estructurales de v7.4.0 y deja de abortar únicamente por incumplimientos poblacionales remanentes.
- `motor/ddd_core/m05_swap_polish.py` v1.0.1 añade exclusivamente la fase C determinista y está desacoplado del motor base.
- `motor/ddd_core/m05_population_repair.py` conserva la reparación monotónica genérica posterior al motor base y al pulido. Se activa según el comportamiento previo si el baseline estructural conserva violaciones duras, salvo `population_repair.enabled: false` explícito.
- `motor/ddd_core/m05_private_annealing.py` implementa una estrategia experimental separada. Solo se selecciona con `population_repair.enabled: true` y `population_repair.strategy: private_annealing`; no está activada por configuraciones territoriales ni por defecto.
- La búsqueda privada no publica estados intermedios. M05 valida atómicamente la candidata mediante M06, el validador territorial y la auditoría configurada antes de promoverla; rechazo, timeout o error preservan los productos anteriores.
- Si OGR puede leer `ddd_unit_id`, el wrapper delega primero al motor v7.4.1 sin transformar la entrada.
- Si OGR pierde el campo, lee las propiedades GeoJSON crudas, asigna códigos enteros estables a las unidades y ejecuta el motor v7.4.1.
- La configuración se resuelve siempre con `ddd_core.config.load_params_yaml`.

## Semántica del informe
- `version`: versión del **motor optimizador** que genera el cuerpo del informe. En el wrapper actual es `7.4.1`.
- `wrapper_version`: versión de la **interfaz/orquestador** activo. En esta versión es `7.8.4`.
- `swap_polish.version`: versión del componente de fase C cuando se ejecuta; actualmente `1.0.1`.
- `population_repair`: evidencia estructurada de la reparación cuando está habilitada, o de su desactivación cuando no lo está.
- `unit_id_normalization`: se registra cuando el fallback de identidad es necesario.

Esta separación evita presentar una evolución de orquestación como si fuera una nueva versión de la lógica base validada y mantiene estable el contrato consumido por R016.

## Restricciones duras
1. K y cuotas definidos por el territorio;
2. provincia infranqueable;
3. contigüidad estricta por M03;
4. suelo/techo poblacional configurado, aplicando suelo efectivo 0 sólo a las particiones incluidas en `population_floor_exempt_partitions` y a los distritos que contienen un municipio de `population_floor_exempt_municipalities` (v7.8.5; Beniel, Murcia), sin eximir el techo;
5. movimientos de `ddd_unit_id` completas;
6. distritos `ddd_closed_urban` no reciben ni ceden unidades;
7. disciplina municipal final auditada contra `municipality_field` real.

## Objetivo canónico
Comparación lexicográfica: violaciones duras → magnitud dura → número fuera de tolerancia → máximo desvío → error cuadrático global.

No debe interpretarse el número de outliers de manera aislada. Un estado con cuatro distritos apenas fuera de tolerancia puede ser estructuralmente mejor que otro con dos outliers si uno de ellos tiene una desviación extrema. La comparación canónica completa es la referencia.

## Estrategia
**Fase A — greedy determinista:** acepta únicamente movimientos individuales que mantienen restricciones duras y mejoran estrictamente el objetivo.

**Fase B — recocido reproducible + refinamiento:** el ámbito se fija a las provincias que tenían distritos fuera de tolerancia al inicio de M05. Puede atravesar estados peores en el objetivo fino, nunca restricciones duras, conserva la mejor solución canónica y agota el presupuesto configurado.

**Fase C — swap-polish determinista, opt-in:** si `swap_polish_max > 0`, enumera swaps 1×1 entre unidades frontera de distritos vecinos, descarta los que violan provincia, suelo/techo, cierre urbano o contigüidad, elige el mejor que reduzca lexicográficamente el objetivo y repite hasta mínimo local o hasta el límite configurado. No acepta pasos neutrales ni peores.

**Fase D — reparación poblacional monotónica:** si la salida de Optimización es estructuralmente válida y conserva violaciones duras de suelo/techo, se conserva el reparador previo con límites acotados. Un `population_repair.enabled: false` explícito lo desactiva.

**Estrategia experimental `private_annealing`:** constituye un modo distinto, opt-in y desactivado por defecto. Puede atravesar infracciones poblacionales únicamente dentro de estado privado; requiere aceptación final con todas las restricciones oficiales y promoción atómica. C-01 emite `UNSUPPORTED` para esta estrategia porque no varía su semilla anidada. Los ensayos de Madrid no certifican una salida productiva ni activan la estrategia en ningún territorio.

## Evidencia validada previa — Aragón Run #9
Primera factibilidad, iteración 9.038: `[0, 0.0, 0, 0.119431695687, 0.182704485064]`.

Resultado final: `[0, 0.0, 0, 0.099299365905, 0.161271162560]`.

Máximo desvío: 11,943 % → **9,930 %**; `fuera_12=0`; restricciones duras PASS.

## Evidencia experimental — Extremadura
EXT-04 estableció `chunk_ratio=0.20` como primer tamaño de macro-unidad interna probado que permite a M04 construir K=65 con cuotas 41/24 y `hard=0`. Después de M05 sin fase C, el máximo desvío baja de 36,79 % del enfoque por sección a aproximadamente 13,30 %, con cuatro outliers leves y menor churn.

EXT-05 Run `34641298906` encontró 8 swaps 1×1 estrictamente mejores sobre ese estado.

EXT-06 Run `34642098588` validó operativamente la fase C sobre c020: acepta 2 swaps, reduce los outliers de 4 a 2 y el error cuadrático de `0.137478882166` a `0.131455334058`, sin modificar el máximo desvío de 13,30 %, sin violaciones duras y sin aumentar splits municipales. Por tanto, la fase C es útil pero todavía no resuelve por sí sola el contrato ±10 % de Extremadura.

## Estado de validación
- La lógica base v7.4.0 permanece validada/promocionada por Run #9 y el motor activo v7.4.1 conserva esa línea estructural.
- El wrapper v7.8.4 conserva el comportamiento previo por defecto. `private_annealing` es experimental, opt-in y requiere validación final atómica.
- La fase C está validada operativamente en EXT-06 pero sigue siendo opt-in; esa evidencia histórica no se presenta como validación territorial de la fase D.
- La reparación monotónica y los caminos canónicos mantienen sus regresiones. Runs 12/13 acreditan una candidata experimental reproducible de Madrid bajo configuración explícita; no constituyen certificación territorial ni cambian el estado de ningún producto.

## Productos auditables
- GeoJSON ZIP de asignación completa optimizada.
- Informe M05 con objetivos, movimientos, primera factibilidad, parámetros, versión del motor, versión del wrapper, mapeo de normalización, metadatos de swaps y evidencia de reparación cuando proceda.

## Baseline vigente
**Aragón Run #9 `34599224954` / `gh-34599224954-1`.** Toda evolución debe mantener sus PASS. Las regresiones territoriales solo se ejecutarán cuando se autoricen expresamente. M05 v7.3.0 y Run #8 permanecen registrados como baseline histórico previo.

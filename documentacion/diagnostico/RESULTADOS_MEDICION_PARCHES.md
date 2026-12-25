# Resultados de la medición de parches (16-12)

Plan: `PLAN_MEDICION_PARCHES.md`. Ramas `claude/medicion-lote1` y `claude/medicion-lote2` (nunca a main). Runs: lote 1 = 49354867587, lote 2 = 49767531660, P00 «Solo el mapa».
Criterio de lectura: C = sin el parche, M05 no encuentra mapa o la puerta falla (regla real); A/B pendiente = M05 aceptado y sin violaciones duras, pero **el mapa no se pudo comparar** con el publicado: el registro durable (`Conservar copia durable`) lo rechazó el entorno `publicacion` y P80 «comparar con el publicado» necesita esa evidencia. Decide el propietario.

| parche | territorio | resultado | evidencia |
|---|---|---|---|
| P21 exenciones de Andalucía | aut01 | **C** (regla real) | P25 NO_FEASIBLE_REPAIR_FOUND, 4 violaciones duras (job 151943363344) |
| P22 Beniel | aut14 | **C** | P25 NO_FEASIBLE_REPAIR_FOUND, 1 violación (job 151934930419) |
| P23 Fuengirola | nac29 | M05 aceptado, sin violaciones; mapa sin comparar | P25 y P26 en verde (job 151913219769) |
| P24 Águilas | nac30 | igual | job 151914806014 |
| P25 Cornellà | nac08 | igual | job 151911857300 |
| P26 San Fernando | nac11 | igual | job 151912531944 |
| P27 Cangas | nac36 | igual | job 151911873131 |
| P28 Mogán | nac35 | igual | job 151912385678 |
| P29 gemelos congreso350 | — | no medido | sin veredicto en el lote 1 |
| P01 atomicidad 1,25 → 1,75 | aut01 | **C** | NO_FEASIBLE_REPAIR_FOUND, 1 violación (job 153362113809) |
| P02 | aut09 | **C** | 3 violaciones (job 153363936370) |
| P03 | aut16 | **C** | 2 violaciones (job 153373650316) |
| P04 | aut10 | **C** | 5 violaciones (job 153363054617) |
| P05 suelo 0,50 → 0,80 | aut19 | **C** | P24 (M04): INCOMPATIBLE_ATOMIC_POPULATION provincia 52, 44 nodos, k=25, 6 singletons exigidos y 2 válidos (job 154146419364, run 50001625803). Antes, dos caídas en P11 por errores de la propia variante, ya corregidos |
| P06 techo 1,16 → 1,15 | nac11 | **C** | M05 aceptado, pero P26: «el motor 2 no tiene ganador válido» (exit 3) |
| P07 techo 1,28 → 1,15 | nac07 | M05 aceptado; mapa sin comparar | durable rechazado por `publicacion` |
| P60 recargo de comarca 0,3 → 0 | aut02 | M05 aceptado; mapa sin comparar | igual |

Sin medir: P29, P33-P42 (lote 3, requiere interruptores en `ddd_core`), P44-P46 (lote 0).
Los dos pasos que quedan para cerrar A/B: que el registro durable acepte las ramas `claude/medicion-*` (entorno `publicacion`) y repetir P80 «comparar con el publicado».

## Adenda: lectura estática del lote 0 (sin generar)

- **P45** (opciones de criterio de Deslinde): la producción solo usa `Criterio()` por defecto (`motor/ddd_motor2/competir.py:127-128` lo exige; `formacion.py`, `exhaustivo.py`, `m04_formacion_global.py` lo construyen sin opciones). Las variantes (`tolerancia=dura`, `max_mixtos=fijo_1`, `provincia_defecto`, `exencion_particion`, `metodo`) solo las ejercen `reglas/criterios.py`, `certificador_exacto.py` y las pruebas. Retirar las variantes no cambia ningún mapa ni veredicto de producción; sí cambia la huella de código de Deslinde y las comparaciones con `validar_ejecucion` 1.3.5 (perfil `compatibilidad_produccion`). Clase A para la producción.
- **P46** («primera» frente a «todas»): solo importa en distritos con varias particiones de distinto estado de exención (territorios con `population_floor_exempt_partitions`: aut04, aut05, nac07, nac08, nac35 y gemelos). No medido: exige las secciones de los 52 mapas (geopandas, no disponible en la sesión).
- **P44**: sin efecto en mapas; lo vigila el test de igualdad con `population_cap_exemptions.py`.
- **P05**: la primera medición cayó en P11 por un error de la variante (`limits_profile: exception` con límites estándar); corregido en la rama, pendiente de relanzar solo aut19.

## Lote 3 · heurísticas apagadas (run 50013136199, rama `claude/medicion-lote3`)

Se apagaron a la vez P33, P34, P35, P36, P39 y P41 con `motor/configuracion/medicion_apagar.json` (interruptores en `motor/ddd_core/medicion_parches.py`, solo en la rama). No incluye P37, P38 ni P40.

| territorio (parche de origen) | resultado |
|---|---|
| nac30 (P33), nac29 (P34), nac03 (P35), nac01 (P36), nac05 (P39), nac11 (P41), aut16 (P36) | M05 aceptado, sin violaciones duras; P26 en verde (jobs P25: 154191532735, 154189645133, 154188638939, 154189634320, 154187775623, 154187629799, 154202058426). Mapa sin comparar con el publicado (el registro durable cae en el entorno `publicacion`). Candidatos a retirada, pendientes de esa comparación |
| aut14 | M05 NO_FEASIBLE_REPAIR_FOUND, 1 violación dura (job 154189708721). Al menos uno de P33, P36, P39 o P41 es necesario en Murcia (Beniel); no se aisló cuál. nac30 pasa sin P33, así que lo más probable es P41 (ancla del municipio exento de Beniel) |

Lectura: en siete territorios las heurísticas apagadas no cambian la aceptación de M05. Para decidir su retirada falta (1) comparar el mapa con el publicado y (2) aislar el parche necesario en aut14. P37, P38, P40 y P42: sin medir.

## Aislamiento en Murcia (aut14) y P40

- **aut14, un parche apagado cada vez** (ramas `claude/medicion-aut14-p41` y `-p33`): con solo P41 apagado, M05 da NO_FEASIBLE_REPAIR_FOUND con 1 violación dura (run 50048440565, job 154310177254): **P41 es necesario** (ancla del municipio exento de Beniel). Con solo P33 y P34 apagados, M05 se acepta y P26 consolida (run 50056051855, job 154338689304): **P33 y P34 no hacen falta en Murcia**. P36 y P39 no se aislaron (no hacía falta tras P41).
- **P40, reparación de población apagada** (rama `claude/medicion-p40`, run 50067952404): aut14, nac03, nac08, nac11, nac29, nac36 y aut16: M05 aceptado, sin violaciones duras, P26 en verde (job P25 de aut16: 154419729448). La reparación configurada por contrato no es necesaria para que M05 acepte en esos siete. Mapa sin comparar con el publicado.
- **P38** (rama `claude/medicion-p38`, run 50093937594): nac28 con el movimiento que reduce la violación apagado: M05 aceptado, sin violaciones, P26 en verde (job 154482273349). Mapa sin comparar.
- **No medibles con este método**: P29 (la P00 no lanza los `congreso350_*`: causa CONGRESO_350; tampoco `congreso350_madrid` para P38), P37 (es toda la cadena de reintentos de M04, sin interruptor aislable), P42 (limitación del resolutor, no un parche) y P46 (exige las secciones de los 52 mapas).
- **Pendiente para decidir retirada** (todos los candidatos): comparar el mapa con el publicado; el registro durable de las ramas `claude/medicion-*` cae en el entorno `publicacion`.

## Comparación con el publicado sin el entorno `publicacion` (17-12)

**Método.** El log del job «P26 Consolidación territorial» de cada run de medición imprime `P30 <t>: … huella=<huella_resultado del ganador>`. Se compara con `p30.huella_resultado` de `motor/territorios/<t>/evidencia/generaciones_m06/*.json` (el mapa publicado). Misma huella = mismo mapa (A); distinta = el mapa cambia (B, decide el propietario). Solo lectura: logs por REST (`gh api …/actions/jobs/<id>/logs`), sin artefactos ni R2 ni durable. Limitación: la huella publicada es la de la última generación versionada; una distinta puede deberse también a deriva del motor desde esa generación (falta un run de control sin parches apagados).

| parche | territorio | run | huella | veredicto |
|---|---|---|---|---|
| P23 Fuengirola | nac29 | 49354867587 | c0528ea0… = publicado (47186701552) | **A** |
| P24 Águilas | nac30 | 49354867587 | 58164969… = publicado (47056274691) | **A** |
| P25 Cornellà | nac08 | 49354867587 | a723975c… = publicado (46941228328) | **A** |
| P26 San Fernando | nac11 | 49354867587 | e21ed641… = publicado (46998529785) | **A** |
| P27 Cangas | nac36 | 49354867587 | d18bbfdf… = publicado (47096278205) | **A** |
| P28 Mogán | nac35 | 49354867587 | d774daba… ≠ publicado (72ef5dbd…) | **B** (102 secciones cambian frente al plan canónico del run) |
| P07 techo Mallorca | nac07 | 49767531660 | 434e2ef1… ≠ publicado (8d581928…) | **B** |
| P60 recargo de comarca | aut02 | 49767531660 | 2b717ca3… ≠ publicado (bccbde87…) | **B** (gana «vigente») |
| P38 | nac28 | 50093937594 | 4dd7b409… = publicado (47186701552) | **A** |
| P40 reparación de población | nac08, nac11, nac03, nac29, nac36 | 50067952404 | iguales al publicado | **A** (5/5) |
| P40 | aut14 | 50067952404 | ebab4f6f… ≠ publicado (2dc7a670…) | **B** |
| P40 | aut16 | 50067952404 | c547972e… ≠ publicado (04968a2d…, generación 43747089801, anterior al motor actual) | **B o deriva** |
| P39 | nac05 | 50013136199 | 544fe313… = publicado (46998529785) | **A** |
| P33-P36, P39, P41 apagados a la vez | nac01, nac03, nac11, nac29, nac30, aut16 | 50013136199 | distintas del publicado | **B** (varios parches a la vez: no se atribuye a uno; en nac29 y nac30 el parche P23/P24 solo no cambia el mapa, así que el cambio viene de P33-P36/P41) |

**Lectura.** Retirables sin tocar ningún mapa (A): P23, P24, P25, P26, P27, P38, P39 (en nac05) y P40 en cinco de siete territorios. Cambian el mapa (B, criterio del propietario): P28, P07, P60 y P40 en aut14. P33-P36 y P41 cambian mapas, pero sin atribuir a uno. Pendiente: P41 aislado en aut14 (necesario por M05), un run de control en aut16 y repetir P33/P34 por separado en nac29/nac30 para atribuir.

## Control de aut14 sin apagados (18-12)

Rama `claude/medicion-aut14-control` (igual que `main`), run 50401587913: P25 y P26 en verde, sin diagnóstico de rechazo de M05; huella del mapa `ebab4f6f…`.

- Los runs de aut14 con P36 apagado (50379554150), P39 apagado (50390625480) y P40 apagado (50067952404) dan la **misma** huella `ebab4f6f…`: **A frente al control** para P36, P39 y P40 en aut14. Ninguno cambia el mapa.
- La huella publicada (`2dc7a670…`, generación 49326090287) es distinta de la del control: la diferencia con lo publicado es **deriva del motor desde esa generación**, no efecto de esos parches. Esto matiza las filas «B» de aut14 de la tabla anterior (P40 en aut14, y los apagados de P33-P36/P39/P41 donde la huella distinta no se comparó con un control): para esos casos hay que comparar con el control de cada territorio, no con el publicado.
- Con la `main` actual aut14 acepta M05 sin apagar nada (el 14-12 el run con P41 apagado dio 1 violación dura). Queda por repetir P41 apagado sobre la `main` actual para saber si sigue siendo necesario.

## Controles sin apagados de los ocho territorios (20-12)

Run 50615502611 (rama `claude/medicion-aut14-control`, igual que `main`), P00 «Solo el mapa»: los ocho territorios dan M05 aceptado, sin diagnóstico de rechazo, P25 y P26 en verde. Huellas del control: nac03 `f9d479e0`, nac07 `8d581928`, nac11 `e21ed641`, nac29 `c0528ea0`, nac30 `58164969`, nac35 `d774daba`, aut02 `2b717ca3`, aut16 `c547972e` (aut14 `ebab4f6f`, run 50401587913). Se compara cada variante con su control y no con lo publicado.

| parche (variante) | territorio | huella de la variante | frente al control |
|---|---|---|---|
| P28 Mogán (lote 1) | nac35 | `d774daba` | **igual: A** (la «B» anterior era deriva frente a lo publicado) |
| P60 recargo de comarca (lote 2) | aut02 | `2b717ca3` | **igual: A** |
| P07 techo de Mallorca (lote 2) | nac07 | `434e2ef1` | **distinta: B real** (el control reproduce lo publicado, `8d581928`) |
| P40 reparación de población | nac03, nac11, nac29, aut14, aut16 | = control | **A** |
| P33-P36, P39 y P41 apagados a la vez | aut16 | `c547972e` | **igual: A** |
| P33-P36, P39 y P41 apagados a la vez | nac03 (`b105657f`), nac11 (`216da0fd`), nac29 (`9b3b392b`), nac30 (`d8949d72`) | distintas | **B real**: el control de cada uno reproduce lo publicado; el cambio viene de alguno de esos seis parches |

Lectura. Retirables sin tocar ningún mapa (A): P23, P24, P25, P26, P27, P28, P38, P39, P40, P60, y P36 en aut14. Cambian el mapa (B real, decide el propietario): P07 y algún parche del conjunto P33-P36/P39/P41 en nac03, nac11, nac29 y nac30. Dónde la diferencia con lo publicado era deriva (aut02, nac35, aut14, aut16), el veredicto cambia a A. Pendiente: atribuir ese conjunto (P33/P34 en nac29 y nac30, P41 en aut14 sobre `main`; P35, P36 y P39 por separado en nac03 y nac11) y el control de nac01 y nac36.

## P41 y P33/P34 sobre la `main` actual (20-12)

- **P41 apagado en aut14** (rama `claude/medicion-aut14-p41-main`, run 50628561740): P25 falla, M05 `NO_FEASIBLE_REPAIR_FOUND` con 1 violación dura (job 156231928253). Con P41 encendido (control, run 50401587913) repara: **P41 es regla real** en aut14 (ancla del municipio exento de Beniel), también con la `main` actual.
- **P33/P34 apagados** (rama `claude/medicion-nac-p33`, run 50632348872; comparten interruptor): M05 aceptado y P26 en verde en nac29 y nac30. nac29 `c0528ea0` = control: **A**. nac30 `27e9fdb8` ≠ control `58164969`: **B real** (cambia el mapa sin que el motor rechace ninguno).
- **Atribución del conjunto P33-P36/P39/P41.** nac29: P33/P34 no cambian el mapa, así que el cambio del conjunto viene de P35, P36, P39 o P41. nac30: P33/P34 sí lo cambian. Sigue sin atribuir en nac03 y nac11 (P35, P36, P39, P41 por separado).

## Barrido de los 52 territorios nac (20-21-12)

Medida con la P00 «Solo el mapa» por tandas del Operador: control sin apagados en nac01-nac52 (runs 50637180726, 50648908675, 50658680229, todos con P25 y P26 en verde y sin diagnóstico de rechazo de M05) y después cada parche apagado, comparando la huella de cada territorio con la de su propio control.

| parche apagado | runs | resultado en los nac medidos |
|---|---|---|
| P39 | 50671855576, 50697145409 | huella igual al control en todos: **A** |
| P38 | 50760076050, 50789496665 | huella igual al control en todos: **A** (nac05 y nac33 sin medir por un fallo de infraestructura en P11, a repetir) |
| P36 | 50717155270, 50737207756 | igual al control salvo **nac01** (`f0e6ee6f1599` frente a `c354c9b52884`): **B real en nac01** |
| P33/P34 | ver sección anterior | solo cambia nac30 |

Huellas del control de nac01-nac52 (12 caracteres): ver los logs de P26 de los runs citados (línea `P30 <t>: … huella=`).

**Lectura.** P38 y P39 no cambian ningún mapa en los 51 nac medidos: candidatos a retirar del código. P36 cambia nac01, así que no es retirable por ahora. P40 sigue pendiente (19 territorios, solo en contratos). La segunda PR de retirada debe limitarse a P38 y P39, y solo cuando nac05 y nac33 estén medidos con P38 apagado.

## P38, P39 y P40 en los autonómicos y cierre de P40 (21-22-12)

- **P38 apagado** (run 50870244362; aut01, 02, 04-10, 12-17): huella igual al control en los 15: **A**. aut03 y aut11 no son medibles ni en control (falta el zip de caché m01 en P24).
- **P39 apagado** (run 50897087777; aut01, 02, 04-10, 12, 14, 15, 16): huella igual al control en los 13: **A**. aut13 y aut17 fallaron en P11 antes del motor y se repiten.
- **P40 apagado** (run 50931705861): M05 aceptado en todos. Igual al control en aut01, 04, 05, 07, nac07 y nac28 (y antes en nac03, nac11, nac29, aut14 y aut16): **A**. Distinto del control en **aut09** (`8ad7726cdfb2` frente a `1c376e64a620`), **aut10** (`74b58e77b396` frente a `0ac3827a92eb`), **aut12** (`fb632df2062a` frente a `693c402b9d01`), **aut13** (`f5a5af7d4170` frente a `fb0efc1f1f77`) y **aut15** (`5a4aab1c8f0a` frente a `01d60cb3935c`): **B real** en esas cinco.
- **Lectura.** P38 y P39 son neutros en todo lo medido (PR de retirada #1714). P40 es retirable solo donde sale A (aut01, 04, 05, 07, 14, 16; nac03, 07, 11, 28, 29); no en aut09, 10, 12, 13, 15. nac08, nac36 y aut17 siguen sin medir.

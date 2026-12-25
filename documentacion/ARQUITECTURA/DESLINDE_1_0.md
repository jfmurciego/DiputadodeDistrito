<!--
PROYECTO: Diputado de Distrito
VERSIÓN: 1.2.1
NOMBRE DE VERSIÓN: Definición formal de Deslinde 1.2 · exacto por tamaño
FECHA: 2026-12-18
ESTADO: candidato (documento; describe el código de main ee8e776 más T-265 y T-257)
CAMBIOS: 1.2.1 (M-A3-19, auditoría del 18-12) — §2 y §6: la ruta del núcleo de reglas es la del paquete Deslinde (`motor/paquetes/deslinde/src/deslinde/reglas/`; la
  carpeta `reglas` de `ddd_motor2` que citaba ya no existe desde T-257). Solo rutas: la definición no cambia.
  1.2.0 (T-503, Deslinde 1.2) — el exacto (§5, `exacto.py` 1.1.0) se aplica con 2 ≤ K ≤ 4, como antes, o si
  átomos × K ≤ 2.000 (con TAMANO_MAX = 0, la 1.1); en `huella_resultado` las etapas que no cierran (no OPTIMAL) entran sin su cota (competicion.py 1.6.0).
  Cambia el ganador de Sevilla (8 → 6 demarcaciones partidas, T-502) y la huella de los territorios donde el exacto
  pasa a aplicar (K ≥ 5, una circunscripción, sin exenciones y que quepan); en los demás, nada.
  1.1.0 (T-297, Deslinde 1.1) — (H2) el término 6 de D8 (frontera cortada) usa por fin la longitud real: M02 7.4.0
  escribe `shared_border_m` en cada arista geométrica y M03 7.6.0 la conserva (antes valía 0 en todos los planes: T-296).
  También el recargo de frontera corta del ponderado deja de ser uniforme. (H1) candidato nuevo «exacto» (§5):
  `exacto.py` 1.0.0, OR-Tools CP-SAT determinista sobre la clave D8 con las reglas del núcleo, si K ≤ 4 y una sola
  circunscripción. (H3) desempate por desvío máximo escrito explícitamente en §3 (término 7, sin cambio de orden). La aceptación no cambia, salvo el recuento de candidatos (+1 exacto). Cambian los mapas.
  1.0.2 (T-257, D-88) — §8 nuevo: el núcleo está en el paquete independiente `motor/paquetes/deslinde` (fuente única;
  `ddd_motor2` lo importa). La definición (reglas, D8, semilla, candidatos) no cambia: mismos mapas bit a bit. Las rutas
  `motor/ddd_motor2/<módulo>.py` citadas abajo son hoy `motor/paquetes/deslinde/src/deslinde/<módulo>.py` (tabla en §8).
  1.0.1 (T-265, D-90) — la semilla pública sale del código oficial del territorio en la tabla maestra
  (`motor/configuracion/notacion_territorial.csv`, con su sha256), no del nombre de la carpeta: deja de ser «candidato a
  1.1» y entra en la definición 1.0.1 (§4, punto abierto 2 cerrado). Cambio único y deliberado de los mapas; su
  salida es la nueva referencia de «bit a bit». Reglas, elección D8 y candidatos no cambian.
  1.0.0 — fichero nuevo (T-255).
MOTIVO: D-84 (nombre y composición de Deslinde 1.0) y D-86 (2): definición formal publicada de las reglas, la elección
  D8 y la semilla, sacada solo del código y de las decisiones registradas.
ANTERIOR: archivo/legacy/docs/ARQUITECTURA/DESLINDE_1_0_v1.2.0_20261218.md
ANTERIOR (1.2.0): archivo/legacy/docs/ARQUITECTURA/DESLINDE_1_0_v1.1.0_20261114.md
-->

# Deslinde 1.2 — delimitación reproducible de distritos uninominales

**Qué es (D-84, `documentacion/PLAN.md:121`).** Deslinde 1.0 = trazado canónico + 10 cadenas ReCom + elección D8 + mapa vigente
como candidato. En el código, las «10 cadenas ReCom» son 10 cadenas ReCom **ponderado** de GerryChain (§5). Hoy está implementado como «motor 2» en `motor/ddd_motor2/` (motor nuevo de D-48); el código **no se
renombra antes del corte 5.0.0** (D-84). Tras el corte vienen la optimización (D-85) y el paquete independiente (D-86).

Todas las citas son a `main` en `ee8e776`. Versiones de los ficheros citados: `reglas/modelo.py` 1.0.0,
`reglas/evaluar.py` 1.0.0, `reglas/metodo.py` 1.0.0, `naturalidad_clave.py` 1.1.0, `semilla.py` 1.1.0 (T-265),
`competicion.py` 1.4.0, `competir.py` 1.2.0, `generadores.py` 1.2.1, `produccion.py` 1.1.0, `adaptadores.py` 1.2.0,
`exhaustivo.py` y `calidad.py` 1.0.0, `motor/herramientas/bateria_motor.py` 1.2.4, `documentacion/ARQUITECTURA/ACEPTACION_MOTOR2.md`
1.1.0, `motor/configuracion/politica_generacion_territorial_2025.yaml` 1.7.4.

## 1. Entradas y salidas

**Entradas** (por territorio y edición):
- Contrato del territorio (`motor/territorios/<t>/config/<t>_<edición>.yaml`), con los umbrales que el materializador copia de
  la política (`.claude/rules/contratos.md`). Bloque `validation` (K, suelo, techo, tolerancia, exenciones, provincia
  única, disciplina municipal, núcleos cerrados, contigüidad) y `generation_state.source_inputs` (sha256 del padrón y
  del seccionado, ancla de la semilla).
- Grafo M03 de secciones (`*_m03_grafo.json`, aristas con `shared_border_m`: desde M02 7.4.0 / M03 7.6.0, la longitud en m
  de la frontera compartida en el CRS de trabajo; antes no existía y valía 0) y `topology_bridges` del contrato, que van
  aparte como `puentes` (`adaptadores.py`, cabecera «ENTRADA ÚNICA»).
- Composición M06 del canónico (CSV: `CUSEC_KEY`, `district_id`, `section_pop`, `ddd_unit_id`, `ddd_closed_urban`) y su
  GeoJSON de secciones; en producción es el M06 que acaba de producir el run (`produccion.py`, «QUÉ HACE · competir»).
- Mapa vigente publicado `motor/datos/composicion/<t>.csv` (`generadores.py:273-300`, clase `Vigente`).
- Tablas de naturalidad: `motor/configuracion/partidos_judiciales.csv`, `docs/ESTUDIOS/T64_*/comarcas_agrarias.csv`,
  `motor/datos/movilidad/**` (`produccion.py:67-69`, `DATOS_NATURALIDAD`).

**Salidas** (`produccion.py:246-300`): en `<run>/p30_motor2/`, `COMPETICION.{json,md}` (todos los candidatos juzgados)
y `P30.json` (ganador, generador, validez, `huella_resultado`, `semilla_publica`, huella `motor2`, entorno, bloque
`vigente`, `composicion_m06_sha256`, métricas del ganador y del canónico). Estados: `P30_GANA_CANONICO`,
`P30_GANA_OTRO_PLAN` (reescribe la entrada de M06 con el plan ganador y `rehacer_m06=true`) o `P30_SIN_GANADOR_VALIDO`
(sale con 3; nunca se publica un plan inválido). `verificar` comprueba que el M06 rehecho es el ganador (si no, 4) y
restaura byte a byte la salida M05 (si no, 5).

## 2. Reglas núcleo: «plan válido»

Una sola definición ejecutable: `motor/paquetes/deslinde/src/deslinde/reglas/` (solo stdlib; diseño en `documentacion/ARQUITECTURA/NUCLEO_REGLAS.md`).
Entrada única de las reglas: `Reglas.desde_contrato(cfg, criterio)` (`reglas/modelo.py:239-295`), que **falla**
(`ErrorContrato`) si el contrato no declara K, suelo, techo o tolerancia: no hay valores por defecto ocultos
(`modelo.py:205-211`). Comparaciones exactas: poblaciones enteras y límites como fracciones (`modelo.py:297-300`).

Sea `P` la población total del territorio y `o = P/K` el objetivo (regional; también con cuotas por provincia o isla).
Suelo `s·o`, techo `c·o`, tolerancia absoluta `t·o`, con `s`, `c`, `t` = `population_floor_ratio`,
`population_cap_ratio`, `target_tolerance_ratio` del contrato. Defectos de la política: 0,80 / 1,75 / 0,12 y
atomicidad 1,75 (`politica_generacion_territorial_2025.yaml:22-26`), con excepciones por territorio en
`population_limits` (p. ej. Melilla 0,50/0,50; provincias del Congreso 0,85/1,15/0,15/1,15).

Un plan (unidad → distrito) es válido si y solo si `evaluar` no devuelve ninguna violación (`reglas/evaluar.py:179-225`):

| Código | Regla | Fuente |
|---|---|---|
| R-ATOM | Toda unidad asignada y ninguna desconocida. La unidad es atómica: el adaptador da `ErrorDatos` si una unidad aparece repartida entre distritos | `evaluar.py:152-159`; `adaptadores.py` cabecera |
| R-K | Exactamente K distritos (`validation.expected_districts`) | `evaluar.py:160-161` |
| R-POB-SUELO | Población del distrito ≥ `s·o`, salvo distrito exento | `evaluar.py:108-110` |
| R-POB-TECHO | Población ≤ `c·o` (sin exenciones) | `evaluar.py:111-112` |
| R-TOL | Solo con `Criterio.tolerancia="dura"` (y salvo distrito exento de suelo por debajo del objetivo); el criterio aprobado es «métrica» (D-44), así que la tolerancia **no es regla**: es el primer término de la elección | `evaluar.py:113-115`; `modelo.py:173`; D-44 |
| R-CONTIG | Distrito conexo en el grafo de unidades, contando los puentes (`contiguidad_con_puentes=True`) si `require_graph_contiguity` (por defecto sí) | `evaluar.py:116-117`; `modelo.py:183, 293` |
| R-PROV | Si `require_single_province_per_district`, una sola provincia por distrito; la clave es obligatoria en el contrato (`provincia_defecto="obligatoria"`, D-44) | `evaluar.py:118-121`; `modelo.py:255-261` |
| R-CUOTA | Con provincia única, nº de distritos por provincia = `province_districts` | `evaluar.py:137-141` |
| R-MUN-MIN / R-MUN-MAX | Con `require_municipality_discipline`, un municipio de población `p` está en entre `⌈p/techo⌉` y `⌈p/o⌉` distritos (mín. 1) | `evaluar.py:97-101, 125-131` |
| R-MUN-MIXTOS | Un municipio partido no puede estar en más de `max_mixed_districts_per_split_municipality` distritos mixtos (con más de un municipio); por defecto 1 (D-44, D-66) | `evaluar.py:132-133`; `modelo.py:270-275` |
| R-NUCLEO | Con `preserve_closed_urban` (por defecto sí), cada núcleo cerrado forma **exactamente** un distrito | `evaluar.py:144-149, 211-214` |

Precisiones:
- **Atomicidad de unidades.** Las unidades son las del M04 (`ddd_unit_id`); un municipio de hasta
  `municipality_atomicity_limit_ratio × o` no se parte. Fuera del Congreso y sin `connected_internal_units`, la cadena
  y el vigente usan «piezas finas»: una unidad por sección en los municipios mayores que ese umbral (T-218, D-79;
  `generadores.py:160-172`). El núcleo no comprueba el umbral: lo da la construcción de unidades.
- **Núcleos cerrados.** Son los distritos de referencia formados solo por unidades `ddd_closed_urban`; la referencia es
  el distrito inicial del M04 (`adaptadores.referencia_desde_m04`, 1.2.0) o, si falta, la composición del canónico, la
  misma para todos los candidatos (`competicion.py:308-310`). Sin referencia y con unidades cerradas, el candidato es
  `ERROR_DATOS`.
- **Exenciones de suelo** (`evaluar.py:62-78`): por municipio (`population_floor_exempt_municipalities`, INE de 5 cifras:
  basta uno en el distrito) o por partición (`population_floor_exempt_partitions`: todas las particiones del distrito
  exentas, `exencion_particion="todas"`, D-44). No eximen del techo.
- **Campo municipal de R012**: `unidad_r012` si el contrato usa `partitioning.strategy=connected_internal_units`; si no,
  el municipio, con desglose por municipio en grupos atómicos multimunicipales (`modelo.py:277-279, 98-102`).
- **Huella de las reglas**: `Reglas.huella()` = sha256 de su forma canónica (`modelo.py:302-314`).

## 3. Elección: criterio D8

Decisión D-68 (`documentacion/PLAN.md:105`) y D-79 (`:116`); estudios `archivo/docs/ESTUDIOS/T179_naturalidad_nacional/`,
`T196_BATERIA_D8/`, `T211_ponderado_autonomicas/`. Cada candidato se ordena por una clave lexicográfica (menor es
mejor; `competicion.py:138-143` y `naturalidad_clave.py:64-79`):

1. evaluable (fallo del generador, `ERROR_DATOS` o `ERROR_CONTRATO` van detrás de todo);
2. número de violaciones duras del núcleo (0 = válido);
3. distritos fuera de tolerancia, `|p − o| > t·o`, contados contra el objetivo **regional** del contrato
   (`Natural.fuera_regional`, `naturalidad_clave.py:103-108`; D-68, T-211);
4. exceso sobre el 8 % del mayor desvío relativo entre los distritos **dentro** de tolerancia: `max(0, máx − 0,08)`
   (`TOPES["D8"]`, `naturalidad_clave.py:43, 76-78`). El tope **solo sirve para elegir**; no es regla (cabecera, l. 26);
5. partidos judiciales + comarcas agrarias repartidos en más de un distrito (`partidas`, l. 47-56);
6. frontera cortada entre distritos, en km con 3 decimales (`corte_km`, l. 59-61; suma de `shared_border_m` del M03);
7. desvío máximo relativo: **desempate por desvío máximo** (propietario, Deslinde 1.1): a igualdad de población dentro de
   tolerancia (3-4), de demarcaciones partidas (5) y de forma (6), gana el plan con menor desvío máximo de población. Ya
   era el término 7 en 1.0; en 1.1 se escribe explícitamente y el candidato exacto lo optimiza (en Cuenca, Guadalajara y
   Lugo el ganador 1.0 perdía ahí frente al óptimo, T-296);
8. huella del plan (partición sin etiquetas, `calidad.huella_plan`);
9. orden del candidato (canónico 0, vigente 1, cadenas, exhaustivo, exacto).

Con cuotas de varias circunscripciones, los términos 4 y 7 se miden contra el objetivo de la circunscripción de cada
distrito (`Natural.desvios`, l. 93-101); el término 3, contra el regional. Con una circunscripción coinciden.
Ganador: `min(candidatos, key=Candidato.clave)` (`competicion.py:355`).

## 4. Semilla pública y reproducibilidad

**Semilla** (D-50, `documentacion/PLAN.md:87`; D-61/6 y D-90; `motor/ddd_motor2/semilla.py` 1.1.0, esquema `ddd-semilla-publica/2`):

    código    = codigo_semilla(<territorio>)   (motor/ddd_core/territorio_ids.py sobre motor/configuracion/notacion_territorial.csv)
    semilla_i = int(sha256("ddd-semilla-publica/2|<sha padrón>|<sha seccionado>|<código>|<i>")[:16], 16) mod (2^31 − 2) + 1,  i = 1..N

Ancla: sha256 de los roles `population` y `target_sectioning` de `generation_state.source_inputs`; si falta alguno o no
es un sha256 válido, `ErrorContrato` y no se ejecuta nada (nunca semilla fija; `semilla.py:222-236`). Semillas repetidas
→ error explícito. **Código oficial (definición 1.0.1, T-265):** `<código>` es el de la tabla maestra (AUTnn =
CODAUTO, NACnn = CPRO del INE; p. ej. `NAC01` Álava, `AUT17` La Rioja), resuelto por el resolutor único desde el id de
la carpeta, viejo (`congreso_alava`) o nuevo (`nac01`): renombrar la carpeta (T-220) no cambia la semilla (test
`pruebas/tests/test_motor2_semilla.py`, `CodigoOficial`). Un territorio fuera de la tabla (incluidos `congreso350_*` y el
sufijo reservado `-350`) da `ErrorContrato`: nunca se cae al nombre. `semilla_publica` (en `COMPETICION.json` y
`P30.json`) registra código, derivación y ruta y sha256 de la tabla maestra; esquema, código y sha256 de la tabla entran
en la huella del resultado, y la tabla y su resolutor, en la huella `motor2`. En la definición 1.0.0 el territorio era
el nombre de la carpeta (esquema `ddd-semilla-publica/1`); desde la fusión de T-265 la salida con el esquema 2 es la
referencia de «bit a bit».

**Huella del resultado** (`competicion.py:177-186`): sha256 de la huella de las reglas, la enumeración exacta, el id del
ganador, la función (si no es A), la semilla (esquema, código y sha256 de la tabla maestra, 1.0.1) y, por candidato, id, semilla, estado, huella del plan y sha256 de su composición. Misma entrada ⇒ misma huella (criterio (a) de
`ACEPTACION_MOTOR2.md`).

**Huella del motor `motor2`** (`produccion.py:79-87`): sha256 de `motor/ddd_motor2/**/*.py`, de las tablas de
`DATOS_NATURALIDAD` (incluido `motor/datos/composicion/*.csv`, T-223, y la tabla maestra con `motor/ddd_core/territorio_ids.py`, T-265), de la función (`FUNCION="D8"`) y de N
(`CADENAS=10`), fijados en el código sin opción en la línea de órdenes (`produccion.py:63-64`). Va a la capa `motor2` de
`compatibility/motor.json`: un M06 de otra configuración no se reutiliza.

**Entorno**: `competir` falla cerrado sin `PYTHONHASHSEED=0` (`P30_ENTORNO_NO_REPRODUCIBLE`, sale con 6;
`produccion.py:339-340`); el flujo lo fija (`_reutilizable-generacion-territorial.yml:526`). `P30.json` guarda Python,
`PYTHONHASHSEED`, versiones de numpy, pandas, shapely, geopandas, pyogrio, pyproj, gerrychain, networkx, rustworkx,
scipy y GEOS (`produccion.py:71-72, 219-234`). La batería instala `operacion/requirements.lock` y gerrychain `--no-deps` con los
pines de `operacion/requirements-ensemble.lock` (`bateria-motor.yml:101-205`; T-181).

## 5. Candidatos de la competición

`competicion.competir` (`competicion.py:291-363`), vía `competir_publico` con las N semillas públicas:

| Orden | Candidato | Qué es |
|---|---|---|
| 0 | **canónico** | P30: el M06 del propio run (`CanonicoDelRun`); batería: M04 + M05 canónico 7.4.4 + M06 (`generadores.Canonico`) |
| 1 | **vigente** | `motor/datos/composicion/<t>.csv` sobre las filas del canónico (con piezas finas). Solo compite si es representable, tiene **exactamente** las secciones de la entrada (si no, `VIGENTE_OTRO_SECCIONADO`, 1.2.1) y es válido. Si incumple el núcleo, **vigente reparado** (D-66): `reparar` solo sabe arreglar R-NUCLEO y R-MUN-MIXTOS (con otra infracción no se repara y no compite): reparación mínima y determinista, máx. 20 pasos, sin crear infracciones nuevas, y se juzga de nuevo (`generadores.py:194-269, 329-347`). No compite con la función A |
| 2..N+1 | **ponderado** ×N (N=10, D-67) | Cadena ReCom ponderado de GerryChain (`naturalidad_competicion.cadena`, l. 300-350): 300 pasos, `epsilon = t`, árbol de expansión ponderado con recargos 0,5 (partido judicial) / 0,3 (comarca agraria) / 0,2 (área de movilidad) / 0,3 (frontera corta) (`generadores.py:356-357`), el núcleo como restricción en cada paso y `rng = semilla_i`; devuelve el mejor estado por D8. Si el vigente compite, la mitad final de las semillas parte de él y el resto del canónico (`competicion.py:329-331`) |
| último | **exacto** (1.1; solo D8, si aplica y aporta plan) | `exacto.resolver` 1.1.0, modelo 1.0.0 (OR-Tools CP-SAT 9.14.6206): modelo entero de las reglas del núcleo (asignación, suelo/techo, R-NUCLEO, contigüidad por árbol, R012 con máx. de mixtos) sobre las unidades del canónico, con los términos 3-7 de la clave D8 resueltos por etapas lexicográficas (cada óptimo se fija). Aplica con 2 ≤ K ≤ 4 o, desde T-503, con K ≥ 5 si átomos × K ≤ 2.000; además, una circunscripción y sin exenciones de suelo ni techo. Determinista: 4 hilos fijos con `interleave_search`, `random_seed=0` y tope de 60 unidades de tiempo determinista por etapa. Pista: el mejor candidato ya juzgado. Si una etapa no prueba el óptimo, aporta su mejor plan válido; si no hay ninguno, no compite. La decisión (`estado`, etapas con valor y cota) va a COMPETICION.json («exacto») y a `huella_resultado`, salvo la cota de las etapas que no cierran (no es reproducible en CP-SAT) |
| penúltimo | **exhaustivo** (si aplica) | Enumeración exacta de todos los planes válidos sobre las unidades del canónico si termina dentro de `presupuesto_nodos=200 000` (`Criterio.metodo="presupuesto"`, `modelo.py:177-178`; `exhaustivo.py:41-70`) |

Diferencia con el ReCom de producción (`motor/ddd_core/m05_gerrychain_strategy.py`, generador `GerryChain`, que solo compite
con la función A): el ponderado usa un árbol de expansión con recargos por demarcación y frontera, juzga cada paso con el
núcleo de `motor/paquetes/deslinde/src/deslinde/reglas`, trabaja con piezas finas fuera del Congreso, parte del canónico o del vigente y devuelve
el mejor estado por D8; el de producción parte del M04/M05 y optimiza con la función A. El código no cambia en 1.0.

Ganador: el primero por la clave D8 (§3) entre todos. Como el canónico (y el vigente válido) compiten, la clave del
ganador nunca es peor que la suya (aserción `competicion.py:356`). Sin ningún candidato válido, `P30_SIN_GANADOR_VALIDO`.

## 6. Criterios de aceptación

`documentacion/ARQUITECTURA/ACEPTACION_MOTOR2.md` 1.1.0 (T-194, T-212) y `motor/herramientas/bateria_motor.py`
(`criterio_aceptacion`, l. 1007-1041; `aceptacion`, l. 1044). Aceptación = todos a la vez:
- todos los territorios presentes y con ganador válido;
- **comprobación 1**: clave de elección del ganador nunca peor que la del canónico (`frente_al_canonico != "empeora"`,
  `competir.comparar`, sin huella ni orden);
- **comprobación 2**: recuento bruto de distritos fuera de tolerancia del ganador (el del contrato) nunca mayor que el del
  vigente publicado (`peor_que`, l. 759-765; T-212, T-228/T-229). Desvío máximo mayor que el del vigente = aviso, no
  bloquea. HOY (código): `SIN_VIGENTE` y `NO_EVALUABLE` constan por nombre y **no hay aceptación**; `UN_DISTRITO` vale.
  OBJETIVO (decisión, punto abierto 5): sin vigente comparable la comprobación 2 no se aplica y no bloquea;
- cadenas evaluables, sin `FALLO_GENERADOR`, y nº de candidatos = 1 + N (+1 exhaustivo) (+1 exacto) (+1 si el vigente
  compite) (T-222, T-297);
- N=10 es la definición (D-67); el N=5 de `pruebas/tests/test_motor2_aceptacion.py:37` es solo un atajo de CI, no una regla;
- huella real igual en dos ejecuciones en `congreso_soria`, `congreso_alava` y `melilla` (`HUELLA_REAL`, l. 726);
- en CI (`pruebas/tests/test_motor2_aceptacion.py`): huellas fijas (a), ganador certificado por
  `motor/herramientas/certificador_exacto` (b), `COMPETIDOR.csv` sin empeoras (c) y casos adversos rechazados (d).

## 7. Límites conocidos: qué NO garantiza Deslinde 1.0

- **No es un óptimo demostrado, salvo con el exacto.** Es el mejor de un conjunto finito de candidatos (canónico, vigente,
  10 cadenas de 300 pasos y, desde 1.1, el exacto). Si el exacto aplica y su `estado` es `OPTIMO`, el ganador es el
  óptimo D8 demostrado sobre las unidades del canónico (hasta la huella; la frontera se optimiza en mm enteros por par de
  unidades y la clave la redondea a m: diferencias de milésimas de km pueden desempatar distinto). Sin el exacto
  (K > 4, varias circunscripciones, exenciones) sigue sin serlo. Óptimo demostrado o cota con resolutor exacto es el paso 3 de la hoja de ruta (D-86); el encargo de esta tarea
  lo sitúa en Deslinde 1.1/2.0 (D-87/D-88, no registradas: Puntos abiertos).
- **El exhaustivo no es el óptimo D8**: la enumeración guarda el mejor plan por la regla de calidad A (`calidad.py`:
  duras → fuera → desvío → ECM → huella; `exhaustivo.py:55-56`), no por D8; ese plan compite después con la clave D8.
  Medido en la batería r3 (`archivo/docs/ESTUDIOS/T196_BATERIA_D8/datos/`, run 42886114842): 11 territorios con exhaustivo; en
  los 11 gana el canónico y el plan exhaustivo es el mismo que el canónico (misma `huella_plan` en `CANDIDATOS.csv`).
  En 8 hay un solo distrito (Congreso: Ávila, Ceuta, Melilla, Palencia, Segovia, Soria, Teruel y Zamora) y en
  Álava (Congreso) hay 1 solo plan válido (`T136_CERTIFICADOR_EXACTO.md:62`): ahí elegir por A o por D8 da lo mismo.
  En Ceuta y Melilla (autonómicas, K=25) los datos versionados no dicen cuántos planes válidos hay (el recuento está en
  `COMPETICION.json`, artefacto no versionado): no se puede afirmar ni descartar que D8 eligiera otro.
- **La tolerancia no es regla** (D-44): un mapa válido puede tener distritos fuera de tolerancia; Deslinde solo los
  minimiza en la elección.
- **Óptimo local respecto a la atomicidad del contrato**: no parte municipios que el contrato declara atómicos ni
  unidades M04 en el Congreso o con `connected_internal_units` (T-211 (a)/(b): parte de la mejora del laboratorio no es
  alcanzable).
- **Naturalidad aproximada**: partidos judiciales y comarcas agrarias por el municipio de la unidad; la frontera es la
  `shared_border_m` del M03 (0 si falta; desde M02 7.4.0 siempre viene en las aristas geométricas, no en las pasarelas).
- **Reproducibilidad bit a bit** solo con las mismas entradas, `PYTHONHASHSEED=0` y el mismo entorno; con el motor real
  no corre en CI (`ACEPTACION_MOTOR2.md`, «Límite conocido»).
- Con la función A el vigente no compite (`produccion.generadores_por_defecto`, l. 236-243).
- El criterio (e) «mismo mapa con id viejo y nuevo» (D-60) está en `skip` hasta el corte.

## 8. Paquete independiente (T-257, D-88)

Desde T-257 el núcleo de Deslinde es el paquete Python `deslinde` 1.0.0 en `motor/paquetes/deslinde/` (pyproject propio,
`requirements-deslinde.lock`, `MAPAS.json`; privado, D-94: la licencia la fija #744). Es la **fuente única**: `ddd_motor2.<módulo>` de
los módulos movidos es el mismo objeto que `deslinde.<módulo>` (`motor/ddd_motor2/__init__.py`, `MOVIDOS`).

| Antes (`motor/ddd_motor2/`) | Ahora (`motor/paquetes/deslinde/src/deslinde/`) |
|---|---|
| `reglas/*`, `adaptadores`, `calidad`, `exhaustivo`, `excepcion_d66`, `competicion`, `naturalidad_clave`, `informe` | mismos nombres |
| `semilla` (fórmula) | `semilla` (+ `territorio`: resolutor del código oficial) |
| `naturalidad_competicion.cadena`, `arbol_ponderado`, `huella_plan` | `ponderado` |
| `generadores.piezas_finas`, `reparar`, `Ponderado`, lógica de `Vigente`; `produccion.CanonicoDelRun` | `candidatos` |
| `motor/ddd_core/population_cap_exemptions.py` (leído) | `exenciones` (copia literal vigilada por test) |
| — | `tablas`, `contrato`, `api`, `__main__` |

Siguen en `motor/ddd_motor2/`: lo que depende del repo — `produccion` (P30 de la 00), `vigente` (mapa del visor),
`generadores` (Canonico/GerryChain de la batería y el Vigente del visor como subclase), `competir`, `competidor`, el
laboratorio y los informes de naturalidad, y los registros del repo: `semilla.py` (resolutor con la tabla maestra,
`ddd_core.territorio_ids`) y `tablas_repo.py` (las tres tablas de naturalidad versionadas).

**Sin el repo.** El código oficial lo da quien llama (`territorio="NAC22"`) o un resolutor registrado; la semilla y su
fórmula no cambian, pero sin tabla maestra `huella_resultado` no lleva su sha256 (los candidatos y el ganador son los
mismos). Las tablas de naturalidad las aporta quien llama (`deslinde.tablas.desde_ficheros`) y `DESLINDE.json` registra
la ruta y el sha256 de cada una; el paquete no trae datos de terceros. El vigente es opcional (D-84). El contrato debe
venir materializado. `PYTHONHASHSEED=0` es obligatorio **y efectivo**: con `python -I` o `-E` la variable se ignora y
las cadenas cambian (T-257 lo vio en nac26); la CLI sale con 6.

**Equivalencia (T-257).** Batería real con 10 cadenas y D8, `main` b5bd69e frente a la rama: nac22, nac26, aut17 y
nac35 (contrato 2025 con la exención de techo 35-G01 del de 2026) dan la misma `huella_resultado` (ganador, semillas,
planes y sha256 de las composiciones de todos los candidatos). El paquete aislado (sin `ddd_core` ni `ddd_motor2`
cargados) da en nac26 los mismos 12 candidatos. En CI: `pruebas/tests/test_t257_paquete_deslinde.py` y `HUELLAS_FIJAS` de
`pruebas/tests/test_motor2_aceptacion.py`.

**Mapas (D-88, D-94).** `motor/paquetes/deslinde/MAPAS.json` lista los mapas regenerados con Deslinde 1.0.0 (composición
y GeoJSON con sha256, `huella_resultado`, semilla pública); vacío hasta que se regeneren. Zenodo publica solo los mapas (D-94);
sus metadatos de depósito van en T-276.

## Puntos abiertos

Decisiones del Planificador (vía Coordinador, 11-11) sobre lo que esta definición encontró. En cada punto, HOY = lo que
hace el código en `ee8e776`; OBJETIVO = la decisión, todavía no implementada.

1. **D-87 a D-89.** HOY: no están en `documentacion/PLAN.md` ni en ningún fichero de `main` (la última es D-86). OBJETIVO: D-87 a
   D-89 (en el plan 1.0.43), pendientes de registro; aquí no se cita su texto. Las menciones a «Deslinde 1.1/2.0» de §7
   dependen de ellas.
2. **Territorio en la semilla.** CERRADO en la definición 1.0.1 (T-265, D-90): el código oficial de la tabla maestra
   vía resolutor (§4). Cambió todas las semillas y huellas una sola vez; la salida desde esa fusión es la referencia.
3. **N.** HOY: `produccion.py:64` y `competir.py` usan 10; `pruebas/tests/test_motor2_aceptacion.py:37` usa 5 y
   `competir_publico` tiene 5 por defecto (`competicion.py:367`). OBJETIVO: la definición es N=10 (D-67); el 5 es solo
   un atajo de CI.
4. **Un único vigente.** HOY: el candidato vigente de la competición lee `motor/datos/composicion/<t>.csv`
   (`generadores.py:279, 286`); la comprobación 2 lee `composicion_publicada`: `motor/datos/composicion/runs/<t>_<run>.csv`
   del `canonical_m06` del visor si existe y, si no, el mismo `<t>.csv` (`bateria_motor.py:473-476`). Pueden diferir.
   OBJETIVO: un solo vigente, el mapa publicado en el visor (registro de publicaciones, `runs/<t>_<run>.csv`), también
   en la competición: tarea T-258 (convergencia).
5. **Sin vigente comparable** (otro seccionado, p. ej. las 52 del Congreso con el par 2025/2025, D-65/D-80). HOY:
   `competir.py` 1.2.0 dice que no bloquea, pero `bateria_motor.criterio_aceptacion` (l. 1018, 1041) y
   `ACEPTACION_MOTOR2.md` (c2) dejan el territorio sin aceptación. OBJETIVO: «fuera de tolerancia nunca peor que el
   vigente» no se aplica; se registra «sin vigente comparable», la aceptación queda en «clave nunca peor que el
   canónico» y la batería deja de bloquear en ese caso (T-224, sube de prioridad).
6. **Excepción de D-66** (motivo, máximo 2). HOY: solo `max_mixed_districts_per_split_municipality` por contrato
   (todos los contratos versionados declaran 1); no hay campo de excepción con motivo ni tope de 2. OBJETIVO: ese campo,
   tarea T-259.
7. **Canónico de referencia.** HOY: la batería usa M05 canónico 7.4.4 con semilla fija (`generadores.Canonico`); el P30
   usa el M06 del run (`CanonicoDelRun`). OBJETIVO: el canónico de referencia es el del run de producción (P30); la
   batería se alinea (T-258).
8. **«10 cadenas ReCom» (D-84).** HOY: 10 cadenas ReCom ponderado de GerryChain (`generadores.Ponderado`), no el ReCom de
   producción (§5). OBJETIVO: la definición dice exactamente eso; el código no cambia.

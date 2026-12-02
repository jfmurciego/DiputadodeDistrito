# T-667 · Inventario de parches del motor (D-265)

Fecha: 2026-12-02. Base: `origin/main` c06fb482. Solo documentación; no cambia código, umbrales ni contratos.

Encargo (D-265): convertir los parches en mejoras de Deslinde. En paralelo, T-666 construye la formación global exacta
(CP-SAT: reparto de municipios divididos + agrupación de vecinos, con suelo, techo, K, contigüidad y atomicidad, sin
relajaciones, y certificado de infactibilidad).

Clases:
- **a**: la absorbe la formación global. Se retira cuando T-666 resuelva ese territorio con las reglas nominales; si
  da certificado de infactibilidad, pasa a regla declarada (b) con el certificado en lugar del texto actual.
- **b**: regla real (legal, geográfica o de diseño general aprobada) que se queda, declarada.
- **c**: sobra (duplicado, incoherencia o canal de relajación) y se retira.

Abreviaturas de ruta: `POL` = `configuracion/politica_generacion_territorial_2025.yaml`;
`ISL` = `configuracion/particiones_insulares_2025.json`; `T/x` = `territorios/x/config/`.
Los nombres de municipio salen de `datos/distritos/municipios_ine_2025.csv` o del propio contrato; no de memoria.

## 1. Umbrales por territorio (política)

| id | qué hace | territorio | evidencia | decisión | clase | motivo | riesgo de retirarlo |
|---|---|---|---|---|---|---|---|
| P01 | Atomicidad municipal 1,25 (general 1,75) | Andalucía (aut01) | POL:41 | Propietario 29-10, opción B (run 40891753503) | a | Se bajó para que la reparación pudiera partir municipios medianos; la formación global decide qué se parte | Volver a 1,75 sin certificado puede reabrir la infactibilidad. Cambiar la atomicidad requiere decisión del propietario |
| P02 | Atomicidad 1,25 | Cataluña (aut09) | POL:99 | Propietario 29-10, opción B (run 40891810589) | a | Igual que P01 | Igual que P01 |
| P03 | Atomicidad 1,25 | País Vasco (aut16) | POL:124 | Propietario 29-10, opción B (run 40891768209) | a | Igual que P01 | Igual que P01 |
| P04 | Atomicidad 1,5 | Comunidad Valenciana (aut10) | POL:109 | #336, 29-10 (Torrevieja/Pilar de la Horadada) | a | Igual que P01 | Igual que P01 |
| P05 | Suelo y tolerancia 0,50 | Melilla (aut19) | POL:136; POL:11 | Propietario 28-10 | a | Que haga falta bajar de 0,80 sí es estructural (44 secciones indivisibles para K=25; la 6.ª mayor es el 72,8 % del objetivo). Pero el valor 0,50 salió de una heurística: «con 0,70 la M04 no encuentra partición conexa» (POL:11). El certificado de T-666 debe fijar el suelo mínimo necesario, y entonces pasa a b | Sin rebaja no hay partición: lo que se retira es el valor, no la rebaja |
| P06 | Techo 1,16 (Congreso 1,15) | Cádiz (nac11 y gemelo congreso350_cadiz) | POL:287, POL:1062 | Propietario 01-11 (run 41327505480) | a | Distrito de dos municipios enteros a 1,159, resultado de la búsqueda local; otra agrupación puede caber | Si es estructural, Cádiz vuelve a bloquearse: hace falta certificado antes |
| P07 | Techo 1,28 | Baleares (nac07) | POL:857 | Propietario 02-11 (run 41444676996; se pasa por 391 hab.) | a | Exceso de búsqueda en Mallorca, no geográfico | Igual que P06 |
| P08 | Techo provincial 1,40 | Las Palmas (nac35) | POL:872 | Propietario 31-10 (anterior a D-83) | c | Se subió por Lanzarote y La Graciosa (1,38); desde D-83 ese distrito tiene su propia exención de techo (P20), así que 1,40 solo relaja al resto de la provincia | Gran Canaria y Fuerteventura vuelven a 1,15: comprobar con T-666 antes de retirarlo |
| P09 | Reparto fijo de distritos por isla (`component_districts`) | Baleares, Las Palmas (nac07, nac35) | POL:844, POL:868 | Propietario 31-10 | b | Decisión de representación del propietario (cuántos distritos tiene cada isla), no un remedio de búsqueda. Queda declarada salvo que T-666 demuestre que el reparto de la política (Hamilton con mínimo factible, POL:1812) es factible y el propietario lo prefiera | Puede cambiar cuántos distritos recibe cada isla |
| P52 | Reglas generales: Congreso 0,85/1,15/atomicidad 1,15; autonómicas 0,80/1,75/1,75 | todos | POL:23-33; reglas del Congreso en cada `population_limits` | D-19, piloto Huesca 31-10 | b | Diseño general aprobado, no es un parche | — |

## 2. Islas y componentes físicas

| id | qué hace | territorio | evidencia | decisión | clase | motivo | riesgo de retirarlo |
|---|---|---|---|---|---|---|---|
| P10 | Aristas marítimas `maritime_group` (Ibiza–Formentera; Lanzarote–La Graciosa; La Gomera–La Palma–El Hierro) | nac07, nac35, nac38 | ISL:417, ISL:557, ISL:660 | Propietario 31-10 (opción B) | b | Insularidad: agrupar islas es una regla geográfica. **Incoherencia:** POL:1816 dice «nunca se crea una arista marítima». Hay que declararlo como excepción del Congreso | Sin ellas, islas de menos de un distrito quedan sueltas |
| P11 | Regla de componente pequeño: una isla bajo el suelo recibe 1 distrito exento | archipiélagos | POL:1815-1816; `herramientas/materializar_contrato_generacion.py:839` | Política 1.4.0 | b | Geográfica (insularidad) | — |
| P12 | Exención de suelo: Menorca | aut04 07-C02 | POL:60; `T/aut04/aut04_2025.yaml:218` | #313, 28-10 | b | Aritmética: Mahón y Ciudadela indivisibles; quedan 37.330 hab. para un mínimo de 49.218 | — |
| P13 | Exención de suelo: Ibiza | aut04 07-C04 | POL:64; `T/aut04/aut04_2025.yaml:231` | Propietario 29-10, opción A (run 40891796781) | a | Justificada porque la reparación no lo arregló; no hay prueba aritmética | Si es estructural, vuelve el bloqueo |
| P14 | Exención de suelo: Formentera (componente pequeño) | aut04 07-C03 | `T/aut04/aut04_2025.yaml:224` | Regla P11 | b | Aplica P11 | — |
| P15 | Exención de suelo de partición 35-C02 | aut05 | POL:82; `T/aut05/aut05_2025.yaml:235` | Propietario 29-10, opción A (run 40891782899) | a | «M05 no puede reparar» | Igual que P13 |
| P16 | Exención de suelo: Tenerife | aut05 38-C01 | POL:86; `T/aut05/aut05_2025.yaml:241` | Propietario 29-10, opción A | a | Tres distritos residuales que la reparación no arregló | Igual que P13 |
| P17 | Exenciones de componente pequeño 35-C04, 38-C02, 38-C04 | aut05 | `T/aut05/aut05_2025.yaml:247-264` | Regla P11 | b | Aplica P11 | — |
| P18 | Exención de suelo: Menorca, 1 distrito (0,82) | nac07 07-C02 | POL:846; `T/nac07/nac07_2026.yaml:231` | Propietario 31-10 | b | Isla de un distrito bajo el suelo | — |
| P19 | Exención de suelo: Ibiza y Formentera, 2 distritos (0,70) | nac07 07-G01 | POL:850; `T/nac07/nac07_2026.yaml:237` | Propietario 31-10 | b | Con 1 distrito quedaría en 1,41, por encima del techo | Depende de P07 y P09 |
| P20 | Exención de techo: Lanzarote y La Graciosa (1,424) | nac35 35-G01 | `ddd_core/population_cap_exemptions.py`; `T/nac35/nac35_2026.yaml:230` | D-83 (T-235) | b | Unidad insular atómica de K=1 | — |
| P53 | Asignación manual de una sección a una isla (`section_overrides`): la sección 3502401010 de Teguise va a La Graciosa (35-C04). Las otras 4 entradas están vacías | Canarias (aut05) | ISL:275; vacías en ISL:93, 415, 555, 658; `modulos/04_generar_semillas.py:296`; `herramientas/materializar_contrato_generacion.py:722`; `herramientas/_resolver_ejecucion_completa_core.py:338` | Inventario insular (#369, #370) | b | Geográfica: La Graciosa pertenece al municipio de Teguise y es otra isla | La Graciosa sin población |
| P54 | Ceuta y Melilla: un único distrito cada una en el Congreso (K=1) y 25 en su asamblea. Melilla lleva además P05; Ceuta, los umbrales generales | nac51, nac52, congreso350_ceuta, congreso350_melilla, aut18, aut19 | POL:802, POL:816, POL:1772, POL:1791, POL:129-136 | N06, D-19 | b | Ley electoral y tamaño de la cámara. Con K=1 el distrito es el territorio entero y no hay formación que decidir | — |
| P48 | La época histórica deriva la exención de partición (p. ej. Fuerteventura 2011) | 07, 35, 38 histórico | `herramientas/contrato_historico_epoca.py:884` | D-180 (T-400) | b | Aplica P11 | — |
| P55 | Exención del tope del 1 % de población estimada (D-126) para provincias de un diputado; hoy solo Ceuta en 2011-11 (1,69 %) | Ceuta (histórico 2011-11) | `herramientas/contrato_historico_epoca.py:96-97,528`; `configuracion/historico_epoca/exenciones_relleno_epoca.json` | D-197 (T-448), D-126 | b | Con K=1 el reparto interno de la población no cambia el mapa. Atada al sha256 del seccionado; falla cerrado | — |

## 3. Exenciones de suelo por municipio (contratos)

| id | qué hace | territorio | evidencia | decisión | clase | motivo | riesgo de retirarlo |
|---|---|---|---|---|---|---|---|
| P21 | Exentos los distritos de Alcalá de los Gazules (11001), Alcalá del Valle (11002), Algodonales (11005) y Aguadulce (41001) | Andalucía (aut01) | `T/aut01/aut01_2025.yaml:241-280` | Propietario 29-10 (run 40952332904, #343) | a | «No admite reparación» con atomicidad 1,25; sin prueba estructural | Cuatro distritos bajo el suelo si el modelo global tampoco cierra |
| P22 | Exento el distrito de Beniel (30010) | Región de Murcia (aut14) | `T/aut14/aut14_2025.yaml:214`; `ddd_core/population_floor_exemptions.py:10` | Propietario 29-10 | a | Beniel es un enclave de Murcia, que es municipio dividido: decidir a la vez el corte de Murcia y la agrupación de Beniel es justo lo que hace T-666 | Igual que P21 |
| P23 | Exento el distrito de Fuengirola (29054) | Málaga (nac29 y gemelo) | `T/nac29/nac29_2026.yaml:213`; `docs/PLAN.md:958` | D-6 (T-44) | b | Estructural según el argumento de D-6: solo linda con Mijas y Benalmádena, indivisibles; sola no llega al suelo y con cualquiera supera el techo. No hay certificado: la evidencia es la propia decisión. T-666 debe aportarlo | Málaga infactible |
| P24 | Exento el distrito de Águilas (30003) | Murcia (nac30 y gemelo) | `T/nac30/nac30_2026.yaml:213` | Propietario 02-11 (T-23) | b | Argumento aritmético de la decisión: Lorca + Águilas + Puerto Lumbreras = 152.095, por encima del techo 137.265. Sin certificado: T-666 debe aportarlo | Murcia infactible |
| P25 | Exento el distrito de Cornellà de Llobregat (08073) | Barcelona (nac08 y gemelo) | `T/nac08/nac08_2026.yaml:206` | Propietario 01-11 | a | La decisión no comprueba los vecinos; puede agruparse con un vecino divisible | Igual que P21 |
| P26 | Exento el distrito de San Fernando (11031) | Cádiz (nac11 y gemelo) | `T/nac11/nac11_2026.yaml:209` | Propietario 01-11 (T-02b) | a | Igual que P25 | Igual que P21 |
| P27 | Exento el distrito de Cangas (36008) | Pontevedra (nac36 y gemelo) | `T/nac36/nac36_2026.yaml:220` | Propietario 01-11 (T-02b) | a | Se concedió «tras la reparación más profunda sin mejora»: fallo de búsqueda | Igual que P21 |
| P28 | Exento el distrito de Mogán (35012) | Las Palmas (nac35) | `T/nac35/nac35_2026.yaml:223` | Propietario 01-11 (#384, #405) | a | Sin prueba estructural | Igual que P21 |
| P29 | Copias de P23-P27 en los gemelos `congreso350_*` (Barcelona, Cádiz, Málaga, Murcia, Pontevedra) | congreso350 | `T/congreso350_<prov>/…_2025.yaml` (validation) | Las mismas | a | Sigue a su original: se retira o se certifica a la vez | Se desalinean los gemelos |

## 4. Enlaces topológicos

| id | qué hace | territorio | evidencia | decisión | clase | motivo | riesgo de retirarlo |
|---|---|---|---|---|---|---|---|
| P30 | 42 enlaces administrativos (`administrative_bridge/enclave/exclave`, `municipal_discontinuity/exclave`, `same_municipality_exclave`) en 30 contratos | aut01, aut06-aut16, nac03-nac48… | p. ej. `T/aut01/aut01_2025.yaml:128` | Auditorías AND-02 y herencia de los contratos autonómicos (#371) | b | Geografía real: municipios con trozos separados | Grafo no conexo; la etapa previa a la formación falla |
| P31 | Enlaces `cartographic_gap`, 2 por contrato en 4 contratos (Monasterio de la Sierra–Valle de Valdelaguna, 758 m; Hacinas–Salas de los Infantes, 622 m) | Burgos (nac09 2025 y 2026, congreso350_burgos, aut07) | `T/nac09/nac09_2026.yaml:119,125`; `T/nac09/nac09_2025.yaml:112,119`; `T/congreso350_burgos/congreso350_burgos_2025.yaml:111,117`; `T/aut07/aut07_2025.yaml:151,158` | Auditoría geométrica | c | Corrige un hueco del seccionado: es un defecto de datos y debe ir en la normalización geométrica, no en el contrato | Se rompe la contigüidad si se quita antes de corregir la fuente |
| P32 | `island_administrative_bridge`: A Illa de Arousa | Pontevedra (nac36, aut12) | `T/nac36/nac36_2026.yaml:112`; `T/aut12/aut12_2025.yaml:107` | Auditoría | b | Isla que es municipio propio | Isla suelta |

## 5. Heurísticas y reintentos del motor (fases 4 y 5)

| id | qué hace | territorio | evidencia | decisión | clase | motivo | riesgo de retirarlo |
|---|---|---|---|---|---|---|---|
| P33 | Alivio de residuos: cede secciones de la parte sobrante de un municipio dividido a sus núcleos | genérico (origen: Murcia, Alcantarilla y Beniel) | `ddd_core/m04_overcap_residual_relief.py:39`; `ddd_core/m04_seed_engine.py:513` | T-22 | a | Corrige un tamaño mal fijado en la formación por etapas | Mientras no exista T-666, Murcia vuelve a superar el techo |
| P34 | Alivio en dos saltos | genérico (origen: Málaga, Benalmádena y Torremolinos) | `ddd_core/m04_overcap_residual_relief.py:18` | T-44 | a | Igual que P33 | Igual que P33, en Málaga |
| P35 | Reintento con un núcleo cerrado más si residuo + enclaves superan el techo | genérico (origen: Elche + Santa Pola) | `ddd_core/m04_seed_engine.py:16,574-595` | T-44, D-4 | a | Igual que P33 | Igual que P33, en Alicante |
| P36 | Unidad flexible `:F`: bloque de secciones fronterizas cedible | genérico (origen: Álava, Vitoria) | `modulos/04_generar_semillas.py:15,127` | T-02 | a | Sirve para que la fase 5 pueda partir lo que la fase 4 fijó | Álava aborta |
| P37 | Reparación de núcleos cerrados y cadena de reintentos (secuencial → equilibrado → crecimiento conexo → residuo primero) | genérico | `ddd_core/m04_closed_target_cores.py`; `ddd_core/m04_seed_engine_v7410.py:17-19` | 7.4.15-7.4.17 | a | Búsqueda en etapas que el modelo exacto sustituye | Particiones que hoy salen dejarían de salir sin T-666 |
| P38 | Se acepta un movimiento que reduce la violación de un distrito ya fuera de límites | genérico (origen: congreso350_madrid) | `ddd_core/m05_opt_engine_v741.py:22,98` | T-115 | a | Ajuste de búsqueda local | Madrid sin reparar |
| P39 | Disciplina municipal impuesta movimiento a movimiento en voraz y recocido | genérico (origen: Ávila) | `ddd_core/m05_opt_engine_v741.py:28`; `ddd_core/m05_private_annealing.py` 1.1.0 | T-107 | a | La regla (máx. 1 mixto) es b; el parche es que la búsqueda no la respetaba | Se reabren los mixtos |
| P40 | Reparación de población activada por contrato en 19 territorios (`private_annealing` en 10; profundidad 4 o 6, 500.000 candidatos, 300 s) | aut01, 04, 05, 07, 09, 10, 12-17; nac03, 07, 08, 11, 28, 29, 36 | `modulos/05_optimizar_distritos.py:255`; p. ej. `T/nac29/nac29_2026.yaml:139` | Varias (T-02b…) | a | Reintentos por territorio; `.claude/rules/contratos.md` ya constata que no mejora lo estructural | Sin T-666, estos territorios vuelven a fallar |
| P41 | Anclas de municipios exentos (`floor_exempt_anchor`) y detección por campo de municipio | genérico (origen: Cádiz) | `modulos/05_optimizar_distritos.py:24,284,295` | T-15, T-24 | a | Remedio para que una exención no se desplace de distrito | Exenciones mal aplicadas |
| P56 | Suelo por distrito (`district_floor_overrides`): suelo 0 en los distritos exentos, indexado por número de distrito, durante la reparación | genérico | `modulos/05_optimizar_distritos.py:311,331-353,382,410`; `ddd_core/m05_population_repair.py:882-892` | #343, T-15 | a | Traduce las exenciones a suelos por número de distrito, que es de donde salió el fallo que arregló T-15. El modelo global declara el suelo de cada distrito directamente | Exenciones mal aplicadas en la reparación |
| P57 | Unidades internas por territorio (`partitioning`: atomicidad 1,5 y troceo 0,5 en Asturias; 1,1 y 0,2 en Extremadura, que además lleva `internal_partition_chunk_ratio` 0,2) | Asturias (aut03), Extremadura (aut11) | `T/aut03/aut03_2025.yaml:78-89`; `T/aut11/aut11_2025.yaml:75,89-101`; lo lee `ddd_core/m05_gerrychain_strategy.py:241` | Contratos de origen | a | Parámetros de troceo por territorio que la formación global decide | Cambia la preparación de esos dos territorios |
| P42 | El resolutor exacto de Deslinde no se aplica con exenciones, con varias circunscripciones ni con K grande | genérico | `paquetes/deslinde/src/deslinde/exacto.py:60-80` | T-297, T-502 | a | T-666 debe cubrir esos casos | — |

## 6. Deslinde: criterios, copias y canales de relajación

| id | qué hace | territorio | evidencia | decisión | clase | motivo | riesgo de retirarlo |
|---|---|---|---|---|---|---|---|
| P43 | Canal de excepción D-66: hasta 2 municipios con 2 mixtos (esquema; el núcleo no lo aplica, T-269 pendiente) | genérico | `paquetes/deslinde/src/deslinde/excepcion_d66.py:15-33`; `docs/PLAN.md:103,205` | D-66, T-259 | c | Es una relajación (D-265 la prohíbe) y nunca se ha usado; el certificado de T-666 cubre su caso | Si aparece un territorio infactible con 1 mixto, no hay vía declarada: lo decide el propietario con el certificado |
| P44 | Copia de la exención de techo dentro de Deslinde | genérico | `paquetes/deslinde/src/deslinde/exenciones.py:10-13` | T-257 | c | Duplicado de `ddd_core/population_cap_exemptions.py`, vigilado por un test; debe haber una sola fuente | Bajo; mover la regla invalida la huella de la fase 5 |
| P45 | Opciones de criterio y perfil de compatibilidad (tolerancia métrica o dura; mixtos «contrato» o «1 fijo»; provincia por defecto; exención de partición «todas/alguna/primera»; municipio tomado de CUSEC[:5]) | genérico | `paquetes/deslinde/src/deslinde/reglas/modelo.py:158-196`; `adaptadores.py:229-250` | D-44 | c | Cada opción es una variante de regla; con D-265 debe quedar una sola regla declarada | Se pierde la comparación con lo ya publicado (validador 1.3.5) |
| P46 | El validador exime por la **primera** partición y Deslinde exige **todas** | genérico | `herramientas/validar_ejecucion.py:68-70` (`parts[0] in exempt_parts`); `modelo.py:165` | — | c | Incoherencia: dos reglas para lo mismo | Pueden cambiar veredictos de mapas publicados |
| P58 | Reglas de número mínimo y máximo de distritos por municipio (`municipality_min/max_districts_rule`), solo en Aragón | Aragón (aut02) | `T/aut02/aut02_2025.yaml:208-209` | — | c | Ningún código de `ddd_core`, `modulos` ni `herramientas` las lee: es configuración muerta | Ninguno en el motor. Cambia la huella del contrato y los fixtures de los tests. Si se quieren, como regla general |
| P59 | `require_closed_core_province_residual_feasibility`, solo en tres territorios | Castilla y León, Galicia, La Rioja (aut07, aut12, aut17) | `T/aut07/aut07_2025.yaml:88` (también en aut12 y aut17) | — | c | Ningún código la lee: configuración muerta | Ninguno en el motor. Cambia la huella de los contratos y los fixtures de los tests |
| P60 | Recargo por comarca 0,3 en el ensemble de Aragón (Galicia 0,0; el resto sin clave) | Aragón (aut02) | `T/aut02/aut02_2025.yaml:140`; lo leen `ddd_core/m05_gerrychain_strategy.py:307`, `ddd_core/m05_gerrychain_engine.py:687-721` y `herramientas/barrer_comarca_surcharge_aragon.py` | — | c | No es configuración muerta: es una preferencia blanda activa en un solo territorio, sin decisión registrada. O pasa a criterio general de comunidades de interés o se retira | Cambian los mapas candidatos de Aragón |

## 7. Infraestructura que declara reglas (se queda)

| id | qué hace | territorio | evidencia | decisión | clase | motivo | riesgo de retirarlo |
|---|---|---|---|---|---|---|---|
| P47 | Exenciones gobernadas: toda exención trae fecha, `decided_by=propietario`, motivo y evidencia, o la CI falla; el reparto de componentes debe coincidir con la auditoría | genérico | `herramientas/comprobar_exenciones_gobernadas.py:9-84`; `herramientas/_resolver_ejecucion_completa_core.py:372` | #343, D-83 | b | Es el canal de declaración. Debería exigir además el certificado de T-666 | — |
| P49 | Módulos comunes de exención de suelo y techo | genérico | `ddd_core/population_floor_exemptions.py`; `ddd_core/population_cap_exemptions.py` | #343, D-83 | b | Mecanismo de las exenciones b | — |
| P50 | K por norma: tamaño de cada cámara autonómica (Ceuta y Melilla 25); Congreso 350 con los escaños del BOE-A-2023-18907 (Ceuta y Melilla 1) | aut18, aut19, congreso350_* | POL:130-136 y bloques `congreso350_*` (sha256 c7a636f2…) | D-19 | b | Ley electoral | — |
| P51 | K del Congreso con la fórmula N06 (P+60.000)/120.000 y la población 65034 | nac01-nac52 | POL (`k_source: formula`); `.claude/rules/contratos.md` | N06, opción A | b | Diseño aprobado | — |

(Los ids no siguen el orden de las secciones; la numeración es estable para citarla. P53-P60 se añadieron en la revisión del Coordinador; P05 pasa de b a a y P09 de a a b.)

## Resumen para el propietario

- **60 entradas: 29 de clase a, 22 de clase b y 9 de clase c.**
- **Clase a (29): las sustituye la formación global.** Son de tres tipos:
  - Las heurísticas y reintentos del motor: alivio de residuos de Murcia y Málaga, núcleo extra de Elche, unidad
    flexible de Álava, reintentos y reparación por territorio, suelos por número de distrito, troceo propio de
    Asturias y Extremadura.
  - Los ajustes de umbral o las exenciones concedidas porque la búsqueda no encontró solución, no porque se probara
    que no la hay: atomicidad 1,25 y 1,5 en cuatro comunidades, techos de Cádiz (1,16) y Baleares (1,28), Ibiza y
    Tenerife autonómicas, Cornellà, San Fernando, Cangas, Mogán, Beniel y cuatro municipios de Andalucía.
  - El valor 0,50 del suelo de Melilla: hace falta bajar el suelo, pero cuánto lo debe fijar el certificado, no la
    heurística que lo eligió.

  Con T-666 cada uno se resuelve igual: si el modelo exacto encuentra mapa con las reglas normales, se retira; si
  no, deja un certificado y pasa a regla declarada.
- **Clase b (22): se quedan.** Son reglas reales:
  - Insularidad: Menorca, Formentera, islas pequeñas de Canarias, Lanzarote con La Graciosa (D-83), agrupaciones
    de islas, la sección de Teguise que pertenece a La Graciosa, y el número de distritos de cada isla (decisión de
    representación).
  - Ceuta y Melilla como un único distrito en el Congreso; la exención histórica de Ceuta (D-197).
  - Enlaces de municipios con trozos separados, y K por ley o por la fórmula aprobada.
  - Fuengirola (D-6) y Águilas: se justifican con un argumento de la propia decisión, no con un certificado.
    T-666 debe confirmarlos.
- **Clase c (9): sobran.**
  - El techo 1,40 de Las Palmas: con D-83 ya no hace falta.
  - El canal de excepción D-66: es una relajación que nunca se ha usado.
  - La copia duplicada de la exención en Deslinde.
  - Las opciones de criterio alternativas.
  - La incoherencia «primera partición / todas» entre el validador y Deslinde.
  - Los dos huecos cartográficos de Burgos, repetidos en cuatro contratos: deben arreglarse en la geometría y no en
    el contrato.
  - Dos claves de contrato que ningún código lee (Aragón; Castilla y León, Galicia y La Rioja): quitarlas no cambia
    los mapas.
  - Aparte, el recargo por comarca solo en Aragón: el motor sí lo usa. Quitarlo cambia los mapas candidatos de
    Aragón; es una preferencia de un solo territorio que hay que generalizar o retirar.

**Qué conviene decidir primero:**
1. **Las Palmas, techo 1,40 (P08):** retirarlo es barato y comprobable en cuanto T-666 resuelva Las Palmas.
2. **Canal D-66 y opciones de criterio (P43, P45, P46):** «sin relajaciones» obliga a elegir una sola regla. Lo
   recomendable: mixtos = 1, exención por todas las particiones y retirar el canal de excepción.
3. **Aristas marítimas (P10):** la política dice que nunca se crean, pero el Congreso las usa en tres provincias.
   Hay que declararlas como regla insular del Congreso o quitarlas.
4. **Configuración muerta (P58, P59):** se retira sin efecto en los mapas (solo cambia la huella del contrato y los fixtures).
5. **Orden para las de clase a cuando exista T-666:** primero las que cambian umbrales (P01-P07), porque afectan a
   territorios enteros; después las exenciones municipales.

Objeción (D-216): retirar cualquier a o c cambia contratos o política, invalida checkpoints y huellas, y obliga a
regenerar desde la fuente; ninguna se retira sin la frase del propietario.

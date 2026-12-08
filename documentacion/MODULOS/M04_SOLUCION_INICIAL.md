# M04 — Generar solución inicial

> **Deslinde 1.0 (T-234, D-82/D-84).** M04 sigue ejecutándose igual: su solución, optimizada por M05, es el candidato «canónico» de la competición de Deslinde 1.0 (`motor2` en el código) y su M04 da la referencia de núcleos cerrados. La ruta autónoma M04 + M05 sin competición (`motor=m05`) está retirada; el código no se mueve ni se renombra (huellas y tests R015/R016).

## Propósito
M04 produce exactamente K=67 distritos iniciales contiguos y territorialmente válidos. No es solo un semillado numérico: debe respetar desde el origen las fronteras provinciales y la disciplina municipal.

## Principio territorial R012
M04 trabaja por provincia. La cardinalidad 67 se reparte mediante Hamilton sobre población: Huesca 11, Teruel 7 y Zaragoza 49. Ningún distrito puede cruzar provincia.

Antes de ensamblar distritos, M04 debe tratar los municipios como unidades territoriales atómicas siempre que su población quepa en un distrito. Un municipio pequeño o medio no puede repartirse arbitrariamente entre varios distritos.

Los municipios cuya población exige varios distritos se dividen internamente en unidades urbanas conectadas. Se forman primero distritos exclusivamente municipales; solo la unidad residual final puede completarse con municipios menores adyacentes de la misma provincia. Como máximo un distrito que contenga partes de un municipio dividido puede ser mixto.

## Por qué existe separado de M05
Inicialización y optimización son problemas distintos. M05 no debe gastar iteraciones reparando violaciones estructurales creadas por M04. M04 debe entregar una solución ya compatible con provincia, contigüidad y disciplina municipal; M05 mejora población y calidad territorial dentro de ese espacio válido.

## Entradas
Grafo M03, geometría M01, población, provincia, municipio, K, método de apportionment y semilla.

## Productos
`aragon_2025_m04_semillas.geojson.zip`: las 1.463 secciones con `district_id` inicial. `M04/asignacion_inicial.csv`: tabla completa sección→distrito con CUSEC, municipio, provincia y población. `aragon_2025_m04_informe.json`: target, cardinalidad total y provincial, municipios divididos, distritos mixtos, mínimo/máximo poblacional y controles de asignación.

## Validaciones duras
- exactamente 67 distritos;
- 11 Huesca, 7 Teruel, 49 Zaragoza;
- cero distritos interprovinciales;
- contigüidad;
- cero secciones sin asignar;
- municipio que cabe en un distrito: máximo un distrito;
- municipio dividido: máximo `ceil(P/target)` distritos y como máximo un distrito mixto;
- determinismo con iguales datos y semilla.

## Interpretación
Una desviación poblacional inicial puede ser reparada por M05. Una violación provincial o una fragmentación municipal indebida no es reparable aceptablemente a posteriori: M04 debe impedir que nazca.

## Unidad flexible del residual (entrada 7.6.0)
Cuando un distrito es solo el residual monolítico de un municipio dividido (`<municipio>:R`) y los demás distritos abiertos de la provincia quedan bajo el suelo, M04 expone una unidad flexible `:F` en la frontera del residual para que M05 pueda moverla. La unidad no cambia la asignación de M04.

Desde 7.6.0, si ninguna sección fronteriza individual cubre el déficit, la unidad `:F` puede ser un bloque conexo de secciones del residual, adyacente al receptor, que cubra el déficit sin desconectar al donante, sin superar el slack del donante ni el techo del receptor y sin usar secciones de puentes topológicos. Si basta una sección, el resultado es idéntico a 7.5.9. Caso que lo motivó: Congreso Álava (residual de Vitoria, 01059:R, déficit de 14.402 habitantes).

## Alivio de residuos sobre el techo (entrada 7.6.6)
M05 mueve unidades enteras (`ddd_unit_id`) y no puede redibujar las piezas internas de un municipio dividido. Desde 7.6.6, antes del postproceso, M04 repara los distritos sobre el techo con tres movimientos, siempre dentro del mismo municipio dividido y sin tocar puentes ni pasarelas protegidas: (1) cede secciones fronterizas del residual `:R` a núcleos `:U` con margen hasta `target+tol`; (2) si el distrito no tiene residual que ceder, traslada un municipio completo al distrito del residual vecino de otro municipio dividido (su único distrito mixto) y aplica (1) sobre ese distrito, deshaciendo el traslado si no queda bajo el techo; (3) si los núcleos vecinos del residual están llenos, pasa una sección a otro núcleo del mismo municipio que siga dentro de la tolerancia. Se exige conexidad del residual, de los núcleos y de los distritos de origen y destino, y que el residual conserve una pasarela fuera del municipio. Casos que lo motivaron (T-22): Murcia (Alcantarilla y Beniel, enclaves de Murcia, empujaban el residual a 171.010) y Madrid (Pozuelo + Boadilla + Villaviciosa = 181.853; Pozuelo pasa al residual de Madrid).

## Núcleo adicional por enclaves dependientes (entrada 7.6.7)
El número de piezas de un municipio dividido se decidía solo con su población. Si un municipio vecino solo linda con él (enclave dependiente), irá forzosamente con su residual; cuando residual + enclaves supera el techo, M05 no puede repararlo. Desde 7.6.7, fuera de `closed_target_cores_plus_open_residual`, M04 reintenta la partición con un núcleo cerrado más (secuencial, equilibrada y por crecimiento) y la acepta solo si residual + enclaves cabe bajo el techo; si no, conserva la partición original. Caso que lo motivó (T-44): Elche (238.285) + Santa Pola (37.839), que solo linda con Elche; con dos piezas el residual quedaba en 144.394.
En 7.6.7 el alivio de residuos (módulo 1.1.0) admite además una cadena de dos saltos: si ningún municipio del distrito sobre el techo linda con un residual, pasa uno a un distrito vecino sin residual y desde allí traslada otro al residual, que cede el exceso a sus núcleos. Caso (T-44, Málaga con Fuengirola exenta de suelo): Benalmádena pasa con Alhaurín de la Torre y Torremolinos al residual de Málaga.

## Exención de techo de una partición atómica (entrada 7.6.8)
El preflight de población usa el techo efectivo de cada partición con `motor/ddd_core/population_cap_exemptions.py`, la misma regla que M05, M06, el validador y motor2. Solo una partición de `validation.population_cap_exempt_partitions` con K=1 y decisión del propietario queda sin techo: su distrito es la partición entera. Sin la clave nada cambia (composiciones idénticas bit a bit en Huesca, La Rioja, Congreso La Rioja, Santa Cruz de Tenerife y Las Palmas 2025). Caso (T-235, D-83): Lanzarote y La Graciosa (35-G01) con el padrón 2025, 166.878 hab. = 1,424 de la media frente al techo 1,40.

## Formación global de Deslinde 1.4 (entrada 7.7.0, T-666)
Si la formación por etapas se para, o su salida no cumple el núcleo de reglas de Deslinde y la optimización canónica
(sondeada sobre una copia temporal) tampoco la repara, entra la formación global exacta de Deslinde 1.4
(`motor/paquetes/deslinde/src/deslinde/formacion.py`, adaptador `motor/ddd_core/m04_formacion_global.py`). Decide a la vez cuántos
distritos propios tiene cada municipio partido, su único trozo mixto y la agrupación de los municipios enteros, con
las reglas de hoy (K y cuota, suelo y techo, exenciones declaradas, atomicidad, disciplina municipal, contigüidad).
Escribe el mismo formato (`U<i>` cerrados, `R` mixto, `M` enteros) o para con `FORMACION_GLOBAL_CERTIFICADO` y un
certificado de infactibilidad (`*_m04_certificado_infactibilidad.json`). Agotar el presupuesto
(`FORMACION_GLOBAL_SIN_SOLUCION`) no es un certificado. Lo que hoy pasa no cambia: la formación global no se ejecuta.

## Entradas con código (entrada 7.8.0, Deslinde 1.5, T-666b)
Antes de cualquier formación, M04 valida la geometría M01 y el grafo M03 (con los enlaces declarados) con
`motor/paquetes/deslinde/src/deslinde/entradas.py`. Cada defecto para con su código, nunca se rellena:
`ENTRADA_POBLACION_FALTA` (sección sin nodo o nodo sin población entera ≥ 0), `ENTRADA_SIN_GEOMETRIA` (nodo sin
sección o geometría nula o vacía) y `ENTRADA_MUNICIPIO_NO_CONEXO` (un municipio en varios trozos que ningún enlace
declarado une). Las provincias que hoy pasan no tienen ningún defecto: su salida no cambia.

## Islas en la formación global (Deslinde 1.6, adaptador 1.2.0, T-666b)
La formación global admite las exenciones por partición (suelo: todos los distritos de la partición; techo: solo con
un distrito, D-83). Una partición de un distrito es la partición entera, o un certificado aritmético de su clase. El
informe lleva `componentes` (`motor/paquetes/deslinde/src/deslinde/componentes.py`): componentes físicos (grafo con los enlaces
declarados), reparto exacto de K entre ellos (menor desviación máxima; Hamilton como desempate) frente al declarado, y
los certificados de clase: «isla menor que un distrito», «isla entre suelo y techo» (peldaño ①: n distritos exentos de
suelo) e «isla indivisible mayor que el techo» (peldaño ②: un distrito exento de techo, solo si ① no la puede partir),
en el orden de D-268: el primero que resuelve. El reparto declarado se respeta; el informe dice si coincide.

## Escalera D-268 y modelo 2.0 (Deslinde 1.7, adaptador 1.3.0, T-666b)
Cuando la formación global da un certificado, sube la escalera D-268. Un peldaño solo con el certificado del
anterior y solo en su unidad:
- ①: un enclave bajo el suelo; su distrito queda exento de suelo.
- ②: un indivisible sobre el techo; su distrito queda exento de techo.
- Ante un «reparto global» (T-666d, criterio del planificador sobre D-268), ① y ② se aplican según lo que contiene el
  núcleo, no según que el certificado sea local o global. La prueba es local: indivisibles bajo el suelo cuyo único
  vecino es el mismo indivisible y que con él pasan del techo (Águilas y Puerto Lumbreras con Lorca).
  - Cada uno es un enclave bajo el suelo (①, el más poblado primero).
  - El indivisible con ellos es una unidad sobre el techo (②, en su distrito).
  - Se prueban en ese orden, el primero que resuelve.
  - Si no hay o no resuelven, ③ lleva esa evidencia («① no aplicable: no hay enclave bajo el suelo», …).
- ③: se parte el indivisible más pequeño junto a la zona del certificado que hace factible el modelo por municipios.
- ④: un segundo distrito mixto en el municipio partido de la zona.

El modelo 2.0 admite dos trozos mixtos por municipio partido (contrato con `max_mixed_districts_per_split_municipality: 2`
o peldaño ④); el segundo trozo es `:R2`. Si la escalera llega a un plan válido usando solo ②, ③ o ④, **ese plan es la
salida de M04** y lleva al lado su certificado (adaptador 1.4.0, T-687: ver la sección siguiente). Si usa ①, o si el
plan no cumple, se guarda aparte (`*_m04_plan_escalera.geojson.zip`) y M04 para con `FORMACION_GLOBAL_CERTIFICADO`,
el certificado y los peldaños usados.

## Plan con escalera como salida de M04 (adaptador 1.4.0, T-687)
Si la escalera llega a un plan que cumple el núcleo con sus relajaciones y solo usa los peldaños ②, ③ o ④, ese plan
**es la salida de M04**. El certificado se escribe junto a ella (`*_m04_certificado_escalera.json`,
`motor/ddd_core/escalera_d268.py`), ligado al plan (sha256 de los pares sección → distrito), con la clase, el peldaño y las
unidades del núcleo. M05, M06 y el validador aceptan esas relajaciones con él, y solo en sus municipios:
- ②: el distrito del municipio, sin techo y sin R-MUN-MIN;
- ③: el municipio se puede partir (R-MUN-MAX);
- ④: el municipio admite dos distritos mixtos (R-MUN-MIXTOS).

Sin certificado, o con uno ligado a otro plan, no se relaja nada. Cada ejecución de M04 borra antes el certificado
anterior. Con el peldaño ① (o un plan que no cumple), M04 para como en 1.3.0.

# T-559 · Diseño: la mejora local exacta (L1) dentro de la competición de Deslinde

VERSIÓN: 1.0.0 · FECHA: 2026-11-28 · ANTERIOR: ninguna (fichero nuevo)

Solo diseño, para aprobación del propietario (D-216). No cambia el motor, no lanza ni publica nada.

Fuentes (todo lo que se cita sale de aquí; nada de memoria):
- **L1**: rama `investigacion/2026-11-28-L1-mejora-local`: `docs/AUDITORIAS/INVESTIGACION_2026-11-28/L1_mejora-local.md`,
  `docs/ESTUDIOS/T509_LAB_MEJORA_LOCAL/mejora_local.py`, `resultados/RESUMEN.csv` y `resultados/<t>_r1.json`, `<t>_r2.json`.
- **T-519**: rama `t519-repeticion-exacto`: `docs/ESTUDIOS/T519_REPETICION_EXACTO/INFORME.md`, `TABLA.md` y
  `VERIFICACION_L1_ZARAGOZA.md` (Zaragoza, CONFIRMADO).
- **Motor**: `main` 536a7898: `paquetes/deslinde/src/deslinde/competicion.py` 1.6.0 (`competir`, líneas 358-447) y
  `exacto.py` 1.1.0 (`HILOS = 4`, `K_MAX = 4`, `TAMANO_MAX = 2000`).
- **Publicado**: `orchestracion/publicaciones_visor.json` en `main` 536a7898.

## Qué pasa hoy

L1 mejora la clave D8 oficial en 6 de 6 territorios con las reglas duras cumplidas (`RESUMEN.csv`, columnas `mejora` y
`reglas_duras_ok`), pero es un guion fuera del motor, con topes de reloj (60 s por subproblema, 900 s por territorio;
`mejora_local.py`, argumentos `--tope-sub` y `--tope-total`) y 4 hilos.

## 1. Dónde entra: un candidato nuevo, «pulido», al final de la competición

- En `competir` (D8), **después** del bloque del exacto: semilla = el mejor candidato ya juzgado (exacto incluido) si es
  `VALIDO`, con las unidades del canónico, igual que `_exacto` toma su pista. Mismo `problema_y_plan`,
  `natural_desde_m06` y `escribir_composicion`; el resultado lo juzga el mismo `juzgar` y gana por `Candidato.clave`.
- Solo emite composición si la clave oficial baja estrictamente y `nat.valido` es cierto (lo que ya hace L1,
  `mejorar`): no puede empeorar el ganador. Si no mejora, no hay candidato, y consta en un bloque `pulido` de
  `COMPETICION.json` y de `huella_resultado`, como hoy el bloque `exacto`.
- Módulo nuevo `deslinde/pulido.py` (el submodelo de L1, sin reloj); sube Deslinde de versión (1.2.0 → 1.3.0) y
  `competicion.py` (1.6.0 → 1.7.0).
- **No aplica**, con motivo literal en el bloque: K = 1 (no hay pares), función ≠ D8, canónico fallido, y exacto con
  todas sus etapas en óptimo demostrado (no hay nada que pulir; evita el coste).

## 2. Huella y repetibilidad

Lo medido:
- T-519: el exacto con 4 hilos no se repite cuando una etapa no cierra, sin depender de la velocidad: Tarragona (nac43)
  da dos mapas (467,2 y 386,8 km) y Castellón (nac12) dos `huella_resultado` en 4 ejecuciones (`INFORME.md`, tabla 2).
- L1, con 4 hilos y reloj, ya muestra lo mismo: Cantabria no repite el mapa (623,2 frente a 642,9 km; 678 frente a 639
  subproblemas en `aut06_r1.json` y `aut06_r2.json`). Aun donde el mapa se repite, los contadores no: La Rioja 283 / 277
  subproblemas (7 / 6 sin cerrar), Alicante 0 / 1 sin cerrar. Si esos contadores entraran en la huella con el diseño de
  L1, la huella no se repetiría en 3 de 6.
- El verificador de Zaragoza: 3 de las 8 mejoras salen de subproblemas que no cerraron, y la última llegó a los 590 s
  con un tope de 900 s (`VERIFICACION_L1_ZARAGOZA.md`, «Salvedad»).

Diseño:
- **Submodelo con 1 hilo** (`num_workers = 1`), `random_seed = 0`, solo `max_deterministic_time`; ningún
  `max_time_in_seconds`. Los subproblemas son de 2 o 3 distritos: el hilo único es donde menos cuesta. El exacto de
  todo el territorio sigue con su `HILOS` (es T-519, fuera de esta tarea).
- Orden fijo de grupos (el de L1: pares ordenados, luego tríos, y vuelta a pares tras cada mejora) y parada solo por
  contadores (punto 4). Con eso, misma entrada ⇒ misma secuencia de subproblemas, mismo estado y mismo plan.
- Bloque de huella: `[versión, estado (OPTIMO_LOCAL | PRESUPUESTO | NO_APLICA), subproblemas resueltos, sin cerrar,
  mejoras, presupuesto]` (+ motivo si no aplica). Solo enteros y literales: nada de tiempos.
- **Dependencia**: el pulido parte del ganador. Donde el exacto no se repite (Tarragona, Castellón según T-519), el
  pulido hereda esa variación. La repetición completa exige también el arreglo de T-519 (hipótesis `HILOS = 1`).

## 3. El caso de Asturias: freno de desvío máximo

Lo medido (`RESUMEN.csv`, fila `aut03`): fuera de tolerancia 3 → 2, partidas 26 → 19, frontera 1.243,0 → 1.144,5 km,
pero el desvío máximo sube de 0,3708 a 0,6367 (37 % → 64 %) y el exceso sobre el 8 % de 0,0262 a 0,0325. La clave lo
admite porque el desvío máximo es su último término.

Diseño: **el pulido no puede subir el desvío máximo de su semilla**. Restricción dura en el submodelo (ningún distrito
del grupo por encima del desvío máximo del plan actual) y comprobación al aceptar. No toca la clave, el suelo, el techo
ni K: solo limita qué propone este candidato.

Efecto esperado en la muestra (sobre los valores finales de `RESUMEN.csv`; el efecto real se mide):
- Solo Asturias choca: en los otros cinco el desvío máximo baja o queda igual (Zaragoza 0,11437 → 0,11428; Valencia
  0,0909 → 0,0781; Alicante, Cantabria y La Rioja iguales).
- Un freno más amplio, «ningún término empeora», pararía también Cantabria (exceso sobre el 8 % 0,02946 → 0,02993).
  Por eso se propone solo el del desvío máximo.

## 4. El tope determinista que sustituye a los 15 minutos

- Por subproblema: **12 unidades deterministas por etapa** (5 etapas; el `--tdet` por defecto de L1), 1 hilo.
- Por territorio: **presupuesto de 30·K subproblemas resueltos**, y además un tope de unidades deterministas acumuladas
  (la suma de `deterministic_time` de cada resolución, reproducible con 1 hilo) que fija la calibración. Ambos son
  constantes del módulo y entran en la huella.
- El 30·K cubre lo que L1 terminó: Zaragoza 123 ≤ 240, Alicante 231 ≤ 510, Asturias 1.218 ≤ 1.350 (óptimo local
  demostrado). En los tres que cortó el reloj (Cantabria 678, Valencia 449, La Rioja 283) da 1.050, 690 y 990.
- Sin reloj en la decisión. Si el job agota su tiempo, la 00 falla a la vista; nunca se recorta en silencio.
- Calibración (parte de la implementación): con 1 hilo, medir en los seis territorios tiempo y mejoras con el
  presupuesto. Si alguno supera los 15 minutos, se baja el tope de unidades deterministas acumuladas (no el de reloj).
  Estimación, no medida: el coste de L1 lo dominan los subproblemas sin cerrar (Zaragoza 10 de 123 en 639 s; La Rioja
  7 de 283 en 900 s), así que el tope por subproblema es la palanca principal.

## 5. Cuántos mapas publicados cambiarían

`publicaciones_visor.json` (`main` 536a7898): 245 entradas `canonical_m06` (174 propias y 71 alias de ids) de
**71 territorios**. Por K (`expected_districts`):

| K | Territorios | Qué hace el pulido |
|---|---|---|
| 1 | 8 | Nada: no aplica. Mapa y composición iguales. |
| 2-4 | 16 | El exacto siempre aplica: no aplica si demostró el óptimo; donde da «mejor válido», puede mejorar. |
| ≥ 5 | 47 | Aplica: el exacto solo entra si átomos × K ≤ 2.000 y, aun así, casi nunca cierra (T-519). |

- **Cota superior: 63 de 71 mapas** (todos menos los 8 de K = 1). En la muestra de L1 (6 territorios, todos con K ≥ 8)
  cambiaron 6 de 6, pero el «antes» de L1 es el ganador de una competición local, no el mapa publicado
  (`L1_mejora-local.md`, veredicto 6).
- `huella_resultado` cambia en los 71 por el bloque nuevo, también donde no actúa, como pasó con el exacto 1.5.0.
- La cifra exacta sale de la batería (criterio 6) antes de republicar. Madrid no se puede adquirir en la nube.

## Criterio de aceptación de la implementación (verificable)

1. En los seis territorios de L1 (Zaragoza, Alicante, Cantabria, Asturias, Valencia y La Rioja; Congreso o autonómica
   como en `RESUMEN.csv`): clave D8 del ganador ≤ la de hoy en todos, estrictamente menor en al menos 5, `evaluar`
   válido, y en Asturias desvío máximo ≤ 0,3708.
2. Repetición: `repetir.sh` de T-519 adaptado a esos seis (reposo × 2, un núcleo, con carga) da un solo valor por
   territorio de ganador, composición sha256 y `huella_resultado` (todo a 1 en su `TABLA.md`).
3. Tiempo añadido ≤ 15 min por territorio en el runner de 4 núcleos (medido; no es un tope del código).
4. Test: `pulido.py` no usa `max_time_in_seconds` ni lee el reloj para decidir; los topes están en la huella.
5. Test: en un territorio donde el exacto demuestra el óptimo, el bloque es NO_APLICA con su motivo; con K = 1 y con
   las funciones A, C y D5, la composición del ganador no cambia.
6. Batería local de los 70 territorios adquiribles: tabla de mapas que cambian, con la clave antes y después, para
   que el propietario decida la republicación.

Modo de 00 tras fusionar: «Generar desde fuente territorial acreditada» (o «Ejecutar desde el principio»), nunca
«Reutilizar progreso existente»: cambia el resultado del motor.

Objeción (una línea): el freno de Asturias corrige en un candidato lo que es una cuestión de la clave D8; si el
propietario prefiere adelantar el desvío máximo en la clave, el freno sobra y hay que decidirlo antes de implementar.

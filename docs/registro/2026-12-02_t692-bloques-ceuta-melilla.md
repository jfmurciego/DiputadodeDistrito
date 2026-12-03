## 2026-12-02 — T-692 — Bloques de Ceuta y Melilla 2023-05 y P75 que aparta una comunidad sin filas de bloques

**Causa.** La P75 (run 46954291671) fallaba en aut18 y aut19 con «Sin filas de la elección 2023-05 en bloques_partidos_autonomicas_2026-11-25.csv»: T-676 (#1233) metió sus votos pero no las filas de bloques de sus candidaturas. Además, esa falta era un `ValueError` que acababa en `ERROR` (fallo), no una apartada.

**Cambio.**
- `bloques_autonomicas.py` 1.5.0: aut18 y aut19 entran en `VIGENTES` con sus votos oficiales (T-676; ZIP de Interior sha256 20dac696…0de3, release `fuente-infoelectoral-municipales-202305`, municipios 51001 y 52001, candidaturas del fichero 03 verificadas). Regla nueva `PODEMOS` → Izquierdas (familia Podemos–Sumar de la tabla aprobada) y `CS` → sin bloque (como Cs). Las dos tablas (`bloques_partidos_autonomicas_2026-11-25.csv`, `alias_partidos_autonomicas.csv`) las regenera el generador, no se tocan a mano. Único efecto colateral: el motivo de aut08/CS pasa de «resto de menores» a «D-168: Cs» (mismo bloque, vacío).
- `doble_vuelta.py` 1.6.0 y `doble_vuelta_cobertura.py` 1.2.1: `SinFilasBloques(ValueError)`.
- `publicar_doble_vuelta.py` 1.8.3: `SIN_BLOQUES` en ESTADOS_APARTADA (si no, el publicador la tomaba por estado desconocido y rechazaba todo; test de extremo a extremo).
- `p75_doble_vuelta_r2.py` 1.4.3: `SIN_BLOQUES` es apartada (con motivo) en nacional y aut, como CUADRE_NO_OK; las demás siguen.

**Tabla de asignaciones (D-182).**
| comunidad | sigla | bloque | motivo |
|---|---|---|---|
| aut18 | PP | Derecha nacional | misma sigla en la tabla aprobada |
| aut18 | PSOE | Izquierdas | ídem |
| aut18 | VOX | Derecha nacional | ídem |
| aut18 | PODEMOS | Izquierdas | familia Podemos–Sumar (D-168) |
| aut18 | CS | sin bloque | Cs sin bloque (D-168) |
| aut18 | LB | sin bloque | sin bloque en la tabla aprobada |
| aut18 | MDYC, CEUTA YA! | sin bloque | locales (resto de menores, propietario 19-11) |
| aut19 | PP / VOX | Derecha nacional | misma sigla en la tabla aprobada |
| aut19 | PSOE | Izquierdas | ídem |
| aut19 | PODEMOS | Izquierdas | familia Podemos–Sumar (D-168) |
| aut19 | CPM, SML, ADEME, CREAME | sin bloque | locales (resto de menores) |

**Pruebas.** `tests/test_t692_sin_bloques.py` (comunidad sin filas → `SIN_BLOQUES` apartada; cifras reales de aut18 y aut19 con valores literales de los MANIFEST) y los tests que importan los módulos tocados. `doble_vuelta.generar` de aut18 y aut19 con los datos reales, en local: sin error, 0 votos sin casar.

**Efectos.** Añadir filas cambia el sha256 de la tabla de bloques y, por tanto, de todos los ZIP de P75 aut (`cobertura.json` lleva ese sha256): hay que relanzar la P75 aut (la lanza el Operador con permiso). No toca motor ni huellas M05.

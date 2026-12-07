# T-681 · ¿De dónde salen los 211 votos de Melilla que no están en ninguna mesa?

VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato · ANTERIOR: ninguna (fichero nuevo)

Fuente única: `04202305_MESA.zip` (Ministerio del Interior, municipales del 28-05-2023; sha256 `20dac696cd2efaa63c9346384ddb682f3da4fda92c6af67447159a60f1ab0de3`, 8.503.878 bytes). Ficheros leídos, con su sha256: `05042305.DAT` `6f560b61…`, `07042305.DAT` `d47b0f47…`, `08042305.DAT` `de72a3fa…`, `09042305.DAT` `c3741e8b…`, `10042305.DAT` `350b0b93…`, y el documento de formatos `FICHEROS.doc` `b441f5f5…`. Solo análisis; no cambia #1233.

## Causa (resumen)

Los 211 votos (29.359 − 29.148) están en los totales oficiales de Melilla y **no hay ninguna fila de mesa que los lleve**: ni mesa especial, ni código de municipio 999, ni fila de comunidad o provincia con otro código. Llegan con un censo de escrutinio de 5.940 electores que tampoco está en las mesas. El propio documento de formatos de Interior dice que, en municipales, los ficheros de mesas **no incluyen datos del voto CERA**. Todo apunta a voto CERA, pero **el fichero no lo etiqueta**: es una deducción documental, no una cifra oficial de CERA. No se aplica la opción (a) con esta evidencia.

## Cifras del fichero

| Melilla (52001) | Total oficial (ficheros 05, 07, 08) | Suma de mesas (ficheros 09, 10; 87 mesas) | Diferencia |
|---|---|---|---|
| Votos a candidaturas | 29.359 | 29.148 | **211** |
| Votos en blanco | 394 | 392 | 2 |
| Votos nulos | 486 | 469 | 17 |
| Votantes (suma de los tres) | 30.239 | 30.009 | 230 |
| Censo de escrutinio | 61.138 | 55.198 | **5.940** |
| Censo INE | 55.187 | 55.187 | 0 |
| Censo CERE (residentes extranjeros) y votantes CERE | 78 y 0 | 78 y 0 | 0 |
| Votantes del 1.er y 2.º avance de participación | 14.194 y 20.374 | 14.194 y 20.374 | 0 |

Ceuta (51001) repite el patrón: 33.888 frente a 33.753 (135 votos), 1 blanco y 18 nulos de más (154 votantes) y 2.959 electores de más en el censo de escrutinio (63.301 frente a 60.342).

## Comprobaciones

1. **No hay mesas especiales.** En los ficheros 09 y 10, ninguna fila tiene municipio 999 ni provincia 99; toda fila de la comunidad 19 es de la provincia 52, municipio 001 (el fichero 09 tiene 183 filas de mesa entre las dos ciudades: 96 de Ceuta y 87 de Melilla). El fichero 07 solo trae dos filas de Melilla (provincia 52 y total de comunidad, provincia 99) y son idénticas; en el 08, las candidaturas de la provincia 52 y las del total de comunidad coinciden una a una.
2. **El censo de escrutinio es la señal.** El censo INE coincide al elector, pero el de escrutinio oficial supera a las mesas en 5.940. De los 5.272 municipios del fichero, solo Melilla y Ceuta tienen una diferencia de censo mayor de 11 (otros 23 difieren en votos sin diferencia de censo: p. ej. Garrucha 120, Castro Caldelas 77, Miengo 42; causa distinta, fuera de este informe).
3. **Participación del bloque sin mesa:** 230 votantes sobre 5.940 electores es el 3,9 % (Ceuta, 154 sobre 2.959: 5,2 %), muy por debajo del 54 % de las mesas, como cabe en un censo de residentes ausentes.
4. **Texto de Interior (`FICHEROS.doc`, ficheros 09 y 10):** «En elecciones "Municipales", el fichero solo contendrá datos correspondientes a las mesas de los municipios mayores de 250 habitantes. Es decir, no constarán datos procedentes del C.E.R.A. ni de mesas de municipios de menos de 250 habitantes.» Melilla y Ceuta tienen más de 250 habitantes, así que lo único que el documento deja fuera de sus mesas es el CERA. Además, en el fichero 09 el campo «Censo de escrutinio o censo C.E.R.A.» es el mismo, lo que cuadra con que el escrutinio oficial sume el censo CERA.
5. **Reparto por candidatura (Melilla):** los 211 votos se reparten entre las 8 candidaturas (PP 75, CPM 33, PSOE 56, VOX 20, SML 16, PODEMOS 5, ADEME 4, CREAME 2); las cuotas oficial y de mesas difieren menos de 0,15 puntos en todas (PP 53,27 % frente a 53,40 %). No hay una candidatura que explique la diferencia.

## Qué falta para la opción (a)

Evidencia oficial de la **cifra** de voto CERA de Melilla (y Ceuta) en esas elecciones, de un fichero con fuente y sha256: el ZIP no la trae porque su formato excluye el CERA de las mesas. Sin ella, la diferencia (0,719 %) sigue por encima del tope D-17 (0,5 %) y aut19 queda fuera. En Ceuta (0,398 %) no hace falta.

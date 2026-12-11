# T-526 · Distritos fuera de tolerancia con la población de otro año (estudio con cálculo)

Fecha: 2026-12-11. Solo cálculo en local; no toca el motor, las huellas, el catálogo ni la política. No se lanzó ni publicó nada.
Criterio (informe T-509, apartado 4, ficha `archivo/docs/tareas/T-526.md`): «tablas de 3 filas en 4 territorios y distritos fuera de tolerancia con la población de 4 años antes». El informe no está en `main` (rama `investigacion/2026-11-28`, no disponible aquí): la lectura de abajo es mía.

## Lectura elegida
- Tabla de 3 filas por territorio = la **misma partición en distritos** (la de `motor/datos/composicion/congreso_<prov>.csv`, dibujada con el padrón de 2023) medida con la población por sección de **2025, 2023 y 2021**. 2021 es 4 años anterior a 2025.
- Cuatro territorios = los de mayor K (Madrid, Barcelona, Valencia, Alicante). Se calculan además las 52 provincias (`resumen_52.csv`, `distritos_52.csv`).
- No es «redibujar con la población de hace 4 años» (eso exige el motor, que no se toca): mide cuánto envejece un mapa fijo.

## Método
- Población: INE 65034 (sha256 `91d3ff9a…`, reconstruido de `motor/inputs/partes/`), filas Total · Todas las edades, años 2021 a 2025, por sección censal.
- Objetivo por distrito = población de la provincia en ese año ÷ K. Fuera de tolerancia = |población − objetivo| / objetivo > tolerancia (misma definición que `naturalidad_competicion.py`). No se descuentan exenciones.
- Tolerancia: la política dice ±12 % (`target_tolerance_ratio`), pero los mapas de 2023 salen casi todos dentro de ±15 % (Madrid, Alicante y Valencia con 0 fuera a 15 % y 6, 10 y 0 a 12 %), así que se dan las dos. Para K=1 (8 provincias) no hay nada que medir.
- Secciones sin dato en un año (`""` en el INE, o no existentes): se toma el año más cercano de la misma sección; si no hay ninguno, la cifra del dibujo. Se declaran en la última columna.
- Reproducir: `python -I calcular.py <raíz_repo> <secc.tsv> <salida>`, con `secc.tsv` = `sección<TAB>año<TAB>total` extraído del 65034.

## Resultado: cuatro territorios

Fuera de tolerancia = distritos fuera de ±12 % / ±15 %. Sin dato = secciones sustituidas (y su peso).

**Madrid (K=59)**
| Año | Población | Fuera 12 % | Fuera 15 % | Desvío máx. % | Desvío medio % | Sin dato |
|---|---|---|---|---|---|---|
| 2025 | 7.039.435 | 5 | 3 | 16,71 | 4,38 | 7 (0,1 %) |
| 2023 (dibujo) | 6.871.903 | 6 | 0 | 14,80 | 3,98 | 0 |
| 2021 | 6.885.207 | 5 | 1 | 18,27 | 4,77 | 103 (2,8 %) |

**Barcelona (K=50)**
| Año | Población | Fuera 12 % | Fuera 15 % | Desvío máx. % | Desvío medio % | Sin dato |
|---|---|---|---|---|---|---|
| 2025 | 5.942.269 | 3 | 2 | 22,37 | 4,22 | 1 (0,0 %) |
| 2023 (dibujo) | 5.797.358 | 3 | 1 | 22,31 | 3,80 | 1 (0,0 %) |
| 2021 | 5.742.646 | 5 | 2 | 21,13 | 3,97 | 29 (0,8 %) |

**Valencia (K=23)**
| Año | Población | Fuera 12 % | Fuera 15 % | Desvío máx. % | Desvío medio % | Sin dato |
|---|---|---|---|---|---|---|
| 2025 | 2.750.736 | 0 | 0 | 10,69 | 2,23 | 17 (0,9 %) |
| 2023 (dibujo) | 2.656.841 | 0 | 0 | 9,09 | 2,26 | 0 |
| 2021 | 2.615.821 | 0 | 0 | 9,79 | 2,45 | 25 (1,3 %) |

**Alicante (K=17)**
| Año | Población | Fuera 12 % | Fuera 15 % | Desvío máx. % | Desvío medio % | Sin dato |
|---|---|---|---|---|---|---|
| 2025 | 2.026.908 | 7 | 2 | 16,33 | 10,70 | 6 (0,2 %) |
| 2023 (dibujo) | 1.955.268 | 10 | 0 | 14,99 | 10,52 | 0 |
| 2021 | 1.913.091 | 7 | 1 | 16,93 | 9,85 | 13 (1,4 %) |

## Resultado: las 44 provincias con K ≥ 2 (399 distritos)

| Año | Fuera 12 % | Fuera 15 % | Secciones sin dato |
|---|---|---|---|
| 2025 | 45 | 25 | 141 (0,24 % de la población) |
| 2023 (dibujo) | 49 | 15 | 1 |
| 2021 | 49 | 23 | 313 (1,07 %) |

Cambio de estado entre 2025 y 2021 (misma partición, 4 años de diferencia), distritos de las 52 provincias:
- ±15 %: 16 fuera en ambos años, 9 fuera solo en 2025, 7 fuera solo en 2021, 375 dentro en ambos.
- ±12 %: 35 fuera en ambos, 10 solo en 2025, 14 solo en 2021, 348 dentro en ambos.

## Lectura
1. Con ±15 %, un mapa dibujado con el padrón de 2023 pasa de 15 a 25 distritos fuera con el de 2025 y a 23 con el de 2021: unos 8 a 10 distritos más (del 3,8 % al 6,3 % de 399) a dos años de distancia. La causa es el envejecimiento del padrón, no el dibujo.
2. Con ±12 % el recuento casi no se mueve (45 a 49), porque el dibujo ya tiene unos 49 distritos fuera de ese umbral: el efecto del año queda dentro del ruido del propio mapa.
3. Entre 2021 y 2025 no hay una dirección única: 9 distritos entran y 7 salen de la tolerancia a ±15 %. Un desfase de 4 años mueve el estado de unos 16 distritos (4 %), sin sesgo claro.
4. Límites: 2021 tiene 1 % de la población en secciones sustituidas (Madrid 2,8 %), lo que ensucia esa fila; la partición es la de 2023, no una dibujada con la población de 2021; el desvío máximo de Murcia (69 %) y Barcelona (22 %) es casi igual en los tres años: no depende del año (no he comprobado si son distritos exentos).

## Objeción (D-216)
Para responder «si se hubiera dibujado con la población de 4 años antes» hace falta correr el motor con el padrón de 2021 y comparar; no se hace aquí (toca motor y cómputo largo) y no cambia las conclusiones de arriba salvo en magnitud.

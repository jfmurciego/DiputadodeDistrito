# Tiempos del motor por territorio y escala útil

**Versión:** 1.0.0
**Fecha:** 2026-12-18
**Estado:** candidato (cifras medidas en un equipo concreto; ver «Qué no dicen estas cifras»)
**Anterior:** ninguna (fichero nuevo)

Cuánto tarda el motor real (M01-M06, M05 canónico 7.4.4) en cada territorio, qué empeoramiento debe dar la alarma y hasta qué tamaño se ha medido que cabe en los jobs de la P00.
Origen: auditoría del 18-12 (M-A3-18 y M-A3-10). Herramientas: `motor/herramientas/medir_escala_motor.py` (mide) y `motor/herramientas/tiempos_motor.py` (tabla, alerta ×2 y ajuste).
Dato versionado: `documentacion/tiempos_motor_referencia.json`; lo lee `pruebas/tests/test_tiempos_motor.py`, que no ejecuta el motor.

## Cómo se midió

- **Equipo:** Intel Xeon (KVM) a 2,10 GHz, 4 núcleos, 15 GiB de RAM, Linux 6.18, Python 3.11.18 (pandas 2.3.2, geopandas 1.1.1, shapely 2.1.1, numpy 2.4.6, OR-Tools 9.14); máquina compartida con otras tareas en paralelo.
- **Fecha:** 2026-12-18.
- **Fuentes:** copias nacionales de 2025 reconstruidas de motor/inputs/partes con su sha256: seccionado_2025.zip 55c9da7e34d3bb3cb725400c35b58e72f4db2ea8321ef91237a89e708d2dbcc4 y tabla INE 65034 91d3ff9a90bac1c06e26df97179daa325b65fa77c9209879d6a40333b17057f3; sin red. El sha256 de las fuentes materializadas por territorio no coincide con el anotado en el contrato (igual_contrato=False): los tiempos valen para estas fuentes, no prueban que el mapa sea el publicado.
- **Métrica:** segundos de CPU (usuario + sistema) de cada proceso hijo, no de reloj. La máquina era compartida (carga media de 3 a 8 sobre 4 núcleos) y el reloj se infla: en la misma pasada, Cádiz dio M04 = 18,8 s de reloj frente a 9,9 s de CPU, y Tarragona 11,4 s frente a 7,8 s. La batería sigue guardando el reloj en `RESULTADO.json.tiempos`; la CPU va al lado, en `RESULTADO.json.cpu`.
- **Qué entra en cada cifra:** el proceso completo del módulo, con 1 o 2 s de arranque de Python y geopandas (por eso ningún módulo baja de 1 s). `M01`-`M03` son las entradas; `M04`-`M06`, el motor. La adquisición de las fuentes no se mide (depende del disco).
- **Una sola pasada por territorio.** Es un orden de magnitud, no un presupuesto exacto: Álava dio M04 = 22,1 s, 24,0 s y 18,8 s de reloj en tres pasadas (la auditoría midió 14,3 s en otra máquina).

## Tabla de referencia (territorios reales)

Con las fuentes locales solo se pueden medir los contratos cuyo seccionado y población son de 2025: `nac01`-`nac52` y cuatro autonómicas (`aut01`, `aut02`, `aut07`, `aut11`) de los 71 de la batería; no se midió ninguna autonómica. Las ediciones 2023 y 2024 se bajan de R2 (`entradas --desde-fuente` las pide todas: M-A3-13). Los K salen de cada contrato y las secciones, de la validación de la propia ejecución; el test comprueba que coinciden con `k_districts` y `target_section_count` del contrato.
Orden por nº de secciones; segundos de CPU.

<!-- tabla-tiempos:inicio -->
| Territorio | Secciones | K | M01 (s) | M02 (s) | M03 (s) | M04 (s) | M05 (s) | M06 (s) | M04+M05+M06 (s) |
|---|---|---|---|---|---|---|---|---|---|
| nac52 Congreso Melilla | 44 | 1 | 1,1 | 1,3 | 1,0 | 6,2 | 1,5 | 1,2 | 8,9 |
| nac42 Congreso Soria | 218 | 1 | 1,0 | 1,4 | 1,3 | 3,1 | 1,9 | 1,4 | 6,4 |
| nac01 Congreso Álava | 240 | 3 | 2,6 | 2,6 | 1,3 | 19,1 | 6,6 | 3,2 | 28,9 |
| nac22 Congreso Huesca | 287 | 2 | 1,6 | 2,3 | 1,1 | 4,5 | 3,0 | 1,7 | 9,2 |
| nac26 Congreso La Rioja | 343 | 3 | 1,2 | 1,8 | 1,0 | 4,5 | 2,3 | 1,4 | 8,2 |
| nac39 Congreso Cantabria | 458 | 5 | 1,3 | 1,8 | 1,0 | 4,7 | 2,5 | 1,8 | 9,0 |
| nac47 Congreso Valladolid | 565 | 4 | 1,3 | 2,2 | 1,1 | 3,9 | 2,4 | 1,6 | 7,9 |
| nac43 Congreso Tarragona | 568 | 7 | 1,9 | 2,7 | 1,2 | 7,8 | 4,0 | 2,0 | 13,8 |
| nac31 Congreso Navarra | 582 | 6 | 4,4 | 6,1 | 2,3 | 27,5 | 12,7 | 5,9 | 46,1 |
| nac11 Congreso Cádiz | 923 | 11 | 2,0 | 3,5 | 1,2 | 9,9 | 5,4 | 2,5 | 17,8 |
| nac48 Congreso Vizcaya | 923 | 10 | 1,9 | 3,8 | 1,6 | 9,9 | 4,7 | 2,9 | 17,5 |
| nac30 Congreso Murcia | 1224 | 13 | 1,9 | 3,3 | 1,2 | 165,7 | 4,9 | 2,7 | 173,3 |
| nac03 Congreso Alicante | 1238 | 17 | 1,7 | 3,2 | 1,3 | 12,0 | 4,5 | 2,4 | 18,9 |
| nac41 Congreso Sevilla | 1377 | 16 | 1,6 | 3,7 | 1,1 | 14,2 | 4,0 | 2,1 | 20,3 |
<!-- tabla-tiempos:fin -->

Lo que dice la tabla:

- **M04 domina:** en la mediana de los 14 territorios es el 57 % de M04+M05+M06 (mediana de M04: 8,8 s).
- **El tiempo no sigue al tamaño.** Los dos M04 más lentos son nac30 (1.224 secciones, K=13: 165,7 s) y nac31 (582 secciones, K=6: 27,5 s), más lentos que territorios con más secciones (Valladolid, 565 secciones: 3,9 s). El log de M04 anota `fallbacks=1` (formación rápida con violaciones que repara la optimización) en: nac01, nac11, nac30. Navarra, segunda en lentitud, tiene `fallbacks=0`. La auditoría (a3, §2.5) cita Murcia entre las provincias difíciles (Águilas, 69 % bajo el suelo, exento). No se ha investigado la causa del coste de ninguna de las dos.
- **Lo medido llega a 1.377 secciones** (Sevilla) y el mayor M04+M05+M06 es de 173,3 s (Murcia). Madrid, Barcelona, Valencia y Málaga no se midieron (ver «Qué no dicen estas cifras»).

## Alerta ×2

`python motor/herramientas/tiempos_motor.py comprobar --resultados <carpeta de la batería, una sola versión de M05>` compara cada paso con la referencia **del mismo territorio** y sale con 1 si algún tiempo la supera ×2 (y la diferencia pasa de 1 s: la batería redondea a 0,1 s y un módulo que pasa de 0,1 s a 0,3 s no es una regresión). Un territorio que no está en la referencia o cuya batería no acabó en `OK`/`PASS` no se da por bueno (`--exigir-referencia` lo convierte en fallo). Compara en la métrica de la referencia (CPU) y solo vale en un equipo comparable al anotado arriba: en otro hay que regenerar la referencia con `tiempos_motor.py generar`.
**No la ejecuta ningún job:** la CI no mide el motor. Quien cambie M04, M05 o lo que importan mide en local con `medir_escala_motor.py reales` y pasa `comprobar`; engancharla a P80 es otra PR (toca workflows).

## Escala útil (M-A3-10)

Medido con el motor real (M01-M06 y los parámetros de un contrato real: suelo 85 %, techo 115 %, tolerancia 15 %, recocido de 20.000 iteraciones) sobre rejillas de secciones cuadradas con municipios de 2×2 secciones (4×4 por encima de 62 de lado) y población de 1.000 a 1.800 por sección con semilla fija. Cada celda es una ejecución; no se ha extrapolado nada. Segundos de CPU.

| Rejilla | Secciones | K | Secciones por distrito | M04 (s) | M05 (s) | M06 (s) | M04+M05+M06 (s) | Resultado |
|---|---|---|---|---|---|---|---|---|
| 16×16 | 256 | 3 | 85 | 1,2 | 1,1 | 1,2 | 3,5 | mapa válido |
| 22×22 | 484 | 6 | 81 | 1,3 | 1,3 | 1,2 | 3,8 | mapa válido |
| 30×30 | 900 | 4 | 225 | 1,7 | 1,4 | 1,2 | 4,3 | mapa válido |
| 30×30 | 900 | 11 | 82 | 2,7 | 1,4 | 1,3 | 5,4 | mapa válido |
| 30×30 | 900 | 22 | 41 | 2,4 | 1,5 | 1,3 | 5,2 | mapa válido |
| 40×40 | 1.600 | 8 | 200 | 4,3 | 1,7 | 1,1 | 7,1 | mapa válido |
| 40×40 | 1.600 | 20 | 80 | 4,9 | 1,8 | 1,2 | 7,9 | mapa válido |
| 40×40 | 1.600 | 40 | 40 | 4,9 | 1,8 | 1,1 | 7,8 | mapa válido |
| 50×50 | 2.500 | 31 | 81 | 10,7 | 2,2 | 1,3 | 14,2 | mapa válido |
| 56×56 | 3.136 | 39 | 80 | 14,4 | 2,3 | 1,2 | 17,9 | mapa válido |
| 64×64 | 4.096 | 8 | 512 | 4,6 | 2,6 | 1,3 | 8,5 | mapa válido |
| 64×64 | 4.096 | 25 | 164 | 4,6 | 2,1 | 1,6 | 8,3 | mapa válido |
| 64×64 | 4.096 | 40 | 102 | 4,5 | 2,0 | 1,2 | 7,7 | mapa válido |
| 64×64 | 4.096 | 51 | 80 | 607,3 | 3,1 | 1,6 | 612,0 | mapa inválido: 48 de 51 distritos en tolerancia |
| 100×100 | 10.000 | 20 | 500 | 15,2 | 4,3 | 1,8 | 21,3 | mapa válido |
| 100×100 | 10.000 | 60 | 167 | 15,2 | 4,2 | 2,2 | 21,6 | mapa válido |

- **Dieron mapa válido 15 de 16 rejillas.** La mayor, 10.000 secciones con K=20, necesitó M04+M05+M06 = 21,3 s (más 14,2 s de M01-M03), y con K=60 21,6 s: cabe con holgura en los 240 min de los jobs `m04` y `m05` de `p20-distritos.yml`. No se midió más allá de 10.000 secciones y no se afirma nada para tamaños mayores.
- **Sin mapa válido:** 64×64 con K=51: M04 607,3 s de CPU y mapa inválido: 48 de 51 distritos en tolerancia. Es un resultado del motor, no del medidor: en esa rejilla regular M04 tarda más de 100 veces lo que con K=40 (mismo N) y el mapa final deja 3 de 51 distritos fuera de la tolerancia del 15 %. No se ha investigado si es del motor o de la instancia, y no se ha tocado ningún criterio.
- **No se midieron** 6.400 secciones con K=80 ni 10.000 con K=125 (80 secciones por distrito, como el caso anterior): se cortaron por el tope de tiempo de esta medición.
- **El tiempo de M04 no es una función suave de N y K.** A unas 80 secciones por distrito (la proporción de los territorios reales): 256 secciones y K=3: 1,2 s; 484 secciones y K=6: 1,3 s; 900 secciones y K=11: 2,7 s; 1.600 secciones y K=20: 4,9 s; 2.500 secciones y K=31: 10,7 s; 3.136 secciones y K=39: 14,4 s; 4.096 secciones y K=51: 607,3 s, mapa inválido: 48 de 51 distritos en tolerancia. Con otro K en el mismo N el tiempo vuelve a segundos (4.096 secciones: K=8, 25 y 40 en 4,5 a 4,6 s). La frontera entre segundos y minutos no sale de N y K.
- **Las rejillas regulares son el caso fácil.** Álava (240 secciones) tarda en M04 (19,1 s) más que la rejilla de 4.096 secciones con K=8 (4,6 s). El tiempo de un territorio real puede ser varias veces el de una rejilla del mismo tamaño.

### Tendencia ajustada

`python motor/herramientas/tiempos_motor.py ajustar --modulo M04 [--solo reales|sinteticas] [--n-min N]` ajusta por mínimos cuadrados una potencia en N, una potencia en N y K y una recta en ln N, y mide el error en tiempo (no en logaritmo). Las rejillas sin mapa válido no son puntos.

| Paso | Datos | Puntos | Modelo | Forma | Error medio | Error máximo |
|---|---|---|---|---|---|---|
| M04 | territorios reales | 14 | potencia_N | t = 0,455·N^0,50 | 70 % | 174 % |
| M04 | territorios reales | 14 | potencia_N_K | t = 42,1·N^-0,51·K^1,07 | 57 % | 115 % |
| M04 | territorios reales | 14 | lineal_logN | t = -72,64 + 15,16·ln N | 209 % | 500 % |
| M05 | territorios reales | 14 | potencia_N | t = 0,47·N^0,33 | 29 % | 69 % |
| M05 | territorios reales | 14 | potencia_N_K | t = 1,96·N^0,01·K^0,34 | 28 % | 69 % |
| M05 | territorios reales | 14 | lineal_logN | t = -1,90 + 1,01·ln N | 40 % | 87 % |
| M04 | rejillas con N ≥ 900 | 13 | potencia_N | t = 0,025·N^0,69 | 34 % | 70 % |
| M04 | rejillas con N ≥ 900 | 13 | potencia_N_K | t = 0,0309·N^0,55·K^0,30 | 30 % | 96 % |
| M04 | rejillas con N ≥ 900 | 13 | lineal_logN | t = -29,06 + 4,60·ln N | 37 % | 104 % |
| M05 | rejillas con N ≥ 900 | 13 | potencia_N | t = 0,0823·N^0,41 | 8 % | 29 % |
| M05 | rejillas con N ≥ 900 | 13 | potencia_N_K | t = 0,0816·N^0,42·K^-0,01 | 8 % | 28 % |
| M05 | rejillas con N ≥ 900 | 13 | lineal_logN | t = -5,88 + 1,04·ln N | 13 % | 38 % |

**Conclusión del ajuste.**

- **M05: potencia en N.** Es el mejor modelo con los dos conjuntos: t = 0,0823·N^0,41 en rejillas (error medio 8 %, máximo 29 %) y t = 0,47·N^0,33 en territorios reales (error medio 29 %): crece como N elevado a 0,3-0,4 (menos que linealmente) y la recta en ln N queda peor en ambos. K no mejora el ajuste (exponente -0,01 en rejillas). Con N=10.000 el modelo da 3,7 s frente a los 4,3 s medidos (dentro de lo medido).
- **M04: ningún modelo sirve.** Con los territorios reales el error medio es de 57 % o más y el máximo de 115 % o más; con las rejillas con mapa válido, la mejor potencia (0,025·N^0,69) falla un 34 % de media y un 70 % como máximo, y para 4.096 secciones con K=51 daría 7,6 s cuando esa rejilla tardó 607,3 s y no dio un mapa válido. M04 no se estima: se mide en cada territorio.
- **Por eso la viabilidad de arriba es medida, no ajustada.** `ajustar --predecir N K` devuelve «fuera de lo medido» para cualquier N o K fuera del rango de los datos.

## Qué no dicen estas cifras

- **Un solo equipo y una sola pasada.** No son un presupuesto de CI: los jobs de la P00 corren en runners de GitHub, con otro procesador.
- **Faltan los territorios más grandes:** Madrid (K=59), Barcelona (K=50), Valencia (K=23) y Málaga (K=15; en la auditoría, M04 de unos 190 s de reloj), y todas las comunidades autónomas. Con las fuentes locales solo se miden los contratos de 2025; los de 2023 y 2024 necesitan R2.
- **El motor medido es el canónico** (M05 7.4.4, `DDD_OPTIMIZATION_ALGORITHM=Canónico`). No se midieron GerryChain ni Deslinde (cadenas y exacto): su coste está en `.claude/rules/diagnostico-local.md` y en el informe de la auditoría (a3); con pandas 3 el M05 canónico no corre (falla cerrado).
- **Las rejillas no tienen la dificultad de un territorio real** (municipios de tamaño parejo, sin enclaves, exenciones ni islas): sirven para ver cómo crece el coste cuando nada se complica, no para predecir un territorio.

## Reproducir

```bash
# pila con OR-Tools y en una copia de trabajo (la batería escribe en motor/inputs y en .cache)
/tmp/venv311_exacto/bin/python motor/herramientas/medir_escala_motor.py reales --out /tmp/med --territorios nac01 nac22 nac42
/tmp/venv311_exacto/bin/python motor/herramientas/medir_escala_motor.py sinteticas --out /tmp/med --lados 30 40 50 --k 11 20 31
python motor/herramientas/tiempos_motor.py generar --resultados /tmp/med/motor/7.4.4 --metrica cpu --sinteticas /tmp/med/sinteticas.json \
    --equipo "..." --fecha AAAA-MM-DD --fuentes "..." --salida documentacion/tiempos_motor_referencia.json
python motor/herramientas/tiempos_motor.py tabla        # la tabla de arriba, entre las marcas
python motor/herramientas/tiempos_motor.py comprobar --resultados /tmp/med/motor/7.4.4
```

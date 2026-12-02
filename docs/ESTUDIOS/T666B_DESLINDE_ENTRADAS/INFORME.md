# T-666b · PR-1 · Deslinde 1.5: entradas con código (D-266 punto 1)

Fecha: 2026-12-02. Base: `main` e102ee15. Montaje C de T-666 (`../T666_DESLINDE_FORMACION_GLOBAL/comparacion/`).
No se ha lanzado ningún workflow.

## Qué hace
| código | dónde | tratamiento |
|---|---|---|
| `ENTRADA_POBLACION_FALTA` | M04 7.8.0, antes de formar | para (sección sin nodo, o nodo sin población entera ≥ 0); antes la formación global daba 0 a un nodo sin `pop` y descartaba en silencio una sección sin nodo |
| `ENTRADA_SIN_GEOMETRIA` | M04 7.8.0 | para (nodo sin sección, o geometría nula o vacía) |
| `ENTRADA_MUNICIPIO_NO_CONEXO` | M04 7.8.0 | se repara solo con los enlaces declarados (P30), que ya son aristas del grafo; si sigue partido, para |
| `ENTRADA_CODIGO_CAMBIADO` | M01 7.3.0 | sección de la población sin geometría: solo la renombra una fila 1:1 de la tabla oficial declarada (`io.input.population_cip.code_equivalence`, sha256 comprobado); si no, para como antes (`POPULATION_WITHOUT_GEOMETRY`), ahora con el código |
| `ENTRADA_HUECO` (P31) | M02 7.5.0 | normalización geométrica con una tolerancia única (`deslinde.entradas.TOLERANCIA_HUECO_M`); **sin activar** (ver abajo) |

Las reglas están en `paquetes/deslinde/src/deslinde/entradas.py` (funciones puras). M01, M02 y M04 solo las llaman.

## P31: medición de la tolerancia de 1.000 m
Criterio (planificador, D-268): se activa solo si, medida en las 52 provincias y las 19 comunidades, las adyacencias
nuevas que crea son exactamente los huecos declarados hoy. Método (`medir_huecos_p31.py`): se quitan del grafo M02 las
aristas `cartographic_gap` declaradas, se aplica `normalizar_huecos` y se comparan las aristas nuevas con las declaradas.

| ámbito | medidos | resultado con 1.000 m |
|---|---|---|
| provincias (nac01-nac52) | 52 de 52 | nac09 (Burgos): 2 nuevas = las 2 declaradas (621 y 759 m); las otras 51: 0 |
| comunidades | 4 de 19 (aut01, aut02, aut07, aut11) | aut07 (Castilla y León): 2 nuevas = las 2 declaradas (622 y 758 m); las otras 3: 0 |

Las otras 15 comunidades usan los seccionados INE 2023 y 2024. Desde la sesión cloud no se pueden bajar: el INE sirve
su certificado sin el intermedio de la FNMT, y el host que lo publica (`www.cert.fnmt.es`) está bloqueado por la red
del entorno. Hasta medirlas, la tolerancia queda sin activar y M02 da la salida de 7.4.0 byte a byte.

## Igual que `main` (criterio de aceptación)
Montaje C, M01-M05 desde cero en dos `git worktree` (`main` e102ee15 y la rama), mismas entradas
(`LINEA_BASE.json`: seccionado `55c9da7e…`, 65034 normalizado `697ca774…`, contratos con su sha256), `PYTHONHASHSEED=0`.
**Resultado: 52 de 52 iguales** (huellas de formación y de optimización), Madrid incluida
(`huellas_rama.csv`; la validación de entradas imprime «entradas válidas» en las 52). Tiempo de M04: la validación añade de 0 a 5 s
(Barcelona, la mayor diferencia); las diferencias negativas, de hasta −29 s en Madrid, son ruido de carga de la máquina.

Entorno de esta medición (guardado en `LINEA_BASE.json`, clave `medicion_t666b`): Python 3.11, GEOS 3.13.1,
shapely 2.1.1, numpy 2.4.6, pandas 2.3.2, geopandas 1.1.1, pyogrio 0.11.1, GDAL 3.10.3, OR-Tools 9.14.6206. T-666 no
registró el suyo. Con este entorno, `main` reproduce `LINEA_BASE.json` en 50 de 52
provincias. Badajoz (nac06) y Pontevedra (nac36) dan otra huella ya en `main`, con el mismo código y el mismo contrato
2026, y de forma determinista. Es un efecto del entorno geométrico, no del código. Por eso la rama se compara con `main`
en el mismo entorno.

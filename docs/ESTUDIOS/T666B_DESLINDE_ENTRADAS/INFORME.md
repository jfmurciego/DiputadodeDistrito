# T-666b · PR-1 · Deslinde 1.5: entradas con código (D-266 punto 1)

Fecha: 2026-12-02. Base: `main` e102ee15. Montaje C de T-666 (`../T666_DESLINDE_FORMACION_GLOBAL/comparacion/`).
No se ha lanzado ningún workflow.

## Qué hace
| código | dónde | tratamiento |
|---|---|---|
| `ENTRADA_POBLACION_FALTA` | M04 7.8.0, antes de formar | para (sección sin nodo, o nodo sin población entera ≥ 0); antes la formación global daba 0 a un nodo sin `pop` y descartaba en silencio una sección sin nodo |
| `ENTRADA_SIN_GEOMETRIA` | M04 7.8.0 | para (nodo sin sección, o geometría nula o vacía) |
| `ENTRADA_MUNICIPIO_NO_CONEXO` | M04 7.8.0 | se repara solo con los enlaces declarados (P30), que ya son aristas del grafo; si sigue partido, para |
| `ENTRADA_CODIGO_CAMBIADO` | regla en Deslinde (`reconciliar_codigos`) | sección de la población sin geometría: solo la renombra una fila 1:1 de una tabla oficial con fuente y sha256; si no, para. **Sin conectar a M01** (ver abajo) |
| `ENTRADA_HUECO` (P31) | regla en Deslinde (`normalizar_huecos`) | normalización geométrica con una tolerancia única (`TOLERANCIA_HUECO_M`); **sin activar ni conectar a M02** (T-666c) |

Las reglas están en `paquetes/deslinde/src/deslinde/entradas.py`. M04 llama a `validar`.

Por qué M01 y M02 no cambian en esta PR: la identidad de la preparación pre-M04 incluye el blob de M01, M02 y M03
(`herramientas/_resolver_ejecucion_completa_core.py`, `_pre_m04_implementation_binding`). Tocarlos invalida la
preparación territorial de todos los territorios, como mostró `test_reanudacion_m08_huerfano` (Ceuta). Hoy ningún contrato
declara tabla de equivalencias y la tolerancia de P31 no está activada, así que conectar las dos reglas costaría una
re-preparación general sin efecto en ningún mapa. La conexión va con la activación de P31 (T-666c), en una sola
invalidación.

## P31: medición de la tolerancia de 1.000 m
Criterio (planificador, D-268): se activa solo si, medida en las 52 provincias y las 19 comunidades, las adyacencias
nuevas que crea son exactamente los huecos declarados hoy. Método (`medir_huecos_p31.py`, resultado en
`p31_tolerancia_1000.csv`): se quitan del grafo M02 las aristas `cartographic_gap` declaradas, se aplica
`normalizar_huecos` (solo en territorios continentales sin particiones físicas) y se comparan las aristas nuevas con
las declaradas.

| ámbito | medidos | resultado con 1.000 m |
|---|---|---|
| provincias (nac01-nac52) | 52 de 52 | nac09 (Burgos): 2 nuevas = las 2 declaradas (621 y 759 m); las otras 51: 0 |
| comunidades | 4 de 19 (aut01, aut02, aut07, aut11) | aut07 (Castilla y León): 2 nuevas = las 2 declaradas (622 y 758 m); las otras 3: 0 |

Las otras 15 comunidades usan los seccionados INE 2023 y 2024. Desde la sesión cloud no se pueden bajar: el INE sirve
su certificado sin el intermedio de la FNMT, y el host que lo publica (`www.cert.fnmt.es`) está bloqueado por la red
del entorno. Hasta medirlas, la tolerancia queda sin activar (T-666c).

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

## Validación de entradas fuera de las 52 (revisión de #1245)
`validar_entradas` para M04 ante cualquier defecto, así que se ha pasado también por las comunidades que se pueden
montar en la nube (M01-M03 con el código de `main` y el contrato `_2025`; en Extremadura, más
`herramientas/preparar_unidades_internas.py`):

| territorio | secciones | municipios (o unidades) | resultado |
|---|---|---|---|
| aut01 Andalucía | 6.029 | 785 | entradas válidas |
| aut02 Aragón | 1.463 | 731 | entradas válidas |
| aut07 Castilla y León | 3.506 | 2.248 | entradas válidas |
| aut11 Extremadura (unidades internas) | 964 | 521 | entradas válidas |

Las otras 15 comunidades y los 49 contratos `congreso350_*` usan el seccionado INE 2023 o 2024, que no se puede bajar
desde la nube (ver P31). Quedan para T-666c, con el espejo del Mac del propietario.


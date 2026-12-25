# Ejemplo ejecutable: Soria (M01 → M03) con los datos del repositorio

**Versión del documento:** 1.0.0 — 2026-12-18 (M-A2-07)

Un tercero reproduce aquí, con solo este repositorio, la preparación de la base territorial de la provincia de Soria
(218 secciones, 90.183 habitantes en 2025): M01 (secciones y población), M02 (adyacencias) y M03 (grafo). Sin red, sin R2 y sin
escribir en el repositorio: se trabaja en una copia de esta carpeta en un directorio temporal. Unos 3 s.

## Qué hay

| Fichero | Qué es |
|---|---|
| `datos/seccionado_soria_2025.zip` | Los 218 registros con CPRO 42 del seccionado INE 2025 (`motor/inputs/seccionado_2025.zip`, sha256 `55c9da7e34d3bb3cb725400c35b58e72f4db2ea8321ef91237a89e708d2dbcc4`), copiados byte a byte. ETRS89 / UTM 30N (EPSG:25830). |
| `datos/poblacion_soria_2025.csv` | Las filas literales del padrón INE 65034 (`motor/inputs/65034.csv.zip`, sha256 `91d3ff9a90bac1c06e26df97179daa325b65fa77c9209879d6a40333b17057f3`) de esas secciones con Sexo «Total» y Edad «Todas las edades», periodos 2021-2025 (1.090 filas). Separador TAB, como la fuente. |
| `datos/procedencia.json` | Fuentes, regla de selección y sha256 de cada fichero del extracto (y de cada miembro del ZIP). |
| `contrato_soria_2025.yaml` | Parte del contrato real de Soria (`motor/territorios/nac42/config/nac42_2025.yaml`): lo que leen M01-M03, con los mismos criterios (`contact`, 1,0 m de frontera mínima, EPSG:3035). Sin K, límites ni autorización: no es un contrato de producción. |
| `extraer_ejemplo.py` | Saca `datos/` de las fuentes oficiales y comprueba que coincide (biblioteca estándar; no descarga nada). |

El contrato real no corre con las entradas de `motor/inputs/` (declara fuentes preparadas aparte y `sep: ;`, y el padrón nacional lleva
TAB y filas de totales sin sección). Este contrato declara `sep` TAB, la clave `Secciones` y el extracto: es lo que M01 necesita para leerlas.

## Reproducir M01 → M03

Con Python 3.11 y `operacion/requirements.lock` instalado (`python -m pip install -r operacion/requirements.lock`), desde la raíz del repositorio:

```bash
T=$(mktemp -d)
cp -r motor/ejemplos/soria_2025 "$T/ej"
python motor/modulos/01_preparar_base_territorial.py --params "$T/ej/contrato_soria_2025.yaml"
python motor/modulos/02_construir_adyacencias.py --params "$T/ej/contrato_soria_2025.yaml"
python motor/modulos/03_construir_grafo.py --params "$T/ej/contrato_soria_2025.yaml"
```

Cada módulo debe terminar con `OK`: `rows=218`, `edges=572 geometric=572 bridges=0 gaps_p31=0` y `nodes=218 edges=572 isolated=0`.
Las salidas quedan en `$T/ej/salida/`. Compara su CONTENIDO con estas huellas:

```bash
cd "$T/ej/salida"
unzip -p nac42_2025_m01_secciones_poblacion.geojson.zip | sha256sum   # GeoJSON de M01
sha256sum nac42_2025_m02_adyacencias.jsonl nac42_2025_m03_grafo.json  # M02 y M03
```

| Salida | sha256 esperado |
|---|---|
| M01, GeoJSON (dentro del ZIP) | `5d05711bb7c8f27279a0ef27652fc6dd996f3347ff3dd37356f85d93743b2689` |
| M02, `nac42_2025_m02_adyacencias.jsonl` | `a3932bec759bea57f7467009fc9b0896ad7dc84c625eeda4bc58cac184bca5a9` |
| M03, `nac42_2025_m03_grafo.json` | `6d1aa485d714904c467cf3645a7ab774925ffc8f207610ec558031baa436729d` |

- **Se compara el contenido, no el ZIP de M01.** M01 guarda en el ZIP la fecha del fichero temporal, así que sus bytes cambian entre
  ejecuciones; el GeoJSON de dentro no (H-A2-02). El nombre de la capa del GeoJSON sale del nombre de la salida, que aquí es el del contrato real.
- **Versiones.** Las huellas son las de `operacion/requirements.lock` (shapely 2.1.1 con GEOS 3.13.1, pyogrio 0.11.1 con GDAL 3.10.3,
  pyproj 3.7.2, numpy 2.4.6); las mismas tres huellas salen con GDAL 3.12.4, pyogrio 0.13.0, geopandas 1.1.4 y pandas 3.0.5 (con GEOS 3.13.1). Con
  otro GEOS o GDAL el texto de las coordenadas del GeoJSON o la longitud compartida de M02 podrían diferir en los últimos decimales: compara
  entonces nodos, aristas y población (218, 572, 90.183).
- **`POP_2023`.** El campo de población se llama así en los contratos de Congreso, pero aquí contiene el padrón de 2025 (`population_year: 2025`).
- Las tres huellas coinciden con las que obtuvo la auditoría del 18-12 por su cuenta (prefijos `a3932bec`, `6d1aa485`, `5d05711b`).

## Comprobar que el extracto sale de las fuentes oficiales

```bash
python motor/ejemplos/soria_2025/extraer_ejemplo.py verificar
```

Comprueba los sha256 de `datos/`, verifica las partes y las fuentes completas de `motor/inputs/partes/` (si `motor/inputs/seccionado_2025.zip` y
`65034.csv.zip` no están, las reconstruye en un directorio temporal; nunca escribe en `motor/inputs/`), vuelve a sacar el extracto y exige que
sea idéntico byte a byte. Tarda unos 15 s (lee 1,6 GB de padrón) y no cabe en la CI, que no lleva `motor/inputs/`. Para regenerar `datos/` en otro
directorio: `python motor/ejemplos/soria_2025/extraer_ejemplo.py extraer --salida DIR`.

## Qué cubre y qué no

- Cubre el camino M01-M03 de una provincia continental con las fuentes nacionales del repositorio. Lo prueba `pruebas/tests/test_ejemplo_soria_m01_m03.py`
  (dos ejecuciones con `PYTHONHASHSEED` distinto, mismas huellas; el extracto íntegro).
- No cubre M04-M06 ni provincias con islas o puentes, ni sustituye la preparación de producción (P10 y el contrato de `motor/territorios/`).
- Si cambian M01-M03, sus criterios o las versiones fijadas, las huellas de este ejemplo cambian: es lo que se busca. Actualízalas con la PR
  que las cambia, tras comprobar que el cambio es el esperado.

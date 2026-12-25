# Reproducción por un tercero

**Versión:** 1.2.0  
**Fecha:** 2026-12-18  
**Estado:** candidato; el paquete de fuentes se puede bajar y verificar, y las dos entradas que lee M01 se pueden reconstruir con solo fuentes públicas y compararse bit a bit con el contrato; pero los mapas publicados todavía no se reproducen bit a bit (ver «Estado real»)  
**Anterior:** archivo/legacy/docs/REPRODUCCION_POR_TERCEROS_v1.1.0_20261218.md  
**Cambios 1.2.0:** nueva sección «Reconstruir las entradas de M01 desde fuentes públicas» (herramienta `motor/herramientas/reconstruir_paquete_fuentes.py`, M-A1-15) y lo que sigue sin poder hacerse (el sha256 del paquete completo). Texto a revisar por el propietario.  
**Cambios 1.1.0:** los pasos usan lo que hay: el release público `fuente-paquete-referencia-2025`, el subcomando `reproducir` de la herramienta (verifica el paquete y diagnostica) y las carpetas actuales (`motor/`, `operacion/`, `pruebas/`, `documentacion/`, `archivo/`); se corrige dónde van las entradas (`motor/inputs`, y no la carpeta `inputs` de cada territorio); tabla de los territorios de referencia; estado real. Las rutas de esta guía las vigila `pruebas/tests/test_reproduccion_rutas_vivas.py`.  
**Motivo:** auditoría del 18-12-2026 (hallazgos H-A9GOB-01, H-A9GOB-02 y H-A1-01): la guía 1.0.0 no se podía seguir (rutas anteriores a la mudanza, entradas en una carpeta equivocada, paquete «pendiente» cuando ya estaba publicado); la 1.1.0 seguía sin dar a un tercero un camino para los territorios sin paquete público.

## Qué se promete

Quien no es el autor puede regenerar un territorio desde cero y comparar sus resultados con **las huellas publicadas**. Se comparan tres:

1. `huella_resultado` del P30 (la competición que elige el plan ganador).
2. `motor2_fingerprint` (el código del motor que lo produjo).
3. El sha256 del GeoJSON del M06 (el producto territorial). El ZIP no sirve: lleva fecha y cambia de hash en cada ejecución.

Dos órdenes dicen qué debe salir y si el paquete de fuentes es el bueno, sin red ni secretos:

```bash
python3 motor/herramientas/reproduccion_tercero.py esperado nac51
python3 motor/herramientas/reproduccion_tercero.py reproducir nac51 --paquete paquete_nac51_2025_eef35f4b8441.zip
```

`esperado` da el commit con el que se generó el mapa publicado, el contrato, la identidad del paquete de fuentes y las tres huellas. `reproducir` verifica el paquete que has bajado, comprueba que sus entradas están donde el contrato las busca y, si algo no coincide, dice la causa.

## Estado real (18-12-2026)

Lo que sí se puede hacer hoy: bajar el paquete público, verificarlo, colocar las entradas, ejecutar M01 a M06 y el P30 y medir las tres huellas. Lo que **todavía no** se puede: obtener las huellas publicadas.

- Los mapas publicados de los 52 territorios del Congreso se generaron en commits del 15 y 16 de noviembre de 2026, anteriores a la mudanza de carpetas del 7 de diciembre. En esos commits no existen ni `motor/`, ni `operacion/`, ni esta herramienta.
- Los paquetes públicos (release `fuente-paquete-referencia-2025`, publicado el 14-12-2026, solo Huesca y Ceuta) se adquirieron los días 2 y 3 de diciembre y **no son los paquetes con los que se generaron esos mapas**: cambian el manifiesto, el seccionado (el contrato del commit de origen leía el fichero de seccionado de 2023; el vigente, el de 2025) y la población. Por eso `reproducir` con el paquete público sale con 1 y la causa `PAQUETE_NO_ES_EL_DE_LA_GENERACION`, y `comprobar` da `REPRODUCCION_DISTINTA`.
- Ensayo de la auditoría (nac51, Ceuta, sin Docker, con los mismos paquetes de Python que `operacion/requirements.lock`): M01 a M06 sin error en un minuto y P30 con el mismo ganador que el publicado (`canonico`); las tres huellas salen distintas. Comparado con el producto M06 publicado, la geometría de los distritos es idéntica y solo cambia la población (83.567 habitantes frente a 83.052).
- Los pasos con Docker no se han ejecutado de principio a fin en una máquina limpia.
- Falta decidir si se publican los paquetes originales de cada mapa o se regeneran Huesca y Ceuta con el paquete público. Hasta entonces, lo que puede comprobar un tercero es la integridad del paquete (`reproducir --solo-integridad`) y que el motor corre con él.

## Territorios de referencia

Tabla leída de `esperado` (commit y manifiesto de la generación) y de los contratos (`package_sha256`, habitantes). Los sha256 van abreviados a 12 cifras.

| Territorio | Commit de origen | Fecha del commit (UTC) | Carpetas en ese commit | Manifiesto de la generación | Paquete de la generación (habitantes) | Paquete público (habitantes) |
|---|---|---|---|---|---|---|
| nac22 Huesca (2 distritos) | `a09c0965206d` | 2026-11-16 00:04 | anteriores a la mudanza <!-- historico --> | `36b9f1151b7b` | `25a2511f8065` (226.878) | `116c720b20d4` (230.087); manifest.json `25ecf264c8b6` |
| nac51 Ceuta (1 distrito) | `805b3eea3b6e` | 2026-11-16 03:52 | anteriores a la mudanza <!-- historico --> | `221a9569285f` | `d630d12a0e09` (83.052) | `eef35f4b8441` (83.567); manifest.json `4fde83dd8fce` |

El «manifiesto de la generación» es el sha256 del `manifest.json` del paquete usado (`fuentes_source_manifest_sha256` de `esperado`). `reproducir` calcula el del paquete que has bajado y lo compara con él.

Carpetas en el commit de origen: la raíz tenía `Dockerfile`, `ddd-local.sh`, `procedimiento.sh` y los `requirements*.lock`, y las carpetas `docs`, `tests`, `herramientas`, `modulos`, `ddd_core`, `territorios`, `configuracion`, `orchestracion` e `inputs`, sin `motor/` ni `operacion/`. <!-- historico --> <!-- mudanza:vieja -->

Carpetas actuales: `documentacion/` (antes `docs`), `pruebas/tests/` (antes `tests`), `motor/` (el código, los contratos y `motor/inputs`), `operacion/` (Docker y lanzadores), `datos/`, `web/` y `archivo/` (lo histórico). El mapa completo del traslado está en `motor/herramientas/mudanza_mapa.json`.

## Reconstruir las entradas de M01 desde fuentes públicas

_Texto a revisar por el propietario (redactado por la auditoría del 18-12-2026)._

Para un territorio con contrato (`motor/territorios/<t>/config/<t>_2025.yaml`) cuyo seccionado se generó desde el 1-11-2026 (la búsqueda de la fecha del `.dbf` empieza ahí; con un contrato anterior, indica la fecha con `--fecha-dbf AAAA-MM-DD` o la búsqueda no puede dar con ella), con solo este repositorio y la red hacia GitHub, se pueden rehacer las dos entradas que lee M01 (`65034.csv.zip` y `seccionado_2025.zip`) y comprobar si su sha256 es el que el contrato registra (`generation_state.source_inputs`):

```bash
pip install -r operacion/requirements.lock        # o la imagen de operacion/Dockerfile
python3 motor/herramientas/reconstruir_paquete_fuentes.py verificar nac42
python3 motor/herramientas/reconstruir_paquete_fuentes.py reconstruir nac42 --salida /tmp/nac42
```

- **De dónde sale cada entrada.** El padrón, de `motor/inputs/partes` (cada parte contra `MANIFEST_PARTES.sha256` y el conjunto contra `MANIFEST.sha256`), filtrado con la misma función que usa la adquisición de P10. El seccionado, de las páginas OGC del INE guardadas en los releases públicos `fuente-ine-ogc-secciones-<edición>` (solo GET; cada una contra el sha256 de `motor/orchestracion/espejo_ine_ogc_secciones.json`). Si una huella no casa, falta una parte o una pieza no está en el índice, la herramienta se detiene (salida 2): nunca recurre al INE en vivo.
- **Qué dice.** Por entrada: `COINCIDE` o `DIFIERE` (con el sha256 esperado, el obtenido y la causa probable), y el recuento de secciones y de población frente a `validation.source_baseline`. Sale con 0 solo si todo coincide; con 1 si algo difiere. `reconstruir` no escribe en el repositorio (se niega a hacerlo) y deja `reconstruccion.json` con las fuentes usadas, sus huellas y las versiones de GDAL y de las librerías.
- **Medido el 18-12-2026** (Python 3.11 con `operacion/requirements.lock`, 4 CPU, 28-54 s por territorio): Soria (nac42, 218 secciones), Teruel (nac44, 284), Baleares (nac07, 674; islas y puentes) y Ceuta (nac51, 56) dan las dos entradas idénticas bit a bit a las del contrato y el mismo recuento que `source_baseline`. El `.dbf` del seccionado lleva en su cabecera la fecha del día en que se escribió (la pone GDAL): la herramienta la recupera probando fechas hasta que el sha256 coincide (era 2026-12-03 en Soria, Teruel y Ceuta, y 2026-12-02 en Baleares) y la anota en `reconstruccion.json`.
- **Lo que NO da.** El `package_sha256` del contrato es el del paquete completo (`prepared_sources.zip`), que además de esas dos entradas lleva el padrón crudo y la evidencia de la ejecución original (en el paquete público de Ceuta: la fecha de adquisición de cada fuente y rutas del runner de Actions). Esa evidencia no está en el repositorio, así que ese sha256 no se puede rehacer con fuentes públicas; la herramienta lo muestra como `NO VERIFICABLE`, con los recibos de la evidencia (los runs que llevan ese `package_sha256`) y la última generación registrada, donde están sus huellas. Para comprobarlo hace falta el paquete original (paso 3).
- **Para ejecutar M01 con el contrato real** colócalas en `motor/inputs` de un clon desechable (los contratos las leen de ahí; el padrón nacional de las partes tiene otro formato y la herramienta, que lo vuelve a leer, se detendría).

## Pasos

Territorio de ejemplo: **nac51 (Ceuta, 1 distrito, 56 secciones)**, el más pequeño. Para Huesca, cambia `nac51` por `nac22` y el nombre del paquete por `paquete_nac22_2025_116c720b20d4.zip`.

1. **Clonar `main`.** La herramienta y esta guía solo existen en el código actual.
   ```bash
   git clone https://github.com/jfmurciego/DiputadodeDistrito && cd DiputadodeDistrito
   ```
   Para ver también el código con el que se generó un mapa hay que situarse en el `commit` de `esperado`; en ese commit las rutas son las anteriores a la mudanza (ver la tabla) y no existe `reproducir`: úsalo desde `main`.
2. **Construir el entorno fijado.** Solo hace falta Docker. La imagen fija Python 3.11.13 y las versiones de `operacion/requirements.lock`; con otro Python o GEOS las huellas pueden cambiar (se vio en nac06 y nac36).
   ```bash
   docker build -f operacion/Dockerfile -t ddd-local:1.0 .
   ```
   `./operacion/ddd-local.sh construir` hace lo mismo.
3. **Bajar el paquete de fuentes** del release público y comprobarlo:
   ```bash
   curl -L -O https://github.com/jfmurciego/DiputadodeDistrito/releases/download/fuente-paquete-referencia-2025/paquete_nac51_2025_eef35f4b8441.zip
   curl -L -O https://github.com/jfmurciego/DiputadodeDistrito/releases/download/fuente-paquete-referencia-2025/SHA256SUMS
   python3 motor/herramientas/reproduccion_tercero.py reproducir nac51 --paquete paquete_nac51_2025_eef35f4b8441.zip
   ```
   `reproducir` lee el contrato con PyYAML (`pip install pyyaml`, o ejecútalo en la imagen: `docker run --rm -v "$PWD:/app" -w /app --entrypoint python ddd-local:1.0 motor/herramientas/reproduccion_tercero.py reproducir nac51 --paquete <zip>`). Comprueba, por este orden: el zip contra `SHA256SUMS`; el `manifest.json` contra el contrato (territorio, edición, año de población y de seccionado); `prepared_sources.zip` contra el sha256 del manifiesto y el `package_sha256` del contrato; cada entrada del paquete contra la que declara el contrato; que las entradas estén donde el contrato las busca; y que el paquete sea el de la generación publicada. Cada fallo sale con su código (`SHA_DISTINTO`, `FICHERO_AUSENTE`, `IDENTIDAD_DISTINTA`, `PAQUETE_DISTINTO_DEL_CONTRATO`, `PAQUETE_NO_ES_EL_DE_LA_GENERACION`) y la causa. Sale con 0 si todo coincide, 1 si hay alguna discrepancia y 2 si falta un dato.
4. **Colocar las entradas.** El paquete es un zip con `manifest.json` y `prepared_sources.zip`; las dos entradas que lee el motor, `65034.csv.zip` (población INE 65034) y `seccionado_2025.zip` (seccionado censal), están en `materialized/inputs/` de este último y **van a `motor/inputs`**: los contratos las resuelven contra `motor/` (`project_root`), no contra `motor/territorios/<t>/`. Si faltan, `reproducir` imprime las órdenes exactas; son estas:
   ```bash
   unzip -o paquete_nac51_2025_eef35f4b8441.zip -d paquete_nac51_2025_eef35f4b8441
   unzip -j -o paquete_nac51_2025_eef35f4b8441/prepared_sources.zip materialized/inputs/65034.csv.zip materialized/inputs/seccionado_2025.zip -d motor/inputs
   ```
   No extraigas el resto de `prepared_sources.zip`: trae 1,98 GB de población sin comprimir que el motor no lee. Repite `reproducir`: sin errores imprime `PAQUETE_OK` y los comandos del siguiente paso. Con el paquete público de hoy saldrá con 1 por `PAQUETE_NO_ES_EL_DE_LA_GENERACION` (ver «Estado real»); para ensayar el motor igualmente, añade `--solo-integridad`.
   El insumo nacional que reconstruye `reconstruir_fuentes.sh` (en la carpeta `partes` de `motor/inputs`) **no sirve** a estos contratos: su CSV va separado por tabuladores y el contrato exige `;`.
5. **Ejecutar M01 a M06** con el contrato del territorio:
   ```bash
   docker run --rm -v "$PWD:/app" -w /app -e DDD_PARAMS=motor/territorios/nac51/config/nac51_2025.yaml \
     -e DDD_RUN_ID=repro-nac51 -e DDD_FROM_STAGE=M01 -e DDD_TO_STAGE=M06 ddd-local:1.0
   ```
6. **Competición P30** (la que elige el plan publicado; exige `PYTHONHASHSEED=0`) y, si el ganador no es el canónico, rehacer M06 con el plan ganador, como hace P20 en el job `m06`:
   ```bash
   docker run --rm -v "$PWD:/app" -w /app -e PYTHONHASHSEED=0 -e DDD_RUN_ID=repro-nac51 --entrypoint python ddd-local:1.0 \
     -m ddd_motor2.produccion competir --params motor/territorios/nac51/config/nac51_2025.yaml \
     --runs-dir motor/territorios/nac51/resultados/ejecuciones/repro-nac51
   ```
   Con `rehacer_m06: true` en `p30_motor2/P30.json`, repetir el paso 5 con `DDD_FROM_STAGE=M06` y `DDD_TO_STAGE=M06`, y ejecutar `... -m ddd_motor2.produccion verificar` con los mismos argumentos.
7. **Comparar:**
   ```bash
   python3 motor/herramientas/reproduccion_tercero.py comprobar nac51 \
     --runs-dir motor/territorios/nac51/resultados/ejecuciones/repro-nac51 \
     --m06 motor/territorios/nac51/.cache/ddd/preparacion/nac51_2025/nac51_2025_m06_distritos.geojson.zip
   ```
   Imprime `REPRODUCCION_OK` (código 0) o `REPRODUCCION_DISTINTA` (1). Si falta una medida sale con 2: nunca da por buena una huella que no ha medido.

## Lo que aún no se puede hacer sin ayuda

- **Reproducir las huellas publicadas** (ver «Estado real»): falta publicar los paquetes originales de cada mapa o regenerar los territorios de referencia con el paquete público. Es una decisión del propietario; el release lo crea `motor/herramientas/publicar_paquete_referencia.py`, con su autorización.
- **Territorios sin paquete público.** Solo Huesca y Ceuta lo tienen. El resto de paquetes completos están en el almacén privado y en artefactos de Actions que caducan; sus dos entradas de M01 sí se reconstruyen con fuentes públicas (sección anterior), pero el sha256 del paquete completo (`package_sha256`) no, porque incluye evidencia de la ejecución original. Falta decidir si se publica cada paquete original o se da por referencia la huella de las entradas (decisión del propietario).
- **Territorios con unidades internas, islas o partición física** (aut04, aut05, nac07, nac35, nac38) necesitan pasos adicionales; esta guía cubre los provinciales simples.
- `esperado` y `reproducir` solo conocen los 52 territorios del Congreso de `datos/abiertos/INDEX.json`; los autonómicos publicados no tienen aún esta comprobación.
- Las pruebas de estas herramientas están en `pruebas/tests/test_reproduccion_tercero.py` y `pruebas/tests/test_reproduccion_reproducir.py`; las rutas y órdenes de esta guía, en `pruebas/tests/test_reproduccion_rutas_vivas.py`.

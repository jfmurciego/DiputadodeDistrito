# Reproducción por un tercero

**Versión:** 1.0.0
**Fecha:** 2026-12-12
**Estado:** borrador; la parte de fuentes está pendiente (ver «Lo que aún no se puede hacer sin ayuda»)
**Anterior:** ninguna (fichero nuevo)

## Qué se promete

Quien no es el autor puede regenerar un territorio desde cero y obtener **las mismas huellas** que las publicadas. Se comparan tres:

1. `huella_resultado` del P30 (la competición que elige el plan ganador).
2. `motor2_fingerprint` (el código del motor que lo produjo).
3. El sha256 del GeoJSON del M06 (el producto territorial). El ZIP no sirve: lleva fecha y cambia de hash en cada ejecución.

Un solo comando dice qué debe salir, sin red ni secretos:

```bash
python3 motor/herramientas/reproduccion_tercero.py esperado nac22
```

Da el commit con el que se generó el mapa publicado, el contrato, la identidad del paquete de fuentes y las tres huellas.

## Pasos

Territorio de ejemplo: **nac22 (Huesca, 2 distritos)**. Para una prueba de humo, nac51 (Ceuta, 1 distrito).

1. **Clonar y situarse en el commit de origen.** El `commit` de `esperado` es el código con el que se generó el mapa. Un commit posterior puede dar otra huella del motor aunque el mapa sea el mismo (el motor se ha movido de sitio y ha subido de versión desde entonces).
   ```bash
   git clone https://github.com/jfmurciego/DiputadodeDistrito && cd DiputadodeDistrito
   git checkout <commit de «esperado»>
   ```
   Los mapas de los 52 territorios se generaron entre noviembre y diciembre de 2026, antes y después de la mudanza a `motor/` y `operacion/` (7-12-2026). Si el commit es anterior, las rutas de esta guía (`motor/…`, `operacion/…`) no existen en él: usa en ese commit las equivalentes, o regenera el territorio con un commit posterior y compara solo el sha256 del GeoJSON M06 (la huella del motor sí cambiará). Elegir como referencia territorios generados después de la mudanza evita el problema.
2. **Construir el entorno fijado.** Solo hace falta Docker. La imagen fija Python 3.11.13 y las versiones de `operacion/*.lock`; con otro Python o GEOS las huellas pueden cambiar (se vio en nac06 y nac36). El lanzador `./operacion/ddd-local.sh construir` hace lo mismo desde la versión 1.0.3; en commits anteriores no construía la imagen (`docker build .` sin `-f`), así que usa directamente
   ```bash
   docker build -f operacion/Dockerfile -t ddd-local:1.0 .
   ```
3. **Colocar las fuentes** del paquete cuyo identificador sale en `fuentes_source_manifest_sha256`: población INE 65034 y seccionado censal 2025 de la provincia, en `motor/territorios/<t>/inputs/`. Ver la sección siguiente.
4. **Ejecutar M01 a M06** con el contrato del territorio:
   ```bash
   docker run --rm -v "$PWD:/app" -w /app -e DDD_PARAMS=motor/territorios/nac22/config/nac22_2025.yaml \
     -e DDD_RUN_ID=repro-nac22 -e DDD_FROM_STAGE=M01 -e DDD_TO_STAGE=M06 ddd-local:1.0
   ```
5. **Competición P30** (la que elige el plan publicado; exige `PYTHONHASHSEED=0`) y, si el ganador no es el canónico, rehacer M06 con el plan ganador, como hace P20 en el job `m06`:
   ```bash
   docker run --rm -v "$PWD:/app" -w /app -e PYTHONHASHSEED=0 -e DDD_RUN_ID=repro-nac22 --entrypoint python ddd-local:1.0 \
     -m ddd_motor2.produccion competir --params motor/territorios/nac22/config/nac22_2025.yaml --runs-dir <carpeta del run>
   ```
   Con `rehacer_m06: true` en `p30_motor2/P30.json`, repetir el paso 4 con `DDD_FROM_STAGE=M06` y `DDD_TO_STAGE=M06`, y ejecutar `... -m ddd_motor2.produccion verificar` con los mismos argumentos.
6. **Comparar:**
   ```bash
   python3 motor/herramientas/reproduccion_tercero.py comprobar nac22 --runs-dir <carpeta del run> --m06 <ZIP M06>
   ```
   Imprime `REPRODUCCION_OK` (código 0) o `REPRODUCCION_DISTINTA` (1). Si falta una medida sale con 2: nunca da por buena una huella que no ha medido.

## Lo que aún no se puede hacer sin ayuda

- **Paso 3, fuentes.** El paquete de fuentes con el que se generó cada mapa vive hoy en el almacén privado (R2) y en artefactos de Actions que caducan a los 30 días. Públicas hay copias de las piezas del INE (releases `fuente-ine-ogc-secciones-2025` y el padrón 65034), pero falta la herramienta que las convierta en el paquete exacto y la comprobación de que su sha256 coincide con `fuentes_source_manifest_sha256`. Hasta entonces un tercero no puede cerrar el paso 3. Se propone publicar el paquete de cada territorio de referencia como release público con su sha256.
- **Los pasos 4 a 6 no se han ejecutado de principio a fin** en una máquina limpia. Solo está verificada la herramienta del paso 6 (pruebas en `pruebas/tests/test_reproduccion_tercero.py`) y la lectura de lo esperado, que funciona para los 52 territorios del Congreso. El ensayo en limpio queda a la espera de las fuentes y del permiso para lanzarlo.
- **Territorios con unidades internas, islas o partición física** (aut04, aut05, nac07, nac35, nac38) necesitan pasos adicionales; esta guía cubre los provinciales simples.

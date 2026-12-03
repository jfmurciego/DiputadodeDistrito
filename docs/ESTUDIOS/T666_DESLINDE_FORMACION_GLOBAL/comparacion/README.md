# Comparación main frente a la rama (criterio b de T-666)

Huella = sha256[:16] del GeoJSON descomprimido de la formación (`*_m04_semillas`) y de la optimización (`*_m05_distritos_optimizados`). Las dos se ejecutan con `PYTHONHASHSEED=0`.

Montaje de las entradas:
1. `bash inputs/partes/reconstruir_fuentes.sh`.
2. Se bajan `seccionado_2023.zip` y `seccionado_2024.zip` del INE a una carpeta. Su sha256 se comprueba contra `orchestracion/fuentes_r2.json`.
3. Se ejecuta `DDD_ESPEJO_DIR=<carpeta> python entradas2026.py <salida> nac01 … nac52`. Es la ruta `entradas_uno` de la batería, con el contrato `_2026`.
4. Al final se vuelve a ejecutar `reconstruir_fuentes.sh`, porque la batería deja en `inputs/` el recorte del último territorio.

Ejecución: `formacion_y_optimizacion.sh <raíz> <salida> <territorio>`, primero en `main` (05a24410) y después en la rama, con las mismas entradas. `juzgar_con_deslinde.py` juzga cada salida con el núcleo de reglas.

Resultado (`huellas_main_frente_a_rama.csv`): 48 de 48 iguales entre las provincias medibles.
- Madrid (nac28) y Málaga (nac29) cambian: en `main` fallan o son inválidas.
- La Rioja (nac26) y Toledo (nac45) fallan antes de la formación, en `main` y en la rama.

Frente a las huellas de T-521a, que usaron otro montaje (seccionado sintético y CSV 65034 normalizado), coinciden 22 y difieren 22. En esas 22, `main` y la rama son iguales entre sí, así que la diferencia es del montaje, no del código.
El tiempo de formación de la rama incluye el juicio con el núcleo de Deslinde (de 1 a 3 s) y, en Álava (nac01) y Murcia (nac30), la sonda de la optimización.

## Montaje C (estilo T-521a) y conciliación con T-521a
Pasos:
- `normalizar_65034.py`: CSV 65034 normalizado como dice el informe de T-521a (36.554 filas y 338 vacías omitidas, el mismo recuento).
- El seccionado nacional `inputs/seccionado_2025.zip` (sha256 `55c9da7e…`) sin normalizar.
- `montaje_c_m01_m05.sh`: M01-M05 desde cero con el contrato `_2026`, en dos `git worktree`: `main@f7249e67` (el commit de T-521a) y la rama.

Resultado (`huellas_montaje_c.csv`): **50 de 52 iguales** entre `main` y la rama, incluidas La Rioja (nac26) y Toledo (nac45). Solo cambian Madrid y Málaga, con las mismas huellas que en el montaje A. Los montajes A y C dan la misma huella en todas las provincias que miden los dos.

Las huellas de T-521a no salen con ninguno de los tres montajes probados:
- montaje A;
- montaje C;
- contrato `_2025` rematerializado con `contrato_m01_desde_paquete.py` y el paquete de la adquisición (nac01: `afef44563fd0958c`/`6c41f69a72578c6d` frente a `c330a20a…`/`d326719f…`).

T-521a se hizo con un paquete sintético que no está guardado y con un contrato `_2025` rematerializado. Con ese montaje fallaban nac25, nac35 y nac47, que con los montajes A y C pasan. La diferencia es del montaje, no del código: con las mismas entradas, `main` y la rama son idénticos.

## Nueva línea base (para la próxima comparación)
`LINEA_BASE.json` guarda todo lo necesario para repetirla:
- **Entradas con su huella:**
  - seccionado nacional `55c9da7e…`, en `inputs/partes`;
  - 65034 original `91d3ff9a…`, en `inputs/partes`;
  - 65034 normalizado, guardado en `entradas/` (zip `697ca774…`, CSV `278ccb16…`; el zip sale byte a byte con `normalizar_65034.py`);
  - sha256 de los 52 contratos `_2026`, que son los mismos en `main@f7249e67` y en la rama.
- **Código:** `main@f7249e67` y la rama.
- **Resultado:** las huellas de formación y de optimización de cada provincia en los dos códigos (50 de 52 iguales).

## Entorno (T-685)
Las huellas dependen de GEOS, shapely y numpy. `LINEA_BASE.json` anota en `entorno` las versiones (Python 3.11.13, numpy 2.4.6, shapely 2.1.1 con GEOS 3.13.1, pandas, geopandas, pyogrio, pyproj) y `requirements.lock` 1.2.0 las fija; la imagen de CI y los runners lo instalan igual. Main y rama se miden siempre en ese mismo entorno: `python -m pip install -r requirements.lock` y, antes de medir, `python -m unittest tests.test_t685_entorno_fijo` (falla si el entorno instalado difiere). La huella de P30 (`P30.json`, `entorno`) ya guarda numpy, shapely y GEOS.

Medición de T-685 (2026-12-03, motor con Deslinde 1.7.0, main f013a295): dos venv nuevos de CPython 3.11.13 exacto (`uv python install 3.11.13`; el de la imagen de CI; con 3.11.18 salieron las mismas 52 huellas) con `requirements.lock` 1.2.0 (numpy 2.4.6, shapely 2.1.1, GEOS 3.13.1, pandas 2.3.2, geopandas 1.1.1, pyogrio 0.11.1, pyproj 3.7.2) más `requirements-exacto.lock`, y el venv de `requirements-gerrychain-m05.lock` como `DDD_GERRYCHAIN_PYTHON`. Un `git worktree` por entorno con `inputs/_nacional` (de `b.nacionales(None, ediciones=(2025,))`, sin el INE vivo). En cada uno, con `PYTHONHASHSEED=0`: `python entradas2026.py <salida> nac01 … nac52` y `formacion_y_optimizacion.sh <raíz> <salida> <nacNN>` por territorio.
Resultado: 52 de 52 iguales entre los dos entornos (50 con huella; nac26 y nac45 fallan en las entradas en los dos). Frente a T-666 cambian nac06 y nac36, que ahora coinciden con `medicion_t666b.huellas_main`. La causa es el Python: con 3.13.18 y el mismo lock salen las huellas antiguas de T-666; con 3.11.18, las nuevas. Mide siempre con el Python de la imagen de CI (3.11.13); `tests/test_t685_entorno_fijo.py` falla cerrado con otro.

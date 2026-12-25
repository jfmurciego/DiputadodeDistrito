---
paths:
  - "motor/modulos/**"
  - "motor/ddd_core/**"
  - "motor/territorios/**"
  - "pruebas/tests/**"
---

# Diagnóstico local (sin descargar artefactos: desde la sesión cloud dan 403)

- El propietario sube con un script desde su Mac el grafo M03 y el M01 del run a una rama `diagnostico/*`
  (`lanzadores/subir_diagnostico_t02.sh` en la rama `lanzadores-mac`; acepta `ddd-state-<run>-M03` o `-M03U`).
- Copia ambos a `motor/territorios/<t>/.cache/ddd/preparacion/<t>_2025/` y ejecuta el motor real:
  `python motor/modulos/04_generar_semillas.py --params motor/territorios/<t>/config/<t>_2025.yaml` (no `ddd_core.m04_seed_engine`,
  que omite la unidad flexible :F de 7.6.0) y
  `python motor/modulos/05_optimizar_distritos.py --params …`. Las rutas se resuelven respecto al contrato: las copias
  temporales del contrato van en `motor/territorios/<t>/config/`, nunca fuera.
- Antes de gastar una 00, prueba el cambio en local (M04+M05 tardan ~15 s) con el contrato temporal. Los volcados
  `diagnostico/*` traen M01 y M03 grafo, pero no `*_m03_particiones*` (las islas no corren).
- `ddd-audit-<run>` (KB) trae `block_causes.json`; el informe M05 está en `ddd-state-<run>-M05` (~80 MB).
- Instala siempre con `operacion/requirements.lock`: con pyogrio 0.13.0 (GDAL 3.12) M05 aborta con «unidad partida» en las provincias 01-23 con K>1
  (`ddd_unit_id` «NN:…» se lee como hora); no es pandas 3. `python motor/herramientas/matriz_pilas.py comprobar` dice si tu pila está medida.
- Pytest no viene instalado: `pip install -r operacion/requirements.lock pytest==8.4.2`. La suite entera pasa de 10 min
  (~15 min: en segundo plano); la CI usa `unittest` por módulos, y en local basta con los ficheros de materialización,
  política, gobernanza y contratos. `test_pipeline_adversarial_c07` y `test_pipeline_sintetico_m01_m06` fallan en
  local también en `main` (entorno); en CI pasan. Sin geopandas, `M05Determinism` de R015 da error en local.
- Regresión: los zip M04/M05 cambian de hash en cada ejecución (llevan fecha); compara el GeoJSON descomprimido
  (`unzip -p … | sha256sum`) y el informe con claves ordenadas.
- El «hard=N» del log de M05 cuenta también los exentos de suelo; la verdad está en `population_baseline_status` y en
  los no-PASS del informe.
- M05 escribe `ddd_unit_id` sin tipo OGR («Skipping field»): lee las unidades del M04 con
  `m04_seed_engine_v7411.load_geo`. Sin M01 (Andalucía, volcado del 28-10) se rehace con las secciones del M05 quitando
  las columnas `ddd_*` y `district_*`.
- No hagas `git stash` ni edites `motor/ddd_core/` con una regresión en segundo plano: los procesos que arrancan cargan
  código a medias. `/usr/bin/time` no existe en la sesión cloud.
- M04 de Málaga (nac29) usa la formación exacta: sin OR-Tools falla con `FORMACION_SIN_ORTOOLS` tras ~100 s. Instala también `operacion/requirements-exacto.lock` (`--no-deps --require-hashes`); Cádiz y Murcia corren sin él.
- `load_params_yaml` resuelve como ruta toda cadena del contrato con «/» o extensión conocida (también un texto libre): al comparar salidas de M02/M03 entre directorios, las pasarelas ya llevan el texto declarado (M02 7.5.2), pero otros campos de texto no se tocan.
- En una sesión cloud limpia faltan pyproj, geopandas y gerrychain (y networkx, shapely, numpy, pandas): instálalos
  con pip, versiones de `operacion/requirements.lock`, antes de los tests del ensemble o de R015. Los contratos con
  `topology_bridges` o exenciones por partición no valen para el ensemble; la exención municipal sí (T-98, motor 1.3.0).

## Lecciones 08-11 (Coordinador)
- Antes de buscar una regresión, compara el algoritmo de los dos runs: `UI_ALGORITHM` en el log de «Planificar» y `optimization_algorithm` en `evidencia/ejecuciones_completas/<run>.json` (CyL: «GerryChain 50» pasó, «Canónico» no; el canónico dejaba 2 mixtos en Ávila 05019, arreglado en M05 7.4.3, #546).
- Un desajuste de sección que no cambia el distrito no es error de distrito: mira la composición antes de regenerar (Valencia/Bétera, regla «contenida_distrito», #538).
- «Identidad remota no única» también sale con 0 artefactos: la retención del paquete electoral es de 30 días; el catálogo puede apuntar a uno ya purgado (Canarias). Receta: 03 con reutilizar=false → `prepare_one` → 00 «Reutilizar».
- Tests de M05 en la sesión cloud: instala `operacion/requirements.lock` (geopandas, pyproj).
- Visor v2 (T-109): la maqueta tenía 156 polígonos vacíos y Ávila desplazada; en cloud MapLibre se prueba con `npm pack` + `page.route`.
- Escaño oficial ≠ K de DDD (N06, 407): los escaños 2026 (Madrid 38, Cádiz 8) no tocan `k_districts`.
- Motor nuevo, aceptación y núcleos (10-11): sin GerryChain/OR-Tools/geopandas en la nube los tests de aceptación usan fixtures sintéticos (`certificador_exacto.juzgar` funciona sin OR-Tools); las entradas reales de la batería no están en git. Si cambian reglas, semilla, N o calidad, regenerar `HUELLAS_FIJAS`. La referencia de núcleos de la competición sale del M04 (`district_id` + `ddd_closed_urban`); un dato parcial o corrupto es `ErrorDatos`, nunca un respaldo silencioso (solo se degrada si falta por completo, con el motivo en `log.txt`); un zip corrupto lanza `BadZipFile`. En tests, las clases antes de `if __name__ == "__main__"`.
- Naturalidad/cadenas (10-11): `recom` de GerryChain comprueba contra un único `pop_target`: con objetivos por circunscripción, epsilon holgado y corte en el `bipartition_tree`. El M04 de unidades internas no se reconstruye con otro grafo (los trozos cambian). `topology_bridges` llega como entero sin cero inicial (`zfill(10)`); en islas la partición hace de provincia. Un proceso largo con `| grep` sin `--line-buffered` oculta errores; el segundo plano muere a las 2 h (tandas con `--reanudar`). `rm -rf $D/*` lo bloquea la guarda: `"${D:?}"`. Una cifra de README se recalcula desde el CSV (restar sin redondear antes); «anidamiento» por construcción no prueba nada, sí la reproducibilidad (Badajoz 6/6).
- Entorno cloud (11-14): sin `geopandas/pyproj/shapely/ortools/pytest` salen ~140 errores de import falsos: `pip install -r operacion/requirements.lock pytest` (y `pyproj` real, no un stub: rompe `Transformer`). Los procesos hijos no heredan `PYTHONPATH`. No edites código mientras corre una competición en segundo plano. Sustituciones `s.replace(old,new)` en scripts: `assert old in s` antes (fallan en silencio). Una cadena como «APPLIED» contiene «PP» y la rechaza `test_r039` (módulos sin nombres de partido).
- GerryChain puro y esperas (T-465, 26-11): sobre átomos cuesta 2,6-18 min por cadena de 10⁵ pasos (≈60× Deslinde) y no mejora a Deslinde; como referencia basta con 10⁴. Los procesos lanzados con `xargs` en segundo plano sobreviven al fin de turno; las esperas, con Bash `run_in_background` (Monitor caduca a los 5 min).
- Capturas de Explorar (T-506, 26-11): servir una copia con `web/visor/v4/*` más `web/visor/v2` como raíz con `python -m http.server` (las rutas son `../` desde /mapa/), Playwright sobre /mapa/, provincia por `#search` + Enter. Lotes grandes de unittest (>120 s): por módulos o a la CI.

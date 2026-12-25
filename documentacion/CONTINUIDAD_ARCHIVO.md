# Continuidad del archivo: matriz de reconstrucción y escenarios de pérdida

Versión: 1.0.0
Fecha: 2026-12-18
Estado: candidato
Anterior: ninguna (fichero nuevo)
Origen: M-A9GOB-13 de la auditoría del 18-12-2026 (H-A9GOB-14).

Qué se pierde y qué se rehace si cae GitHub, si cae R2 o si se compromete la cuenta. Las tablas las genera
`motor/herramientas/matriz_reconstruccion.py` sin red, a partir de los inventarios versionados; cada cifra viene de un fichero
citado en la columna «Inventario». Cifras a 2026-12-18; para regenerarlas: `python motor/herramientas/matriz_reconstruccion.py --markdown`.
`python motor/herramientas/matriz_reconstruccion.py --comprobar` sale con 1 si un producto no reconstruible tiene menos de 2 copias independientes
fuera de la deuda declarada (abajo); lo vigila `pruebas/tests/test_matriz_reconstruccion.py`.

## Qué cuenta la matriz
- **Dominio de fallo:** `github` (repositorio, releases, blobs de git), `r2` (Cloudflare R2; todos los objetos inventariados están en el bucket `ddd-research-archive`), `zenodo` (depósitos con DOI) y `fuente_oficial`
  (el sitio del organismo que publica el dato). **Copia independiente** es una copia en un dominio distinto: dos objetos de GitHub cuentan como una.
- **Reconstruible** vale «sí» solo si hay un procedimiento que devuelve el mismo sha256 desde un origen público (`fuentes`) o desde el repositorio (`web`).
  Lo que genera el motor (mapas M06, resultados, paquetes P10) se declara «no» mientras la reproducción bit a bit no esté comprobada
  (`documentacion/REPRODUCCION_POR_TERCEROS.md`, «Estado real»).
- **Presencia en R2:** la da el único listado real del bucket que hay versionado (P74 del 2026-12-12, 5.131 objetos: `archivo/docs/ESTUDIOS/T760_PODA_R2/inventario_r2_20261212.csv`, con clave y bytes,
  sin sha256). Un objeto archivado después solo cuenta si su inventario lo declara con fecha posterior. Las copias por edición de los paquetes P10
  (`archivo/docs/ESTUDIOS/T145_PODA_R2/copias_p10_por_edicion.csv`) son un plan, no una copia: no cuentan.
- **Lo que no hace:** no vuelve a listar R2, no comprueba que un blob de git siga accesible ni inventaría el sitio ya desplegado (Pages, R2) ni las copias locales de ninguna persona.

## Matriz
<!-- matriz:inicio -->
### Productos

| Familia | Inventario | Objetos | Con sha256 | Bytes registrados | github | r2 | zenodo | fuente oficial | Con menos de 2 copias | Sin ninguna copia | Reconstruible |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `codigo` · Código del proyecto (repositorio) | `CITATION.cff`, `documentacion/PUBLICACION_ZENODO.md` | 1 | 0 | sin dato | 1 | 0 | 0 | 0 | 1 | 0 | no |
| `fuentes` · Fuentes INE, Interior y BOE | `motor/orchestracion/fuentes_r2.json`, `motor/inputs/MANIFEST.sha256`, `archivo/docs/ESTUDIOS/T760_PODA_R2/inventario_r2_20261212.csv` | 659 | 652 | 1.267,2 MiB (12 objetos sin dato) | 8 | 647 | 0 | 659 | 7 | 0 | sí |
| `paquetes_p10` · Paquetes de fuentes P10 por territorio | `archivo/docs/ESTUDIOS/T145_PODA_R2/copias_p10_por_edicion.csv`, `motor/herramientas/publicar_paquete_referencia.py`, `archivo/docs/ESTUDIOS/T760_PODA_R2/inventario_r2_20261212.csv` | 120 | 120 | sin dato | 2 | 68 | 0 | 0 | 120 | 50 | no |
| `mapas_m06` · Mapas M06 del registro | `motor/orchestracion/publicaciones_visor.json`, `motor/orchestracion/almacen_m06_r2.json`, `archivo/docs/ESTUDIOS/T760_PODA_R2/inventario_r2_20261212.csv` | 254 | 254 | sin dato | 254 | 7 | 0 | 0 | 247 | 0 | no |
| `resultados` · Resultados por distrito (M08) | `datos/resultados/MANIFEST.json` | 71 | 71 | sin dato | 71 | 0 | 0 | 0 | 71 | 0 | no |
| `web` · Código y textos del sitio (`web/`) | `web/` | 220 | 220 | 6,1 MiB | 220 | 0 | 0 | 0 | 220 | 0 | sí |
| `paquetes_zenodo` · Paquetes de mapas con DOI (versiones reales) | `web/visor/v4/doi_versiones.json` | 71 | 71 | sin dato | 71 | 0 | 71 | 0 | 0 | 0 | no |
| `archivo_ejecuciones` · Artefactos de ejecuciones archivados en R2 | `motor/orchestracion/archivo_r2.json`, `archivo/docs/ESTUDIOS/T760_PODA_R2/inventario_r2_20261212.csv` | 1452 | 1452 | 2.375,8 MiB | 0 | 1449 | 0 | 0 | 1452 | 3 | no |

### Escenarios

| Escenario | Dominios perdidos | Objetos irrecuperables | Objetivo (irrecuperables) |
|---|---|---:|---:|
| GitHub cae | github | 594 | 0 |
| R2 cae | r2 | 1570 | 0 |
| Cuenta comprometida | github, r2 | 2118 | 0 |

### Orden de reconstrucción

1. **Repositorio.** Clonar `main` (código, contratos e inventarios). Hoy solo hay copia en GitHub.
2. **Fuentes oficiales.** Bajar INE, Interior y BOE y comprobar cada sha256 contra `motor/orchestracion/fuentes_r2.json` y `motor/inputs/MANIFEST.sha256`.
3. **Paquetes P10.** Restaurar el paquete de fuentes de cada territorio (`package_sha256` de su contrato); no se rehace desde la fuente pública.
4. **M01-M03.** Preparar base territorial, adyacencias y grafo con el código de `main` y el paquete del paso 3.
5. **P30 y M06.** Generar los distritos (canónico M04+M05, cadenas ReCom y Deslinde) y consolidarlos en M06.
6. **M07-M08.** Agregar los resultados electorales a los distritos y cerrar el producto final.
7. **Publicación (P40, P50).** Publicar sitio y datos abiertos; los paquetes con DOI se depositan en Zenodo.
<!-- matriz:fin -->

## Lo que dice hoy (2026-12-18)
- **Código del proyecto:** una copia, en GitHub; Zenodo solo admite mapas (`documentacion/PUBLICACION_ZENODO.md`). Si cae GitHub se pierden también los contratos y los inventarios con los que se rehace todo lo demás.
- **Mapas M06 del registro (254) y resultados (71):** el registro los referencia por `blob_sha` de git (GitHub); solo 7 mapas tienen además su run en un objeto `arc-p/m06/` del listado de R2. Los mapas vigentes de
  `datos/abiertos/INDEX.json` están, en otro objeto y con otro sha256, dentro de los paquetes de la versión 1.1.0 de Zenodo (familia `paquetes_zenodo`: 71 paquetes con dos copias, Zenodo y el release de GitHub).
- **Paquetes P10 (120 del plan):** 68 figuran en `arc-e/paquetes-p10/` del listado del 12-12 y 2 (Huesca y Ceuta) están en el release público `fuente-paquete-referencia-2025`; **50 no figuran en ningún sitio**
  (puede que hoy estén en `fuentes/por-territorio/`, la ruta que escribe P71 y que lee antes `motor/herramientas/publicar_paquete_referencia.py`, pero el listado del 12-12 no trae ninguna clave de esa ruta y no hay inventario posterior). El INE cambia tablas (`motor/orchestracion/fuentes_r2.json`, 29005.csv): un paquete no se rehace desde la fuente pública.
- **Fuentes (659):** 647 en R2 (todas las que tienen `clave`; su campo `estado` sigue diciendo «pendiente», pero el listado del 12-12 ya las trae), 8 con copia en GitHub (releases de respaldo y entradas versionadas de
  `motor/inputs/MANIFEST.sha256`) y 7 solo en su origen público. Interior rechaza a los runners: el espejo de las mesas de 2023 está en el release `fuente-infoelectoral-02202307`.
- **Artefactos de ejecuciones (1.452):** 1.449 solo en R2 (el run y su artefacto caducaron en GitHub, `caducidad_original`) y 3 sin copia: no figuran en el listado.

## Escenarios y objetivos de recuperación
Objetivo común (RPO): 0 objetos irrecuperables, es decir, todo producto no reconstruible conserva una copia fuera del dominio perdido. La columna «Objetos irrecuperables» de la matriz dice
cuánto falta hoy. Objetivo de tiempo (RTO): sin fijar; se medirá en el primer simulacro de restauración (paso futuro).

| Escenario | Se da por perdido | Sobrevive | Primera acción |
|---|---|---|---|
| GitHub cae | repositorio, releases y blobs de git | R2, Zenodo y los organismos | Sin copia del código fuera de GitHub no hay procedimiento: recuperar el código es lo primero (paso futuro 1). |
| R2 cae | el bucket entero | GitHub, Zenodo y los organismos | Rehacer las fuentes desde su origen y comprobar cada sha256 contra `motor/orchestracion/fuentes_r2.json`; los paquetes P10 y los artefactos archivados no se rehacen. |
| Cuenta comprometida | GitHub y R2 (las credenciales de R2 son secretos y variables de GitHub) | Zenodo (versiones ya publicadas) y los organismos | Revocar credenciales y tratar como no fiable todo lo que solo está en GitHub o en R2 hasta compararlo con Zenodo (`web/visor/v4/doi_versiones.json`). |

## Deuda declarada
Familias no reconstruibles con objetos de menos de 2 copias independientes que hoy se aceptan (`DEUDA_DECLARADA` en `motor/herramientas/matriz_reconstruccion.py`): `codigo`, `mapas_m06`,
`resultados`, `paquetes_p10` y `archivo_ejecuciones`. Una familia nueva con una sola copia falla la comprobación. Qué copiar y dónde es decisión del propietario.

## Pasos futuros (no implementados)
1. Instantánea del código fuera de GitHub: archivo del repositorio en Software Heritage y/o depósito del código en Zenodo en cada versión del motor (requiere decisión y frase del propietario).
2. Verificador de integridad de solo lectura de R2 y de los blobs del registro (M-A9GOB-06 y M-A6-10 de la auditoría): vuelve a listar, recalcula sha256 y sustituye el listado del 12-12 por uno vigente.
3. Simulacro de restauración con medición de tiempo, para fijar el RTO.

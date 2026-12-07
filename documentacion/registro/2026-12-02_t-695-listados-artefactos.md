## 2026-12-02 — T-695 — Listados de artefactos: por nombre o paginación completa

**Causa.** `archivo_origen.py` (P30, M08 a R2) y `localizar_artefacto_durable.py` listaban `actions/runs/<run>/artifacts?per_page=100`
sin paginar y filtraban después: en una P00 con más de 100 artefactos (el run 46961719612 tenía 119 antes de P21) el buscado
queda en la página 2 y se declara ausente o caducado. T-694 (#1267) lo corrigió en P10, P20 y P30; no en las herramientas compartidas.

**Cambio (solo `herramientas/`).** `archivo_origen.py` 1.0.7 y `localizar_artefacto_durable.py` 1.3.1 piden `?name=<exacto>`;
`verificar_bytes_paquete.py` 1.0.1 codifica el nombre en la URL. Fallo cerrado: `archivo_origen` da `ARCHIVO_R2_ARTEFACTO_AUSENTE` (0) o
`ARCHIVO_R2_ARTEFACTO_AMBIGUO` (varios) con `ARCHIVO_R2_FAILED`; `localizar` mantiene 44 (varios vivos); `verificar_bytes_paquete` 44 / 42.
Los YAML no se tocan aquí: #1267 sigue abierta y cambia p10/p20/p30/p00-cadena. Pendiente en una segunda PR tras fusionarla (filas «pendiente»).

**Auditoría** (sitio → qué busca → cómo lo busca hoy → estado):

| Sitio | Qué busca | Hoy | Estado |
|---|---|---|---|
| herramientas/archivo_origen.py:151 | M06/M08 del run | `?per_page=100` | **corregido** `?name=` + AUSENTE/AMBIGUO |
| herramientas/localizar_artefacto_durable.py:219 | estado/auditoría acreditados | `?per_page=100` | **corregido** `?name=` (varios = 44) |
| herramientas/verificar_bytes_paquete.py:58 | paquete de fuentes | `?name=` sin codificar | **corregido** `quote`; 44/42 ya cerraban |
| herramientas/almacen_m06_r2.py:155 | estado y auditoría M06 | `?name=` + exige 1 vivo | legítimo (T-628) |
| herramientas/archivar_artefactos_r2.py:516 | inventario global | `?per_page=100&page=N` hasta lote corto | legítimo (paginación completa) |
| herramientas/detectar_producto_electoral_huerfano.py:287-311 | evidencia ya descargada | compara `total_count` con lo recibido | legítimo (falla si no coincide) |
| herramientas/descargar_artefacto.py | envoltorio `gh run download --name` | nombre exacto | legítimo |
| p00-cadena.yml:332; p00-campana.yml:531,536; p70-archivo.yml:341,346 | artefactos del run (evidencia) | `--paginate --slurp` | legítimo |
| p10-fuentes.yml:356,819; p20-distritos.yml:307,1626,2270,2406; p30-resultados-electorales.yml:188,284,332 | paquete/estado/auditoría por nombre | `per_page=100` sin nombre en main | #1267 (T-694) los pasa a `?name=`; verificar tras fusión |
| p10-fuentes.yml:933 | snapshot eleccionesdb | `?name=` | legítimo |
| p10-fuentes.yml:1465; p20-distritos.yml:608; p70-archivo.yml:879 | inventario global | `--paginate` | legítimo |
| _reutilizable-puerta-validacion.yml:127,171 | artefactos de la fuente / auditoría del run | `per_page=100` sin nombre | **pendiente** (2.ª PR) |
| _reutilizable-puerta-validacion.yml:132 | artefacto por nombre (global) | `?name=` | legítimo (comprobar que exige uno solo) |
| p40-publicacion.yml:179,903 | existencia de `github-pages`, recuento de artefactos | `per_page=100` sin nombre | **pendiente** (2.ª PR; recuento: paginar) |
| p70-archivo.yml:496 | informe/auditoría de recuperación | `per_page=100` sin nombre | **pendiente** (2.ª PR) |
| `gh run download -n/--name` (p10, p20, p30, p70) | un artefacto por nombre | nombre exacto | legítimo |
| `gh run download --pattern` (p20:960, p40:496-510, p70:229) | varios por patrón | patrón | **a comprobar**: si `gh` pagina su propio listado; no verificado aquí |

**Pruebas.** `tests/test_t695_listados_artefactos.py` (7): API simulada con 119 artefactos de relleno y el buscado en la página 2,
filtrando por `name` y paginando de 100 en 100. Sin el arreglo: 3 fallos y 2 errores; con él, OK. Más los 190 tests que importan los
módulos tocados, `GovernanceHeaders`, `test_t220_renombrado` y `comprobar_guardian_main.py todo`.

**Riesgos.** Ninguno de huellas M04/M05. No requiere 00. Fusionar en un hueco sin cadena en marcha (D-276), con `no-automerge`.

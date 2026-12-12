## 2026-12-12 — T-777 — P80 comparativa: el estado M06 se baja de arc-p/m06

- Causa: P80 «comparativa GerryChain y redist» falló dos veces (runs 48907458629 y 48909539150): el job buscaba el estado M06 en `ci-productos/territorial/<run>/…`, donde solo existe el de aut03; los de las campañas están en `arc-p/m06/<nombre>_<sha12>.zip` (`almacen_m06_r2.py conservar`). La instalación de GerryChain no fallaba (log: «Successfully installed … gerrychain-1.0.0»).
- Cambio: `estado_m06_r2.py` 1.0.0 (clave de (nombre, sha256), bajada, comprobación del sha256 y extracción segura; salidas 44, 45 y 2); `p80_comparativa.sh` 1.1.0 lo usa primero y cae a `producto_r2.py` si no está; `exportar_caso_comparativa.py` 1.1.0 acepta el grafo P23 repetido con el mismo contenido (el estado de campaña lo trae en `cache/` y puede repetirlo bajo `run/`). El workflow no cambia.
- Pruebas: `test_estado_m06_r2` (5) y dos casos nuevos en `test_exportar_caso_comparativa`.
- Límite: no se ha podido comprobar el contenido de un zip real de arc-p; si falta el grafo o la competición del P30 en él, el exportador falla cerrado con `COMPARATIVA_ESTADO_INCOMPLETO`.
- Efectos: sin 00; solo lectura de R2; no escribe en R2 ni en main.

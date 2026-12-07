## 2026-12-05 — T-599 — PR 3b: el histórico por época llega al sitio y a los resultados ligeros

Causa: con los kinds `historico_m06`/`historico_m08` en el registro (PR 3a), `preparar_visor_ejecucion` lanzaba «kind no soportado» y no había forma de sacar los resultados por distrito de una elección histórica (diseño T-395 C12 y C15).
Cambio: `herramientas/preparar_visor_ejecucion.py` 1.7.0 (copia 1.6.1 en `legacy/`): `historico_*` se materializa en `data/results/epoca/<AAAA-MM>/<territorio>/<run>/m0X.geojson` y se ordena tras todo lo vigente; `herramientas/resultados_ligeros.py` 1.6.0 (copia 1.5.0): `--kind historico` lee los `historico_m08` de la elección (run mayor) y escribe en `datos/resultados/epoca/<AAAA-MM>/`; una elección sin entradas falla cerrado (`RESULTADOS_SIN_ENTRADAS`). Sin `--kind`, idéntico a 1.5.0. Test nuevo `test_t599_visor_datos_historico` (10).
Pruebas: 10 nuevos; 190 tests de los 17 módulos que usan estas herramientas, en verde. No toca el workflow P40 (PR 4, con `describe-historico`).
Riesgos: depende de #1375 (kinds en el registro). `no-automerge`.

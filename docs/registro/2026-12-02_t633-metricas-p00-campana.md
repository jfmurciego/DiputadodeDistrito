## 2026-12-02 — T-633 — «P00 a la primera» se mide con P00 Campaña y se retira la puerta del paquete electoral

- **Causa.** `metricas_proceso.py` filtraba las ejecuciones de la 00 por `ejecucion-completa-proyecto.yml` (borrada), así que
  «P00 a la primera» no veía ningún run de campaña. `medir_fallos_repetidos.py` aún aceptaba el nombre antiguo.
- **Cambio.** `metricas_proceso.py` 1.2.3: `WF_00 = p00-campana.yml`; el filtro pasa a `runs_de_00`. `medir_fallos_repetidos.py`
  1.0.1: `WORKFLOWS_00` solo con `p00-campana.yml`. Copias en `legacy/herramientas`.
- **Borrado.** `herramientas/comprobar_paquete_electoral_remoto.py` y su test: D-251/T-625, cubierto en P20. Sin llamadores
  (grep en `herramientas/`, `tests/`, `.github/`, `.claude/`; solo lo nombraba una lista de `--help` de `test_t375_p10_equivalencia.py`,
  ya corregida). Última versión (1.0.2) en `legacy/herramientas`.
- **No borrado.** `herramientas/consumir_par_fuentes_legislatura.py` tiene llamadores vivos (`p00_funciones.py:91`,
  `estado_derivado_f10.py:274` y unos 12 tests): queda para decisión del Planificador. `tests/legacy` intacto.
- **Pruebas.** `tests/test_metricas_proceso.py` (histórico simulado con runs de campaña, 00 antigua y `push`).
- **Efectos.** No toca el motor ni huellas; no exige ninguna 00.

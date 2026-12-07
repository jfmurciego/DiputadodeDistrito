# T-724b — Referencias a `gestor-campanas.yml` y `preparacion-legislatura-vigente.yml` (main 46a44def)

Búsqueda: `git grep -n "gestor-campanas\|preparacion-legislatura"` (206 líneas fuera de legacy y registro).
Criterio: nada que use la cadena actual cambia de comportamiento. Ninguna referencia es funcional para la cadena;
solo dos son código que se ejecuta y se quedan (con su prueba actual).

| Referencia | Qué hace | Decisión |
|---|---|---|
| `.claude/skills/lanzar-campana/SKILL.md` (descripción y línea 15) | Texto de la skill: avisa de que el Gestor se retiró | **Se quita** (la skill ya dice que toda campaña va por P00 Campaña) |
| `.github/workflows/p00-cadena.yml:53` | Entrada `CAMBIOS 1.2.0` (historia): de dónde salió el job `par` | **Historia**: se queda; tocarla exigiría VERSIÓN, ANTERIOR y copia en legacy sin cambiar comportamiento |
| `herramientas/guion_lanzar.py:18,54` | `RETIRADOS["gestor"]`: `--workflow gestor` sale 64 con el motivo (código vivo); línea 18 es `CAMBIOS` | **Se queda**: probado por `tests/test_t516_guion_lanzar.py`; quitarlo cambia el mensaje de error |
| `herramientas/medir_fallos_repetidos.py:43,272` | `WORKFLOWS_GESTOR`: cuenta ejecuciones antiguas del Gestor que siguen en la API | **Se queda**: cambia los totales históricos; `tests/test_t491_medir_fallos_repetidos.py:55` lo cubre |
| `herramientas/clave_eleccion.py`, `generar_provincias_congreso*.py`, `legislatura_vigente.py` (`CAMBIOS`) | Historia de versiones | **Historia** |
| `tests/test_t585_lista_workflows.py:50-53` | Tabla de retirados con su copia en legacy | **Se queda** (es la prueba de la retirada) |
| `tests/test_t613_funciones_p00.py`, `test_t614_escuchas_workflow_run.py:47`, `test_t591a_paridad_historica.py`, `test_legislatura_vigente.py`, `test_gestor_campana_nacional.py`, `test_corte_5_0_0_equivalencias.py:84-85`, `tests/generar_equivalencias_5_0_0.py` | Comentarios de retirada o aserción `assertNotIn` de que ya no existen | **Se quedan** (comprueban la ausencia) |
| `tests/test_t491_medir_fallos_repetidos.py:55`, `tests/fixtures/guion_lanzar/**`, `tests/legacy/**` | Fixtures congeladas | **Historia** |
| `docs/ARQUITECTURA/CORTE_5_0_0.md`, `EQUIVALENCIAS_5_0_0.md`, `EQUIVALENCIAS_D129.md`, `docs/autorizaciones/*`, `docs/ESTUDIOS/*`, `docs/AUDITORIAS/*`, `docs/TRASPASO_*`, `docs/INVENTARIO_IMPACTO_*` | Equivalencias y estudios fechados | **Historia** |
| `evals/oro/casos/ADV-11.json`, `evals/oro/resultados/*` | Caso de oro que cita un diff real | **Historia** (fixture) |
| `dashboard/metricas_proceso.json`, `orchestracion/metricas_proceso.json` | Métricas generadas de runs antiguos | **Historia** (generado) |

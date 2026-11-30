## 2026-11-30 — T-589 — Retirar el workflow «_P00 Campaña — Elección» (limpieza, PR 3)

**Causa.** El diseño aprobado de la limpieza (PR #1110, D-235, D-239) retira `activacion-por-eleccion.yml`: lanzaba la
activación, la 03 o la 00 de todos los territorios de una elección, y esa función la cubre la P00 nueva.

**Barrido previo.** Workflows, herramientas, Gestor, fichas de `docs/autorizaciones`, skills y reglas: ningún workflow
lo llama ni lo encadena (solo `ejecucion-completa-proyecto.yml` conserva la entrada `lanzado_por_eleccion`, que él
rellenaba, sin otro uso; se deja tal cual hasta su retirada). `herramientas/clave_eleccion.py` solo lo cita en un
comentario. Lo demás son tests de listas y documentos históricos.

**Cambio.** El fichero pasa a `legacy/workflows/activacion-por-eleccion_v1.1.4_20261130.yml` (copia íntegra). En
`tests/test_t585_lista_workflows.py` sale de la lista de transición y entra en `RETIRADOS`, con una prueba de que no
existe en disco y de que su copia está en legacy. Se quita de las listas de botones y nombres de
`test_codauto_preparation_contract`, `test_design_a_matriz_sintetica` y `test_t397_nombres_workflows`; `test_corte_5_0_0_equivalencias` admite el retirado ausente; el test de
`test_clave_eleccion` pasa a comprobar que ya no existe. No se toca ningún otro workflow.

**Pruebas.** `python herramientas/comprobar_guardian_main.py registro` y `python -m unittest tests.test_t553_permisos_workflows`, más los tests tocados.

**Riesgos.** Ninguno en producción; no exige cambios de motor ni una 00. Quien lanzara la activación por elección debe usar la P00 nueva.

**Revisión.** `.dockerignore` 1.4.6 ya admite `legacy/workflows/*.yml` (la copia está en la raíz). El docstring de `herramientas/clave_eleccion.py` deja de citar el workflow (1.2.1, solo comentario; copia de 1.2.0 en legacy). Con la #1116 (T-594), el valor por defecto del workflow dejaba de resolverse con el registro vivo: un motivo más para retirarlo.

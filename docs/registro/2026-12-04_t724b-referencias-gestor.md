## 2026-12-04 — T-724b — Referencias vivas al Gestor y a la Legislatura

Causa: tras retirar `gestor-campanas.yml` y `preparacion-legislatura-vigente.yml` quedaban 206 líneas con su nombre.
Cambio: inventario con decisión por referencia (`docs/ESTUDIOS/T724_WORKFLOWS_INTERNOS/REFERENCIAS_GESTOR_LEGISLATURA.md`):
ninguna es funcional para la cadena; solo se quita el aviso redundante de la skill `lanzar-campana`. El resto es historia
(CAMBIOS, registro, legacy, fixtures) o código/pruebas que comprueban la retirada (`RETIRADOS` de `guion_lanzar.py`,
`WORKFLOWS_GESTOR` de `medir_fallos_repetidos.py`), que se quedan. Ningún workflow ni herramienta cambia: sin VERSIÓN ni legacy.
Pruebas: t585, t545, t696, t706, t707, GovernanceHeaders, workflow_safety, t366/t379 y guardián en local. Riesgos: ninguno.

## 2026-11-30 — T-585 — Poda de legacy/workflows/ (PR 2 de 4)

- **Causa:** `legacy/workflows/` guardaba 526 copias de versiones antiguas de workflows (D-235: la regla de poda aprobada en el
  diseño de la #1110, §B5); cada versión sigue en la historia de git.
- **Cambio:** se borran 325 copias y quedan 201 (antes 526 → después 201). Se conserva una copia si la cita la línea
  ANTERIOR de un workflow vigente (28), cualquier fichero fuera de `legacy/` y `.github/` (tests, fixtures, herramientas,
  skills, reglas, docs, `.dockerignore`; 144 por barrido de texto de todo el repositorio), es la última versión de un
  workflow retirado (58) o está en `retirados_20261031/` (16). Las carpetas de archivo por fecha solo conservan lo citado.
  El guion (conteo y borrado) queda en `docs/ESTUDIOS/T585_LIMPIEZA_WORKFLOWS/PODA_LEGACY_GUION.py`. Test nuevo
  `tests/test_t585_poda_legacy_workflows.py` (límite 210, comprueba también que cada ANTERIOR de los vigentes existe) y una
  línea en `.claude/rules/workflows.md`; no choca con la regla de copias de `gobernanza.md`, que la poda respeta (ANTERIOR
  siempre apunta a una copia existente). No se toca ningún workflow vigente.
- **Pruebas:** suites que leen `legacy/` y workflows, `GovernanceHeaders`, `test_t220_renombrado`, `comprobar_guardian_main.py`.
- **Efectos:** ninguno en motor, datos ni huellas; nada lanzado ni publicado. Desviación del diseño: queda 201 (no ≤200) porque
  la regla conserva la única copia de `verificar-andalucia-2026-provisional`; el límite del test es 210 (margen de subidas).

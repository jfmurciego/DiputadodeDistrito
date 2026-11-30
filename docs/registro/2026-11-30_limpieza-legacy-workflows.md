## 2026-11-30 — T-585 — Poda de legacy/workflows/ (PR 2 de 4)

- **Causa:** `legacy/workflows/` guardaba 526 copias de versiones antiguas de workflows (D-235: la regla de poda aprobada en el
  diseño de la #1110, §B5); cada versión sigue en la historia de git.
- **Cambio:** se borran 308 copias y quedan 218 (antes 526 → después 218). Se conserva una copia si la cita la línea
  ANTERIOR o «ANTERIOR (x.y.z):» de un workflow vigente (87), cualquier fichero fuera de `legacy/workflows/` (incluidos
  `.github/` y el resto de `legacy/`: tests, fixtures, herramientas, skills, reglas, docs, `.dockerignore`; 174 por barrido
  de texto de todo el repositorio), es la última versión de un
  workflow retirado (58) o está en `retirados_20261031/` (16). Las carpetas de archivo por fecha solo conservan lo citado.
  El guion (conteo y borrado) queda en `docs/ESTUDIOS/T585_LIMPIEZA_WORKFLOWS/PODA_LEGACY_GUION.py`. Test nuevo
  `tests/test_t585_poda_legacy_workflows.py` (límite 225; lee el árbol sin git y corre en CI; comprueba que cada ANTERIOR de los vigentes existe, en sus dos formas) `.dockerignore` 1.4.6 (incluye los .yml de la raíz de `legacy/workflows/`, copia 1.4.5 en `legacy/`) y una
  referencia en `.claude/rules/workflows.md` (sustituye la frase duplicada de coordinación: el fichero no puede crecer, `test_skills_coherencia`); no choca con la regla de copias de `gobernanza.md`, que la poda respeta (ANTERIOR
  siempre apunta a una copia existente). No se toca ningún workflow vigente.
- **Pruebas:** suites que leen `legacy/` y workflows, `GovernanceHeaders`, `test_t220_renombrado`, `comprobar_guardian_main.py`.
- **Efectos:** ninguno en motor, datos ni huellas; nada lanzado ni publicado. Desviación del diseño: quedan 218 (no ≤200) porque
  las cabeceras históricas «ANTERIOR (x.y.z)» de los vigentes y las copias citadas desde `legacy/` también cuentan; el límite
  del test es 225 (margen de subidas).

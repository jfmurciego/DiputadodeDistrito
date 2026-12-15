## 2026-12-15 — T-651 — main en verde: contratos autonómicos por época al día con aut08 y aut14

**Causa.** La nocturna 49656392858 y `suite (6)` fallan solo en `test_contrato_epoca_autonomica.Contratos.test_al_dia` (época 2011-11). El commit de bot 45846f24f (cierre de la P00 49326090287, 14-12) reescribió `motor/territorios/aut08/config/aut08_2025.yaml` y `aut14_2025.yaml`; los cinco `contrato_<época>.json` fijan su sha256 en `contrato_base` y quedaron obsoletos. Un commit de datos de bot no corre la suite (ci-lecciones, 10/12).
Los mensajes `FUENTE_R2_SHA256 galicia_parlamento_2024_*` de las anotaciones NO son la causa: son salida de stderr de `test_t354_espejo_galicia` (que prueba el fallo cerrado con bytes `otra cosa`, sha 030762a3…) y el test pasa. El índice `fuentes_r2.json` de Galicia es coherente con los CSV oficiales (T-747h); no se toca. Del mismo modo, `COPIA_SHA_R2_DISTINTO x/1/ddd-state-1-M07.zip` es salida de `test_podar_r2` (fixture), y el rojo de `documentacion` de #1523 es el tope de tamaño de CLAUDE.md/workflows.md por su propio diff.

**Cambio.** Regenerados con `contrato_epoca_autonomica.py generar` los cinco contratos (2011-11, 2015-12, 2016-06, 2019-04, 2019-11); solo cambian dos líneas `sha256` de cada uno (aut08 y aut14).

**Pruebas.** `test_contrato_epoca_autonomica` en verde (6 tests); en `origin/main` falla `test_al_dia`.

**PR.** Pendiente de número.

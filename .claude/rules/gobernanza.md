---
paths:
  - "motor/modulos/**"
  - "motor/ddd_core/**"
  - "motor/ddd_ensemble/**"
  - "motor/herramientas/**"
  - "motor/configuracion/**"
  - "documentacion/**"
  - "archivo/docs/**"
  - "docs/ESTUDIOS/**"
  - "operacion/procedimiento.sh"
---

# Gobernanza de ficheros versionados

- Cada cambio de un fichero versionado sube su cabecera VERSIÓN (con FECHA, CAMBIOS, MOTIVO) y deja la copia
  anterior en `archivo/legacy/` con ANTERIOR apuntando a ella. Lo comprueba `tests.test_r015_invariantes.GovernanceHeaders` (17 ficheros fijos) y, en cada PR,
  el guardián `motor/herramientas/comprobar_version_cambiada.py` (todo `.py` de `motor/` y `pruebas/` con cabecera; falla si cambia sin cambiar su VERSIÓN). Excepción
  escrita en la entrada de registro de la propia PR: `Sin subir VERSIÓN: <ruta> — <motivo de al menos 10 caracteres>` (mudanzas de rutas, cambios mecánicos).
- Los documentos `documentacion/MODULOS/*.md` declaran la versión activa del código (test de gobernanza R015).
- T-545 (02-12): el registro ya no se copia a `archivo/legacy/docs`; su `Anterior:` es `git:<sha>` del último commit (el guardián comprueba que el commit existe). Solo rige para el registro: `GovernanceHeaders` y el resto de ficheros versionados siguen con copia en `archivo/legacy/`. Lo retirado de legacy (nadie lo citaba) está en `archivo/legacy/INDICE_RETIRADOS.tsv` con sha256 y se recupera con `git show <commit>:<ruta>`; `pruebas/tests/test_t545_legacy.py` vigila que no se cite un retirado.
- El registro de cambios no se edita a mano: la entrada de cada PR va en `documentacion/registro/` y la numera un job de `main`
  (`.claude/rules/registro.md`).
- Fichero nuevo: cabecera con VERSIÓN 1.0.0 y `ANTERIOR: ninguna (fichero nuevo)`.
- No renombrar `motor/modulos/0X_*`: están en las huellas M05, en las evidencias N08 y en los tests R015/R016.
- `motor/herramientas/`, `motor/modulos/`, `motor/ddd_core/`, catálogo y política son compartidos: avisa a la otra sesión antes de tocarlos.
- No cambiar suelo, techo, K ni atomicidad sin decisión del propietario.
- Textos públicos (T-463, 26-11): `test_visor_v4_base::test_metodologia_en_lenguaje_llano` veta jerga («repositorio») en metodo.md. Cambiar un DOI exige el mismo valor en CITATION.cff, README y documentacion/PUBLICACION_ZENODO.md (cabecera versionada y legacy; `test_t127_metadatos_zenodo`). Suites largas (T-460): comparar por nombre de test contra un worktree de origin/main, no por recuento.
- Al subir la versión de un test, comprobar que existe la copia en archivo/legacy/ de la anterior (faltaba `test_visor_v4_mapa` 2.2.0, T-506).
- Excepción D-295 (Planificador, 07-12; T-754): un fichero cuyo único cambio es resolver rutas de datos contra `motor/`
  (`raiz_motor`, `motor/` puesto o quitado, el bloque `sys.path` `_t754`) sube VERSIÓN por guion con el CAMBIOS «D-295: rutas de
  datos resueltas contra motor/ (raiz_motor)» y SIN copia en archivo/legacy/. Va en `adaptados` de `motor/herramientas/mudanza_base.json`
  y `mudanza.py verificar` comprueba que su diff se reduce a eso; si no, regla normal (VERSIÓN + legacy).
